"""
OrbitGuard - Orbital Simulation / Prediction Engine

Public API surface for K.V. (maneuver/decision analysis) and Rohit
(backend/API integration). Typical usage:

    from simulation import (
        CelesTrakProvider, MockProvider,
        SpaceObject, run_simulation,
    )

    provider = MockProvider()  # or CelesTrakProvider()
    target = SpaceObject.from_gp_data(provider.get_object(25544))
    others = [SpaceObject.from_gp_data(g) for g in provider.get_objects([90001, 90002])]

    result = run_simulation(target, others, duration_seconds=3600, step_seconds=10)
"""

from .providers import OrbitalDataProvider, GPData, CelesTrakProvider, CelesTrakError, MockProvider
from .space_object import SpaceObject, SpaceObjectError
from .propagator import propagate_object, PropagationError
from .trajectory import generate_trajectory, TrajectoryError
from .closest_approach import calculate_closest_approach, ClosestApproachError
from .risk import classify_risk, RiskThresholds, DEFAULT_THRESHOLDS
from .simulation import run_simulation

__all__ = [
    "OrbitalDataProvider", "GPData", "CelesTrakProvider", "CelesTrakError", "MockProvider",
    "SpaceObject", "SpaceObjectError",
    "propagate_object", "PropagationError",
    "generate_trajectory", "TrajectoryError",
    "calculate_closest_approach", "ClosestApproachError",
    "classify_risk", "RiskThresholds", "DEFAULT_THRESHOLDS",
    "run_simulation",
]
