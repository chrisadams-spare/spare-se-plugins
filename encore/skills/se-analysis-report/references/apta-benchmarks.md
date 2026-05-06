# APTA 2025 Public Transportation Fact Book — Demand Response Benchmarks

Source: American Public Transportation Association, 76th Edition, August 2025
Data Year: Report Year 2023 (NTD FY2023)
File: `APTA-2025-Public-Transportation-Fact-Book.pdf` in this folder

---

## Why This Matters for Simulation Reports

The APTA Fact Book provides **pre-aggregated national benchmarks** drawn from NTD data. While
the skill already has raw NTD data for individual agencies, the Fact Book gives you the industry-wide
averages and totals needed to contextualize any agency's performance. Use it for the "here's how
you compare" narrative layer.

**Key use cases in reports:**
- Compare an agency's cost/trip to the national DR average
- Show where an agency ranks among the Top 50 DR providers
- Frame demand response's share of national transit spending (cost vs. ridership proportion)
- Highlight the contracting trend (70% of DR is purchased transportation)
- Contextualize fleet age against FTA minimum useful life guidelines

---

## National Demand Response Totals (FY2023)

From the National Totals Table (pages 4-5):

| Metric | Demand Response Value | All Modes Total | DR Share |
|--------|----------------------|-----------------|----------|
| Unlinked Passenger Trips | 534.8M | 7,040.3M | 2% |
| Passenger Miles | 3,671.4M (est.) | 36,600M | 3% |
| Vehicle Revenue Hours (VRH) | 95.1M | 303.8M | 27% |
| Vehicle Revenue Miles (VRM) | 80.6M (est.) | 4,520M | ~18% |
| Operating Expenses | $7,365.1M | $61,500M | 12% |
| Number of Systems | 6,371 | — | — |

**The critical disparity:** Demand response accounts for only 2% of trips but 12% of operating
expenses and 27% of vehicle revenue hours. This is the fundamental cost challenge that
Spare's scheduling optimization addresses — every percentage point improvement in BPVH
(boardings per vehicle hour) has outsized cost impact.

---

## Key DR Benchmarks for Report Comparisons

### Cost Metrics (Figure 32, p.26)

| Metric | Demand Response | All Bus Modes | Heavy Rail | Light Rail |
|--------|----------------|---------------|------------|------------|
| Cost per Vehicle Revenue Mile | ~$8 | ~$13 | ~$25 | ~$22 |
| Cost per Unlinked Passenger Trip | ~$46 | ~$10 | ~$5 | ~$30 |

**How to use:** Compare an agency's cost/trip against the ~$46 national DR average. If the agency
is above average, frame it as "even in the context of an industry where DR already costs ~$46/trip
nationally, [Agency] faces particular pressure at $XX/trip." If below average, frame as competitive
positioning that optimization can protect.

### Ridership Trends

- DR ridership increased **22% from 2022 to 2023**, reaching 159M trips (note: this is the
  directly-operated + purchased transportation combined figure from the text on p.11-12)
- DR accounts for **2% of all unlinked passenger trips** and **3% of passenger miles**
- Post-pandemic, roadway modes (bus + DR) now make up **52% of all trips** (up from 50.4%
  pre-pandemic average), as rail commuter ridership hasn't fully recovered

### Service Provision (Figure 12, p.14)

- DR accounts for **2% of unlinked passenger trips**
- DR accounts for **3% of passenger miles**
- DR accounts for **27% of vehicle revenue hours** (the cost driver)
- DR accounts for **18% of vehicle revenue miles**

**Narrative angle:** DR consumes a disproportionate share of vehicle revenue hours relative to
the trips it delivers. This is exactly the problem that AI-optimized scheduling solves — increasing
the number of trips served per vehicle hour without adding fleet or drivers.

---

## Fleet and Vehicle Data

### DR Fleet (p.15-16)

