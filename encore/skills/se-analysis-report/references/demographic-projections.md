# U.S. State Population & Aging Projections (Cooper Center)

Source: University of Virginia, Weldon Cooper Center for Public Service
Released: July 1, 2024
URL: https://www.coopercenter.org/national-population-projections

**Important:** This dataset contains U.S. state-level projections only. If the agency
is outside the United States, notify the SE that the included demographic dataset covers
American projections only, then ask if they have national data for their specific location
to upload, or if they'd prefer you to research it independently.

## Why This Matters for Paratransit

Paratransit demand is heavily driven by the 65+ population — this demographic accounts for
the majority of ADA-eligible riders. States and counties with rapid senior population growth
face increasing demand pressure on existing paratransit systems. This data helps frame the
"growing demand" narrative in simulation reports and strengthens the case for efficiency gains.

When building a report, look up the agency's state to establish the macro demographic trend,
then supplement with county-level data via web search (U.S. Census ACS estimates) for the
specific service area.

## How to Use This Data in Reports

**You have two levels of data available — always use the most specific one:**

### Step 1: County-Level Lookup (Preferred)
Open `county_demographic_projections_ssp2.csv` in this folder — it contains **3,221 U.S. counties**
with total population and 65+ projections at 2020, 2030, 2040, and 2050 (SSP2 "middle of road"
scenario from NASA/SEDAC Hauer dataset). This gives you the exact service-area demographic story.

To find an agency's county:
- Search by county name in the `NAME10` or `NAMELSAD10` column
- Use `STATEFP10` (state FIPS) to disambiguate if multiple states share a county name
- The `GEOID10` column is the full county FIPS code (state + county)

Key columns: `TotalPop_2020`, `TotalPop_2050`, `Pop65Plus_2020`, `Pop65Plus_2050`,
`Pct65Plus_2020`, `Pct65Plus_2050`, `PopGrowth_2020_2050`, `Pop65Growth_2020_2050`

**Example:** For HART (Hillsborough County, FL — GEOID 12057):
- Total pop: 1,480,297 → 2,203,427 (+48.9%)
- 65+ pop: 216,021 → 524,662 (+142.9%)
- 65+ share: 14.6% → 23.8%

### Step 2: State-Level Context
Use the state tables below to set the macro context alongside the county-specific data.

### Step 3: Cross-Reference
Compare your findings against the agency's own demographic claims (if they publish a service
overview or annual report). Discrepancies are worth noting — they may reflect service-area vs.
county boundaries, or different projection methodologies.

---

## U.S. National Summary

| Metric | 2020 (Census) | 2030 | 2040 | 2050 |
|--------|---------------|------|------|------|
| Total Population | 331,449,281 | 349,695,864 | 362,293,471 | 371,766,981 |
| Population 65+ | 55,792,501 | 71,099,401 | 74,947,219 | 75,882,130 |
| % Population 65+ | 16.8% | 20.3% | 20.7% | 20.4% |
| Total Pop Growth (2020-2050) | 12.2% | | | |
| 65+ Pop Growth (2020-2050) | 36.0% | | | |

---

## State-Level Detail

