"""
--------------------------------------------------------------------
ORBIT PROPAGATION
--------------------------------------------------------------------
WHAT:
    Given a SpaceObject and a timestamp, calculate where that object
    is (position) and how fast it's moving (velocity) at that exact
    moment.

WHY:
    This is the physics engine of the module. Orbital mechanics is
    hard and full of subtle real-world effects (atmospheric drag,
    Earth's non-spherical shape, gravity from the Moon/Sun, etc).
    We do NOT write this math ourselves - we use SGP4, the standard,
    battle-tested algorithm the entire satellite tracking community
    uses for exactly this kind of General Perturbations orbital data.

    ("Use a reliable existing SGP4 implementation. DO NOT write an
    orbital mechanics engine from scratch." - project requirement.)

COORDINATE SYSTEM:
    TEME (True Equator, Mean Equinox) - this is the standard
    coordinate frame SGP4 natively outputs. It is Earth-centered,
    non-rotating (inertial), and time-dependent (the axes drift
    slightly as Earth precesses/nutates). It is NOT the same as
    ECEF (Earth-fixed, rotates with the Earth) - we do not convert
    to ECEF here since our purpose (relative distance between two
    TEME-frame trajectories at the same instants) works correctly
    directly in TEME.

UNITS:
    - Position: kilometers (km), as an (x, y, z) tuple
    - Velocity: kilometers per second (km/s), as an (vx, vy, vz) tuple
    - Timestamp: Python datetime.datetime, timezone-aware, UTC

INPUT:  object (SpaceObject), timestamp (datetime, UTC)
OUTPUT: (position_km, velocity_km_s) - two 3-tuples of floats
--------------------------------------------------------------------
"""

from datetime import datetime, timezone
from typing import Tuple

from .space_object import SpaceObject


class PropagationError(Exception):
    """Raised when SGP4 cannot produce a valid position/velocity at
    the requested timestamp (e.g. decayed orbit, numerical error,
    or a timestamp far outside the elements' valid range)."""
    pass


# SGP4 error codes -> human-readable explanations. These come from
# the sgp4 library's own documented error codes.
_SGP4_ERROR_MESSAGES = {
    1: "mean element problem (eccentricity out of range, etc.)",
    2: "mean motion less than zero",
    3: "perturbed eccentricity out of range",
    4: "semi-latus rectum < 0 (orbit decayed)",
    5: "epoch elements are sub-orbital",
    6: "satellite has decayed",
}


def propagate_object(space_object: SpaceObject, timestamp: datetime) -> Tuple[tuple, tuple]:
    """
    Calculate an object's position and velocity at a given time.

    Input:
        space_object: a SpaceObject (see space_object.py)
        timestamp:    a timezone-aware datetime.datetime, UTC

    Output:
        (position_km, velocity_km_s)
        position_km:    (x, y, z) in kilometers, TEME frame
        velocity_km_s:  (vx, vy, vz) in kilometers/second, TEME frame

    Raises:
        PropagationError if the timestamp is invalid, or if SGP4
        reports an error (e.g. the object's orbit has decayed by
        the requested time).
    """
    if timestamp.tzinfo is None:
        raise PropagationError(
            "timestamp must be timezone-aware (UTC). Got a naive datetime."
        )

    # SGP4 wants Julian date split into (jd, fr) for numerical precision.
    utc = timestamp.astimezone(timezone.utc)
    jd, fr = _datetime_to_jd_fr(utc)

    error_code, position, velocity = space_object._satrec.sgp4(jd, fr)

    if error_code != 0:
        reason = _SGP4_ERROR_MESSAGES.get(error_code, f"unknown SGP4 error code {error_code}")
        raise PropagationError(
            f"SGP4 propagation failed for '{space_object.name}' "
            f"at {utc.isoformat()}: {reason}"
        )

    return position, velocity


def _datetime_to_jd_fr(dt_utc: datetime) -> Tuple[float, float]:
    """
    Convert a UTC datetime into the (jd, fr) Julian-date pair that
    the sgp4 library's low-level API expects.

    WHAT: A Julian Date is a continuous day-count used in astronomy.
          Splitting it into a whole-day part (jd) and a day-fraction
          part (fr) preserves floating point precision, which
          matters for accurate propagation over long time spans.
    """
    from sgp4.api import jday
    jd, fr = jday(dt_utc.year, dt_utc.month, dt_utc.day,
                  dt_utc.hour, dt_utc.minute,
                  dt_utc.second + dt_utc.microsecond / 1e6)
    return jd, fr
