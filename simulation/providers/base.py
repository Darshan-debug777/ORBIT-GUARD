"""
--------------------------------------------------------------------
ORBITAL DATA PROVIDER INTERFACE
--------------------------------------------------------------------
WHAT:
    Defines the "contract" every orbital data source (CelesTrak, a
    local file, a mock generator, Space-Track, etc.) must follow.

WHY:
    The rest of OrbitGuard (propagation, trajectory generation,
    closest-approach analysis) should NEVER need to know WHERE the
    orbital data came from. It only calls provider.get_object(id)
    and gets back a standardized GPData record. This means we can
    swap CelesTrak for Space-Track, or for an offline file, WITHOUT
    touching any other code in the project.

INPUT:  A catalog_id (NORAD catalog number, e.g. 25544 for ISS)
OUTPUT: A standardized GPData object with everything SGP4 needs.
--------------------------------------------------------------------
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, Dict, Any


@dataclass
class GPData:
    """
    --------------------------------------------------------------
    STANDARDIZED "GENERAL PERTURBATIONS" ORBITAL DATA RECORD
    --------------------------------------------------------------
    Common shape returned by EVERY provider, regardless of whether
    the raw data came from CelesTrak JSON, a local file, or a mock
    generator. This is standard OMM (Orbit Mean-elements Message)
    data - the same information a classic 2-line TLE encodes, just
    as named fields instead of fixed-width text columns.

    All angle fields are in DEGREES, mean_motion is in
    REVOLUTIONS PER DAY - these are documented per-field below and
    are exactly what the sgp4 library's OMM loader expects.
    --------------------------------------------------------------
    """

    name: str                  # Human-readable name, e.g. "ISS (ZARYA)"
    catalog_id: int            # NORAD Catalog Number
    object_type: str           # SATELLITE / DEBRIS / ROCKET_BODY / OTHER
    epoch: str                 # ISO8601 UTC timestamp, elements' reference time
    source: str                # "CELESTRAK" / "MOCK" / "LOCAL_FILE"

    # Raw OMM fields required by SGP4 propagation (see propagator.py).
    # Kept as a dict so any provider can populate them uniformly.
    omm_fields: Dict[str, Any] = field(default_factory=dict)


class OrbitalDataProvider(ABC):
    """Abstract base class: every data source implements this."""

    @abstractmethod
    def get_object(self, catalog_id: int) -> Optional[GPData]:
        """
        Input:  catalog_id (NORAD catalog number)
        Output: GPData, or None if the object was not found.

        Must NOT raise for "object not found" (return None instead).
        MAY raise (e.g. CelesTrakError) for genuine failures like a
        network outage or malformed server response - callers such
        as simulation.py are expected to catch these and can choose
        to fall back to another provider (e.g. MockProvider).
        """
        raise NotImplementedError

    @abstractmethod
    def get_objects(self, catalog_ids: list) -> list:
        """
        Input:  list of NORAD catalog numbers
        Output: list of GPData (objects not found are simply skipped)
        """
        raise NotImplementedError
