"""
Data models for the ROI Calculator.

Defines input and output structures as dataclasses.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from enum import Enum


class ServiceType(Enum):
    """Types of transit services."""

    PARATRANSIT = "paratransit"
    MICROTRANSIT = "microtransit"


class Period(Enum):
    """Time periods for input normalization."""

    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    ANNUAL = "annual"


@dataclass
class AgencyProfile:
    """Core agency operational data."""

    ridership: float = 0.0  # Number of trips
    ridership_period: Period = Period.ANNUAL
    vehicle_hours: float = 0.0  # Total vehicle service hours
    vehicle_hours_period: Period = Period.ANNUAL
    service_types: List[ServiceType] = field(
        default_factory=lambda: [ServiceType.PARATRANSIT]
    )
    operating_days_per_year: int = 365

    # Optional: if productivity known, use it directly
    known_productivity: Optional[float] = None  # trips per vehicle hour


@dataclass
class CostDrivers:
    """Cost parameters for the agency."""

    cost_per_vehicle_hour: float = 75.00
    cost_per_call: float = 6.00


@dataclass
class CallCenterData:
    """Call center volume data."""

    call_center_volume: Optional[float] = None  # If None, will be estimated
    call_center_volume_period: Period = Period.ANNUAL

    # Optional breakdown for more accurate AI Voice estimates
    booking_calls_percent: Optional[float] = None
    cancellation_calls_percent: Optional[float] = None
    status_calls_percent: Optional[float] = None

    # Baseline self-serve rates (already done via app before Spare)
    baseline_self_serve_booking: float = 0.0    # e.g., 0.04 = 4% of bookings via app
    baseline_self_serve_cancellation: float = 0.0  # e.g., 0.19 = 19% of cancellations via app
    baseline_self_serve_status: float = 0.0     # e.g., 0.0 = 0% of status checks via app


@dataclass
class CurrentPerformance:
    """Current operational performance metrics."""

    current_otp_percent: float = 85.0
    current_productivity: Optional[float] = None  # trips/VH - calculated if not provided
    current_app_adoption: float = 0.0
    current_no_show_rate: float = 10.0
    average_wait_time_minutes: float = 15.0


@dataclass
class SpareAssumptions:
    """Expected improvements from Spare implementation."""

    # Use scenario preset or individual values
    scenario: Optional[str] = "midpoint"  # conservative, midpoint, optimistic

    # Individual overrides (used if scenario is None)
    productivity_improvement_percent: Optional[float] = None
    app_adoption_year1: Optional[float] = None
    app_adoption_long_run: Optional[float] = None
    ai_voice_eligible_percent: Optional[float] = None  # % of calls forwarded to AI
    ai_voice_resolution_year1: Optional[float] = None  # % of AI calls resolved
    ai_voice_resolution_long_run: Optional[float] = None
    ai_voice_cost_per_call: float = 0.75
    charge_failed_ai_calls: bool = True  # Charge AI cost for escalated calls
    # Commingling - trip-based model
    commingling_eligible_percent: Optional[float] = None  # % of trips that could share vehicles
    commingling_efficiency: Optional[float] = None  # % of eligible trips resulting in savings
    commingling_productivity_override: Optional[float] = None  # Direct override (advanced)
    fleet_reduction_percent: Optional[float] = None
    tnc_overflow_factor: Optional[float] = None
    tnc_cost_per_trip: float = 25.00
    call_reduction_rate: float = 0.75


@dataclass
class RiderExperience:
    """Parameters for rider experience value calculations."""

    value_of_rider_time_per_hour: float = 15.00
    missed_appointment_cost: float = 75.00
    medical_trip_percent: float = 40.0
    expected_wait_time_reduction_minutes: float = 5.0
    expected_otp_improvement_percent: float = 10.0
    expected_no_show_reduction_percent: float = 3.0


@dataclass
class ClientProfile:
    """
    Complete client profile for ROI calculation.

    This mirrors the YAML template structure.
    """

    # Metadata
    name: str = "Unnamed Agency"
    contact: str = ""
    analysis_date: str = ""
    prepared_by: str = ""
    notes: str = ""

    # Core data
    agency_profile: AgencyProfile = field(default_factory=AgencyProfile)
    cost_drivers: CostDrivers = field(default_factory=CostDrivers)
    call_center: CallCenterData = field(default_factory=CallCenterData)
    current_performance: CurrentPerformance = field(default_factory=CurrentPerformance)
    spare_assumptions: SpareAssumptions = field(default_factory=SpareAssumptions)
    rider_experience: RiderExperience = field(default_factory=RiderExperience)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ClientProfile":
        """Create a ClientProfile from a dictionary (e.g., parsed YAML)."""
        profile = cls()

        # Metadata
        if "client" in data:
            client = data["client"]
            profile.name = client.get("name", profile.name)
            profile.contact = client.get("contact", profile.contact)
            profile.analysis_date = client.get("analysis_date", profile.analysis_date)
            profile.prepared_by = client.get("prepared_by", profile.prepared_by)
            profile.notes = client.get("notes", profile.notes)

        # Agency profile
        if "agency_profile" in data:
            ap = data["agency_profile"]
            profile.agency_profile = AgencyProfile(
                ridership=ap.get("ridership", 0),
                ridership_period=Period(ap.get("ridership_period", "annual")),
                vehicle_hours=ap.get("vehicle_hours", 0),
                vehicle_hours_period=Period(ap.get("vehicle_hours_period", "annual")),
                service_types=[
                    ServiceType(s) for s in ap.get("service_types", ["paratransit"])
                ],
                operating_days_per_year=ap.get("operating_days_per_year", 365),
                known_productivity=ap.get("known_productivity"),
            )

        # Cost drivers
        if "cost_drivers" in data:
            cd = data["cost_drivers"]
            profile.cost_drivers = CostDrivers(
                cost_per_vehicle_hour=cd.get("cost_per_vehicle_hour", 75.00),
                cost_per_call=cd.get("cost_per_call", 6.00),
            )

        # Call center
        if "call_center" in data:
            cc = data["call_center"]
            profile.call_center = CallCenterData(
                call_center_volume=cc.get("call_center_volume"),
                call_center_volume_period=Period(
                    cc.get("call_center_volume_period", "annual")
                ),
                baseline_self_serve_booking=cc.get("baseline_self_serve_booking", 0.0),
                baseline_self_serve_cancellation=cc.get("baseline_self_serve_cancellation", 0.0),
                baseline_self_serve_status=cc.get("baseline_self_serve_status", 0.0),
            )

        # Current performance
        if "current_performance" in data:
            cp = data["current_performance"]
            profile.current_performance = CurrentPerformance(
                current_otp_percent=cp.get("current_otp_percent", 85.0),
                current_productivity=cp.get("current_productivity"),
                current_app_adoption=cp.get("current_app_adoption", 0.0),
                current_no_show_rate=cp.get("current_no_show_rate", 10.0),
                average_wait_time_minutes=cp.get("average_wait_time_minutes", 15.0),
            )

        # Spare assumptions
        if "spare_assumptions" in data:
            sa = data["spare_assumptions"]
            profile.spare_assumptions = SpareAssumptions(
                scenario=sa.get("scenario", "midpoint"),
                productivity_improvement_percent=sa.get(
                    "productivity_improvement_percent"
                ),
                app_adoption_year1=sa.get("app_adoption_year1"),
                app_adoption_long_run=sa.get("app_adoption_long_run"),
                ai_voice_eligible_percent=sa.get("ai_voice_eligible_percent"),
                ai_voice_resolution_year1=sa.get("ai_voice_resolution_year1"),
                ai_voice_resolution_long_run=sa.get("ai_voice_resolution_long_run"),
                ai_voice_cost_per_call=sa.get("ai_voice_cost_per_call", 0.75),
                charge_failed_ai_calls=sa.get("charge_failed_ai_calls", True),
                commingling_eligible_percent=sa.get("commingling_eligible_percent"),
                commingling_efficiency=sa.get("commingling_efficiency"),
                commingling_productivity_override=sa.get("commingling_productivity_override"),
                fleet_reduction_percent=sa.get("fleet_reduction_percent"),
                tnc_overflow_factor=sa.get("tnc_overflow_factor"),
                tnc_cost_per_trip=sa.get("tnc_cost_per_trip", 25.00),
                call_reduction_rate=sa.get("call_reduction_rate", 0.75),
            )

        # Rider experience
        if "rider_experience" in data:
            re = data["rider_experience"]
            profile.rider_experience = RiderExperience(
                value_of_rider_time_per_hour=re.get("value_of_rider_time_per_hour", 15.0),
                missed_appointment_cost=re.get("missed_appointment_cost", 75.0),
                medical_trip_percent=re.get("medical_trip_percent", 40.0),
            )

        return profile


@dataclass
class LeverSavings:
    """Savings result for a single value lever."""

    name: str
    year1: float
    long_run: float  # Long run / steady state (typically Year 3+)
    breakdown: Dict[str, Any] = field(default_factory=dict)
    applicable: bool = True  # False if lever doesn't apply (e.g., no commingling)

    @property
    def year1_rounded(self) -> float:
        """Year 1 savings rounded to nearest $100K."""
        return round(self.year1 / 100000) * 100000

    @property
    def long_run_rounded(self) -> float:
        """Long run savings rounded to nearest $100K."""
        return round(self.long_run / 100000) * 100000


@dataclass
class SavingsResult:
    """Complete savings result across all levers."""

    optimization: LeverSavings
    self_serve: LeverSavings
    ai_voice: LeverSavings
    commingling: LeverSavings
    open_fleet: LeverSavings

    @property
    def total_year1(self) -> float:
        """Total Year 1 savings."""
        return sum(
            [
                self.optimization.year1 if self.optimization.applicable else 0,
                self.self_serve.year1 if self.self_serve.applicable else 0,
                self.ai_voice.year1 if self.ai_voice.applicable else 0,
                self.commingling.year1 if self.commingling.applicable else 0,
                self.open_fleet.year1 if self.open_fleet.applicable else 0,
            ]
        )

    @property
    def total_long_run(self) -> float:
        """Total Long Run savings."""
        return sum(
            [
                self.optimization.long_run if self.optimization.applicable else 0,
                self.self_serve.long_run if self.self_serve.applicable else 0,
                self.ai_voice.long_run if self.ai_voice.applicable else 0,
                self.commingling.long_run if self.commingling.applicable else 0,
                self.open_fleet.long_run if self.open_fleet.applicable else 0,
            ]
        )

    @property
    def total_year1_rounded(self) -> float:
        """Total Year 1 rounded to nearest $100K."""
        return round(self.total_year1 / 100000) * 100000

    @property
    def total_long_run_rounded(self) -> float:
        """Total Long Run rounded to nearest $100K."""
        return round(self.total_long_run / 100000) * 100000

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for display/export."""
        return {
            "optimization": {
                "year1": self.optimization.year1_rounded,
                "long_run": self.optimization.long_run_rounded,
                "applicable": self.optimization.applicable,
            },
            "self_serve": {
                "year1": self.self_serve.year1_rounded,
                "long_run": self.self_serve.long_run_rounded,
                "applicable": self.self_serve.applicable,
            },
            "ai_voice": {
                "year1": self.ai_voice.year1_rounded,
                "long_run": self.ai_voice.long_run_rounded,
                "applicable": self.ai_voice.applicable,
            },
            "commingling": {
                "year1": self.commingling.year1_rounded,
                "long_run": self.commingling.long_run_rounded,
                "applicable": self.commingling.applicable,
            },
            "open_fleet": {
                "year1": self.open_fleet.year1_rounded,
                "long_run": self.open_fleet.long_run_rounded,
                "applicable": self.open_fleet.applicable,
            },
            "total": {
                "year1": self.total_year1_rounded,
                "long_run": self.total_long_run_rounded,
            },
        }


# Alias for backwards compatibility
TotalSavings = SavingsResult

