"""
--------------------------------------------------------------------
MANEUVER DATA MODELS (SIMPLIFIED PROTOTYPE)
--------------------------------------------------------------------
WHAT:
    The plain data structures shared by the whole maneuver package:
    which way we can burn, one candidate burn, and the evaluated
    result of a candidate burn.

WHY:
    Keeping these in one file means the generator, the simulator,
    the evaluator and the decision engine all agree on one vocabulary
    and there are no magic strings scattered around.

LABEL:
    Simplified prototype model. NOT operational spacecraft guidance.
--------------------------------------------------------------------
"""

from dataclasses import dataclass
from enum import Enum
from typing import Tuple


class ManeuverDirection(Enum):
    """
    Burn directions expressed in the spacecraft's local RTN /
    LVLH frame:

        PROGRADE   - along the velocity vector (speeds up)
        RETROGRADE - against the velocity vector (slows down)
        RADIAL_OUT - away from Earth's centre
        RADIAL_IN  - toward Earth's centre

    The unit vector below is (radial, along-track, cross-track).
    """
    PROGRADE = "PROGRADE"
    RETROGRADE = "RETROGRADE"
    RADIAL_OUT = "RADIAL_OUT"
    RADIAL_IN = "RADIAL_IN"

    @property
    def rtn_unit_vector(self) -> Tuple[float, float, float]:
        return {
            "PROGRADE": (0.0, 1.0, 0.0),
            "RETROGRADE": (0.0, -1.0, 0.0),
            "RADIAL_OUT": (1.0, 0.0, 0.0),
            "RADIAL_IN": (-1.0, 0.0, 0.0),
        }[self.value]


# The four directions and three delta-v magnitudes the demo evaluates.
# Kept here (not hardcoded in the demo) so they are configurable in
# exactly one place.
DEFAULT_DIRECTIONS = (
    ManeuverDirection.PROGRADE,
    ManeuverDirection.RETROGRADE,
    ManeuverDirection.RADIAL_IN,
    ManeuverDirection.RADIAL_OUT,
)

DEFAULT_DELTA_V_MPS = (1.0, 2.0, 5.0)


@dataclass(frozen=True)
class ManeuverCandidate:
    """
    One proposed burn.

    maneuver_id:        stable human-readable id, e.g. "MNV-01"
    direction:          ManeuverDirection
    delta_v_mps:        burn magnitude in metres per second
    burn_time_seconds:  seconds_from_start at which the burn happens
    """
    maneuver_id: str
    direction: ManeuverDirection
    delta_v_mps: float
    burn_time_seconds: int = 0

    @property
    def delta_v_kms(self) -> float:
        """Delta-v in km/s, which is the unit the trajectories use."""
        return self.delta_v_mps / 1000.0

    def to_dict(self) -> dict:
        return {
            "maneuver_id": self.maneuver_id,
            "direction": self.direction.value,
            "delta_v_mps": self.delta_v_mps,
            "burn_time_seconds": self.burn_time_seconds,
        }


@dataclass(frozen=True)
class ManeuverEvaluation:
    """
    The scored outcome of simulating one ManeuverCandidate.

    baseline_distance_km / new_distance_km both come from the
    EXISTING calculate_closest_approach(); baseline_risk / new_risk
    both come from the EXISTING classify_risk().

    improvement_km is positive when the maneuver INCREASES the miss
    distance (i.e. makes things safer).
    """
    candidate: ManeuverCandidate
    baseline_distance_km: float
    new_distance_km: float
    improvement_km: float
    improvement_percent: float
    baseline_risk: str
    new_risk: str
    risk_reduced: bool
    score: float
    new_time_to_closest_approach_seconds: int

    def to_dict(self) -> dict:
        data = self.candidate.to_dict()
        data.update({
            "baseline_distance_km": self.baseline_distance_km,
            "new_distance_km": self.new_distance_km,
            "improvement_km": self.improvement_km,
            "improvement_percent": self.improvement_percent,
            "baseline_risk": self.baseline_risk,
            "new_risk": self.new_risk,
            "risk_reduced": self.risk_reduced,
            "score": self.score,
            "new_time_to_closest_approach_seconds":
                self.new_time_to_closest_approach_seconds,
        })
        return data
