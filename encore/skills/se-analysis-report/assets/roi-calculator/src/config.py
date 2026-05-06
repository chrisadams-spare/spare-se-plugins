"""
Default parameters, constants, and scenario presets for the ROI Calculator.

All values are documented in docs/INPUT_PARAMETERS.md with sources.
"""

from dataclasses import dataclass
from typing import Dict, Any

# =============================================================================
# COST DEFAULTS
# =============================================================================

COST_PER_VEHICLE_HOUR = 75.00  # Fully-loaded (driver, fuel, maintenance, overhead)

# Call center costs - derived from agent productivity
AGENT_HOURLY_SALARY = 40.00  # Average hourly salary for call center agent
CALLS_PER_AGENT_PER_HOUR = 10.0  # Average calls handled per agent per hour
COST_PER_CALL = AGENT_HOURLY_SALARY / CALLS_PER_AGENT_PER_HOUR  # = $4.00 per call

AI_VOICE_COST_PER_CALL = 0.75  # Based on assumed 1.5 outcomes per call and $0.50 per outcome (Spare AI Voice pricing)
TNC_COST_PER_TRIP = 25.00  # Average TNC trip cost

# =============================================================================
# PERFORMANCE DEFAULTS
# =============================================================================

DEFAULT_PRODUCTIVITY = 1.8  # Trips per vehicle hour (paratransit average)

# NOTE: The following are placeholders for future Rider Experience calculations.
# They are not currently used in any ROI calculations.
DEFAULT_OTP_PERCENT = 85.0  # On-time performance
DEFAULT_NO_SHOW_RATE = 10.0  # No-show/late cancel rate
DEFAULT_WAIT_TIME_MINUTES = 15.0

# =============================================================================
# IMPROVEMENT ASSUMPTIONS (Midpoint defaults)
# =============================================================================

PRODUCTIVITY_IMPROVEMENT_PERCENT = 12.0  # Midpoint of 5-20% range

# Commingling - trip-based model (primary approach)
COMMINGLING_ELIGIBLE_PERCENT = 10.0  # % of trips that could share vehicles across services
COMMINGLING_EFFICIENCY = 50.0  # % of eligible trips that result in VH savings
# Derived: 10% × 50% = 5% effective productivity gain

# App adoption
APP_ADOPTION_YEAR1 = 15.0  # % of riders (Year 1)
APP_ADOPTION_LONG_RUN = 30.0  # % of riders (Long Run / steady state)
CALL_REDUCTION_RATE = 0.75  # App users make 75% fewer calls

# AI Voice
AI_VOICE_ELIGIBLE_PERCENT = 66.0  # % of calls forwarded to AI
AI_VOICE_RESOLUTION_YEAR1 = 50.0  # % of AI calls fully resolved (Year 1)
AI_VOICE_RESOLUTION_LONG_RUN = 80.0  # % of AI calls fully resolved (Long Run) - AI improves significantly
CHARGE_FAILED_AI_CALLS = True  # If True, escalated calls pay AI cost + human cost

# Open Fleet / TNC
# Fleet reduction approach: reduce fleet by X%, shift overflow to TNCs
FLEET_REDUCTION_PERCENT = 10.0  # % reduction in dedicated fleet
TNC_OVERFLOW_FACTOR = 0.8  # What portion of reduced capacity results in TNC trips
# Higher overflow factor = more conservative (more TNC costs, lower savings)

# =============================================================================
# ADOPTION CURVES (% of full potential realized)
# =============================================================================

# Adoption curves: % of full potential realized over time
# Year 1 = first year of implementation
# Long Run = steady state (typically Year 3+)
ADOPTION_CURVES = {
    "optimization": {"year1": 0.80, "long_run": 1.00},  # Algorithms improve, dispatchers learn
    "self_serve": {"year1": 0.15, "long_run": 0.30},  # These ARE the adoption rates (% of riders)
    # AI Voice uses resolution rate instead of adoption curve (see AI_VOICE_RESOLUTION_*)
    "commingling": {"year1": 0.50, "long_run": 1.00},  # More optimal scheduling over time
    "open_fleet": {"year1": 0.50, "long_run": 1.00},  # Agency gains confidence to reduce fleet
}

