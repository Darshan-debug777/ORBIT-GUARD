"""
--------------------------------------------------------------------
CANDIDATE MANEUVER GENERATOR (SIMPLIFIED PROTOTYPE)
--------------------------------------------------------------------
WHAT:
    Enumerates the set of candidate burns to be evaluated: every
    requested direction crossed with every requested delta-v.

WHY:
    A real conjunction-avoidance study searches a space of possible
    burns and picks the cheapest one that clears the threat. This is
    the prototype version of that search space: 4 directions x 3
    delta-v magnitudes = 12 candidates, all deterministic and all
    generated in a fixed, repeatable order.

INPUT:  optional directions, delta-v list, burn time
OUTPUT: list[ManeuverCandidate]

LABEL:  Simplified prototype model. NOT operational spacecraft guidance.
--------------------------------------------------------------------
"""

from typing import Iterable, List, Optional

from .models import (
    ManeuverCandidate,
    ManeuverDirection,
    DEFAULT_DIRECTIONS,
    DEFAULT_DELTA_V_MPS,
)


def generate_candidates(directions: Optional[Iterable[ManeuverDirection]] = None,
                        delta_vs_mps: Optional[Iterable[float]] = None,
                        burn_time_seconds: int = 0) -> List[ManeuverCandidate]:
    """
    Input:
        directions:        iterable of ManeuverDirection
                           (default: PROGRADE, RETROGRADE,
                            RADIAL_IN, RADIAL_OUT)
        delta_vs_mps:      iterable of burn magnitudes in m/s
                           (default: 1.0, 2.0, 5.0)
        burn_time_seconds: seconds_from_start at which the burn is
                           applied (default: 0, i.e. immediately at
                           the start of the simulated window)

    Output:
        list[ManeuverCandidate], ordered direction-major then
        delta-v ascending, with ids MNV-01, MNV-02, ...

    Raises:
        ValueError if a non-positive delta-v is requested or the
        burn time is negative.
    """
    directions = tuple(directions) if directions is not None else DEFAULT_DIRECTIONS
    delta_vs_mps = tuple(delta_vs_mps) if delta_vs_mps is not None else DEFAULT_DELTA_V_MPS

    if burn_time_seconds < 0:
        raise ValueError("burn_time_seconds cannot be negative.")
    if not directions:
        raise ValueError("At least one maneuver direction is required.")
    if not delta_vs_mps:
        raise ValueError("At least one delta-v magnitude is required.")
    for dv in delta_vs_mps:
        if dv <= 0:
            raise ValueError(f"delta-v must be positive, got {dv} m/s.")

    candidates: List[ManeuverCandidate] = []
    index = 1
    for direction in directions:
        for delta_v in delta_vs_mps:
            candidates.append(ManeuverCandidate(
                maneuver_id=f"MNV-{index:02d}",
                direction=direction,
                delta_v_mps=float(delta_v),
                burn_time_seconds=burn_time_seconds,
            ))
            index += 1

    return candidates
