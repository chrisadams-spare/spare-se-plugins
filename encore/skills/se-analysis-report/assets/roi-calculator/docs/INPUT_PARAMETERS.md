# Input Parameters Specification

This document defines all input parameters for the Spare ROI Calculator, including defaults, validation rules, and normalization logic.

---

## Overview

The calculator accepts inputs at various time granularities and automatically normalizes them to annual figures for consistent calculations.

---

## Input Normalization

### Supported Input Periods

| Period | Multiplier | Example |
|--------|------------|---------|
| `daily` | × 365 (or × operating_days) | 100 trips/day → 36,500/year |
| `weekly` | × 52 | 500 trips/week → 26,000/year |
| `monthly` | × 12 | 2,000 trips/month → 24,000/year |
| `annual` | × 1 | 25,000 trips/year → 25,000/year |

### Operating Days Override

For agencies that don't operate 365 days/year, an optional `operating_days_per_year` parameter (default: 365) adjusts daily normalization.

```python
# Normalization logic
def normalize_to_annual(value: float, period: str, operating_days: int = 365) -> float:
    multipliers = {
        "daily": operating_days,
        "weekly": 52,
        "monthly": 12,
        "annual": 1
    }
    return value * multipliers[period]
```

---

## Parameter Categories

### 1. Agency Profile (Required)

| Parameter | Type | Default | Required | Description |
|-----------|------|---------|----------|-------------|
| `ridership` | float | — | **Yes** | Number of trips (any period) |
| `ridership_period` | enum | `annual` | No | Period: daily, weekly, monthly, annual |
| `vehicle_hours` | float | — | **Yes** | Total vehicle service hours (any period) |
| `vehicle_hours_period` | enum | `annual` | No | Period: daily, weekly, monthly, annual |
| `service_types` | list[enum] | `["paratransit"]` | No | Options: paratransit, microtransit |
| `operating_days_per_year` | int | `365` | No | Days of operation per year |

**Validation Rules:**
- `ridership` must be > 0
- `vehicle_hours` must be > 0
- `service_types` must contain at least one valid option

---

### 2. Cost Drivers

| Parameter | Type | Default | Required | Description |
|-----------|------|---------|----------|-------------|
| `cost_per_vehicle_hour` | float | `$75.00` | No | Fully-loaded cost (driver, fuel, maintenance, overhead) |
| `agent_hourly_salary` | float | `$40.00` | No | Average call center agent hourly salary |
| `calls_per_agent_per_hour` | float | `10.0` | No | Average calls handled per agent per hour |
| `cost_per_call` | float | `$4.00` | No | Derived: agent_hourly_salary / calls_per_agent_per_hour |
| `call_center_volume` | float | — | **Yes** | Number of calls handled (any period) |
| `call_center_volume_period` | enum | `annual` | No | Period: daily, weekly, monthly, annual |
| `impactable_call_percent` | float | `90%` | No | % of calls impactable by App/AI (excludes complaints) |

**Default Sources:**
- `$75/vehicle hour`: Industry average for paratransit (includes driver wage, benefits, fuel, vehicle depreciation, maintenance, insurance, overhead)
- `$40/hr agent salary`: Average call center agent salary
- `10 calls/hr`: Agent productivity benchmark
- `$4/call`: Derived from $40 ÷ 10 = $4.00

**Validation Rules:**
- All cost values must be > 0
- `call_center_volume` must be ≥ 0

---

### 3. Current Performance Metrics

| Parameter | Type | Default | Required | Description |
|-----------|------|---------|----------|-------------|
| `current_otp_percent` | float | `85.0` | No | Current on-time performance (%) |
| `current_productivity` | float | `1.8` | No | Trips per vehicle hour |
| `current_app_adoption` | float | `0.0` | No | Current rider app usage (%) |
| `current_no_show_rate` | float | `10.0` | No | Current no-show/late cancel rate (%) |
| `average_wait_time_minutes` | float | `15.0` | No | Current average rider wait time |

**Default Sources:**
- `85% OTP`: Industry average for demand-response transit
- `1.8 trips/VH`: Paratransit industry average (FTA NTD data)
- `0% app adoption`: Conservative assumption for pre-Spare baseline
- `10% no-show rate`: Industry average
- `15 min wait time`: Typical for next-day booking services

**Validation Rules:**
- Percentages must be between 0 and 100
- `current_productivity` must be > 0
- `average_wait_time_minutes` must be ≥ 0

---

### 4. Spare Improvement Assumptions (Configurable)

These parameters control the expected improvements from Spare implementation. Defaults are midpoint conservative estimates.

#### Optimization
| Parameter | Type | Default | Range | Description |
|-----------|------|---------|-------|-------------|
| `productivity_improvement_percent` | float | `12.0` | 5-20% | Expected productivity/OTP gain |

#### Self-Serve (App)
| Parameter | Type | Default | Range | Description |
|-----------|------|---------|-------|-------------|
| `app_adoption_year1` | float | `15.0` | 10-25% | Rider app adoption after Year 1 |
| `app_adoption_long_run` | float | `30.0` | 25-50% | Rider app adoption Long Run (steady state) |
| `call_reduction_rate` | float | `75.0` | 50-90% | % reduction in calls for app users |

