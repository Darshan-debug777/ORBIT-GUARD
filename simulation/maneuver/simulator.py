"""
--------------------------------------------------------------------
MANEUVER SIMULATOR (SIMPLIFIED PROTOTYPE)
--------------------------------------------------------------------
WHAT:
    Takes an existing trajectory (the standard OrbitGuard list of
    {"timestamp", "seconds_from_start", "position", "velocity"}
    dicts) and returns a NEW trajectory representing where that
    object would be if it performed an impulsive burn at
    burn_time_seconds.

HOW (and why this is not made up):
    We use the classical Clohessy-Wiltshire (Hill) equations of
    linearised relative motion for a near-circular orbit. They give
    the displacement of a spacecraft relative to where it WOULD have
    been, after an impulsive velocity change, in the rotating local
    RTN / LVLH frame:

        x(t) = (vr/n) sin(nt) + (2 vt/n) (1 - cos(nt))
        y(t) = (2 vr/n) (cos(nt) - 1) + (vt/n) (4 sin(nt) - 3 n t)
        z(t) = (vn/n) sin(nt)

    where
        x = radial, y = along-track, z = cross-track,
        (vr, vt, vn) = the applied delta-v in that frame,
        n = mean motion of the reference orbit,
        t = time elapsed since the burn.

    Note the -3 n t secular term: an along-track burn mostly shows up
    as a growing along-track drift, which is exactly why small burns
    executed early are effective in real conjunction avoidance.

IMPORTANT LIMITATIONS (explicitly documented, as required):
    * This is a SIMPLIFIED PROTOTYPE MODEL, not operational
      spacecraft guidance and not flight software.
    * The motion is LINEARISED: it is only valid for small
      displacements over a fraction of an orbit. It is not re-derived
      through SGP4, so it ignores drag, J2, and third-body effects.
    * The reference orbit is assumed near-circular; the mean motion
      is estimated from the trajectory itself.
    * Real conjunction avoidance uses covariance-based probability of
      collision and full force-model re-propagation. This does not.

INPUT:  trajectory (list of dicts), ManeuverCandidate
OUTPUT: a new trajectory list of dicts, SAME format, same timestamps
--------------------------------------------------------------------
"""

import math
from typing import Any, Dict, List

from .models import ManeuverCandidate

# ----------------------------------------------------------------
# PROTOTYPE TUNING KNOB
#
# DV_EFFECT_SCALE multiplies the applied delta-v before the
# Clohessy-Wiltshire propagation. 1.0 means "use the physics as-is",
# which is the honest default and what the demo runs with. It exists
# only as a single, clearly-labelled place to exaggerate or damp the
# prototype's response for teaching purposes - it is NOT a physical
# quantity and must stay at 1.0 for any result that is presented as
# representative.
# ----------------------------------------------------------------
DV_EFFECT_SCALE = 1.0


class ManeuverSimulationError(Exception):
    """Raised when a maneuver cannot be simulated on the given
    trajectory (e.g. empty trajectory, or a degenerate state vector
    from which no local RTN frame can be built)."""
    pass


def _cross(a, b):
    return [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]


def _norm(a):
    return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])


def _unit(a):
    magnitude = _norm(a)
    if magnitude == 0:
        raise ManeuverSimulationError(
            "Degenerate state vector: cannot build a local RTN frame "
            "from a zero-length position or velocity vector."
        )
    return [a[0] / magnitude, a[1] / magnitude, a[2] / magnitude]


def _rtn_basis(position, velocity):
    """
    Build the local orbital frame at one trajectory point.

        radial      = outward along the position vector
        cross_track = orbit normal (position x velocity)
        along_track = completes the right-handed set, and points
                      essentially along the velocity vector
    """
    radial = _unit(position)
    cross_track = _unit(_cross(position, velocity))
    along_track = _cross(cross_track, radial)
    return radial, along_track, cross_track


def _mean_motion(position, velocity) -> float:
    """
    Mean motion n of the reference orbit, estimated as |v| / |r|.

    For a near-circular orbit this is exact; for the mildly
    eccentric orbits this prototype deals with it is a good enough
    approximation, and it avoids having to hardcode a gravitational
    parameter or assume a specific central body radius.
    """
    r = _norm(position)
    v = _norm(velocity)
    if r == 0 or v == 0:
        raise ManeuverSimulationError(
            "Cannot estimate mean motion from a zero position or velocity."
        )
    return v / r


