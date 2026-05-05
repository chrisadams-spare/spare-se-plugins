# Bundled NTD Data Files — How to Use Them

This skill includes three NTD data files that eliminate the need to web-search for agency data
in most cases. **Always check these files first before searching the web.**

---

## File 1: TS2.1 — The Primary Lookup (Annual Data, 2015-2024)

**Filename:** `2024 TS2.1 Service Data and Operating Expenses Time Series by Mode.xlsx`
**Size:** ~6.7 MB
**Source:** FTA National Transit Database, 2024 Annual Data Tables
**Coverage:** All U.S. transit agencies, all modes, 10 years (2015-2024)

### Why This Is the Gold Mine

This single file contains everything needed to build an agency baseline: operating expenses,
ridership (UPT), vehicle revenue hours (VRH), vehicle revenue miles (VRM), fleet size (VOMS),
passenger miles (PMT), fares, and directional route miles — all broken out by agency, mode,
and type of service (DO/TX). Ten years of history lets you show trends.

### Sheet Structure

| Sheet | What It Contains | Key Use |
|-------|-----------------|---------|
| `OpExp Total` | Total operating expenses by agency/mode/TOS | Numerator for cost/trip, cost/VRH |
| `OpExp VO` | Vehicle Operations expenses | Labor cost breakdown |
| `OpExp VM` | Vehicle Maintenance expenses | Maintenance cost breakdown |
| `OpExp NVM` | Non-Vehicle Maintenance expenses | Facility costs |
| `OpExp GA` | General Administration expenses | Admin overhead |
| `Fares` | Fare revenue by agency/mode/TOS | Farebox recovery calculation |
| `DRM` | Directional Route Miles | Service area extent |
| `VOMS` | Vehicles Operated in Maximum Service | Peak fleet size |
| `VRM` | Vehicle Revenue Miles | Miles in revenue service |
| `VRH` | Vehicle Revenue Hours | Hours in revenue service (key denominator) |
| `UPT` | Unlinked Passenger Trips | Trip count (key denominator) |
| `PMT` | Passenger Miles Traveled | Distance-based ridership |

### Column Layout (All Data Sheets)

Columns 0-15 are identifiers, columns 16-25 are year values:

| Column | Field | Notes |
|--------|-------|-------|
| 0 | Last Report Year | Always 2024 |
| 1 | NTD ID | Unique agency identifier |
| 2 | Agency Name | Full name |
| 3 | Agency Status | Active/Inactive |
| 4 | Reporter Type | Full Reporter / Reduced Reporter / etc. |
| 5 | Reporting Module | Urban / Rural |
| 6 | City | HQ city |
| 7 | State | HQ state (2-letter) |
| 8 | Census Year | 2020 |
| 9 | Primary UZA Name | Urbanized area name |
| 10 | UACE Code | Urbanized area census code |
| 11 | UZA Area SQ Miles | UZA square miles |
| 12 | UZA Population | UZA population |
| 13 | Mode_Status | Operating/Separate/etc. |
| 14 | Mode | DR, MB, LR, HR, CB, VP, etc. |
| 15 | Type of Service | DO (Directly Operated), PT (Purchased Transportation), TX (same as PT) |
| 16 | 2015 | Value for FY2015 |
| 17 | 2016 | Value for FY2016 |
| ... | ... | ... |
| 25 | 2024 | Value for FY2024 (most recent) |

### How to Look Up an Agency

1. Open the relevant sheet (e.g., `OpExp Total` for operating expenses)
2. Filter for `Mode` = "DR" to get Demand Response rows
3. Search for the agency by name (column 2) or NTD ID (column 1)
4. You'll typically find **two DR rows** per agency:
   - **DO** (Type of Service = "DO") — Directly Operated
   - **PT** or **TX** (Type of Service = "PT") — Purchased Transportation
5. Extract the 2024 value (column 25) for both rows
6. Repeat across sheets: `OpExp Total`, `UPT`, `VRH`, `VRM`, `VOMS`

### Calculating Key Metrics

Once you have the raw values from the relevant sheets:

