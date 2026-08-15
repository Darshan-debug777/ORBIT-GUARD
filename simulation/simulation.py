"""
--------------------------------------------------------------------
MAIN SIMULATION
--------------------------------------------------------------------
WHAT:
    Ties every other piece of this module together into one call:

        PUBLIC ORBITAL DATA
              |
        DATA PROVIDER
              |
        SPACE OBJECT
              |
        SGP4 PROPAGATION
              |
        FUTURE TRAJECTORY
              |
        OBJECT-TO-OBJECT DISTANCE
              |
        CLOSEST APPROACH
              |
        PROTOTYPE RISK
              |
        JSON RESULT  ->  K.V. / Rohit

WHY:
    K.V. and Rohit (the next developers) should be able to call ONE
    function - run_simulation() - and get back a clean, documented,
    JSON-serializable result. They should not need to understand
    providers, SGP4, or trajectory internals to use this module.

INPUT:
    target_object:      SpaceObject we are protecting/tracking
    other_objects:       list of SpaceObject to check against target
    duration_seconds:    how far into the future to simulate
    step_seconds:        time resolution

OUTPUT: see the OUTPUT CONTRACT section at the bottom of this file.
--------------------------------------------------------------------
"""

from typing import List, Dict, Any

from .space_object import SpaceObject
from .trajectory import generate_trajectory, TrajectoryError
from .closest_approach import calculate_closest_approach, ClosestApproachError
from .risk import classify_risk, RiskThresholds, DEFAULT_THRESHOLDS


def run_simulation(target_object: SpaceObject, other_objects: List[SpaceObject],
                    duration_seconds: int, step_seconds: int,
                    risk_thresholds: RiskThresholds = DEFAULT_THRESHOLDS) -> Dict[str, Any]:
    """
    Run the full pipeline for one target against a list of other
    tracked objects.

    Input:  see module docstring.
    Output: OUTPUT CONTRACT dict (documented at the bottom of this file).

    Design note: a failure analyzing ONE other_object (e.g. its
    trajectory couldn't be generated) is recorded as a skipped
    object with a reason, rather than aborting the entire simulation
    for every other object. The target's own trajectory failing IS
    fatal, since nothing else can be computed without it.
    """
    target_trajectory = generate_trajectory(
        target_object, _epoch_from_object(target_object), duration_seconds, step_seconds
    )

    threats = []
    skipped = []
    trajectories = {
        "target": target_trajectory,
        "others": {},
    }

    for obj in other_objects:
        try:
            obj_trajectory = generate_trajectory(
                obj, _epoch_from_object(target_object), duration_seconds, step_seconds
            )

            trajectories["others"][str(obj.catalog_id)] = {
                "name": obj.name,
                "catalog_id": obj.catalog_id,
                "object_type": obj.object_type,
                "points": obj_trajectory,
            }

            approach = calculate_closest_approach(
                target_trajectory, obj_trajectory,
                name_a=target_object.name, name_b=obj.name,
            )
            risk = classify_risk(approach["closest_approach_km"], risk_thresholds)

            threats.append({
                "object": obj.name,
                "catalog_id": obj.catalog_id,
                "object_type": obj.object_type,
                "distance_km": approach["closest_approach_km"],
                "time_to_closest_approach_seconds": approach["time_to_closest_approach_seconds"],
                "closest_approach_timestamp": approach["timestamp"],
                "risk": risk,
            })
        except (TrajectoryError, ClosestApproachError) as exc:
            skipped.append({"object": obj.name, "catalog_id": obj.catalog_id, "reason": str(exc)})

    # Sort by danger: closest (most dangerous) distance first.
    threats.sort(key=lambda t: t["distance_km"])

    return {
        "target": {
            "name": target_object.name,
            "catalog_id": target_object.catalog_id,
            "object_type": target_object.object_type,
        },
        "simulation": {
            "duration_seconds": duration_seconds,
            "step_seconds": step_seconds,
            "start_time": target_trajectory[0]["timestamp"],
        },
        "objects_checked": len(other_objects),
        "objects_skipped": skipped,
         "trajectories": trajectories,
        "threats": threats,
        "data_disclaimer": (
            "Positions are computed from latest publicly available orbital "
            "data using SGP4 propagation. This is a prototype, sampled "
            "trajectory comparison - NOT a certified operational collision "
            "probability calculation, and NOT live spacecraft telemetry."
        ),
    }


def _epoch_from_object(space_object: SpaceObject):
    """
    Use the target object's own orbital-elements epoch as the
    simulation start time. This keeps the propagation window close
    to when the elements were actually valid, which matters for
    SGP4 accuracy (elements degrade in accuracy the further you
    propagate from their epoch).
    """
    from datetime import datetime, timezone
    epoch_str = space_object.orbital_data.epoch
    dt = datetime.fromisoformat(epoch_str)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


"""
--------------------------------------------------------------------
OUTPUT CONTRACT (for K.V. and Rohit)
--------------------------------------------------------------------
run_simulation() returns a JSON-serializable dict shaped like:

{
    "target": {
        "name": "ISS (ZARYA)",
        "catalog_id": 25544,
        "object_type": "SATELLITE"
    },
    "simulation": {
        "duration_seconds": 3600,
        "step_seconds": 10,
        "start_time": "2024-01-01T00:00:00+00:00"
    },
    "objects_checked": 2,
    "objects_skipped": [
        {"object": "...", "catalog_id": 12345, "reason": "..."}
    ],
    "threats": [
        {
            "object": "MOCK-DEBRIS-90001",
            "catalog_id": 90001,
            "object_type": "DEBRIS",
            "distance_km": 1.14,
            "time_to_closest_approach_seconds": 1052,
            "closest_approach_timestamp": "2024-01-01T00:17:32+00:00",
            "risk": "HIGH"
        }
    ],
    "data_disclaimer": "..."
}

- "threats" is sorted closest-distance-first (most dangerous first).
- All distances are in kilometers, all times in seconds/ISO8601 UTC.
- This dict can be passed directly to json.dumps() with no further
  transformation required.
--------------------------------------------------------------------
"""
