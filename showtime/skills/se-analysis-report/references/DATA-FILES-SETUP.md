# Required Data Files

The following large data files are NOT bundled with the plugin due to size limits. They need
to be uploaded at the start of each session or placed in a shared workspace folder that
Cowork can access.

## How to Use

**Option A (per-session upload):** Upload the relevant files when starting a new analysis.
Claude will read them and use the data guides already bundled in this skill to interpret them.

**Option B (shared folder):** Keep these files in a folder on your Mac and select that folder
in Cowork at the start of each session. Claude will be able to read them directly.

## Required Files

### NTD Data Files (for agency baseline lookup)

| File | Size | Source | What It Contains |
|------|------|--------|-----------------|
| `2024 TS2.1 Service Data and Operating Expenses Time Series by Mode.xlsx` | 6.8 MB | [FTA NTD Data](https://www.transit.dot.gov/ntd/data-product/ts21-service-data-and-operating-expenses-time-series-mode) | **Primary agency lookup file.** OpEx, UPT, VRH, VRM, VOMS, PMT, Fares, DRM for every U.S. transit agency, every mode, DO and PT, 10 years (2015-2024). |
| `January_2026_Monthly_Ridership.xlsx` | 15 MB | [FTA NTD Monthly Data](https://www.transit.dot.gov/ntd/data-product/monthly-module-adjusted-data-release) | Monthly UPT, VRH, VRM, VOMS from Jan 2002 through Jan 2026. For trend analysis and recent ridership tracking. |
| `2024 National Transit Summaries and Trends 1.1.pdf` | 5.9 MB | [FTA NTD Publications](https://www.transit.dot.gov/ntd/data-product/national-transit-summaries-and-trends) | FTA's narrative analysis of FY2024 NTD data. Contextual framing. |

### APTA Fact Book

| File | Size | Source | What It Contains |
|------|------|--------|-----------------|
| `APTA-2025-Public-Transportation-Fact-Book.pdf` | 6.3 MB | APTA (requires membership) | National transit benchmarks: DR cost/trip averages, Top 50 agencies, contracting rates, fleet data. |

### Brand Reference PDFs (for visual style calibration)

| File | Size | What It Contains |
|------|------|-----------------|
| `TECHNICAL PROPOSAL - Spare Proposal for SMART...pdf` | 33 MB | Real Spare proposal — use as visual style reference |
| `Spare - WeDriveU Content Package.pdf` | 16 MB | Real Spare content package — brand tone reference |
| `rabbittransit AI Voice Front Door...pdf` | 14 MB | Real Spare proposal — technical writing reference |

### Demographic Projections

| File | Size | What It Contains |
|------|------|-----------------|
| `NationalProjections_ProjectedAgeSexDistribution_2030-2050.xlsx` | 196 KB | National age/sex projections |
| `NationalProjections_ProjectedTotalPopulation_2030-2050.xlsx` | 16 KB | National population projections |

**Note:** The county-level demographic CSV (`county_demographic_projections_ssp2.csv`) IS
bundled with the plugin since it's small enough. The two Excel files above are supplementary
national-level projections.

## What's Already Bundled

The following files ARE included in the plugin and don't need to be uploaded:

- All `.md` reference guides (ntd-data-guide, apta-benchmarks, competitive-positioning, etc.)
- County demographic projections CSV
- ROI calculator source code and documentation
- ReportLab PDF template
- Brand style guide (markdown version)
- HART gold standard report (48 KB)
- Report structure template and prompt patterns
