# Calculation Methodology

This document details the calculation formulas, assumptions, and worked examples for each ROI category in the Spare ROI Calculator.

---

## Overview

The calculator computes projected savings across five value levers:

1. **Optimization/Dispatching** — Productivity gains reduce vehicle hours needed
2. **Self-Serve Tools (Rider App)** — Reduced call center volume
3. **AI Voice** — Lower cost per call for automated interactions
4. **Service Commingling** — Shared fleet efficiency gains
5. **Open Fleet Utilization** — Peak demand cost optimization

Each calculation produces Year 1 and Long Run (steady state) projections based on adoption curves.

---

## 1. Optimization/Dispatching Savings

### Concept

Better routing and scheduling algorithms increase trips per vehicle hour, meaning fewer vehicle hours are needed to serve the same ridership.

### Formula

```
current_vehicle_hours = annual_ridership / current_productivity
spare_productivity = current_productivity × (1 + improvement_percent)
spare_vehicle_hours = annual_ridership / spare_productivity
vehicle_hours_saved = current_vehicle_hours - spare_vehicle_hours
annual_savings = vehicle_hours_saved × cost_per_vehicle_hour
```

### Adoption Curve

| Year | Realized Improvement |
|------|---------------------|
| Year 1 | 80% of full potential |
| Long Run | 100% of full potential |

### Worked Example

**Inputs:**
- Annual ridership: 150,000 trips
- Current productivity: 1.8 trips/VH
- Productivity improvement: 12%
- Cost per vehicle hour: $75

**Calculation:**
```
Current VH needed = 150,000 / 1.8 = 83,333 VH
Spare productivity = 1.8 × 1.12 = 2.016 trips/VH
Spare VH needed = 150,000 / 2.016 = 74,405 VH
VH saved = 83,333 - 74,405 = 8,928 VH

Year 1 savings = 8,928 × 0.80 × $75 = $535,680
Long Run savings = 8,928 × 1.00 × $75 = $669,600
```

---

## 2. Self-Serve Tools (Rider App) Savings

### Concept

Riders using the app to book, modify, and check trip status generate fewer calls to the call center.

### Formula (Simplified)

```
impactable_calls = total_call_volume × impactable_call_percent
calls_avoided = impactable_calls × app_adoption_percent × call_reduction_rate
annual_savings = calls_avoided × cost_per_call
```

### Key Assumptions

| Parameter | Default | Notes |
|-----------|---------|-------|
| `impactable_call_percent` | 90% | Excludes complaints, complex issues requiring human |
| `call_reduction_rate` | 75% | App users make 75% fewer calls |
| `cost_per_call` | $4.00 | Derived: $40/hr agent salary ÷ 10 calls/hr |

### Adoption Curve

| Year | App Adoption |
|------|--------------|
| Year 1 | 15% of riders |
| Long Run | 30% of riders |

### Worked Example

**Inputs:**
- Total call volume: 200,000 calls/year
- Impactable calls: 90%
- Cost per call: $4.00
- App adoption Y1: 15%, LR: 30%
- Call reduction rate: 75%

**Calculation:**
```
Impactable calls = 200,000 × 90% = 180,000 calls

Year 1:
  Calls avoided = 180,000 × 15% × 75% = 20,250 calls
  Savings = 20,250 × $4.00 = $81,000

Long Run:
  Calls avoided = 180,000 × 30% × 75% = 40,500 calls
  Savings = 40,500 × $4.00 = $162,000
```

---

## 3. AI Voice Savings

### Concept

AI Voice handles routine calls (booking, cancellation, status checks) at a fraction of human agent cost. Some calls are fully resolved by AI, while others are escalated to human agents.

### Formula (Resolution Rate Model)

```
# Applied to remaining calls after app adoption
ai_forwarded = remaining_calls × ai_eligible_percent

# AI outcomes
ai_resolved = ai_forwarded × resolution_rate          # Pay AI cost only
ai_escalated = ai_forwarded × (1 - resolution_rate)   # Pay AI + human cost

# Cost calculation
current_cost = remaining_calls × human_cost_per_call
new_cost = (ai_resolved × ai_cost) 
         + (ai_escalated × (ai_cost + human_cost))    # if charge_failed_ai_calls=True
         + (direct_to_human × human_cost)

savings = current_cost - new_cost
```

