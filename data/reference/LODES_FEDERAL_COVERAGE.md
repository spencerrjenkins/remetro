# LODES federal employment coverage (accessed 2026-12-10)

## Sources
- LODES Tech Doc 8.3: https://lehd.ces.census.gov/data/lodes/LODES8/LODESTechDoc8.3.pdf
- Federal Employment in LODES/OnTheMap (OTM20230315): https://lehd.ces.census.gov/doc/help/onthemap/FederalEmploymentInOnTheMap.pdf
- LODES Data Note, 2015 Federal counts: https://lehd.ces.census.gov/doc/help/onthemap/LODESDataNote-FedEmp2015.pdf
- OPM EHRI-SDM coverage, which LEHD cites (archived): http://web.archive.org/web/20250615085308/https://www.fedscope.opm.gov/datadefn/aboutehri_sdm.asp
- OPM Data Release Policy (Jan 2014): http://ia800608.us.archive.org/16/items/opm-federal-employment-data/docs/Data%20Release%20Policy%20January%202014.pdf

## What is included
- UI-covered jobs plus OPM federal records: "Datasets for 2010 and later contain additional Job Types that cover Federal employment as supplied by the Office of Personnel Management (OPM)." (Tech Doc 8.3)
- Non-UI workers are absent unless OPM supplies them: "Along with the military, self-employed workers, informally employed people, and several other specific classes of workers, Federal employees are not covered by UI programs" (OTM20230315).

## What is excluded
- Agencies: "Because of security concerns and differences in administrative processing, OPM-sourced data do not contain information on all Federal civilian employees." The partial exclusion list includes the FBI, DEA, ODNI, Office of the Vice President, ATF, Secret Service, Bureau of the Mint, Federal Reserve Board, CIA, **Defense Intelligence Agency**, State Foreign Service, **National Geospatial-Intelligence Agency**, NSA, Postal Regulatory Commission, TVA, **U.S. Postal Service**, White House Office, PHS Commissioned Corps, non-appropriated fund employees, and the **Judicial Branch** (OTM20230315).
- **Uniformed military**: not UI-covered (quoted above) and not in OPM data, which covers only "Federal civilian employees" (OPM EHRI-SDM).
- **USPS**: excluded from OPM ("The EHRI-SDM covers most of the non-Postal Federal Executive Branch"), and the LEHD list above names it. Postal workers are therefore absent from LODES.
- **Legislative branch**: OPM's only "Legislative Branch inclusions" are the Eisenhower Memorial Commission, Financial Crisis Inquiry Commission, **Government Printing Office**, MedPAC, Reagan Centennial Commission, US-China ESRC and USCIRF. House, Senate, Architect of the Capitol, Library of Congress, Capitol Police, GAO and CBO are therefore not in OPM data. GPO is in it, so it is not added to the supplement.
- **Sensitive occupations (from 2015 data)**: "new occupation-level suppressions are appearing in LODES for the first time ... additional Federal jobs are exiting the overall job frame" (2015 Data Note). OPM withholds duty stations for occupations including 0083 Police, 0132 Intelligence, 1811 Criminal Investigating and 1895 CBP.
- **DoD civilians**: LEHD does not say this explicitly. OPM states "DoD has implemented a security-based policy for release of individual-level data on DoD employees." Our LODES 2024 JT04/JT05 checks show 0 federal jobs at the Pentagon, Navy Yard, Walter Reed, JBAB/DIA, NGA, Mark Center, JBM-HH, Fort McNair and Fort Belvoir blocks or tracts. County totals also show none: Portsmouth VA (Norfolk Naval Shipyard) has 544 federal jobs and St. Mary's MD (Pax River) has 105. **We therefore treat DoD civilians as effectively missing.** This is an inference from the data, not documentation.
- Caveat: the Rayburn HOB block (110019800001075) has 9,552 JT05 jobs. Only 5.9% are aged 29 or under (the DC federal average), so they are probably executive-branch records, not House staff.

## JT01 vs JT05
The docs confirm that JT01 includes JT05: "With the inclusion of Federal employment the All Jobs and Primary Jobs categories will be expanded to include Federal jobs", and "Federal Primary Jobs: Subset of All Federal Jobs that are classified as “primary” or “dominant” jobs" (OTM20230315). Primary status is "determined ... based upon the full universe of covered jobs". The 2015 note says the OPM change affects "'Primary Jobs' (JT01) ... and 'Federal Primary Jobs' (JT05)". The 2024 data agree: JT01 >= JT05 in all 164 DC, 1,659 VA and 531 MD blocks that have federal jobs. Totals for 2024 (JT05): DC 107,518, VA 49,516, MD 93,641.

`federal_worksites_supplement.csv` can be added to JT01 without double counting, subject to its contractor and tenant assumptions.
