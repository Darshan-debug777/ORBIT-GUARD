"""
--------------------------------------------------------------------
GENERATE FUTURE TRAJECTORY
--------------------------------------------------------------------
WHAT:
    Repeatedly propagates an object's orbit at regular time steps so
    we can see where it will be over an entire future time window,
    not just at one instant.

WHY:
    A single position tells us nothing about collision risk - we
    need to compare two objects' positions across MANY moments in
    time to find out if/when they come close to each other. This
    function builds that time-series for one object; closest_approach.py
    then compares two such time-series against each other.

INPUT:
    object:           a SpaceObject (see space_object.py)
    start_time:       datetime.datetime, timezone-aware, UTC
    duration_seconds:  how far into the future to simulate
    step_seconds:      time resolution between samples

OUTPUT:
    A list of dicts, one per timestamp:
        {
            "timestamp": "<ISO8601 string>",
            "seconds_from_start": <int>,
            "position": [x, y, z],       # km, TEME frame
            "velocity": [vx, vy, vz],    # km/s, TEME frame
        }
--------------------------------------------------------------------
"""

from datetime import datetime, timedelta
from typing import List, Dict, Any

from .space_object import SpaceObject
from .propagator import propagate_object, PropagationError


class TrajectoryError(Exception):
    """Raised when a trajectory cannot be generated at all (e.g. bad
    input parameters). Individual propagation failures at specific
    timestamps are recorded per-point rather than aborting the whole
    trajectory, so a temporary decay/edge-case doesn't wipe out an
    otherwise useful trajectory."""
    pass


def generate_trajectory(space_object: SpaceObject, start_time: datetime,
                         duration_seconds: int, step_seconds: int) -> List[Dict[str, Any]]:
    """
    Input:  see module docstring above.
    Output: list of {"timestamp", "seconds_from_start", "position", "velocity"} dicts.
    Raises: TrajectoryError for invalid parameters, or if EVERY
            propagation step failed (meaning the trajectory would be
            empty and therefore useless).
    """
    if duration_seconds <= 0:
        raise TrajectoryError("duration_seconds must be positive.")
    if step_seconds <= 0:
        raise TrajectoryError("step_seconds must be positive.")
    if start_time.tzinfo is None:
        raise TrajectoryError("start_time must be timezone-aware (UTC).")

    trajectory = []
    seconds_elapsed = 0
    failures = 0
    total_steps = 0

    while seconds_elapsed <= duration_seconds:
        total_steps += 1
        current_time = start_time + timedelta(seconds=seconds_elapsed)

        try:
            position, velocity = propagate_object(space_object, current_time)
            trajectory.append({
                "timestamp": current_time.isoformat(),
                "seconds_from_start": seconds_elapsed,
                "position": list(position),
                "velocity": list(velocity),
            })
        except PropagationError:
            # Skip this single point (e.g. numerical edge case) but
            # keep going - one bad sample shouldn't kill the whole
            # trajectory. We track failures to decide below whether
            # the trajectory is unusable overall.
            failures += 1

        seconds_elapsed += step_seconds

    if len(trajectory) == 0:
        raise TrajectoryError(
            f"All {failures} propagation steps failed for '{space_object.name}'. "
            f"Trajectory could not be generated (object may have decayed, or "
            f"input elements/timestamps may be invalid)."
        )

    return trajectory