### Key Assumptions

| Parameter | Default | Notes |
|-----------|---------|-------|
| `ai_eligible_percent` | 66% | % of calls forwarded to AI |
| `ai_resolution_year1` | 50% | % of AI calls fully resolved (Year 1) |
| `ai_resolution_long_run` | 80% | % of AI calls fully resolved (Long Run) - AI improves significantly |
| `human_cost_per_call` | $4.00 | Derived: $40/hr ÷ 10 calls/hr |
| `ai_cost_per_call` | $0.75 | Spare AI Voice pricing |
| `charge_failed_ai_calls` | True | Charge AI cost for escalated calls |

### Call Flow

```
Remaining Calls (after app adoption)
├── Forwarded to AI (66%)
│   ├── Resolved by AI (50-80%) → Cost: $0.75
│   └── Escalated to Human (20-50%) → Cost: $0.75 + $4.00 = $4.75
└── Direct to Human (34%) → Cost: $4.00
```

### Worked Example

**Inputs:**
- Remaining calls after app (Y1): 159,750
- AI eligible: 66%
- Resolution rate Y1: 50%, LR: 80%
- Human cost: $4.00, AI cost: $0.75
- Charge failed calls: True

**Calculation (Year 1):**
```
AI forwarded = 159,750 × 66% = 105,435 calls
  AI resolved = 105,435 × 50% = 52,718 → Cost: 52,718 × $0.75 = $39,538
  AI escalated = 105,435 × 50% = 52,718 → Cost: 52,718 × $4.75 = $250,408
Direct to human = 159,750 - 105,435 = 54,315 → Cost: 54,315 × $4.00 = $217,261

Current cost = 159,750 × $4.00 = $639,000
New cost = $39,538 + $250,408 + $217,261 = $507,207
Year 1 Savings = $639,000 - $507,207 = $131,793

Long Run (80% resolution, 139,500 remaining):
  Higher resolution → more $0.75 calls, fewer $4.75 calls
  Long Run Savings = ~$220,000
```

---

## 4. Service Commingling Savings

### Concept

When agencies run multiple service types (paratransit + microtransit), Spare can dispatch shared vehicles across services, reducing deadhead and improving utilization.

### Formula (Trip-Based Model - Primary)

The intuition: If X% of trips could be "commingled" (served by a shared vehicle instead of separate vehicles), we save roughly Y% of that in vehicle hours.

```
# Only applicable if multiple service types
commingling_applicable = len(service_types) > 1

if commingling_applicable:
    # Trip-based approach (more intuitive)
    effective_vh_reduction = commingling_eligible_percent × commingling_efficiency
    vh_saved = current_vehicle_hours × effective_vh_reduction
    annual_savings = vh_saved × cost_per_vehicle_hour
else:
    annual_savings = 0
```

### Key Assumptions

| Parameter | Default | Notes |
|-----------|---------|-------|
| `commingling_eligible_percent` | 10% | % of trips that could share vehicles across services |
| `commingling_efficiency` | 50% | % of eligible trips that result in VH savings |
| Effective VH reduction | 5% | 10% × 50% = 5% |

### Alternative: Productivity Override

For advanced users with specific benchmarks, you can directly specify the productivity improvement instead:

```
commingling_productivity_override = 0.05  # 5% direct VH reduction
```

### Adoption Curve

| Year | Commingling Efficiency |
|------|------------------------|
| Year 1 | 50% of potential |
| Long Run | 100% of potential |

### Worked Example

**Inputs:**
- Service types: [paratransit, microtransit]
- Current vehicle hours: 85,000 VH
- Commingling eligible: 10%
- Commingling efficiency: 50%
- Cost per VH: $75

**Calculation:**
```
Effective VH reduction = 10% × 50% = 5%
VH saved = 85,000 × 5% = 4,250 VH
Full potential savings = 4,250 × $75 = $318,750

Year 1 savings = $318,750 × 50% = $159,375
Long Run savings = $318,750 × 100% = $318,750
```

