"""Build the data snapshot behind the report from EIA-930 six-month balance files.

usage: python prepare_data.py <raw folder> <data folder>

Download the six files below from the EIA Hourly Electric Grid Monitor
(https://www.eia.gov/electricity/gridmonitor/ -> Download Data -> Six-Month Files)
into <raw folder> first:
    EIA930_BALANCE_2024_Jan_Jun.csv ... EIA930_BALANCE_2026_Jul_Dec.csv

The script only selects rows and columns. Values are written exactly as EIA publishes
them: all cleaning is done in Power Query, where each step is visible in the report file.
"""
import csv
import sys
from collections import Counter
from datetime import date, datetime
from pathlib import Path

RAW, OUT = Path(sys.argv[1]), Path(sys.argv[2])
START, END = date(2024, 1, 1), date(2026, 11, 30)  # last complete month at download time

# EIA code -> (short name, full name, area served, time zone used in the EIA files)
OPERATORS = {
    "CISO": ("CAISO", "California Independent System Operator", "California", "Pacific"),
    "ERCO": ("ERCOT", "Electric Reliability Council of Texas", "Texas", "Central"),
    "ISNE": ("ISO-NE", "ISO New England", "New England", "Eastern"),
    "MISO": ("MISO", "Midcontinent Independent System Operator", "Midwest and Gulf South", "Eastern Standard (no DST)"),
    "NYIS": ("NYISO", "New York Independent System Operator", "New York", "Eastern"),
    "PJM": ("PJM", "PJM Interconnection", "Mid-Atlantic and Ohio Valley", "Eastern"),
}
# The seventh US ISO/RTO, Southwest Power Pool, is checked below but left out of the snapshot:
# its hourly demand repeats the previous hour's value on dozens of days (stuck telemetry).
CHECK_ONLY = {"SWPP": "SPP"}

# "Other Fuel Sources" is kept because CAISO reports its batteries there (negative output = charging)
COLUMNS = ["Balancing Authority", "Data Date", "Hour Number", "Local Time at End of Hour", "UTC Time at End of Hour",
           "Demand Forecast (MW)", "Demand (MW)", "Demand (MW) (Adjusted)", "Net Generation (MW) from Other Fuel Sources"]
STAMP = "%m/%d/%Y %I:%M:%S %p"

rows, repeats, last = [], Counter(), {}
total, six = Counter(), Counter()  # adjusted demand by year: every balancing authority in the files vs the six operators
files = sorted(RAW.glob("EIA930_BALANCE_*.csv"))
assert files, f"no EIA930_BALANCE_*.csv files in {RAW}"
for path in files:
    with open(path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            ba = r["Balancing Authority"]
            day = datetime.strptime(r["Data Date"], "%m/%d/%Y").date()
            if not START <= day <= END:
                continue
            mw = float(r["Demand (MW) (Adjusted)"] or 0)
            total[day.year] += mw
            six[day.year] += mw if ba in OPERATORS else 0
            if ba not in OPERATORS and ba not in CHECK_ONLY:
                continue
            utc = datetime.strptime(r["UTC Time at End of Hour"], STAMP)
            rows.append((ba, utc, [r[c] for c in COLUMNS]))

rows.sort(key=lambda x: (x[0], x[1]))
keys = [(ba, utc) for ba, utc, _ in rows]
assert len(set(keys)) == len(keys), "duplicate operator-hour rows"
for ba, _, values in rows:  # stuck telemetry check: an hour that repeats the previous hour's demand exactly
    demand = values[COLUMNS.index("Demand (MW) (Adjusted)")]
    if demand and demand == last.get(ba):
        repeats[ba] += 1
    last[ba] = demand

hours = Counter(ba for ba, _, _ in rows)
days = (END - START).days + 1
print(f"period {START} to {END} ({days} days), files: {len(files)}")
for ba in sorted(hours):
    name = OPERATORS[ba][0] if ba in OPERATORS else CHECK_ONLY[ba] + " (excluded)"
    print(f"  {name:16} hours={hours[ba]:,}  hours repeating the previous value={repeats[ba]:,}")
    assert hours[ba] == days * 24, f"{ba}: expected {days * 24} hourly rows"
assert all(repeats[ba] < 50 for ba in OPERATORS), "an included operator shows stuck demand values"
print("share of all demand in the EIA-930 files: " + ", ".join(f"{y} {six[y] / total[y]:.1%}" for y in sorted(total)))

OUT.mkdir(parents=True, exist_ok=True)
with open(OUT / "hourly_demand.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(COLUMNS)
    w.writerows(values for ba, _, values in rows if ba in OPERATORS)
with open(OUT / "operators.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["BA", "Operator", "Full Name", "Area Served", "Reporting Time Zone"])
    w.writerows([ba, *info] for ba, info in OPERATORS.items())
print(f"wrote {sum(hours[ba] for ba in OPERATORS):,} rows for {len(OPERATORS)} operators -> {OUT}")