```
Cost Per Trip = OpExp Total (2024) ÷ UPT (2024)
BPVH = UPT (2024) ÷ VRH (2024)
Cost Per VRH = OpExp Total (2024) ÷ VRH (2024)
Farebox Recovery = Fares (2024) ÷ OpExp Total (2024)
```

Calculate separately for DO, PT/TX, and Combined (sum both rows).

### Showing Trends

The 10-year history (2015-2024) lets you build trend narratives:
- Cost trajectory: "Operating expenses have grown X% over 10 years"
- Ridership trends: "UPT has [grown/declined] from X to Y since 2015"
- Productivity trends: "BPVH has [improved/declined] from X to Y"
- Pre/post-pandemic comparison: 2019 vs. 2024

### Important Note on Type of Service Codes

In this file, Purchased Transportation appears as **"PT"** (not "TX"). This differs from the
monthly file which uses "TX". They mean the same thing — service contracted to third parties.
Always look for both DO and PT/TX rows to get the complete picture.

---

## File 2: January 2026 Monthly Ridership — Trend Data

**Filename:** `January_2026_Monthly_Ridership.xlsx`
**Size:** ~14.4 MB
**Source:** FTA NTD Monthly Module, released March 2026
**Coverage:** All U.S. transit agencies, monthly data from January 2002 through January 2026

### Sheet Structure

| Sheet | What It Contains |
|-------|-----------------|
| `Master` | Agency metadata + summary columns (27 columns) |
| `UPT` | Monthly Unlinked Passenger Trips (Jan 2002 – Jan 2026) |
| `VRM` | Monthly Vehicle Revenue Miles |
| `VRH` | Monthly Vehicle Revenue Hours |
| `VOMS` | Monthly Vehicles Operated in Maximum Service |
| `UPT Estimates` | Statistical estimates for sampling agencies |
| `VRM Estimates` | Statistical estimates for VRM |
| `Calendar Year UPT` | UPT organized by calendar year |
| `Calendar Year VRM` | VRM organized by calendar year |
| `Mozart Reports` | Reporting compliance tracking |

### Column Layout (UPT, VRM, VRH, VOMS Sheets)

Columns 0-9 are identifiers, columns 10-298 are monthly values:

| Column | Field |
|--------|-------|
| 0 | NTD ID |
| 1 | Legacy NTD ID |
| 2 | Agency |
| 3 | Mode/Type of Service Status |
| 4 | Reporter Type |
| 5 | UACE CD |
| 6 | UZA Name |
| 7 | Mode |
| 8 | TOS (DO, PT, TX) |
| 9 | 3 Mode (Bus, Rail, Ferry) |
| 10 | 1/2002 (Jan 2002) |
| ... | ... |
| 298 | 1/2026 (Jan 2026 — most recent) |

### Key Uses

1. **Recent trend check:** Compare the agency's Jan 2026 ridership to Jan 2025 (or Jan 2024)
   to show whether demand is currently growing or declining.
2. **Seasonal patterns:** Monthly data reveals seasonal demand variation — useful for framing
   why different day types produce different BPVH in simulations.
3. **Pandemic recovery tracking:** Compare current monthly figures to pre-pandemic (Jan 2020)
   to show recovery trajectory.
4. **Month-over-month momentum:** Show whether the agency's ridership trend is accelerating
   or decelerating in recent months.

### Important Notes

- **Does NOT include Operating Expenses.** This file has UPT, VRM, VRH, and VOMS only.
  For cost data, use the TS2.1 annual file.
