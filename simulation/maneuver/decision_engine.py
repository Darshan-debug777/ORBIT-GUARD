"""
--------------------------------------------------------------------
MANEUVER DECISION ENGINE (SIMPLIFIED PROTOTYPE)
--------------------------------------------------------------------
WHAT:
    The single entry point for maneuver analysis. Given a target
    trajectory and a threat trajectory it:

        1. computes the baseline closest approach with the EXISTING
           calculate_closest_approach()
        2. classifies it with the EXISTING classify_risk()
        3. generates candidate burns
        4. evaluates every candidate
        5. ranks them and recommends the best one, with a reason

WHY:
    Same design intent as run_simulation(): one call, one clean
    JSON-serializable dict out, so the demo (and later a backend/API)
    does not need to know anything about the internals.

LABEL:
    Simplified prototype model, for demonstration only. This is NOT
    operational spacecraft guidance and must not be used to plan a
    real collision-avoidance maneuver.
--------------------------------------------------------------------
"""

from typing import Any, Dict, List, Optional

from ..closest_approach import calculate_closest_approach
from ..risk import classify_risk, RiskThresholds, DEFAULT_THRESHOLDS
from .candidate_generator import generate_candidates
from .evaluator import evaluate_maneuver
from .models import ManeuverCandidate

PROTOTYPE_DISCLAIMER = (
    "SIMPLIFIED PROTOTYPE MODEL. Maneuver effects are computed with the "
    "linearised Clohessy-Wiltshire relative-motion equations, not a full "
    "force-model re-propagation, and risk is a distance-bucket "
    "classification rather than a covariance-based probability of "
    "collision. This is a demonstration of the decision workflow only - "
    "it is NOT operational spacecraft guidance."
)


def run_maneuver_analysis(target_trajectory: List[Dict[str, Any]],
                          threat_trajectory: List[Dict[str, Any]],
                          target_name: str = "TARGET",
                          threat_name: str = "THREAT",
                          candidates: Optional[List[ManeuverCandidate]] = None,
                          thresholds: RiskThresholds = DEFAULT_THRESHOLDS) -> Dict[str, Any]:
    """
    Input:
        target_trajectory / threat_trajectory: standard OrbitGuard
            trajectory dict lists, sharing the same timestamps.
        target_name / threat_name: display names.
        candidates: optional explicit candidate list; defaults to
            generate_candidates() (4 directions x 1/2/5 m/s).
        thresholds: RiskThresholds passed through to classify_risk().

    Output: JSON-serializable dict:
        {
            "baseline": {...},
            "evaluations": [ ...one dict per candidate, ranked... ],
            "recommendation": {...},
            "disclaimer": "..."
        }
    """
    baseline_approach = calculate_closest_approach(
        target_trajectory, threat_trajectory,
        name_a=target_name, name_b=threat_name,
    )
    baseline_distance = baseline_approach["closest_approach_km"]
    baseline_risk = classify_risk(baseline_distance, thresholds)

    if candidates is None:
        candidates = generate_candidates()

    evaluations = [
        evaluate_maneuver(
            candidate=candidate,
            target_trajectory=target_trajectory,
            threat_trajectory=threat_trajectory,
            baseline_distance_km=baseline_distance,
            target_name=target_name,
            threat_name=threat_name,
            thresholds=thresholds,
        )
        for candidate in candidates
    ]

    # Rank best-first. Ties broken by cheaper delta-v, then by id so
    # the ordering is fully deterministic.
    ranked = sorted(
        evaluations,
        key=lambda e: (-e.score, e.candidate.delta_v_mps, e.candidate.maneuver_id),
    )

    helpful = [e for e in ranked if e.improvement_km > 0]
    best = helpful[0] if helpful else None

    if best is None:
        recommendation = {
            "action": "NO_MANEUVER_RECOMMENDED",
            "maneuver_id": None,
            "direction": None,
            "delta_v_mps": None,
            "closest_approach_before_km": baseline_distance,
            "closest_approach_after_km": baseline_distance,
            "risk_before": baseline_risk,
            "risk_after": baseline_risk,
            "risk_reduced": False,
            "reason": (
                "No candidate burn increased the miss distance in this "
                "prototype model, so performing any of them would spend "
                "propellant without improving the conjunction."
            ),
        }
    else:
        if best.risk_reduced:
            reason = (
                f"{best.candidate.direction.value} at {best.candidate.delta_v_mps:.1f} m/s "
                f"gives the best clearance-per-propellant trade in this prototype: it "
                f"increases the miss distance from {baseline_distance:.3f} km to "
                f"{best.new_distance_km:.3f} km (+{best.improvement_percent:.2f}%) and "
                f"moves the prototype risk band from {best.baseline_risk} to {best.new_risk}."
            )
        else:
            reason = (
                f"{best.candidate.direction.value} at {best.candidate.delta_v_mps:.1f} m/s "
                f"gives the largest miss-distance gain available "
                f"({baseline_distance:.3f} km -> {best.new_distance_km:.3f} km, "
                f"+{best.improvement_percent:.2f}%), but the conjunction stays in the "
                f"{best.new_risk} band, so it reduces exposure without clearing it."
            )

        recommendation = {
            "action": "EXECUTE_MANEUVER",
            "maneuver_id": best.candidate.maneuver_id,
            "direction": best.candidate.direction.value,
            "delta_v_mps": best.candidate.delta_v_mps,
            "closest_approach_before_km": baseline_distance,
            "closest_approach_after_km": best.new_distance_km,
            "risk_before": best.baseline_risk,
            "risk_after": best.new_risk,
            "risk_reduced": best.risk_reduced,
            "reason": reason,
        }

    return {
        "baseline": {
            "target": target_name,
            "threat": threat_name,
            "closest_approach_km": baseline_distance,
            "time_to_closest_approach_seconds":
                baseline_approach["time_to_closest_approach_seconds"],
            "timestamp": baseline_approach["timestamp"],
            "samples_compared": baseline_approach["samples_compared"],
            "risk": baseline_risk,
        },
        "candidates_evaluated": len(evaluations),
        "evaluations": [e.to_dict() for e in ranked],
        "recommendation": recommendation,
        "disclaimer": PROTOTYPE_DISCLAIMER,
    }
