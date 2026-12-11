# Bay Area rail: observed ridership and OD validation data

Retrieved 2026-12-11. Raw downloads are in `../downloads_od/` and processing scripts in `../scripts/`. Downloads were parsed only as data, with `python3 -I`, and the scripts live outside the download directory.

## 1. BART origin-destination (2025, the latest complete year)

Source: https://afcweb.bart.gov/ridership/origin-destination/date-hour-soo-dest-2025.csv.gz (33.9 MB gz). The file has no header. Its columns are date, hour, origin, destination and trips. A partial 2026 file also exists on the server but was not used.

Processing (script `scripts/bart_od.py`):
- All 365 dates are present and no rows were malformed.
- Weekdays are Mon-Fri, excluding the 11 US federal holidays of 2025: Jan 1, Jan 20 (MLK and Inauguration), Feb 17, May 26, Jun 19, Jul 4, Sep 1, Oct 13, Nov 11, Nov 27 and Dec 25. The day after Thanksgiving and Dec 24, 26 and 31 are not federal holidays, so they are kept even though ridership on them is low.
- Full year: 250 weekdays. Sep-Nov 2025 sensitivity: 61 weekdays.
- The average is the sum of trips over the weekdays divided by the number of weekdays, so a pair with no trips on a given day counts as 0 for that day.
- Station entries are row sums of the OD matrix and exits are column sums. Same-station pairs (for example 12TH to 12TH, about 1,767 per weekday in total) are kept.

| file | rows (excl. header) | notes |
|---|---|---|
| bart_od_2025_avg_weekday.csv | 2,500 (50x50) | origin_code, destination_code, avg_weekday_trips |
| bart_od_2025_avg_weekday_named.csv | 2,500 | same data in WMATA-style columns (entry_station, exit_station, avg_weekday_trips, plus codes) |
| bart_od_2025_sep-nov_avg_weekday.csv / _named.csv | 2,500 | Sep-Nov 2025 sensitivity |
| bart_station_entries_exits_2025_avg_weekday.csv | 50 | station_code, avg_weekday_entries, avg_weekday_exits |
| bart_station_entries_exits_2025_sep-nov_avg_weekday.csv | 50 | Sep-Nov 2025 |
| bart_daily_totals_2025.csv | 365 | daily system totals with weekday and holiday flags, for QA |

Systemwide average weekday trips: **176,284** over the full year 2025 and **179,039** for Sep-Nov 2025.

Caveats:
- Counts are fare-gate entry/exit pairs. Each one is a linked trip within BART, so a transfer between BART lines inside the system is not counted separately.
- Trips that start or end on another operator (Muni, Caltrain, AC Transit) are not visible in this file.
- eBART stations (ANTC Antioch, PCTR Pittsburg Center) and the Oakland Airport connector (OAKL) appear as ordinary stations. OAKL trips are fare-gated at the airport.
- Fare evasion is not counted.
- Sep 5 2025 (81,086 trips) is unusually low, probably because of a service disruption. It is kept in the averages.
- The weekday total varies widely: the minimum is 70,556 on Dec 26 and the maximum is 211,140 on May 1.

## 2. BART stations

Source: https://api.bart.gov/api/stn.aspx?cmd=stns&key=MW9S-E7SL-26DU-VV8V&json=y (BART public demo key), cross-checked against the GTFS stops.txt in https://www.bart.gov/dev/schedules/google_transit.zip (parent stations, location_type=1).

`bart_stations.csv` (50 rows) has the columns code, name, lat, lon, city, county, in_od_2025 and in_gtfs_parent_stops.
- All 50 API codes match the 50 codes in the OD file exactly. All 50 are also GTFS parent stop_ids.
- Coordinates are the API `gtfs_latitude` and `gtfs_longitude` values.

## 3. Caltrain station ridership

Caltrain no longer runs Annual Passenger Counts; the last one was 2019. Its annual ridership reports now estimate ridership by origin station from fare-media sales (the "Fare Media Model"). The reports state that destination or alighting data is not available.

- `caltrain_station_boardings_fy2026.csv` (29 rows, primary). Source: Caltrain FY2026 Annual Ridership Report, https://www.caltrain.com/media/37931, PDF p.15, Table 2.
  - avg_weekday_boardings is the FY2026 (Jul 2025-Jun 2026) Average Mid-Week Ridership by origin station. Mid-week means Tue-Thu.
  - The file also carries FY2025 AMWR and the 2019 count AMWR.
  - The stations sum to 44,262, which matches the report's county-total table.
