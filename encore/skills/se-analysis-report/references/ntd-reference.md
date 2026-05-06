# NTD Quick Reference for Paratransit Analysis

## Mode Codes

| Code | Full Name | What It Is |
|------|-----------|------------|
| DR | Demand Response | Paratransit / ADA service — this is the primary mode code for analysis |
| MB | Motor Bus | Fixed-route bus — not relevant for paratransit analysis |
| LR | Light Rail | Streetcar or light rail — not relevant |
| SR | Streetcar Rail | Alternate code for streetcar — not relevant |
| VP | Vanpool | Commuter vanpool program — not relevant |
| DT | Demand Response – Taxi | Sometimes used for general microtransit (separate from ADA paratransit) |

## Type of Service (TOS) Codes

Within the DR mode code, there are typically two rows distinguished by TOS:

| TOS | Full Name | Meaning |
|-----|-----------|---------|
| DO | Directly Operated | Run by the agency's own staff and vehicles. This is the fleet Spare would directly optimize. |
| TX | Purchased Transportation | Contracted to third parties (Yellow Cab, Uber, other TNCs). The contractor reports data to NTD. |

**Critical:** Always look for both DR/DO and DR/TX rows. Combining them gives the full cost of
delivering paratransit service. Using only one row underrepresents total cost and trip volume.

## Key NTD Data Fields

| Field | Full Name | What It Tells You | Where to Find It |
|-------|-----------|-------------------|-------------------|
| UPT | Unlinked Passenger Trips | Total individual boardings — the trip count | Master sheet or UPT tab |
| VRH | Vehicle Revenue Hours | Hours vehicles were in revenue service | Master sheet or VRH tab |
| VRM | Vehicle Revenue Miles | Miles traveled in revenue service (excludes deadhead) | Master sheet or VRM tab |
| VOMS | Vehicles Operated in Maximum Service | Peak fleet deployment count | VOMS tab |
| OpEx | Operating Expenses | Total cost of operating the service | Master sheet, Operating Expenses column |

### Additional tabs you may encounter:

- **UPT Estimates** — Statistical estimates for agencies using sampling rather than full counts
- **VRM Estimates** — Same concept applied to vehicle revenue miles
- **Calendar Year UPT** — UPT organized by calendar year (Jan–Dec) vs. fiscal year
- **Calendar Year VRM** — Same for vehicle revenue miles

For cost-per-trip calculations, the key tabs are **UPT** (denominator), **VRH** (for BVH),
and the **Master sheet** which typically contains operating expenses.

## Key Formulas

### Cost Per Trip
```
Cost Per Trip = Total DR Operating Expenses ÷ DR UPT
```
Calculate for DO, TX, and Combined separately. The DO figure shows the true cost of the
agency's own fleet. The combined figure is the conservative baseline for ROI.

### Boardings Per Vehicle Hour (BVH / BPVH)
```
BVH = DR UPT ÷ DR VRH
```
This is the core productivity metric. National average for paratransit is ~1.8.
Agencies below this have significant room for improvement.

### Cost Per Vehicle Revenue Hour
```
Cost/VRH = Total DR Operating Expenses ÷ DR VRH
```
This is the multiplier for calculating savings from VRH reduction. If Spare's simulation
reduces required VRH, multiply the reduction by this rate for annual savings.

### Annual Savings (VRH-based)
```
Annual Savings = (Current VRH - Projected VRH) × Cost Per VRH
```
Where Projected VRH = Current Annual Trips ÷ Simulated BPVH.
This is the most defensible savings calculation — it holds cost rates constant
and only applies the productivity improvement.

### Daily Trips (estimated)
```
Daily Trips ≈ Annual UPT ÷ 365
```
Or use agency-reported daily averages if available. Note that weekday demand is
typically 2-3x weekend demand.

## Tips for Working with NTD Data

1. **Fiscal year timing varies.** Most agencies run Oct-Sep fiscal years, but some use Jul-Jun
   or calendar year. NTD reports by the agency's fiscal year.

2. **Cross-reference sources.** NTD figures, the agency's service overview, and their budget
   book may report slightly different numbers. NTD is the most authoritative for federal
   reporting. The agency's own documents may use different counting methods.

3. **Watch for mode code confusion.** If an agency runs both ADA paratransit and general
   microtransit, they may have separate DR rows or use the DT code for microtransit.
   Always verify what each DR row represents before combining.

4. **Operating expenses include everything.** NTD operating expenses cover labor, fuel,
   maintenance, insurance, overhead, and administration. It's the fully loaded cost.

5. **VOMS vs. fleet size.** VOMS is peak vehicles in service, not total fleet size.
   An agency may own 100 vehicles but only deploy 60 at peak. The total fleet size
   is usually in their budget book or service overview.
