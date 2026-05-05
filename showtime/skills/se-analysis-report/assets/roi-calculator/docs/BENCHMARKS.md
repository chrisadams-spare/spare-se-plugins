# Spare Performance Benchmarks

This document contains performance benchmarks and improvement data from Spare implementations, used to calibrate ROI calculator defaults.

---

## Status

> **Note:** This document currently contains preliminary data based on anecdotal observations. 
> As more formalized client data becomes available, this document should be updated with specific, anonymized case studies.

---

## Productivity & OTP Improvements

### Observed Range

| Metric | Low | Midpoint | High | Notes |
|--------|-----|----------|------|-------|
| Productivity improvement | 5% | 12% | 20% | Agency-dependent |
| OTP improvement | 5% | 10% | 20% | From baseline |

### Factors Affecting Improvement

**Higher improvement (15-20%) typically seen when:**
- Baseline productivity is low (<1.5 trips/VH)
- Manual/legacy dispatching being replaced
- High deadhead in current operations
- Irregular demand patterns benefiting from dynamic routing

**Lower improvement (5-10%) typically seen when:**
- Baseline already optimized (>2.0 trips/VH)
- Constrained geography limiting routing options
- Fixed-route hybrid services
- Very short trip distances

### Placeholder for Agency Data

```markdown
## Agency A (Paratransit, Mid-size)
- Baseline productivity: 1.6 trips/VH
- Post-Spare productivity: 1.9 trips/VH
- Improvement: 18.75%
- Implementation period: 6 months to full adoption

## Agency B (Paratransit, Large)
- Baseline productivity: 1.9 trips/VH
- Post-Spare productivity: 2.1 trips/VH
- Improvement: 10.5%
- Implementation period: 12 months

## Agency C (Microtransit)
- Baseline productivity: 2.5 trips/VH
- Post-Spare productivity: 2.9 trips/VH
- Improvement: 16%
```

---

## Rider App Adoption

### Observed Adoption Curves

| Timeline | Adoption Rate | Notes |
|----------|---------------|-------|
| Launch | 5-10% | Early adopters |
| 6 months | 10-15% | Marketing push effects |
| 12 months (Year 1) | 15-20% | Steady state initial |
| 24 months | 25-35% | Mature adoption |
| 36+ months (Long Run) | 30-40% | Plateau typical (steady state) |

### Adoption Accelerators

- Strong agency marketing/promotion
- App-only booking incentives
- Younger rider demographics
- Urban service areas
- Caregiver/family booking features

### Adoption Barriers

- Elderly rider population
- Limited smartphone access
- Rural service areas
- Habitual phone bookers
- Language accessibility gaps

### Default Assumptions

Based on observed patterns, calculator uses:
- **Year 1:** 15% adoption (conservative)
- **Long Run:** 30% adoption (achievable with moderate effort)
- **Impactable calls:** 90% (excludes complaints requiring human agents)
- **Call reduction rate:** 75% (app users make 75% fewer calls)
- **Cost per call:** $4.00 (derived from $40/hr agent salary ÷ 10 calls/hr)

---

## AI Voice Performance

### Resolution Rate Model

AI Voice uses a resolution rate model:
- Calls are **forwarded** to AI (eligible %)
- Some are **fully resolved** by AI (resolution rate)
- Others are **escalated** to human agents

### Call Type Resolution Rates

| Call Type | AI Resolution Rate | Notes |
|-----------|-------------------|-------|
| Trip cancellation | 80-90% | Simple confirmation |
| Status check | 85-95% | Real-time data lookup |
| New booking | 50-70% | May need clarification |
| Trip modification | 40-60% | Often requires escalation |
| Complaints | 10-20% | Requires human empathy |

### Blended Metrics

| Metric | Conservative | Midpoint | Optimistic |
|--------|--------------|----------|------------|
| AI Eligible (forwarded) | 50% | 66% | 75% |
| Resolution Rate Y1 | 40% | 50% | 60% |
| Resolution Rate LR | 70% | 80% | 90% |

### Cost Comparison

| Channel | Cost per Interaction | Notes |
|---------|---------------------|-------|
| Human agent | $4.00 | $40/hr salary ÷ 10 calls/hr |
| AI Voice | $0.75 | Spare pricing (1.5 outcomes × $0.50) |
| AI + Escalation | $4.75 | Failed AI call → pay both |

### Escalation Impact

When `charge_failed_ai_calls = True`:
- Resolved calls save: $4.00 - $0.75 = **$3.25/call**
- Escalated calls lose: **$0.75/call** (AI cost wasted)
- Net savings depends heavily on resolution rate