- DR and bus modes make up the **majority of vehicles available** for service
- DR vehicles available for maximum service: ~68,842
- Average DR vehicle age: **5 years** (2024 data)
- FTA minimum useful life for DR vehicles: **4 years**
- **28% of DR vehicles exceed their useful life** (p.17)
- DR vehicle accessibility: **92%** in 2024 (down slightly from 94% in 2004)

**How to use:** If an agency's fleet is aging, pair this with fleet replacement cost data from their
budget to show how optimization can extend effective fleet life by requiring fewer vehicles to
serve the same trip volume.

---

## Operating Expenses Breakdown (p.25-26)

### By Mode (Figure 29, p.24)
- Bus modes: **48%** of total operating expenses ($29.7B)
- Heavy Rail: **18%** ($11.1B)
- Commuter/Hybrid Rail: **14%** ($8.6B)
- **Demand Response: 12%** ($7.4B)
- Surface Railway: **5%** ($4.9B)
- Other: **3%**

### By Object Class (Figure 31, p.26)
- Salaries and Wages: **33%**
- Fringe Benefits: **26%**
- Purchased Transportation: **15%**
- Services: **10%**
- Materials and Supplies: **9%**
- Casualty and Liability: **3%**
- Utilities: **3%**
- Other: **1%**

**Key insight:** Salaries, wages, and fringe benefits account for **59% of total operating expenses**
across all modes. For demand response specifically, labor is the dominant cost driver, which is
why VRH reduction through better scheduling directly impacts the bottom line.

---

## Contracting and Purchased Transportation (p.27)

- **~70% of demand response service** (by revenue hours) is provided by contractors
- **~28% of all public transit service** is contracted for operation (purchased transportation)
- **77% of vehicles** used by contractors in DR are owned by the public transit agency
- DR and vanpool are the **most contracted modes** (Figure 34, p.28)

**How to use:** Many agencies contract their paratransit operations. When building ROI models,
note whether the agency directly operates or contracts. For contracted operations, the cost
savings from optimization flow through the contract — either as reduced contract payments
(if billed per VRH) or as capacity headroom within a fixed contract.

---

## Employment (p.20)

- Total transit industry employment: **437,313 people** in 2023
- **23% work in demand response** (approximately 100,600 employees)
- 50% work in all bus modes
- Average operating employee compensation: **$83,180**
- 61% in Vehicle Operations, 15% in Vehicle Maintenance, 11% in General Administration

---

## Funding Context (p.22-24)

- Total transit funding (2023, inflation-adjusted): **$93.4 billion** (+5.7% from 2022)
- Fare revenue: **$10.6 billion** (+13% from 2022)
- Average fare per unlinked trip across all modes: **$1.50**
- Operating funding sources: Local/directly generated (34%), State (27%), Fares/agency revenue (22%), Federal (16%)
- Federal COVID relief funding fell **55%** to $10.5B in 2023 (declining)
- Capital expenditures: **$27.6 billion** (67% facilities, 21% rolling stock)

**How to use:** The declining federal COVID relief funding creates budget pressure — agencies
that expanded service during the relief period now face a funding cliff. Optimization that reduces
cost-per-trip helps agencies maintain service levels as federal support recedes.

---

## Top 50 Demand Response Agencies (Table 7, p.37)

The full ranking is in the PDF. Key entries for quick reference:

| Rank | Agency | Urbanized Area | 2023 Trips (000s) |
|------|--------|---------------|-------------------|
| 1 | Access Services | Los Angeles, CA | 3,545.4 |
| 2 | Pace-Suburban Bus Div., ADA Paratransit Svcs. | Chicago, IL | 3,013.5 |
| 3 | MTA New York City Transit | New York, NY | 2,716.6 |
| 4 | Maryland Transit Administration | Baltimore, MD | 2,417.5 |
| 5 | Metropolitan Council | Minneapolis, MN | 2,211.4 |
| 6 | Metro. Transit Auth. of Harris County, Texas | Houston, TX | 1,900.3 |
| 7 | New Jersey Transit Corporation | New York, NY | 1,485.1 |
| 8 | Regional Transp. Comm. of Southern Nevada | Las Vegas, NV | 1,438.8 |
| 9 | County of Miami-Dade | Miami, FL | 1,424.1 |
| 10 | Washington Metro. Area Transit Authority | Washington, DC | 1,394.1 |
| 11 | VIA Metropolitan Transit | San Antonio, TX | 1,141.2 |
| 12 | City and County of Honolulu | Honolulu, HI | 1,116.1 |
| 13 | Dallas Area Rapid Transit | Dallas, TX | 1,066.1 |
| 14 | Orange County Transportation Authority | Los Angeles, CA | 1,031.9 |
| 15 | King County Department of Metro Transit | Seattle, WA | 1,025.1 |

