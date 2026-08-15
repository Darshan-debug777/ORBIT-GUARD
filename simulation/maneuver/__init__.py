"""
--------------------------------------------------------------------
ORBITGUARD - MANEUVER / DECISION ANALYSIS (SIMPLIFIED PROTOTYPE)
--------------------------------------------------------------------
SCOPE LABEL (read this first):
    Everything in this sub-package is a SIMPLIFIED PROTOTYPE MODEL
    for demonstration and teaching purposes only. It is NOT
    operational spacecraft guidance, NOT flight software, and must
    never be used to plan a real collision-avoidance maneuver.

WHAT THIS PACKAGE DOES:
    Given a target trajectory and a threat trajectory (the same
    trajectory dicts produced by simulation/trajectory.py), it:

        1. generate_candidates()   - enumerates candidate burns
        2. simulate_maneuver()     - offsets the target trajectory
                                     using the linearised
                                     Clohessy-Wiltshire relative
                                     motion equations
        3. evaluate_maneuver()     - re-runs the EXISTING
                                     calculate_closest_approach()
                                     and classify_risk() on the
                                     maneuvered trajectory
        4. run_maneuver_analysis() - ranks every candidate and
                                     recommends the best one

    The closest-approach numbers are never invented: they always come
    from simulation/closest_approach.py, and the risk labels always
    come from simulation/risk.py.
--------------------------------------------------------------------
"""

from .models import (
    ManeuverDirection,
    ManeuverCandidate,
    ManeuverEvaluation,
    DEFAULT_DIRECTIONS,
    DEFAULT_DELTA_V_MPS,
)
from .candidate_generator import generate_candidates
from .simulator import simulate_maneuver, DV_EFFECT_SCALE
from .evaluator import evaluate_maneuver
from .decision_engine import run_maneuver_analysis

__all__ = [
    "ManeuverDirection",
    "ManeuverCandidate",
    "ManeuverEvaluation",
    "DEFAULT_DIRECTIONS",
    "DEFAULT_DELTA_V_MPS",
    "generate_candidates",
    "simulate_maneuver",
    "DV_EFFECT_SCALE",
    "evaluate_maneuver",
    "run_maneuver_analysis",
]
