"""
Main ROI Calculator orchestrator.

This is the primary interface for running ROI calculations.
It coordinates all the individual value lever calculators.
"""

import yaml
from pathlib import Path
from typing import Dict, Any, Optional, Union

from .models import (
    ClientProfile,
    AgencyProfile,
    CostDrivers,
    CallCenterData,
    CurrentPerformance,
    SpareAssumptions,
    RiderExperience,
    SavingsResult,
    LeverSavings,
    ServiceType,
    Period,
)
from .config import DEFAULTS, SCENARIOS
from .utils import (
    normalize_to_annual,
    calculate_productivity,
    format_summary_table,
    format_currency,
)
from .estimators import estimate_call_volume
from .calculators import (
    calculate_optimization_savings,
    calculate_self_serve_savings,
    calculate_ai_voice_savings,
    calculate_commingling_savings,
    calculate_open_fleet_savings,
)
from .calculators.self_serve import get_remaining_call_volume


class ROICalculator:
    """
    Main ROI Calculator class.

    Coordinates all value lever calculations and produces aggregated results.

    Usage:
        # From YAML file
        calc = ROICalculator.from_yaml("templates/agency_name.yaml")
        results = calc.calculate()

        # From dict
        calc = ROICalculator.from_dict({
            "agency_profile": {"ridership": 150000, "vehicle_hours": 85000},
            "call_center": {"call_center_volume": 200000},
        })
        results = calc.calculate()

        # Quick calculation
        results = ROICalculator.quick_calculate(
            ridership=150000,
            vehicle_hours=85000,
            call_volume=200000,
        )
    """

    def __init__(self, profile: ClientProfile):
        """
        Initialize calculator with a client profile.

        Args:
            profile: Complete ClientProfile with all inputs
        """
        self.profile = profile
        self._normalized_inputs: Optional[Dict[str, Any]] = None
        self._results: Optional[SavingsResult] = None

    @classmethod
    def from_yaml(cls, path: Union[str, Path]) -> "ROICalculator":
        """Load client profile from YAML file."""
        path = Path(path)
        with open(path, "r") as f:
            data = yaml.safe_load(f)
        profile = ClientProfile.from_dict(data)
        return cls(profile)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ROICalculator":
        """Create calculator from dictionary."""
        profile = ClientProfile.from_dict(data)
        return cls(profile)

    @classmethod
    def quick_calculate(
        cls,
        ridership: float,
        vehicle_hours: Optional[float] = None,
        call_volume: Optional[float] = None,
        productivity: Optional[float] = None,
        cost_per_vh: float = DEFAULTS["cost_per_vehicle_hour"],
        cost_per_call: float = DEFAULTS["cost_per_call"],
        service_types: list = None,
        scenario: str = "midpoint",
    ) -> SavingsResult:
        """
        Quick calculation with minimal inputs.

        Args:
            ridership: Annual trips
            vehicle_hours: Annual vehicle hours (optional if productivity known)
            call_volume: Annual call center volume (optional, will estimate if not provided)
            productivity: Current trips/VH (optional if vehicle_hours known)
            cost_per_vh: Cost per vehicle hour
            cost_per_call: Cost per call
            service_types: List of service types (default: ["paratransit"])
            scenario: Scenario preset

        Returns:
            SavingsResult with all lever calculations
        """
        if service_types is None:
            service_types = ["paratransit"]

        data = {
            "agency_profile": {
                "ridership": ridership,
                "ridership_period": "annual",
                "vehicle_hours": vehicle_hours or 0,
                "vehicle_hours_period": "annual",
                "service_types": service_types,
                "known_productivity": productivity,
            },
            "cost_drivers": {
                "cost_per_vehicle_hour": cost_per_vh,
                "cost_per_call": cost_per_call,
            },
            "call_center": {
                "call_center_volume": call_volume,
                "call_center_volume_period": "annual",
            },
            "current_performance": {
                "current_productivity": productivity,
            },
            "spare_assumptions": {
                "scenario": scenario,
            },
        }

        calc = cls.from_dict(data)
        return calc.calculate()

    def _normalize_inputs(self) -> Dict[str, Any]:
        """Normalize all inputs to annual figures and resolve defaults."""
        if self._normalized_inputs is not None:
            return self._normalized_inputs

        ap = self.profile.agency_profile
        cd = self.profile.cost_drivers
        cc = self.profile.call_center
        cp = self.profile.current_performance
        sa = self.profile.spare_assumptions

        # Normalize ridership to annual
        annual_ridership = normalize_to_annual(
            ap.ridership,
            ap.ridership_period,
            ap.operating_days_per_year,
        )

        # Normalize vehicle hours to annual
        annual_vehicle_hours = normalize_to_annual(
            ap.vehicle_hours,
            ap.vehicle_hours_period,
            ap.operating_days_per_year,
        )

        # Calculate or use provided productivity
        if ap.known_productivity is not None:
            productivity = ap.known_productivity
            if annual_vehicle_hours == 0:
                annual_vehicle_hours = annual_ridership / productivity
        elif cp.current_productivity is not None:
            productivity = cp.current_productivity
            if annual_vehicle_hours == 0:
                annual_vehicle_hours = annual_ridership / productivity
        elif annual_vehicle_hours > 0:
            productivity = calculate_productivity(annual_ridership, annual_vehicle_hours)
        else:
            productivity = DEFAULTS["current_productivity"]
            annual_vehicle_hours = annual_ridership / productivity

        # Baseline self-serve rates
        baseline_self_serve_booking = cc.baseline_self_serve_booking
        baseline_self_serve_cancellation = cc.baseline_self_serve_cancellation
        baseline_self_serve_status = cc.baseline_self_serve_status

        # Normalize or estimate call volume
        if cc.call_center_volume is not None:
            annual_call_volume = normalize_to_annual(
                cc.call_center_volume,
                cc.call_center_volume_period,
                ap.operating_days_per_year,
            )
        else:
            # Estimate from trip data (adjusted for baseline self-serve)
            estimate = estimate_call_volume(
                annual_ridership,
                baseline_self_serve_booking=baseline_self_serve_booking,
                baseline_self_serve_cancellation=baseline_self_serve_cancellation,
                baseline_self_serve_status=baseline_self_serve_status,
            )
            annual_call_volume = estimate.total_calls

        # Get scenario-based assumptions
        scenario = sa.scenario or "midpoint"
        preset = SCENARIOS.get(scenario, SCENARIOS["midpoint"])

        # Resolve improvement assumptions (individual overrides take precedence)
        productivity_improvement = (
            sa.productivity_improvement_percent / 100
            if sa.productivity_improvement_percent
            else preset.productivity_improvement
        )
        app_adoption_year1 = (
            sa.app_adoption_year1 / 100
            if sa.app_adoption_year1 and sa.app_adoption_year1 > 1
            else sa.app_adoption_year1
            if sa.app_adoption_year1
            else preset.app_adoption_year1
        )
        app_adoption_long_run = (
            sa.app_adoption_long_run / 100
            if sa.app_adoption_long_run and sa.app_adoption_long_run > 1
            else sa.app_adoption_long_run
            if sa.app_adoption_long_run
            else preset.app_adoption_long_run
        )
        ai_voice_eligible = (
            sa.ai_voice_eligible_percent / 100
            if sa.ai_voice_eligible_percent and sa.ai_voice_eligible_percent > 1
            else sa.ai_voice_eligible_percent
            if sa.ai_voice_eligible_percent
            else preset.ai_voice_eligible
        )
        ai_voice_resolution_year1 = (
            sa.ai_voice_resolution_year1 / 100
            if sa.ai_voice_resolution_year1 and sa.ai_voice_resolution_year1 > 1
            else sa.ai_voice_resolution_year1
            if sa.ai_voice_resolution_year1
            else preset.ai_voice_resolution_year1
        )
        ai_voice_resolution_long_run = (
            sa.ai_voice_resolution_long_run / 100
            if sa.ai_voice_resolution_long_run and sa.ai_voice_resolution_long_run > 1
            else sa.ai_voice_resolution_long_run
            if sa.ai_voice_resolution_long_run
            else preset.ai_voice_resolution_long_run
        )
        charge_failed_ai_calls = sa.charge_failed_ai_calls
        # Commingling parameters
        commingling_eligible = (
            sa.commingling_eligible_percent / 100
            if sa.commingling_eligible_percent and sa.commingling_eligible_percent > 1
            else sa.commingling_eligible_percent
            if sa.commingling_eligible_percent
            else preset.commingling_eligible
        )
        commingling_efficiency = (
            sa.commingling_efficiency / 100
            if sa.commingling_efficiency and sa.commingling_efficiency > 1
            else sa.commingling_efficiency
            if sa.commingling_efficiency
            else preset.commingling_efficiency
        )
        commingling_productivity_override = (
            sa.commingling_productivity_override / 100
            if sa.commingling_productivity_override and sa.commingling_productivity_override > 1
            else sa.commingling_productivity_override
        )
        fleet_reduction = (
            sa.fleet_reduction_percent / 100
            if sa.fleet_reduction_percent and sa.fleet_reduction_percent > 1
            else sa.fleet_reduction_percent
            if sa.fleet_reduction_percent
            else preset.fleet_reduction
        )
        tnc_overflow_factor = (
            sa.tnc_overflow_factor
            if sa.tnc_overflow_factor
            else preset.tnc_overflow_factor
        )

        self._normalized_inputs = {
            # Core metrics
            "annual_ridership": annual_ridership,
            "annual_vehicle_hours": annual_vehicle_hours,
            "annual_call_volume": annual_call_volume,
            "productivity": productivity,
            # Baseline self-serve rates
            "baseline_self_serve_booking": baseline_self_serve_booking,
            "baseline_self_serve_cancellation": baseline_self_serve_cancellation,
            "baseline_self_serve_status": baseline_self_serve_status,
            # Costs
            "cost_per_vehicle_hour": cd.cost_per_vehicle_hour,
            "cost_per_call": cd.cost_per_call,
            "ai_voice_cost_per_call": sa.ai_voice_cost_per_call,
            "tnc_cost_per_trip": sa.tnc_cost_per_trip,
            # Service types
            "service_types": ap.service_types,
            # Improvements
            "productivity_improvement": productivity_improvement,
            "app_adoption_year1": app_adoption_year1,
            "app_adoption_long_run": app_adoption_long_run,
            "call_reduction_rate": sa.call_reduction_rate,
            "impactable_call_percent": DEFAULTS["impactable_call_percent"],
            "ai_voice_eligible": ai_voice_eligible,
            "ai_voice_resolution_year1": ai_voice_resolution_year1,
            "ai_voice_resolution_long_run": ai_voice_resolution_long_run,
            "charge_failed_ai_calls": charge_failed_ai_calls,
            "commingling_eligible": commingling_eligible,
            "commingling_efficiency": commingling_efficiency,
            "commingling_productivity_override": commingling_productivity_override,
            "fleet_reduction": fleet_reduction,
            "tnc_overflow_factor": tnc_overflow_factor,
            # Scenario
            "scenario": scenario,
        }

        return self._normalized_inputs

    def calculate(self) -> SavingsResult:
        """
        Run all value lever calculations.

        Returns:
            SavingsResult with Year 1 and Long Run projections for all levers
        """
        inputs = self._normalize_inputs()

        # 1. Optimization / Dispatching
        optimization = calculate_optimization_savings(
            annual_ridership=inputs["annual_ridership"],
            current_vehicle_hours=inputs["annual_vehicle_hours"],
            current_productivity=inputs["productivity"],
            productivity_improvement_percent=inputs["productivity_improvement"],
            cost_per_vehicle_hour=inputs["cost_per_vehicle_hour"],
        )

        # 2. Self-Serve (App Adoption)
        self_serve = calculate_self_serve_savings(
            annual_call_volume=inputs["annual_call_volume"],
            app_adoption_year1=inputs["app_adoption_year1"],
            app_adoption_long_run=inputs["app_adoption_long_run"],
            call_reduction_rate=inputs["call_reduction_rate"],
            cost_per_call=inputs["cost_per_call"],
            impactable_call_percent=inputs["impactable_call_percent"],
        )

        # 3. AI Voice (applied to remaining impactable calls after app adoption)
        remaining_calls_y1 = get_remaining_call_volume(
            inputs["annual_call_volume"],
            inputs["app_adoption_year1"],
            inputs["call_reduction_rate"],
            inputs["impactable_call_percent"],
        )
        remaining_calls_lr = get_remaining_call_volume(
            inputs["annual_call_volume"],
            inputs["app_adoption_long_run"],
            inputs["call_reduction_rate"],
            inputs["impactable_call_percent"],
        )

        # Calculate AI Voice savings for Y1 (using Y1 remaining calls)
        ai_voice_y1 = calculate_ai_voice_savings(
            remaining_call_volume=remaining_calls_y1,
            ai_eligible_percent=inputs["ai_voice_eligible"],
            ai_resolution_year1=inputs["ai_voice_resolution_year1"],
            ai_resolution_long_run=inputs["ai_voice_resolution_long_run"],
            human_cost_per_call=inputs["cost_per_call"],
            ai_cost_per_call=inputs["ai_voice_cost_per_call"],
            charge_failed_ai_calls=inputs["charge_failed_ai_calls"],
        )

        # Calculate AI Voice savings for Long Run (using LR remaining calls)
        ai_voice_lr = calculate_ai_voice_savings(
            remaining_call_volume=remaining_calls_lr,
            ai_eligible_percent=inputs["ai_voice_eligible"],
            ai_resolution_year1=inputs["ai_voice_resolution_year1"],
            ai_resolution_long_run=inputs["ai_voice_resolution_long_run"],
            human_cost_per_call=inputs["cost_per_call"],
            ai_cost_per_call=inputs["ai_voice_cost_per_call"],
            charge_failed_ai_calls=inputs["charge_failed_ai_calls"],
        )

        # Combine: use Y1 calc for Y1 savings, LR calc for Long Run savings
        ai_voice = LeverSavings(
            name="AI Voice",
            year1=ai_voice_y1.year1,
            long_run=ai_voice_lr.long_run,
            applicable=True,
            breakdown={
                "year1_base": ai_voice_y1.breakdown,
                "long_run_base": ai_voice_lr.breakdown,
            },
        )

        # 4. Commingling
        commingling = calculate_commingling_savings(
            current_vehicle_hours=inputs["annual_vehicle_hours"],
            service_types=inputs["service_types"],
            commingling_eligible_percent=inputs["commingling_eligible"],
            commingling_efficiency=inputs["commingling_efficiency"],
            productivity_improvement_override=inputs["commingling_productivity_override"],
            cost_per_vehicle_hour=inputs["cost_per_vehicle_hour"],
        )

        # 5. Open Fleet / TNC
        open_fleet = calculate_open_fleet_savings(
            annual_ridership=inputs["annual_ridership"],
            annual_vehicle_hours=inputs["annual_vehicle_hours"],
            fleet_reduction_percent=inputs["fleet_reduction"],
            tnc_overflow_factor=inputs["tnc_overflow_factor"],
            tnc_cost_per_trip=inputs["tnc_cost_per_trip"],
            cost_per_vehicle_hour=inputs["cost_per_vehicle_hour"],
        )

        self._results = SavingsResult(
            optimization=optimization,
            self_serve=self_serve,
            ai_voice=ai_voice,
            commingling=commingling,
            open_fleet=open_fleet,
        )

        return self._results

    def get_summary(self) -> str:
        """Get formatted ASCII summary table."""
        if self._results is None:
            self.calculate()
        return format_summary_table(self._results.to_dict())

    def get_inputs_summary(self) -> Dict[str, Any]:
        """Get normalized inputs for display."""
        inputs = self._normalize_inputs()
        return {
            "Agency": {
                "Annual Ridership": f"{inputs['annual_ridership']:,.0f} trips",
                "Annual Vehicle Hours": f"{inputs['annual_vehicle_hours']:,.0f} VH",
                "Productivity": f"{inputs['productivity']:.2f} trips/VH",
                "Annual Call Volume": f"{inputs['annual_call_volume']:,.0f} calls",
            },
            "Costs": {
                "Cost per Vehicle Hour": format_currency(inputs["cost_per_vehicle_hour"], rounded=False),
                "Cost per Call": format_currency(inputs["cost_per_call"], rounded=False),
                "AI Voice Cost per Call": format_currency(inputs["ai_voice_cost_per_call"], rounded=False),
                "TNC Cost per Trip": format_currency(inputs["tnc_cost_per_trip"], rounded=False),
            },
            "Assumptions": {
                "Scenario": inputs["scenario"].title(),
                "Productivity Improvement": f"{inputs['productivity_improvement'] * 100:.0f}%",
                "App Adoption (Y1/LR)": f"{inputs['app_adoption_year1'] * 100:.0f}% / {inputs['app_adoption_long_run'] * 100:.0f}%",
                "AI Voice Eligible": f"{inputs['ai_voice_eligible'] * 100:.0f}%",
                "AI Voice Resolution (Y1/LR)": f"{inputs['ai_voice_resolution_year1'] * 100:.0f}% / {inputs['ai_voice_resolution_long_run'] * 100:.0f}%",
                "Commingling Eligible": f"{inputs['commingling_eligible'] * 100:.0f}%",
                "Fleet Reduction": f"{inputs['fleet_reduction'] * 100:.0f}%",
                "TNC Overflow Factor": f"{inputs['tnc_overflow_factor']:.0%}",
            },
        }

    def print_summary(self) -> None:
        """Print formatted summary to console."""
        inputs_summary = self.get_inputs_summary()

        print("=" * 61)
        print("  ROI CALCULATOR - INPUT SUMMARY")
        print("=" * 61)

        for section, values in inputs_summary.items():
            print(f"\n  {section}:")
            for key, value in values.items():
                print(f"    {key}: {value}")

        print("\n")
        print(self.get_summary())

    @property
    def results(self) -> Optional[SavingsResult]:
        """Get calculation results (runs calculate if not already done)."""
        if self._results is None:
            self.calculate()
        return self._results