**Note:** If agency only operates one service type, commingling savings = $0.

---

## 5. Open Fleet Utilization Savings

### Concept

Reduce dedicated fleet size and use TNCs (Uber, Lyft) to handle overflow demand during peaks. This saves fixed fleet costs while paying variable TNC costs only when needed.

### Formula (Fleet Reduction Model)

```
# Calculate VH savings from fleet reduction
vh_saved = annual_vehicle_hours × fleet_reduction_percent
vh_savings_value = vh_saved × cost_per_vehicle_hour

# Calculate TNC costs for overflow trips
trips_to_tnc = annual_ridership × fleet_reduction_percent × tnc_overflow_factor
tnc_cost = trips_to_tnc × tnc_cost_per_trip

# Net savings
full_potential = vh_savings_value - tnc_cost
annual_savings = full_potential × adoption_curve
```

### Key Assumptions

| Parameter | Default | Notes |
|-----------|---------|-------|
| `fleet_reduction_percent` | 10% | % reduction in dedicated fleet |
| `tnc_overflow_factor` | 0.80 | Portion of reduced capacity requiring TNC trips |
| `tnc_cost_per_trip` | $25.00 | Average TNC trip cost |

**Overflow Factor Interpretation:**
- Higher (0.90) = More conservative (more TNC trips, lower net savings)
- Lower (0.70) = More optimistic (fewer TNC trips, higher net savings)

### Adoption Curve

| Year | Open Fleet Utilization |
|------|------------------------|
| Year 1 | 50% of potential |
| Long Run | 100% of potential |

### Worked Example

**Inputs:**
- Annual ridership: 150,000 trips
- Annual vehicle hours: 85,000 VH
- Fleet reduction: 10%
- TNC overflow factor: 0.80
- Cost per VH: $75
- TNC cost per trip: $25

**Calculation:**
```
VH saved = 85,000 × 10% = 8,500 VH
VH savings value = 8,500 × $75 = $637,500

Trips to TNC = 150,000 × 10% × 80% = 12,000 trips
TNC cost = 12,000 × $25 = $300,000

Full potential savings = $637,500 - $300,000 = $337,500

Year 1 = $337,500 × 50% = $168,750
Long Run = $337,500 × 100% = $337,500
```

---

## 6. Rider Experience Value (Supplementary)

### Quantifiable Proxies

#### Wait Time Reduction Value

```
wait_time_value = annual_ridership × wait_time_reduction_minutes / 60 × value_of_rider_time_per_hour
```

**Example:**
```
150,000 trips × 5 min / 60 × $15/hr = $187,500/year in rider time value
```

#### Missed Appointment Reduction

```
# Improved OTP reduces missed appointments
current_missed = annual_ridership × (1 - current_otp_percent) × appointment_trip_percent
improved_missed = annual_ridership × (1 - improved_otp_percent) × appointment_trip_percent
appointments_saved = current_missed - improved_missed
value = appointments_saved × missed_appointment_cost
```

**Example:**
```
Medical trip percent: 40%
Current OTP: 85%, Improved OTP: 93%

Current missed = 150,000 × 0.15 × 0.40 = 9,000
Improved missed = 150,000 × 0.07 × 0.40 = 4,200
Appointments saved = 4,800
Value = 4,800 × $75 = $360,000/year
```

#### No-Show Reduction Value

```
no_shows_reduced = annual_ridership × no_show_reduction_percent
recaptured_capacity = no_shows_reduced / current_productivity
value = recaptured_capacity × cost_per_vehicle_hour
```

### Qualitative Benefits (Narrative)

These benefits are presented as qualitative improvements rather than dollar values:

- **Real-time visibility**: Riders see live ETAs and vehicle location
- **24/7 booking**: Self-service available outside call center hours
- **Reduced anxiety**: Trip certainty from proactive notifications
- **Accessibility**: Multi-language support, accessible app design
- **Family/caregiver access**: Trip monitoring for dependents