**How to use:** If the agency you're reporting on appears in this list, note their ranking. If they
don't appear, you can estimate where they'd fall relative to the #50 entry (~420K trips in 2023).

---

## 50 Urbanized Areas with Most Transit Travel (Table 2, p.33)

This table ranks urbanized areas by total transit ridership (all modes). Key entries relevant to
DR-heavy agencies:

| Urbanized Area | Population | 2023 Trips (000s) | 2023 Pass. Miles (000s) |
|---------------|------------|-------------------|------------------------|
| Tampa-St. Petersburg, FL | 2,783,045 | 20,308.3 | 110,567.3 |

**How to use:** If the agency's urbanized area appears here, you can cite their all-modes ridership
context alongside the DR-specific figures from NTD data.

---

## Canadian Context (p.28-29)

For Canadian agencies (Spare is headquartered in Vancouver):

- 102 urban Canadian transit systems reported to CUTA
- 2.63 billion passenger boardings in 2023 (+26% from 2022)
- 70% of trips in Toronto, Montreal, and Vancouver regions
- Canadian specialized transit = essentially demand response
- 473,639 registrants, 19.5M+ passenger trips in 2023 (+23%)
- 113 systems reporting, 60.9M total vehicle miles
- Average bus age: 9.4 years, fleet accessibility 98.8%
- 65,177 Canadian transit employees

**How to use:** For Canadian agency reports, cite CUTA figures rather than NTD. Note that Canadian
"specialized transit services" are the equivalent of U.S. demand response / paratransit.

---

## How to Integrate Benchmarks Into Reports

### In the Executive Summary
Reference national cost-per-trip benchmarks to frame the agency's position:
"The national average cost per demand response trip is approximately $46 (APTA 2025 Fact Book).
[Agency]'s current cost of $XX/trip positions them [above/below/near] the industry average..."

### In the Current State Analysis
Use the disparity between DR's trip share (2%) and expense share (12%) to frame the
structural challenge:
"Demand response nationally accounts for just 2% of transit trips but 12% of operating
expenses — a cost disproportion driven by the vehicle-hours-per-trip intensity of point-to-point
service. This is the challenge that scheduling optimization directly addresses."

### In the ROI Section
Compare the agency's projected post-optimization cost/trip against both their baseline AND
the national average to show where optimization moves them on the spectrum.

### In the Demographics/Growth Section
Pair APTA ridership growth trends (DR ridership +22% in 2023) with the local demographic
projections from the Cooper Center / county CSV data to build the demand pressure narrative.

### Regarding Fleet Data
If the agency has an aging fleet, reference the FTA minimum useful life (4 years for DR) and
the national average age (5 years) to contextualize their fleet investment needs alongside
the optimization opportunity.

---

## Source Traceability

When citing APTA Fact Book data in reports, use this attribution:
"Source: APTA 2025 Public Transportation Fact Book, 76th Edition (Report Year 2023 data)"

For specific figures, reference the figure or table number for auditability:
- National totals → "National Totals Table, pp. 4-5"
- Cost comparisons → "Figure 32, p. 26"
- Top 50 DR agencies → "Table 7, p. 37"
- Fleet data → "Figures 13-15, pp. 15-16"
- Contracting → "Figure 34, p. 28"