| State | Pop 2020 | Pop 2050 | Pop Growth | 65+ % (2020) | 65+ % (2030) | 65+ % (2050) | 65+ Growth (2020-2050) |
|-------|----------|----------|------------|--------------|--------------|--------------|----------------------|
| Alabama | 5,024,279 | 5,263,068 | 4.8% | 17.6% | 20.7% | 20.7% | 23.2% |
| Alaska | 733,391 | 731,686 | -0.2% | 13.0% | 16.9% | 16.4% | 26.0% |
| Arizona | 7,151,502 | 8,881,011 | 24.2% | 18.7% | 23.3% | 23.9% | 58.7% |
| Arkansas | 3,011,524 | 3,005,949 | -0.2% | 17.6% | 20.4% | 20.6% | 17.0% |
| California | 39,538,223 | 42,520,491 | 7.5% | 15.2% | 18.9% | 20.4% | 44.1% |
| Colorado | 5,773,714 | 7,690,558 | 33.2% | 15.0% | 18.5% | 18.1% | 60.0% |
| Connecticut | 3,605,944 | 3,375,527 | -6.4% | 17.9% | 22.1% | 21.8% | 13.6% |
| Delaware | 989,948 | 1,181,074 | 19.3% | 19.7% | 24.6% | 23.6% | 43.0% |
| District of Columbia | 689,545 | 913,940 | 32.5% | 12.6% | 12.7% | 12.3% | 29.6% |
| Florida | 21,538,187 | 28,521,379 | 32.4% | 21.2% | 25.5% | 25.0% | 56.1% |
| Georgia | 10,711,908 | 12,883,055 | 20.3% | 14.7% | 18.6% | 19.1% | 56.2% |
| Hawaii | 1,455,271 | 1,599,519 | 9.9% | 19.4% | 23.3% | 24.2% | 36.8% |
| Idaho | 1,839,106 | 2,598,197 | 41.3% | 16.8% | 20.5% | 19.9% | 67.1% |
| Illinois | 12,812,508 | 11,659,474 | -9.0% | 16.3% | 19.8% | 21.1% | 17.7% |
| Indiana | 6,785,528 | 7,022,738 | 3.5% | 16.5% | 19.7% | 19.5% | 22.3% |
| Iowa | 3,190,369 | 3,308,282 | 3.7% | 18.0% | 21.0% | 20.2% | 16.4% |
| Kansas | 2,937,880 | 2,908,541 | -1.0% | 16.7% | 20.1% | 19.8% | 17.4% |
| Kentucky | 4,505,836 | 4,564,319 | 1.3% | 17.0% | 20.2% | 20.1% | 19.7% |
| Louisiana | 4,657,757 | 4,583,416 | -1.6% | 16.4% | 19.4% | 19.8% | 19.2% |
| Maine | 1,362,359 | 1,334,028 | -2.1% | 21.8% | 26.5% | 25.5% | 14.4% |
| Maryland | 6,177,224 | 6,791,285 | 9.9% | 16.0% | 19.4% | 18.8% | 29.6% |
| Massachusetts | 7,029,917 | 7,802,759 | 11.0% | 17.5% | 20.9% | 20.1% | 27.3% |
| Michigan | 10,077,331 | 9,710,293 | -3.6% | 17.9% | 21.6% | 21.3% | 14.6% |
| Minnesota | 5,706,494 | 6,370,013 | 11.6% | 16.6% | 20.6% | 20.2% | 35.9% |
| Mississippi | 2,961,279 | 2,690,218 | -9.2% | 17.2% | 20.8% | 22.2% | 17.0% |
| Missouri | 6,154,913 | 6,061,168 | -1.5% | 17.5% | 21.1% | 20.7% | 16.4% |
| Montana | 1,084,225 | 1,272,407 | 17.4% | 19.9% | 23.3% | 21.5% | 27.1% |
| Nebraska | 1,961,504 | 2,179,077 | 11.1% | 16.4% | 19.3% | 18.6% | 26.0% |
| Nevada | 3,104,614 | 4,150,836 | 33.7% | 16.4% | 20.3% | 20.6% | 68.0% |
| New Hampshire | 1,377,529 | 1,425,109 | 3.5% | 19.3% | 25.0% | 23.8% | 27.3% |
| New Jersey | 9,288,994 | 9,867,242 | 6.2% | 16.5% | 19.7% | 19.4% | 24.9% |
| New Mexico | 2,117,522 | 2,088,708 | -1.4% | 18.5% | 22.9% | 23.2% | 23.7% |
| New York | 20,201,249 | 20,686,328 | 2.4% | 16.9% | 19.8% | 19.8% | 20.2% |
| North Carolina | 10,439,388 | 12,219,916 | 17.1% | 17.1% | 21.0% | 21.2% | 44.9% |
| North Dakota | 779,094 | 1,063,241 | 36.5% | 15.8% | 18.0% | 16.1% | 38.4% |
| Ohio | 11,799,448 | 11,467,712 | -2.8% | 18.0% | 21.3% | 20.8% | 12.6% |
| Oklahoma | 3,959,353 | 4,193,934 | 5.9% | 16.5% | 19.1% | 18.8% | 20.5% |
| Oregon | 4,237,256 | 5,099,791 | 20.4% | 18.8% | 21.7% | 21.9% | 40.6% |
| Pennsylvania | 13,002,700 | 12,665,983 | -2.6% | 19.1% | 22.6% | 21.8% | 11.0% |
| Rhode Island | 1,097,379 | 1,124,012 | 2.4% | 18.3% | 22.1% | 21.6% | 20.9% |
| South Carolina | 5,118,425 | 6,169,077 | 20.5% | 19.0% | 22.9% | 22.7% | 44.2% |
| South Dakota | 886,667 | 1,023,068 | 15.4% | 17.7% | 21.2% | 20.1% | 31.6% |
| Tennessee | 6,910,840 | 7,973,147 | 15.4% | 17.1% | 20.1% | 19.7% | 32.9% |
| Texas | 29,145,505 | 39,842,849 | 36.7% | 13.5% | 16.7% | 17.2% | 75.0% |
| Utah | 3,271,616 | 4,734,870 | 44.7% | 11.7% | 14.4% | 16.1% | 99.2% |
| Vermont | 643,077 | 633,264 | -1.5% | 20.6% | 25.0% | 23.9% | 14.5% |
| Virginia | 8,631,393 | 9,705,705 | 12.4% | 16.2% | 19.6% | 19.2% | 33.3% |
| Washington | 7,705,281 | 10,210,210 | 32.5% | 16.3% | 19.3% | 18.9% | 54.1% |
| West Virginia | 1,793,716 | 1,498,240 | -16.5% | 20.5% | 23.3% | 23.6% | -3.9% |
| Wisconsin | 5,893,718 | 5,938,600 | 0.8% | 18.0% | 22.4% | 22.1% | 24.0% |
| Wyoming | 576,851 | 561,643 | -2.6% | 17.7% | 21.4% | 20.5% | 13.0% |