---

## Total Savings Calculation

### Aggregation Formula

```python
def calculate_total_savings(inputs):
    optimization = calculate_optimization_savings(inputs)
    self_serve = calculate_self_serve_savings(inputs)
    ai_voice = calculate_ai_voice_savings(inputs)
    commingling = calculate_commingling_savings(inputs)
    open_fleet = calculate_open_fleet_savings(inputs)
    
    year1_total = sum([
        optimization.year1,
        self_serve.year1,
        ai_voice.year1,
        commingling.year1,
        open_fleet.year1
    ])
    
    long_run_total = sum([
        optimization.long_run,
        self_serve.long_run,
        ai_voice.long_run,
        commingling.long_run,
        open_fleet.long_run
    ])
    
    return SavingsResult(year1=year1_total, long_run=long_run_total, breakdown={...})
```

### Summary Output Format

```
┌─────────────────────────────────────────────────────────────┐
│  PROJECTED ANNUAL GROSS SAVINGS                             │
├─────────────────────────────────────────────────────────────┤
│  Category                 Year 1         Long Run           │
│  ─────────────────────────────────────────────────────────  │
│  Optimization Gains       $535,680       $669,600           │
│  Self-Serve (App)         $81,000        $162,000           │
│  AI Voice                 $131,793       $220,000           │
│  Commingling*             $159,375       $318,750           │
│  Open Fleet               $168,750       $337,500           │
├─────────────────────────────────────────────────────────────┤
│  TOTAL                    $1,076,598     $1,707,850         │
└─────────────────────────────────────────────────────────────┘

* Commingling only applicable if multiple service types
```

---

## Sensitivity Analysis

The calculator should support sensitivity analysis on key variables:

| Variable | Range to Test | Impact |
|----------|---------------|--------|
| Productivity improvement | 5% to 20% | High |
| Cost per vehicle hour | $50 to $100 | High |
| AI resolution rate | 40% to 80% | High |
| App adoption rate | 10% to 50% | Medium |
| Commingling eligible % | 5% to 20% | Medium |
| TNC overflow factor | 0.70 to 0.90 | Medium |

### Scenario Comparison

```python
scenarios = {
    "conservative": {
        "productivity_improvement": 0.05,
        "app_adoption_long_run": 0.20,
        "ai_voice_resolution_long_run": 0.70,
        "commingling_eligible": 0.05,  # 2.5% effective
        "tnc_overflow_factor": 0.90,
    },
    "midpoint": {
        "productivity_improvement": 0.12,
        "app_adoption_long_run": 0.30,
        "ai_voice_resolution_long_run": 0.80,
        "commingling_eligible": 0.10,  # 5% effective
        "tnc_overflow_factor": 0.80,
    },
    "optimistic": {
        "productivity_improvement": 0.20,
        "app_adoption_long_run": 0.50,
        "ai_voice_resolution_long_run": 0.90,
        "commingling_eligible": 0.20,  # 10% effective
        "tnc_overflow_factor": 0.70,
    }
}
```

---

## Assumptions and Limitations

### Key Assumptions

1. **Linear adoption curves** — Actual adoption may follow S-curves
2. **Independent savings** — Some overlap may exist between categories
3. **Stable operations** — No major service changes during projection period
4. **Full implementation** — Assumes all Spare features are deployed
5. **AI escalation costs** — Escalated calls incur both AI and human costs

### Known Limitations

1. Does not account for Spare implementation/licensing costs (gross savings only)
2. Commingling requires multiple service types
3. Open fleet savings depend on TNC availability in service area
4. Rider experience value is illustrative, not included in total savings
5. AI Voice savings sensitive to resolution rate assumptions

### Conservative Bias

Default assumptions use midpoint estimates with slight conservative bias:
- Productivity: 12% (midpoint of 5-20% range)
- App adoption: 30% Long Run (below observed 40%+ at some agencies)
- AI Voice resolution: 80% Long Run (AI improves significantly over time)
- Commingling: 5% effective (10% eligible × 50% efficiency)
- TNC overflow: 80% (conservative capacity utilization)