#### AI Voice
| Parameter | Type | Default | Range | Description |
|-----------|------|---------|-------|-------------|
| `ai_voice_eligible_percent` | float | `66.0` | 50-75% | % of calls forwarded to AI |
| `ai_voice_resolution_year1` | float | `50.0` | 40-60% | % of AI calls fully resolved Year 1 |
| `ai_voice_resolution_long_run` | float | `80.0` | 70-90% | % of AI calls fully resolved Long Run (AI improves significantly) |
| `ai_voice_cost_per_call` | float | `$0.75` | $0.50-1.00 | Cost per AI interaction |
| `charge_failed_ai_calls` | bool | `True` | — | Charge AI cost for escalated calls |

#### Commingling (Trip-Based Model)
| Parameter | Type | Default | Range | Description |
|-----------|------|---------|-------|-------------|
| `commingling_eligible_percent` | float | `10.0` | 5-20% | % of trips that could share vehicles |
| `commingling_efficiency` | float | `50.0` | — | % of eligible trips resulting in VH savings |
| `commingling_productivity_override` | float | — | — | Direct % override (advanced users) |

#### Open Fleet / TNC
| Parameter | Type | Default | Range | Description |
|-----------|------|---------|-------|-------------|
| `fleet_reduction_percent` | float | `10.0` | 5-20% | % reduction in dedicated fleet |
| `tnc_overflow_factor` | float | `0.80` | 0.7-0.9 | Portion of reduced capacity going to TNC |
| `tnc_cost_per_trip` | float | `$25.00` | Varies | Average TNC trip cost |

**Scenario Presets:**

| Scenario | Productivity | App LR | AI Resolve LR | Commingling | TNC Overflow |
|----------|-------------|--------|---------------|-------------|--------------|
| Conservative | 5% | 20% | 70% | 2.5% | 0.90 |
| Midpoint | 12% | 30% | 80% | 5% | 0.80 |
| Optimistic | 20% | 50% | 90% | 10% | 0.70 |

---

### 5. Rider Experience Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `value_of_rider_time_per_hour` | float | `$15.00` | Economic value of rider time |
| `missed_appointment_cost` | float | `$75.00` | Cost of missed medical/work appointment |
| `expected_wait_time_reduction_minutes` | float | `5.0` | Expected wait time improvement |
| `expected_otp_improvement_percent` | float | `10.0` | Expected OTP improvement points |
| `expected_no_show_reduction_percent` | float | `3.0` | Expected no-show rate reduction points |

---

## Input Validation Summary

```python
# Validation schema (pseudo-code)
VALIDATION_RULES = {
    # Required fields
    "ridership": {"required": True, "type": float, "min": 0, "exclusive_min": True},
    "vehicle_hours": {"required": True, "type": float, "min": 0, "exclusive_min": True},
    "call_center_volume": {"required": True, "type": float, "min": 0},
    
    # Percentage fields (0-100)
    "current_otp_percent": {"type": float, "min": 0, "max": 100},
    "current_app_adoption": {"type": float, "min": 0, "max": 100},
    "productivity_improvement_percent": {"type": float, "min": 0, "max": 100},
    
    # Enum fields
    "service_types": {"type": list, "allowed": ["paratransit", "microtransit"]},
    "ridership_period": {"type": str, "allowed": ["daily", "weekly", "monthly", "annual"]},
}
```

---

## Example Input Configuration

```yaml
# Minimal required inputs
agency_profile:
  ridership: 150000
  ridership_period: annual
  vehicle_hours: 85000
  vehicle_hours_period: annual
  service_types: [paratransit]

call_center:
  call_center_volume: 200000
  call_center_volume_period: annual

# Everything else uses defaults
```

```yaml
# Fully specified inputs
agency_profile:
  ridership: 3000
  ridership_period: weekly
  vehicle_hours: 1700
  vehicle_hours_period: weekly
  service_types: [paratransit, microtransit]
  operating_days_per_year: 312  # No weekends

cost_drivers:
  cost_per_vehicle_hour: 82.50
  cost_per_call: 7.00
  agent_hourly_rate: 20.00

call_center:
  call_center_volume: 800
  call_center_volume_period: daily

current_performance:
  current_otp_percent: 82.0
  current_productivity: 1.6
  current_app_adoption: 0.0
  current_no_show_rate: 12.0

spare_assumptions:
  productivity_improvement_percent: 15.0
  scenario: optimistic  # Or specify individual values
```

---

## Data Sources for Defaults

| Default Value | Source |
|---------------|--------|
| $75/vehicle hour | APTA paratransit cost studies; FTA NTD data |
| $40/hr agent salary | Call center industry benchmarks |
| 10 calls/agent/hr | Agent productivity benchmarks |
| $4/call | Derived: $40 ÷ 10 calls |
| $0.75/AI call | Spare AI Voice pricing (1.5 outcomes × $0.50) |
| 1.8 trips/VH | FTA National Transit Database averages |
| 85% OTP | Industry performance benchmarks |
| 5-20% productivity improvement | Spare internal client data (anonymized) |
| 15% → 30% app adoption | Observed ramp at Spare partner agencies |
| 50% → 70% AI resolution | AI Voice performance benchmarks |
| 66% AI eligible | Blended call type analysis |