- `caltrain_station_boardings_fy2025.csv` (29 rows). Source: FY2025 Annual Ridership Report, https://www.caltrain.com/media/35885, PDF p.13, Table 3. The stations sum to 32,448, which matches the report's total.

Caveats:
- These are estimated origin boardings, not counts.
- Mid-week (Tue-Thu) runs about 20% higher than Mon/Fri. The FY2026 report gives an all-weekday average of about 40,800, against 44,262 mid-week.
- There is no alightings column because the reports do not publish one.
- Broadway (weekend only), Atherton (closed) and Stanford (event only) are not listed.

## 4. VTA light rail, SMART, Muni Metro

**VTA light rail (obtained).** Source: VTA Open Data Hub, "October 2025 Ridership by Stop" (ArcGIS item c4e66024a47040abaf7c964a138c1b19). Download: https://www.arcgis.com/sharing/rest/content/items/c4e66024a47040abaf7c964a138c1b19/data. Landing page: https://data.vta.org/pages/ridership-by-stop.
- The data is an October 2025 weekday average of APC boardings and alightings by stop. VTA labels it "for planning purposes only".
- Stops were kept if their routes_served included "Blue LR", "Green LR" or "Orange LR". The "PRIVATE-PATRICK HENRY POCKET TRACK" record was dropped. Bus routes and shuttles named Green or Orange (without "LR") were excluded.
- `vta_lightrail_stop_boardings_oct2025_weekday.csv` has 120 platform stops.
- `vta_lightrail_station_boardings_oct2025_weekday.csv` has 59 stations. Platforms were collapsed by stripping the "(0)/(1)/(2)" suffix.
- Totals are 15,241 boardings and 15,221 alightings per weekday.
- A much larger file, OCT_2025_RBS_FULL_DATA_SET (item 1a3ca0f13d4f45a69e3b243504c9adf0, 60 MB xlsx), was downloaded but not processed. It may contain trip- and time-level detail.

**SMART (not available at station level).**
- The monthly Board ridership reports (for example https://www.sonomamarintrain.org/sites/default/files/Documents/06a%20Ridership%20Report%20February%202026.pdf; index at https://sonomamarintrain.org/RidershipReports) give only system totals: monthly, average weekday and by day of week.
- SMART says its APCs count boardings and alightings by station, but no public table by station was found.
- System context: about 4,700 average weekday riders in Aug-Sep 2025.

**Muni Metro (not available at station level).**
- No public dataset of faregate entries or boardings by Muni Metro station was found on DataSF or sfmta.com.
- What exists is ridership by route: "Average daily Muni boardings by route and month", https://www.sfmta.com/reports/average-daily-muni-boardings-route-and-month-pre-pandemic-present.
- The Muni Metro Capacity Study appendix (Sep 2025, https://sfmta.com/media/43313/download) gives Market St subway J/K/L/M/N boardings of roughly 84-88k per day, and notes that Van Ness is the maximum load point. It has no table by station.
- Station-level APC or Clipper data would probably need a request to SFMTA or MTC.

## 5. Inter-system OD and transfer data (availability only, nothing downloaded)

- **MTC Regional Onboard Survey program:** https://mtc.ca.gov/planning/transportation/regional-transportation-studies/regional-onboard-survey. Per-operator surveys of about 5% of riders record first boarding, last alighting and transfers.
  - The standardized microdata appears to be internal (MTC M: drive). Processing code is public at https://github.com/BayAreaMetro/transit-passenger-surveys.
- **MTC 2023-24 Transit Passenger Snapshot Survey:** about 160k riders, published as a dashboard of summaries. Presentation: https://mtc.ca.gov/sites/default/files/meetings/attachments/6270/4bii_25_0247_Presentation_Transit_Passenger_Snapshot_Survey_0.pdf. No public OD or transfer matrix was found.
- **Older published shares of transfers between operators (2015 onboard survey):** MTC Fare Coordination and Integration Study, https://mtc.ca.gov/sites/default/files/documents/2021-10/Draft_FCIS_Report.pdf. Of trips that involve a transfer, about 20% are BART-Muni, 10% AC Transit-BART and 6% Muni-Caltrain.
- **data.bayareametro.gov:** only "Vital Signs" transit ridership by operator, mode and region (for example https://data.bayareametro.gov/d/4sty-xxe2, updated Oct 2026). There is no station or OD data.
- **Clipper transaction data:** not publicly released at the OD or transfer level.