- TOS codes here use **"PT"** and **"TX"** — both mean Purchased Transportation.
- Some agencies have "DO" rows with data and "TX" rows that are all null (meaning they
  don't contract any service). This is normal.
- The most recent month (1/2026) is the latest available. February 2026 has not been released.

---

## File 3: National Transit Summaries and Trends 2024 Edition

**Filename:** `2024 National Transit Summaries and Trends 1.1.pdf`
**Size:** ~5.8 MB
**Source:** FTA Office of Budget and Policy
**Coverage:** Comprehensive narrative analysis of NTD FY2024 data

### What It Contains

This is the FTA's own analytical companion to the raw NTD data. It provides context, trends,
and analysis that the raw spreadsheets don't:

- **Chapter 1:** Fast facts about transit in 2024, comparison with other transportation modes
- **Chapter 2:** Overview of reporting requirements, legislative context
- **Chapter 3:** Transit agency organization types, fiscal year cohorts
- **Chapter 4:** Transit modes overview (including demand response definitions), types of service
- **Chapter 5:** Urbanized area analysis, UZA population and density
- **Chapter 6:** Transit service by area
- **Chapter 7:** Geographic coverage, areas not served by transit, maps
- **Chapter 8:** Vehicle and facility asset inventory, revenue vehicles, ADA accessibility, fuel usage
- **Chapter 9:** Asset conditions & performance, useful life, replacement costs

### Key Uses

1. **Context for unfamiliar agencies:** If you're building a report for an agency and need to
   understand how its urbanized area is classified or what reporting tier it falls into,
   this document explains the framework.
2. **Vehicle fleet context:** Chapter 8 has detailed breakdowns of revenue vehicles by mode,
   average fleet age, FTA minimum useful life requirements, and ADA accessibility rates.
3. **Areas not served:** Chapter 7 maps geographic coverage gaps — useful for framing
   service expansion opportunities.
4. **NTD methodology explanation:** If an agency questions how NTD data is collected or what
   "directly operated" vs. "purchased transportation" means, this document provides the
   official FTA definitions.
5. **Asset condition scoring:** Chapter 9 explains the FTA's asset condition assessment
   methodology, useful when discussing fleet replacement needs.

---

## Recommended Lookup Workflow

When an SE provides an agency name, follow this sequence:

### Step 1: TS2.1 Annual Lookup (baseline data)
```
Open: 2024 TS2.1 Service Data and Operating Expenses Time Series by Mode.xlsx
Sheets to check: OpExp Total, UPT, VRH, VRM, VOMS
Filter: Mode = "DR", search for agency name
Extract: 2024 values for both DO and PT rows
Calculate: Cost/trip, BPVH, Cost/VRH for DO, PT, and Combined
```

### Step 2: Monthly Trend Check
```
Open: January_2026_Monthly_Ridership.xlsx
Sheet: UPT (and optionally VRH)
Filter: Mode = "DR", search for agency name
Compare: Jan 2026 vs. Jan 2025 vs. Jan 2020 (pre-pandemic)
Note: Is ridership growing, flat, or declining?
```

### Step 3: Contextual Research
```
Read: 2024 National Transit Summaries and Trends 1.1.pdf
Check: Agency's UZA classification, fleet data context, geographic coverage
```

### Step 4: Benchmarking
```
Read: apta-benchmarks.md
Compare: Agency's metrics against national DR averages
Check: Does the agency appear in the Top 50 DR list?
```

### Step 5: Demographics
```
Read: county_demographic_projections_ssp2.csv
Lookup: Agency's county for 65+ growth projections
Context: demographic-projections.md for state-level framing
```

### Step 6: Web Research (supplement only)
Only after completing the above, search the web for:
- Agency budget documents (for fleet details, capital plans)
- Service overviews or annual reports
- Board meeting presentations
- Local news coverage

This sequence ensures you start with the most reliable, structured data (NTD) and only
use web research to fill gaps that the bundled data doesn't cover.

---

## Data Currency Summary

| Dataset | Most Recent Data | Notes |
|---------|-----------------|-------|
| TS2.1 Annual | FY2024 | Full year, all metrics including OpEx |
| Monthly Ridership | January 2026 | UPT, VRH, VRM, VOMS only (no OpEx) |
| NTST Narrative | 2024 Edition | FTA analysis of FY2024 data |
| APTA Fact Book | Report Year 2023 | National benchmarks (one year older) |
| FY2025 Annual | Not yet released | Will update when available |
| Feb 2026 Monthly | Not yet released | Will update when available |

When citing data in reports, always note the fiscal year: "Based on NTD FY2024 reporting"
or "Monthly ridership through January 2026."
