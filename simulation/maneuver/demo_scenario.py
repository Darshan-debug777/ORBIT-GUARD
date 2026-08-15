"""
--------------------------------------------------------------------
DETERMINISTIC MANEUVER-DEMO SCENARIO (DEMONSTRATION ONLY)
--------------------------------------------------------------------
WHY THIS FILE EXISTS:
    The real CelesTrak objects, and the offline mock catalog, are
    deliberately realistic - which means their closest approaches are
    thousands of kilometres apart. That is the correct answer, but it
    makes the maneuver engine impossible to demonstrate, because
    every conjunction is already SAFE and no burn is ever needed.

    This module constructs ONE controlled, fully deterministic
    high-risk conjunction whose only purpose is to exercise the
    maneuver engine end to end.

WHAT IS AND IS NOT FAKED:
    The GEOMETRY is constructed. That is the point: it is a staged
    scenario, and it is labelled as such everywhere it is printed.

    The RESULTS are not. The closest approach is measured by the
    existing calculate_closest_approach(), the risk band comes from
    the existing classify_risk(), and the maneuver outcomes come from
    the existing maneuver engine. Nothing in the printed report is a
    hardcoded number.

ISOLATION:
    This module is imported ONLY by the --maneuver-demo path. It does
    not touch the CelesTrak provider, the mock provider's catalog, or
    run_simulation(), so the normal real-data pipeline is completely
    unaffected.

HOW THE GEOMETRY IS BUILT:
    Two circular orbits of identical radius. The threat's orbital
    plane is the target's plane rotated by PLANE_INCLINATION_DEG
    about the x-axis, and the threat leads the target by a tiny
    phase angle epsilon.

    For that construction the separation has a closed form:

        d(theta)^2 = 2 R^2 - 2 R^2 * [ cos(e)(1 + cos i)/2
                                       + cos(2 theta + e)(1 - cos i)/2 ]

    which is minimised exactly at theta = -e/2, where

        d_min = R * sqrt( (1 - cos e)(1 + cos i) )

    Two useful consequences:
      * epsilon is solved from the DESIRED miss distance, so the
        scenario is tuned by one readable constant rather than by
        trial and error;
      * the phase is set so the minimum lands exactly on a sampled
        timestep, which means the sampled closest approach reported
        by calculate_closest_approach() is the true minimum and not a
        sampling artefact.

LABEL:
    Simplified prototype model, staged scenario. NOT real orbital
    data, NOT a real conjunction, NOT operational spacecraft guidance.
--------------------------------------------------------------------
"""

import math
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Tuple

from ..providers.mock import MockProvider

# ----------------------------------------------------------------
# SCENARIO CONSTANTS - all tuning lives here, no magic numbers below.
# ----------------------------------------------------------------
EARTH_MU_KM3_S2 = 398600.4418        # standard gravitational parameter
ORBIT_RADIUS_KM = 6778.0             # ~400 km altitude, ISS-like
PLANE_INCLINATION_DEG = 8.0          # relative tilt between the two planes
TARGET_MISS_DISTANCE_KM = 3.2        # designed baseline closest approach
# The encounter is placed 40 minutes into the 60-minute window. The
# lead time between the burn (t=0) and the encounter matters: the
# along-track term of the Clohessy-Wiltshire solution grows secularly,
# so an earlier burn buys more clearance for the same delta-v. Placing
# the encounter here lets the demo show the full risk ladder -
# HIGH with no burn, WARNING for small burns, SAFE for the largest.
CONJUNCTION_TIME_SECONDS = 2400      # when the encounter happens
SCENARIO_DURATION_SECONDS = 3600
SCENARIO_STEP_SECONDS = 10
SCENARIO_START_TIME = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)

# The target reuses the offline mock ISS record purely for its NAME,
# so the demo header reads like the rest of OrbitGuard. Its name
# already carries the [MOCK] tag, so nothing further is appended.
TARGET_CATALOG_ID = 25544
THREAT_NAME = "DEMO-DEBRIS-99001 [MOCK]"
THREAT_CATALOG_ID = 99001
THREAT_OBJECT_TYPE = "DEBRIS"

SCENARIO_LABEL = (
    "STAGED MANEUVER-DEMO SCENARIO (deterministic, synthetic geometry - "
    "not real orbital data)"
)


def _mean_motion() -> float:
    """Mean motion of the circular reference orbit, rad/s."""
    return math.sqrt(EARTH_MU_KM3_S2 / ORBIT_RADIUS_KM ** 3)