def simulate_maneuver(trajectory: List[Dict[str, Any]],
                      candidate: ManeuverCandidate) -> List[Dict[str, Any]]:
    """
    Input:
        trajectory: list of {"timestamp", "seconds_from_start",
                    "position", "velocity"} dicts, as produced by
                    generate_trajectory().
        candidate:  the ManeuverCandidate to apply.

    Output:
        A NEW list in the identical format. Points before the burn
        time are copied unchanged; points at or after the burn time
        are displaced by the Clohessy-Wiltshire solution above.
        Timestamps and seconds_from_start are preserved exactly so
        the result can be fed straight into the existing
        calculate_closest_approach().

    Raises:
        ManeuverSimulationError on an empty trajectory, or if the
        burn time falls outside the trajectory window.
    """
    if not trajectory:
        raise ManeuverSimulationError("Cannot simulate a maneuver on an empty trajectory.")

    burn_point = None
    for point in trajectory:
        if point["seconds_from_start"] == candidate.burn_time_seconds:
            burn_point = point
            break

    if burn_point is None:
        raise ManeuverSimulationError(
            f"Burn time {candidate.burn_time_seconds}s does not fall on a "
            f"sample in the supplied trajectory - cannot simulate the burn."
        )

    n = _mean_motion(burn_point["position"], burn_point["velocity"])

    # Delta-v expressed in the local RTN frame, in km/s.
    ur, ut, un = candidate.direction.rtn_unit_vector
    magnitude = candidate.delta_v_kms * DV_EFFECT_SCALE
    dv_r, dv_t, dv_n = ur * magnitude, ut * magnitude, un * magnitude

    maneuvered: List[Dict[str, Any]] = []

    for point in trajectory:
        elapsed = point["seconds_from_start"] - candidate.burn_time_seconds

        if elapsed < 0:
            # Before the burn nothing has changed.
            maneuvered.append({
                "timestamp": point["timestamp"],
                "seconds_from_start": point["seconds_from_start"],
                "position": list(point["position"]),
                "velocity": list(point["velocity"]),
            })
            continue

        nt = n * elapsed
        sin_nt = math.sin(nt)
        cos_nt = math.cos(nt)

        # Clohessy-Wiltshire displacement (km) in the rotating frame.
        offset_r = (dv_r / n) * sin_nt + (2.0 * dv_t / n) * (1.0 - cos_nt)
        offset_t = (2.0 * dv_r / n) * (cos_nt - 1.0) + (dv_t / n) * (4.0 * sin_nt - 3.0 * nt)
        offset_n = (dv_n / n) * sin_nt

        # ... and its time derivative (km/s) in the same frame.
        rate_r = dv_r * cos_nt + 2.0 * dv_t * sin_nt
        rate_t = -2.0 * dv_r * sin_nt + dv_t * (4.0 * cos_nt - 3.0)
        rate_n = dv_n * cos_nt

        radial, along_track, cross_track = _rtn_basis(point["position"], point["velocity"])

        position = [
            point["position"][i]
            + offset_r * radial[i] + offset_t * along_track[i] + offset_n * cross_track[i]
            for i in range(3)
        ]

        # The frame itself rotates at n about the orbit normal, so the
        # inertial velocity picks up an omega x offset term as well as
        # the in-frame rate.
        omega = [n * cross_track[i] for i in range(3)]
        offset_vector = [
            offset_r * radial[i] + offset_t * along_track[i] + offset_n * cross_track[i]
            for i in range(3)
        ]
        frame_term = _cross(omega, offset_vector)

        velocity = [
            point["velocity"][i]
            + rate_r * radial[i] + rate_t * along_track[i] + rate_n * cross_track[i]
            + frame_term[i]
            for i in range(3)
        ]

        maneuvered.append({
            "timestamp": point["timestamp"],
            "seconds_from_start": point["seconds_from_start"],
            "position": position,
            "velocity": velocity,
        })

    return maneuvered
