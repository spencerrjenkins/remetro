# San Diego rail: observed station boardings

Retrieved 2026-12-12. Every file has `station, avg_weekday_boardings, period, system`, then the other published periods and `source_url`. Values are boardings only (no alightings). No station-to-station (OD) data was found.

| file | rows | sum | system figure for comparison | confidence |
|---|---|---|---|---|
| `trolley_station_boardings_fy2025.csv` | 64 | 116,436 | 128,083 (MTS FY2025) | medium-high |
| `sprinter_station_boardings_2025.csv` | 15 | 5,940 | 5,892 (NTD FY2025) | medium-high |
| `coaster_station_boardings_2025.csv` | 8 | 2,759 | 2,758 (NTD FY2025) | medium-low (modelled shares) |
| `sprinter_station_boardings_fy2018q4.csv` | 15 | 7,944 | 7,907 (NCTD, Q4 FY2018) | high |
| `coaster_station_boardings_fy2018q4.csv` | 8 | 5,351 | 5,047 (NCTD, Q4 FY2018) | high |

## Trolley

Source: public Google Sheet "Weekday Average Trolley Ridership by Station, FY24 - FY25.xlsx", https://docs.google.com/spreadsheets/d/1cPsb79L0UxOO0RKK9ocRqt0266YbLu3t

Definition, from the sheet: "Weekday North+South or East+West Sum of Passengers On = Daily Weekday Avg On". FY25 columns are marked "*Using Daily Avg On from UTA for calculation".

`avg_weekday_boardings` is DERIVED: the simple mean of the three FY2025 service periods (starting 9 Jun 2024, 1 Sep 2024 and 26 Jan 2025). The six published periods are kept unchanged in their own columns. Nothing was interpolated.

Caveats:
- **The publisher is not stated.** The sheet looks like an MTS export, but no MTS page linking to it was found. Two independent checks agree with it. KPBS, which obtained MTS station data, reports Gillespie Field and Stadium as the two lowest stations and Clairemont Drive as third lowest (https://www.kpbs.org/news/quality-of-life/2025/08/27/mts-ridership-data-reveal-high-cost-of-banning-apartments-near-trolley-stations); the sheet gives the same order. MTS said more than 12,000 people board at San Ysidro on an average weekday (https://voiceofsandiego.org/2022/07/25/could-an-elevated-trolley-be-the-answer-to-long-border-wait-times/); the sheet has 12,700-13,700.
- **The stations sum to 9% less than the MTS system figure** in FY2025. The cause is not stated. Use station shares, or scale to the system total. The FY2024 periods sum to 120,429, 130,648 and 124,260, against 121,002.
- **FY24 and FY25 are not comparable.** The FY25 method changed, and many downtown and South Bay Blue Line stations drop 20-30% between the two years although system ridership rose.
- Boardings include transfers between Trolley lines, so 12th/Imperial, Old Town, City College and El Cajon are overstated as trip origins. El Cajon jumps in Fall 2024, when the Copper Line split began to force a transfer there.
- 12th/Imperial has two rows: the main platforms and the Bayside (Green Line) platform. Add them for one station.
- Summer values include events (Gaslamp, Convention Center) and exclude most student travel (UCSD, SDSU). For a typical term-time weekday use `fall_2024` or `spring_2025`.

## SPRINTER and COASTER, 2025

Source: public Google Sheet "Weekday Average Sprinter and Coaster Ridership by Station", https://docs.google.com/spreadsheets/d/1EK9m1nOBGNCe_eX6o5JApEw-3BFGw7VyBmBbw7NjGzw

Caveats:
- The publisher and the year convention (fiscal or calendar) are not stated. The 2025 sums match the NTD FY2025 weekday averages to within 1%, so 2025 is probably FY2025.
- **COASTER station values are estimates, not counts.** The sheet says "COASTER station-level boardings estimates are based on FY23 sample". The station shares are the same every year and only the total changes. Do not read station trends from this file.
- SPRINTER 2023 looks incomplete: it sums to about 4,100, against 5,679 in the SANDAG system table.
- San Marcos Civic Center and Coast Highway halve between 2024 and 2025. No reason is given.

## SPRINTER and COASTER, Q4 FY2018

Source: NCTD Transit Operations Quarterly Report Q4 FY2018, Tables 12 (COASTER) and 16 (SPRINTER), https://lfportal.nctd.org/WebLink/0/edoc/118431/Transit%20Operations%20Quarterly%20Report%20Q4-FY18.pdf

This is the best official pre-pandemic station table found. It is labelled "average weekday ridership"; the station sums are close to system boardings, so it is read as boardings.

## Looked for and not found

- SANDAG's open data portal has line-level weekday ridership (https://opendata.sandag.org/resource/6wwi-ndg8.csv, 2014-2025) but no stop-level table turned up in its catalog search.
- No station table on the MTS website. KPBS holds seven years of MTS station data but did not publish the table.