# =============================================================================
# CALL VOLUME DEFAULTS
# =============================================================================

# When user provides total call volume, assume X% are impactable by App/AI Voice
# Excludes complaints and other calls requiring human agents
IMPACTABLE_CALL_PERCENT = 0.90  # 90% of calls are booking, status, cancellation

# Used when call volume not provided directly (estimator)
SUBSCRIPTION_TRIP_PERCENT = 0.50  # 50% subscription, 50% on-demand
SUBSCRIPTION_REBOOKING_FREQUENCY = 1 / 12  # Rebooking every ~12 weeks
BOOKING_EVENTS_PER_CALL = 3  # 1 call per 3 booking events
CANCELLATION_RATE = 0.10  # 10% of trips cancelled
CALLS_PER_CANCELLATION = 0.75  # Accounts for roundtrips
TRIPS_PER_STATUS_CALL = 2  # 1 status call per 2 trips

# =============================================================================
# RIDER EXPERIENCE DEFAULTS
# NOTE: These are placeholders for future Rider Experience value calculations.
# They are not currently used in any ROI calculations.
# =============================================================================

VALUE_OF_RIDER_TIME_PER_HOUR = 15.00
MISSED_APPOINTMENT_COST = 75.00
MEDICAL_TRIP_PERCENT = 40.0
EXPECTED_WAIT_TIME_REDUCTION = 5.0  # minutes
EXPECTED_OTP_IMPROVEMENT = 10.0  # percentage points
EXPECTED_NO_SHOW_REDUCTION = 3.0  # percentage points

# =============================================================================
# TIME NORMALIZATION
# =============================================================================

WEEKS_PER_YEAR = 52
DAYS_PER_YEAR = 365
MONTHS_PER_YEAR = 12

PERIOD_MULTIPLIERS = {
    "daily": DAYS_PER_YEAR,
    "weekly": WEEKS_PER_YEAR,
    "monthly": MONTHS_PER_YEAR,
    "annual": 1,
}

# =============================================================================
# SCENARIO PRESETS
# =============================================================================


@dataclass
class ScenarioPreset:
    """Preset scenarios for quick configuration."""

    name: str
    productivity_improvement: float
    app_adoption_year1: float
    app_adoption_long_run: float
    ai_voice_eligible: float  # % of calls forwarded to AI
    ai_voice_resolution_year1: float  # % resolved by AI (Year 1)
    ai_voice_resolution_long_run: float  # % resolved by AI (Long Run)
    commingling_eligible: float  # % of trips that could share vehicles
    commingling_efficiency: float  # % of eligible trips resulting in VH savings
    fleet_reduction: float
    tnc_overflow_factor: float  # Higher = more conservative (more TNC trips)


SCENARIOS = {
    "conservative": ScenarioPreset(
        name="Conservative",
        productivity_improvement=0.05,
        app_adoption_year1=0.10,
        app_adoption_long_run=0.20,
        ai_voice_eligible=0.50,  # Lower forwarding rate
        ai_voice_resolution_year1=0.40,  # Lower resolution
        ai_voice_resolution_long_run=0.70,  # AI still improves significantly
        commingling_eligible=0.05,  # 5% of trips comminglable
        commingling_efficiency=0.50,  # → 2.5% effective gain
        fleet_reduction=0.10,
        tnc_overflow_factor=0.90,  # Higher = more conservative (more TNC costs)
    ),
    "midpoint": ScenarioPreset(
        name="Midpoint",
        productivity_improvement=0.12,
        app_adoption_year1=0.15,
        app_adoption_long_run=0.30,
        ai_voice_eligible=0.66,
        ai_voice_resolution_year1=0.50,
        ai_voice_resolution_long_run=0.80,  # AI improves significantly
        commingling_eligible=0.10,  # 10% of trips comminglable
        commingling_efficiency=0.50,  # → 5% effective gain
        fleet_reduction=0.10,
        tnc_overflow_factor=0.80,
    ),
    "optimistic": ScenarioPreset(
        name="Optimistic",
        productivity_improvement=0.20,
        app_adoption_year1=0.25,
        app_adoption_long_run=0.50,
        ai_voice_eligible=0.75,  # Higher forwarding rate
        ai_voice_resolution_year1=0.60,  # Higher resolution
        ai_voice_resolution_long_run=0.90,  # AI improves significantly
        commingling_eligible=0.20,  # 20% of trips comminglable
        commingling_efficiency=0.50,  # → 10% effective gain
        fleet_reduction=0.10,
        tnc_overflow_factor=0.70,  # Lower = more optimistic (less TNC costs)
    ),
}

