"""
--------------------------------------------------------------------
MANEUVER EVALUATOR (SIMPLIFIED PROTOTYPE)
--------------------------------------------------------------------
WHAT:
    Scores one candidate burn. It simulates the burn, then re-runs
    the EXISTING closest-approach and risk code on the maneuvered
    trajectory and compares against the baseline.

WHY THIS MATTERS:
    The "after" numbers are not estimated or invented anywhere in
    this file. They come from:

        simulation.closest_approach.calculate_closest_approach()
        simulation.risk.classify_risk()

    exactly the same two functions the normal simulation pipeline
    uses. The evaluator only compares them.

SCORING (configurable, no magic numbers scattered around):
    score = improvement_km
            - DELTA_V_COST_PER_MPS * delta_v_mps
            + risk bucket bonus

    Rationale: more clearance is good, propellant is expensive, and
    actually crossing a risk-band boundary is worth more than the
    same clearance gained without crossing one. A maneuver that makes
    the conjunction WORSE scores negative and will never be
    recommended.

LABEL:  Simplified prototype model. NOT operational spacecraft guidance.
--------------------------------------------------------------------
"""

from typing import Any, Dict, List

from ..closest_approach import calculate_closest_approach
from ..risk import classify_risk, RiskThresholds, DEFAULT_THRESHOLDS
from .models import ManeuverCandidate, ManeuverEvaluation
from .simulator import simulate_maneuver

# Cost of propellant expressed in "kilometres of clearance per m/s".
DELTA_V_COST_PER_MPS = 0.25

# Bonus applied when the maneuver lands the conjunction in a safer
# risk band than it started in.
RISK_BAND_BONUS = {
    "SAFE": 5.0,
    "WARNING": 2.0,
    "HIGH": 0.0,
}

# Severity order used to decide whether risk actually went DOWN.
RISK_SEVERITY = {"SAFE": 0, "WARNING": 1, "HIGH": 2}


def evaluate_maneuver(candidate: ManeuverCandidate,
                      target_trajectory: List[Dict[str, Any]],
                      threat_trajectory: List[Dict[str, Any]],
                      baseline_distance_km: float,
                      target_name: str = "TARGET",
                      threat_name: str = "THREAT",
                      thresholds: RiskThresholds = DEFAULT_THRESHOLDS) -> ManeuverEvaluation:
    """
    Input:
        candidate:             the burn to evaluate
        target_trajectory:     the UN-maneuvered target trajectory
        threat_trajectory:     the threat's trajectory
        baseline_distance_km:  the no-maneuver closest approach, as
                               already computed by
                               calculate_closest_approach()
        thresholds:            RiskThresholds for classify_risk()

    Output:
        ManeuverEvaluation

    Raises:
        ValueError if the baseline distance is not positive (a zero
        baseline would make the percentage improvement undefined).
    """
    if baseline_distance_km <= 0:
        raise ValueError(
            "baseline_distance_km must be positive to evaluate a maneuver "
            "(percentage improvement would be undefined)."
        )

    maneuvered_trajectory = simulate_maneuver(target_trajectory, candidate)

    approach = calculate_closest_approach(
        maneuvered_trajectory, threat_trajectory,
        name_a=target_name, name_b=threat_name,
    )

    new_distance_km = approach["closest_approach_km"]

    baseline_risk = classify_risk(baseline_distance_km, thresholds)
    new_risk = classify_risk(new_distance_km, thresholds)

    improvement_km = new_distance_km - baseline_distance_km
    improvement_percent = (improvement_km / baseline_distance_km) * 100.0

    risk_reduced = RISK_SEVERITY[new_risk] < RISK_SEVERITY[baseline_risk]

    bonus = RISK_BAND_BONUS[new_risk] if risk_reduced else 0.0
    score = improvement_km - (DELTA_V_COST_PER_MPS * candidate.delta_v_mps) + bonus

    return ManeuverEvaluation(
        candidate=candidate,
        baseline_distance_km=round(baseline_distance_km, 3),
        new_distance_km=round(new_distance_km, 3),
        improvement_km=round(improvement_km, 3),
        improvement_percent=round(improvement_percent, 2),
        baseline_risk=baseline_risk,
        new_risk=new_risk,
        risk_reduced=risk_reduced,
        score=round(score, 3),
        new_time_to_closest_approach_seconds=approach["time_to_closest_approach_seconds"],
    )
