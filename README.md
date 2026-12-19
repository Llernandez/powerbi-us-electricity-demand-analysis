# US Electricity Demand Analysis: Power BI

A Power BI report on hourly electricity demand across six of the seven US grid operators
that run regional power markets: **CAISO (California), ERCOT (Texas), ISO-NE (New England),
MISO (Midwest), NYISO (New York) and PJM (Mid-Atlantic)**. It is built from public data
published by the U.S. Energy Information Administration (EIA) and covers January 2024 to
November 2026: 153,360 hourly readings, about **58% of the electricity demand** EIA reports
for the Lower 48 states.

The project covers the full workflow I do for clients: **pulling public data → checking
and cleaning it → building a star-schema model → writing DAX → designing a clear report →
turning the numbers into recommendations.**

![Demand Growth](screenshots/01-demand-growth.png)

---

## The questions
1. How fast is electricity demand growing, and where?
2. When does the grid come under the most stress?
3. How accurate are the grid operators' day-ahead demand forecasts?

## Key insights
- **Demand is growing about 3% a year.** The six grids used **2,484 TWh** in 2025
  (**+2.9%**), and January–November 2026 is up **3.4%** on the same months of 2025. Every
  month of 2026 so far has been above the same month of 2025.
- **Two grids supply most of the growth.** PJM (+25.3 TWh) and ERCOT (+21.9 TWh) account
  for **62%** of the 2026 increase. NYISO is the only grid using less than a year earlier
  (−0.6%).
- **Peaks keep rising.** The combined peak hour went from **429 GW** (2024) to **439 GW**
  (2025) and **444 GW** (July 2, 2026). Four of the six grids set a three-year peak in
  summer 2026, and the ten highest-demand days of 2026 all fell between June 30 and
  September 1.
- **The critical hours are 3–7 PM in summer.** Summer days peak once, in the hour ending
  6 PM. Winter days peak twice, around 8–9 AM and 6–8 PM.
- **Day-ahead forecasts are tight, except CAISO at midday.** Average errors run from
  **1.7% (ERCOT) to 3.5% (PJM)**. CAISO's **9.1%** comes from the middle of the day, and
  battery charging accounts for **93%** of that midday gap (see the data notes).

## Recommendations
- **Planning:** start capacity and transmission planning with PJM and ERCOT, which supply
  most of the growth.
- **Demand response and storage:** aim programs at 3–7 PM on summer weekdays, and at both
  daily peaks in winter.
- **Forecast users:** compare like with like. Add battery charging to CAISO's forecast
  before judging it, and adjust for steady biases: MISO's forecast runs 1–3% high in every
  hour, NYISO's about 2% low.

---

## Report pages
| Page | What it answers |
|---|---|
| **Demand Growth** | KPIs vs prior year, monthly energy vs prior year, growth by grid, combined peak by year |
| **Peaks & Load Shape** | Hour × month heatmap, summer vs winter daily profile, peak by grid and year, top 10 days |
| **Forecast & Data Quality** | Forecast error by grid, bias by hour, CAISO's midday gap, data quality by grid |

Year and Operator slicers filter every page. Chart titles state the finding for the default
view (2026, all six grids).

![Peaks & Load Shape](screenshots/02-peaks-load-shape.png)

![Forecast & Data Quality](screenshots/03-forecast-data-quality.png)

---

## Data preparation
`prepare_data.py` selects the six grids and the columns the report needs from EIA's
six-month files, without changing any value. It also checks that every grid has exactly
one row per hour and flags stuck telemetry. All cleaning happens in Power Query, where
each step is visible:

| Issue | Fix |
|---|---|
| Blank cells | Replaced with null before typing |
| US-style dates and times (`07/02/2026 6:00:00 PM`) | Typed with the en-US locale |
| Midnight is written as 12:00 AM of the next day | Converted to hour ending 24 of the same day |
| 333 hours the grid did not report, filled in by EIA | Kept, labeled "Imputed by EIA" |
| 12 readings that are zero or a one-hour drop (NYISO, CAISO) | Removed: below half of that grid's median for the day |
| 51 hours with no value at all | Left blank |
| Day-ahead forecasts of 0 MW (NYISO) | Treated as missing |

The source folder is a **parameter** (`DataFolder`), so the report can point to a new
location without editing any query.

## Data model
Star schema with single-direction relationships and hidden keys.

- **Fact:** Demand (one row per grid per hour: demand, day-ahead forecast, battery charging)
- **Dimensions:** Operators, Date (a calculated table that ends on the last day of data, so
  January–November 2026 is compared with January–November 2025)

![Model](screenshots/model.png)

## DAX highlights
- **Coincident peak:** the grids' demand is added up hour by hour on UTC time, so the
  combined peak is a real hour, not a sum of peaks that happened at different times
- Like-for-like year-over-year comparison for a partial year
- Forecast error (MAPE) and bias calculated only on hours that have both a forecast and a
  usable actual
- Measure-driven formatting: record-year shading and dynamic subtitles

```dax
Peak Demand (GW) =
-- Coincident peak: the highest hour of the selected operators' combined demand, matched on UTC time
DIVIDE ( MAXX ( VALUES ( Demand[UTC Time] ), CALCULATE ( SUM ( Demand[Demand MW] ) ) ), 1000 )
```

---

## Data notes
- **Source:** U.S. Energy Information Administration, Hourly Electric Grid Monitor
  ([Form EIA-930](https://www.eia.gov/electricity/gridmonitor/)), six-month balance files
  for 2024–2026, downloaded on December 19, 2026. EIA data is in the public domain. EIA
  publishes the grids' data as they report it and advises caution in using it.
- **Why not SPP:** Southwest Power Pool, the seventh market operator, is left out. Its
  hourly demand repeats the previous hour's value 1,749 times in the period (the other six:
  5–22 times), including whole days stuck at one value.
- **Time:** hours are each grid's own clock, as EIA publishes them. MISO reports in
  Eastern Standard Time all year. Days when clocks change have 23 or 25 hours.
- **CAISO's forecast gap:** CAISO's battery column in the EIA files is empty, but its
  "other" generation turns negative at midday and positive in the evening, which is how
  battery storage behaves. The report treats that negative output as battery charging.
  CAISO's reported demand appears to include the charging while its day-ahead forecast does
  not: adding the charging to the forecast closes 93% of the midday gap. EIA does not
  document this, so treat it as a likely explanation, not a fact. It also lifts CAISO's 2026
  growth: +5.8% with charging, about +4.1% without.

## Repository contents
| File | Description |
|---|---|
| `US_Electricity_Demand.pbix` | Power BI report |
| `data/hourly_demand.csv` | Hourly demand, forecast and "other" generation for the six grids (EIA columns, values unchanged) |
| `data/operators.csv` | Grid names, areas served and reporting time zones |
| `prepare_data.py` | Builds `data/` from the EIA files and runs the quality checks |
| `grid-theme.json` | Custom report theme |
| `screenshots/` | Report images |

To rebuild the data, download the six files `EIA930_BALANCE_2024_Jan_Jun.csv` …
`EIA930_BALANCE_2026_Jul_Dec.csv` from the Grid Monitor's download page into `raw/` and run
`python prepare_data.py raw data`.

## Tools
Power BI Desktop · Power Query (M) · DAX · Python (data extraction and checks)

---

**Need a dashboard like this for your business?** I build Power BI reporting end to end,
from raw public or company data to a report your team actually uses.
[Contact me on Upwork](#) <!-- replace with your Upwork profile link -->