---

## Service Commingling

### Trip-Based Model

Commingling savings are estimated based on the % of trips that could share vehicles across services:

| Scenario | Eligible Trips | Efficiency | Effective VH Reduction |
|----------|----------------|------------|------------------------|
| Low overlap | 5% | 50% | 2.5% |
| Moderate overlap | 10% | 50% | 5% |
| High overlap | 20% | 50% | 10% |

### Factors Affecting Eligible %

**Higher eligible % (15-20%):**
- Overlapping service areas
- Complementary demand patterns (ADA peaks vs. general demand)
- Shared vehicle types
- Similar operating hours

**Lower eligible % (5-10%):**
- Geographically separate service areas
- Different operating hours
- Incompatible vehicle requirements
- Distinct rider populations

### Default Assumptions

| Parameter | Default | Notes |
|-----------|---------|-------|
| Commingling eligible % | 10% | % of trips that could share vehicles |
| Commingling efficiency | 50% | % of eligible trips resulting in VH savings |
| Effective VH reduction | 5% | 10% × 50% = 5% |

**Note:** Only applicable when `service_types` includes multiple types (e.g., paratransit + microtransit)

---

## Open Fleet / TNC Utilization

### Fleet Reduction Model

Instead of estimating peak trips, we model fleet reduction with TNC overflow:

| Parameter | Conservative | Midpoint | Optimistic |
|-----------|--------------|----------|------------|
| Fleet reduction | 10% | 10% | 10% |
| TNC overflow factor | 0.90 | 0.80 | 0.70 |
| Net VH savings | ~6% | ~7% | ~8% |

**Overflow Factor Interpretation:**
- **0.90 (Conservative):** 90% of reduced capacity requires TNC trips
- **0.80 (Midpoint):** 80% of reduced capacity requires TNC trips
- **0.70 (Optimistic):** 70% of reduced capacity requires TNC trips

### Cost-Effectiveness

```
VH savings value = 8,500 VH × $75 = $637,500
TNC cost (80% overflow) = 12,000 trips × $25 = $300,000
Net savings = $337,500/year (at full adoption)
```

### TNC Availability Factors

| Area Type | TNC Availability | Impact on Overflow Factor |
|-----------|------------------|---------------------------|
| Urban core | 90-100% | Can use lower overflow factor |
| Suburban | 70-85% | Use midpoint overflow factor |
| Rural | 20-50% | May not be viable |

### Default Assumptions

| Parameter | Default | Notes |
|-----------|---------|-------|
| Fleet reduction % | 10% | Conservative starting point |
| TNC overflow factor | 0.80 | Midpoint (80% of reduced capacity to TNC) |
| TNC cost per trip | $25 | Average TNC trip cost |

---

## Industry Benchmarks (External Sources)

### FTA National Transit Database Averages

| Metric | Demand Response Average | Notes |
|--------|------------------------|-------|
| Operating cost/VH | $70-85 | Varies by region |
| Trips per VH | 1.7-2.0 | Paratransit average |
| OTP | 80-90% | Definition varies |

### APTA Paratransit Studies

| Metric | Range | Source |
|--------|-------|--------|
| Cost per trip | $35-50 | APTA 2022 |
| Call center cost/call | $5-8 | Industry surveys |
| No-show rate | 8-15% | Agency reports |

---

## Data Collection Template

For adding new agency benchmarks:

```yaml
agency_id: "AGENCY_XXX"
anonymized: true
collection_date: "YYYY-MM"

baseline:
  productivity_trips_per_vh: 
  otp_percent: 
  no_show_rate_percent: 
  call_center_volume_annual: 
  app_adoption_percent: 0

post_spare:
  productivity_trips_per_vh: 
  otp_percent: 
  no_show_rate_percent: 
  app_adoption_percent: 
  ai_voice_containment_percent: 

improvements:
  productivity_improvement_percent: 
  otp_improvement_points: 
  no_show_reduction_points: 

context:
  service_types: []
  annual_ridership: 
  fleet_size: 
  service_area_type:  # urban, suburban, rural, mixed
  implementation_duration_months: 

notes: |
  Additional context about this implementation.
```

---

## Updating This Document

This document should be updated when:

1. **New client data available** — Add anonymized benchmarks
2. **Pricing changes** — Update AI Voice or other cost assumptions
3. **Product improvements** — Adjust expected improvement ranges
4. **Industry data releases** — Incorporate new NTD or APTA data

**Last updated:** [Date TBD]
**Data sources:** Spare internal observations, FTA NTD, APTA studies