def _phase_offset_for_miss_distance(miss_distance_km: float, inclination_rad: float) -> float:
    """
    Invert d_min = R * sqrt((1 - cos e)(1 + cos i)) for e.

    Input:  desired miss distance (km), plane tilt (rad)
    Output: the phase lead epsilon, in radians
    Raises: ValueError if the requested miss distance is not
            achievable with this geometry.
    """
    if miss_distance_km <= 0:
        raise ValueError("Desired miss distance must be positive.")

    denominator = (1.0 + math.cos(inclination_rad))
    cos_epsilon = 1.0 - (miss_distance_km ** 2) / (ORBIT_RADIUS_KM ** 2 * denominator)
    if not -1.0 <= cos_epsilon <= 1.0:
        raise ValueError(
            f"Miss distance {miss_distance_km} km is not achievable with "
            f"radius {ORBIT_RADIUS_KM} km and inclination "
            f"{math.degrees(inclination_rad)} deg."
        )
    return math.acos(cos_epsilon)


def _rotate_about_x(vector: List[float], angle_rad: float) -> List[float]:
    cos_a, sin_a = math.cos(angle_rad), math.sin(angle_rad)
    return [
        vector[0],
        vector[1] * cos_a - vector[2] * sin_a,
        vector[1] * sin_a + vector[2] * cos_a,
    ]


def _circular_state(phase_rad: float, n: float) -> Tuple[List[float], List[float]]:
    """Position (km) and velocity (km/s) on the reference circle."""
    position = [
        ORBIT_RADIUS_KM * math.cos(phase_rad),
        ORBIT_RADIUS_KM * math.sin(phase_rad),
        0.0,
    ]
    velocity = [
        -ORBIT_RADIUS_KM * n * math.sin(phase_rad),
        ORBIT_RADIUS_KM * n * math.cos(phase_rad),
        0.0,
    ]
    return position, velocity


def build_maneuver_demo_scenario() -> Dict[str, Any]:
    """
    Input:  none - the scenario is fully determined by the constants above.

    Output: dict
        {
            "target_name": str,
            "target_catalog_id": int,
            "threat_name": str,
            "threat_catalog_id": int,
            "threat_object_type": str,
            "target_trajectory": [ {timestamp, seconds_from_start,
                                    position, velocity}, ... ],
            "threat_trajectory": [ ...same format... ],
            "designed_miss_distance_km": float,
            "expected_conjunction_seconds": int,
            "duration_seconds": int,
            "step_seconds": int,
            "start_time": str,
            "label": str,
        }

    The two trajectories use the EXACT dictionary format produced by
    simulation/trajectory.py, so they drop straight into
    calculate_closest_approach() and the maneuver engine.
    """
    n = _mean_motion()
    inclination = math.radians(PLANE_INCLINATION_DEG)
    epsilon = _phase_offset_for_miss_distance(TARGET_MISS_DISTANCE_KM, inclination)

    # Put the analytic minimum (theta = -epsilon/2) exactly on the
    # sampled timestep CONJUNCTION_TIME_SECONDS.
    initial_phase = -epsilon / 2.0 - n * CONJUNCTION_TIME_SECONDS

    target_trajectory: List[Dict[str, Any]] = []
    threat_trajectory: List[Dict[str, Any]] = []

    seconds = 0
    while seconds <= SCENARIO_DURATION_SECONDS:
        timestamp = (SCENARIO_START_TIME + timedelta(seconds=seconds)).isoformat()
        phase = initial_phase + n * seconds

        target_position, target_velocity = _circular_state(phase, n)
        target_trajectory.append({
            "timestamp": timestamp,
            "seconds_from_start": seconds,
            "position": target_position,
            "velocity": target_velocity,
        })

        threat_position, threat_velocity = _circular_state(phase + epsilon, n)
        threat_trajectory.append({
            "timestamp": timestamp,
            "seconds_from_start": seconds,
            "position": _rotate_about_x(threat_position, inclination),
            "velocity": _rotate_about_x(threat_velocity, inclination),
        })

        seconds += SCENARIO_STEP_SECONDS

    # Borrow the offline mock record's display name only. This does
    # NOT touch the CelesTrak provider or the real pipeline.
    mock_record = MockProvider().get_object(TARGET_CATALOG_ID)
    target_name = mock_record.name if mock_record is not None else "DEMO-TARGET [MOCK]"

    return {
        "target_name": target_name,
        "target_catalog_id": TARGET_CATALOG_ID,
        "threat_name": THREAT_NAME,
        "threat_catalog_id": THREAT_CATALOG_ID,
        "threat_object_type": THREAT_OBJECT_TYPE,
        "target_trajectory": target_trajectory,
        "threat_trajectory": threat_trajectory,
        "designed_miss_distance_km": TARGET_MISS_DISTANCE_KM,
        "expected_conjunction_seconds": CONJUNCTION_TIME_SECONDS,
        "duration_seconds": SCENARIO_DURATION_SECONDS,
        "step_seconds": SCENARIO_STEP_SECONDS,
        "start_time": SCENARIO_START_TIME.isoformat(),
        "label": SCENARIO_LABEL,
    }
