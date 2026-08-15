"""
--------------------------------------------------------------------
SPACE OBJECT MODEL
--------------------------------------------------------------------
WHAT:
    Defines SpaceObject - the standard in-memory representation of
    "a thing being tracked in orbit" that the rest of OrbitGuard
    works with. It wraps a GPData record (raw orbital data) plus a
    ready-to-use SGP4 propagator instance.

WHY:
    We don't want propagator.py / trajectory.py / closest_approach.py
    to know about providers, OMM fields, or dataclasses. They just
    want a SpaceObject with a name, a type, and a way to ask
    "where is this at time T?".

    object_type distinguishes SATELLITE / DEBRIS / ROCKET_BODY /
    OTHER because "do not assume the target is always a satellite"
    is an explicit project requirement - a piece of debris is just
    as important to track as an active satellite.

INPUT:  A GPData record (from any OrbitalDataProvider)
OUTPUT: A SpaceObject, ready to be propagated (see propagator.py)
--------------------------------------------------------------------
"""

from dataclasses import dataclass
from sgp4.api import Satrec, WGS72
from sgp4 import omm as sgp4_omm

from .providers.base import GPData


# Allowed classifications. Anything else falls back to "OTHER".
VALID_OBJECT_TYPES = {"SATELLITE", "DEBRIS", "ROCKET_BODY", "OTHER"}


class SpaceObjectError(Exception):
    """Raised when a SpaceObject cannot be constructed from GPData
    (e.g. the orbital elements fail to initialize in SGP4)."""
    pass


@dataclass
class SpaceObject:
    name: str
    catalog_id: int
    object_type: str        # SATELLITE / DEBRIS / ROCKET_BODY / OTHER
    orbital_data: GPData     # original standardized orbital record
    _satrec: Satrec          # internal SGP4 propagator object (not part of output)

    @staticmethod
    def from_gp_data(gp_data: GPData) -> "SpaceObject":
        """
        Build a SpaceObject (including its SGP4 propagator) from a
        standardized GPData record returned by any provider.

        Input:  GPData
        Output: SpaceObject
        Raises: SpaceObjectError if the orbital elements are invalid
                and SGP4 cannot initialize (e.g. malformed data that
                slipped past provider-level validation).
        """
        object_type = gp_data.object_type if gp_data.object_type in VALID_OBJECT_TYPES else "OTHER"

        satrec = Satrec()
        try:
            # sgp4's own OMM loader: takes the raw OMM field dict and
            # initializes the propagator directly. This is the same
            # well-tested library code used for TLE-based init, just
            # fed from named fields instead of fixed-width text.
            sgp4_omm.initialize(satrec, gp_data.omm_fields, gravconst=WGS72)
        except (KeyError, ValueError, TypeError) as exc:
            raise SpaceObjectError(
                f"Could not initialize SGP4 propagator for "
                f"'{gp_data.name}' (catalog_id={gp_data.catalog_id}): {exc}"
            )

        return SpaceObject(
            name=gp_data.name,
            catalog_id=gp_data.catalog_id,
            object_type=object_type,
            orbital_data=gp_data,
            _satrec=satrec,
        )
