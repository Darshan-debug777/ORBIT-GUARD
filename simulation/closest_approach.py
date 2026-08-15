"""
--------------------------------------------------------------------
CLOSEST APPROACH CALCULATION
--------------------------------------------------------------------
WHAT:
    Compares two trajectories (lists of timestamped positions) and
    finds the single moment where the two objects were closest to
    each other in 3D space.

WHY:
    This is the core "will these two things collide" question.
    Closest approach distance + time is the fundamental prototype
    metric that feeds both the risk classifier (risk.py) and the
    maneuver/decision-analysis work K.V. will build on top of this.

IMPORTANT LIMITATION (explicitly required to be documented):
    This is a SAMPLED trajectory comparison - we only check distance
    at each discrete timestep (e.g. every 10 seconds), not
    continuously. The true closest point in time could theoretically
    fall between two samples. This is NOT a certified operational
    collision-probability calculation; it is a prototype proximity
    check suitable for demonstration purposes.

INPUT:
    trajectory_a, trajectory_b: lists of dicts as produced by
    generate_trajectory() (see trajectory.py). Both must use the
    same start_time/step_seconds so timestamps line up.

OUTPUT:
    {
        "object_a": "<name>",
        "object_b": "<name>",
        "closest_approach_km": <float>,
        "time_to_closest_approach_seconds": <int>,
        "timestamp": "<ISO8601 string>",
        "samples_compared": <int>,
    }
--------------------------------------------------------------------
"""

import math
from typing import List, Dict, Any


class ClosestApproachError(Exception):
    """Raised when the two trajectories have no matching timestamps
    to compare (e.g. empty trajectory, or completely misaligned
    time steps)."""
    pass


def _distance_km(pos_a, pos_b) -> float:
    """
    Straight-line (Euclidean) distance between two 3D points.

    WHAT: sqrt((xa-xb)^2 + (ya-yb)^2 + (za-zb)^2)
    WHY:  Both positions are already in the same coordinate frame
          (TEME, km - see propagator.py), so a plain Euclidean
          distance directly gives the physical separation in space.
    """
    return math.sqrt(
        (pos_a[0] - pos_b[0]) ** 2 +
        (pos_a[1] - pos_b[1]) ** 2 +
        (pos_a[2] - pos_b[2]) ** 2
    )


def calculate_closest_approach(trajectory_a: List[Dict[str, Any]],
                                trajectory_b: List[Dict[str, Any]],
                                name_a: str = "OBJECT_A",
                                name_b: str = "OBJECT_B") -> Dict[str, Any]:
    """
    Input:  two trajectories (see module docstring), plus optional
            display names for the two objects.
    Output: dict describing the single closest-approach event.
    Raises: ClosestApproachError if there are no aligned timestamps
            to compare (e.g. an empty trajectory).
    """
    # Index trajectory_b by seconds_from_start so we can quickly find
    # the matching sample for each point in trajectory_a, even if a
    # few individual samples were skipped due to propagation errors.
    b_by_time = {point["seconds_from_start"]: point for point in trajectory_b}

    best_distance = None
    best_point_a = None
    best_point_b = None
    samples_compared = 0

    for point_a in trajectory_a:
        t = point_a["seconds_from_start"]
        point_b = b_by_time.get(t)
        if point_b is None:
            continue  # no matching sample at this timestamp - skip

        distance = _distance_km(point_a["position"], point_b["position"])
        samples_compared += 1

        if best_distance is None or distance < best_distance:
            best_distance = distance
            best_point_a = point_a
            best_point_b = point_b

    if best_distance is None:
        raise ClosestApproachError(
            "No matching timestamps between the two trajectories - "
            "cannot calculate closest approach. Make sure both "
            "trajectories were generated with the same start_time "
            "and step_seconds."
        )

    return {
        "object_a": name_a,
        "object_b": name_b,
        "closest_approach_km": round(best_distance, 3),
        "time_to_closest_approach_seconds": best_point_a["seconds_from_start"],
        "timestamp": best_point_a["timestamp"],
        "samples_compared": samples_compared,
    }