---

## Top 15 States by 65+ Population Growth (2020-2050)

These states have the fastest-growing senior populations — agencies here face the most
urgent demand pressure on paratransit services:

| Rank | State | 65+ Growth (2020-2050) | 65+ % in 2050 | Total Pop Growth |
|------|-------|----------------------|---------------|-----------------|
| 1 | Utah | 99.2% | 16.1% | 44.7% |
| 2 | Texas | 75.0% | 17.2% | 36.7% |
| 3 | Nevada | 68.0% | 20.6% | 33.7% |
| 4 | Idaho | 67.1% | 19.9% | 41.3% |
| 5 | Colorado | 60.0% | 18.1% | 33.2% |
| 6 | Arizona | 58.7% | 23.9% | 24.2% |
| 7 | Georgia | 56.2% | 19.1% | 20.3% |
| 8 | Florida | 56.1% | 25.0% | 32.4% |
| 9 | Washington | 54.1% | 18.9% | 32.5% |
| 10 | North Carolina | 44.9% | 21.2% | 17.1% |
| 11 | South Carolina | 44.2% | 22.7% | 20.5% |
| 12 | California | 44.1% | 20.4% | 7.5% |
| 13 | Delaware | 43.0% | 23.6% | 19.3% |
| 14 | Oregon | 40.6% | 21.9% | 20.4% |
| 15 | North Dakota | 38.4% | 16.1% | 36.5% |

---

## Declining Population States

These states are projected to lose total population by 2050 — agencies here face a
different challenge: maintaining service levels with a shrinking tax base while the
65+ share increases (proportionally more paratransit-eligible riders, fewer taxpayers):

| State | Pop Growth (2020-2050) | 65+ % (2020) | 65+ % (2050) |
|-------|----------------------|--------------|--------------|
| West Virginia | -16.5% | 20.5% | 23.6% |
| Mississippi | -9.2% | 17.2% | 22.2% |
| Illinois | -9.0% | 16.3% | 21.1% |
| Connecticut | -6.4% | 17.9% | 21.8% |
| Michigan | -3.6% | 17.9% | 21.3% |
| Ohio | -2.8% | 18.0% | 20.8% |
| Pennsylvania | -2.6% | 19.1% | 21.8% |
| Wyoming | -2.6% | 17.7% | 20.5% |
| Maine | -2.1% | 21.8% | 25.5% |
| Louisiana | -1.6% | 16.4% | 19.8% |
| Missouri | -1.5% | 17.5% | 20.7% |
| Vermont | -1.5% | 20.6% | 23.9% |
| New Mexico | -1.4% | 18.5% | 23.2% |
| Kansas | -1.0% | 16.7% | 19.8% |
| Alaska | -0.2% | 13.0% | 16.4% |
| Arkansas | -0.2% | 17.6% | 20.6% |

---

## Source Files

### County-Level (Primary — use this first)
- `county_demographic_projections_ssp2.csv` — **3,221 U.S. counties** with total population
  and 65+ projections at 2020/2030/2040/2050. Derived from NASA/SEDAC Hauer dataset using
  SSP2 (middle-of-road) scenario. This is the primary lookup for any agency report.

### State-Level (Context)
- `NationalProjections_ProjectedTotalPopulation_2030-2050.xlsx` — Cooper Center state totals
- `NationalProjections_ProjectedAgeSexDistribution_2030-2050.xlsx` — Cooper Center age/sex by state (4 sheets)

### About the SSP2 Scenario
The county projections use Shared Socioeconomic Pathway 2 (SSP2), the "middle of the road"
scenario that assumes moderate population growth, moderate urbanization, and a continuation of
recent trends. This is the standard baseline used in demographic research and is appropriate
for all report contexts. The dataset covers projections through 2100 but we extracted through 2050
for relevance to transit planning horizons.