# =============================================================================
# CONSOLIDATED DEFAULTS DICT
# =============================================================================

DEFAULTS: Dict[str, Any] = {
    # Costs
    "cost_per_vehicle_hour": COST_PER_VEHICLE_HOUR,
    "agent_hourly_salary": AGENT_HOURLY_SALARY,
    "calls_per_agent_per_hour": CALLS_PER_AGENT_PER_HOUR,
    "cost_per_call": COST_PER_CALL,  # Derived: $40/hr ÷ 10 calls/hr = $4/call
    "ai_voice_cost_per_call": AI_VOICE_COST_PER_CALL,
    "tnc_cost_per_trip": TNC_COST_PER_TRIP,
    # Performance
    "current_productivity": DEFAULT_PRODUCTIVITY,
    "current_otp_percent": DEFAULT_OTP_PERCENT,
    "current_no_show_rate": DEFAULT_NO_SHOW_RATE,
    "current_app_adoption": 0.0,
    "average_wait_time_minutes": DEFAULT_WAIT_TIME_MINUTES,
    # Improvements
    "productivity_improvement_percent": PRODUCTIVITY_IMPROVEMENT_PERCENT,
    # Commingling
    "commingling_eligible_percent": COMMINGLING_ELIGIBLE_PERCENT,
    "commingling_efficiency": COMMINGLING_EFFICIENCY,
    # App
    "app_adoption_year1": APP_ADOPTION_YEAR1,
    "app_adoption_long_run": APP_ADOPTION_LONG_RUN,
    "call_reduction_rate": CALL_REDUCTION_RATE,
    # AI Voice
    "ai_voice_eligible_percent": AI_VOICE_ELIGIBLE_PERCENT,
    "ai_voice_resolution_year1": AI_VOICE_RESOLUTION_YEAR1,
    "ai_voice_resolution_long_run": AI_VOICE_RESOLUTION_LONG_RUN,
    "charge_failed_ai_calls": CHARGE_FAILED_AI_CALLS,
    # Open Fleet / TNC
    "fleet_reduction_percent": FLEET_REDUCTION_PERCENT,
    "tnc_overflow_factor": TNC_OVERFLOW_FACTOR,
    # Call volume
    "impactable_call_percent": IMPACTABLE_CALL_PERCENT,
    # Call estimation
    "subscription_trip_percent": SUBSCRIPTION_TRIP_PERCENT,
    "subscription_rebooking_frequency": SUBSCRIPTION_REBOOKING_FREQUENCY,
    "booking_events_per_call": BOOKING_EVENTS_PER_CALL,
    "cancellation_rate": CANCELLATION_RATE,
    "calls_per_cancellation": CALLS_PER_CANCELLATION,
    "trips_per_status_call": TRIPS_PER_STATUS_CALL,
    # Rider experience
    "value_of_rider_time_per_hour": VALUE_OF_RIDER_TIME_PER_HOUR,
    "missed_appointment_cost": MISSED_APPOINTMENT_COST,
    "medical_trip_percent": MEDICAL_TRIP_PERCENT,
    # Time
    "operating_days_per_year": DAYS_PER_YEAR,
}

