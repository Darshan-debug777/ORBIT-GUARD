"""
--------------------------------------------------------------------
CELESTRAK ORBITAL DATA PROVIDER
--------------------------------------------------------------------
WHAT:
    Fetches "latest publicly available orbital data" from CelesTrak
    (celestrak.org), a long-running public service that republishes
    General Perturbations (GP) orbital element sets sourced from
    public tracking data.

    TERMINOLOGY (important, per project requirements):
    This is NOT live satellite telemetry and NOT a direct downlink
    from a spacecraft. It is "latest publicly available orbital
    data" / "continuously refreshed public orbital data" - a public
    catalog that is refreshed periodically. This module does not
    and cannot operationally control any spacecraft.

WHY:
    This is our REAL data source. It requires internet access.
    If it is unavailable, simulation.py can fall back to
    MockProvider so the demo still works offline (see mock.py).

INPUT:  catalog_id (NORAD catalog number)
OUTPUT: GPData (see base.py) built from CelesTrak's JSON response.

CACHING:
    Successful responses are cached to a local JSON file for a
    configurable number of minutes, so repeated requests for the
    same object don't hit the public API unnecessarily.
--------------------------------------------------------------------
"""

import json
import os
import time
from typing import Optional

import requests

from .base import OrbitalDataProvider, GPData

# The exact OMM fields SGP4 propagation needs. We validate that all
# of these are present before trusting a CelesTrak record - this is
# our "handle malformed data" safeguard.
REQUIRED_OMM_FIELDS = [
    "NORAD_CAT_ID", "OBJECT_ID", "EPOCH", "MEAN_MOTION", "ECCENTRICITY",
    "INCLINATION", "RA_OF_ASC_NODE", "ARG_OF_PERICENTER", "MEAN_ANOMALY",
    "MEAN_MOTION_DOT", "MEAN_MOTION_DDOT", "BSTAR", "ELEMENT_SET_NO",
    "REV_AT_EPOCH", "CLASSIFICATION_TYPE", "EPHEMERIS_TYPE",
]


class CelesTrakError(Exception):
    """Raised for genuine failures: network errors, malformed data, etc."""
    pass


class CelesTrakProvider(OrbitalDataProvider):

    # CelesTrak's GP query endpoint. CATNR = NORAD catalog number.
    # FORMAT=json gives us machine-readable OMM-style records.
    BASE_URL = "https://celestrak.org/NORAD/elements/gp.php"

    def __init__(self, cache_dir: str = ".orbitguard_cache", cache_minutes: int = 60,
                 timeout_seconds: int = 10):
        self.cache_dir = cache_dir
        self.cache_minutes = cache_minutes
        self.timeout_seconds = timeout_seconds
        os.makedirs(self.cache_dir, exist_ok=True)

    # ------------------------------------------------------------
    # CACHE HELPERS
    # WHAT: read/write a small JSON cache file per catalog_id.
    # WHY:  "Do not continuously hammer the public API" is an
    #       explicit project requirement - CelesTrak is a shared
    #       free public resource.
    # ------------------------------------------------------------
    def _cache_path(self, catalog_id: int) -> str:
        return os.path.join(self.cache_dir, f"gp_{catalog_id}.json")

    def _read_cache(self, catalog_id: int) -> Optional[dict]:
        path = self._cache_path(catalog_id)
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r") as f:
                cached = json.load(f)
        except (json.JSONDecodeError, OSError):
            return None  # corrupted cache - ignore, we'll refetch

        age_seconds = time.time() - cached.get("_cached_at", 0)
        if age_seconds > self.cache_minutes * 60:
            return None  # expired

        return cached.get("_data")

    def _write_cache(self, catalog_id: int, data: dict) -> None:
        path = self._cache_path(catalog_id)
        try:
            with open(path, "w") as f:
                json.dump({"_cached_at": time.time(), "_data": data}, f)
        except OSError:
            pass  # caching is best-effort, never fatal

    # ------------------------------------------------------------
    # RAW HTTP FETCH + VALIDATION
    # ------------------------------------------------------------
    def _fetch_raw(self, catalog_id: int) -> dict:
        """
        Input:  catalog_id
        Output: raw, validated OMM record (dict) for that object
        Raises: CelesTrakError on network failure, bad HTTP status,
                malformed JSON, empty results, or missing fields.
        """
        params = {"CATNR": catalog_id, "FORMAT": "json"}

        try:
            response = requests.get(self.BASE_URL, params=params,
                                     timeout=self.timeout_seconds)
        except requests.exceptions.RequestException as exc:
            raise CelesTrakError(f"Network error contacting CelesTrak: {exc}")

        if response.status_code != 200:
            raise CelesTrakError(
                f"CelesTrak returned HTTP {response.status_code} for catalog_id={catalog_id}"
            )

        try:
            records = response.json()
        except ValueError:
            raise CelesTrakError("CelesTrak response was not valid JSON (malformed data).")

        if not isinstance(records, list) or len(records) == 0:
            raise CelesTrakError(
                f"No orbital data found for catalog_id={catalog_id}. "
                f"It may not exist, or may be decayed/unlisted."
            )

        record = records[0]
        missing = [f for f in REQUIRED_OMM_FIELDS if f not in record or record[f] in (None, "")]
        if missing:
            raise CelesTrakError(
                f"CelesTrak record for catalog_id={catalog_id} is missing fields: {missing}"
            )

        return record

    @staticmethod
    def _classify_object_type(omm: dict) -> str:
        """
        Best-effort classification into SATELLITE / DEBRIS /
        ROCKET_BODY / OTHER. CelesTrak's OBJECT_TYPE field (when
        present) is authoritative; otherwise fall back to simple
        name-based heuristics. We never assume "always a satellite".
        """
        raw_type = (omm.get("OBJECT_TYPE") or "").upper()
        if raw_type == "PAYLOAD":
            return "SATELLITE"
        if raw_type == "DEBRIS":
            return "DEBRIS"
        if raw_type in ("ROCKET BODY", "ROCKET_BODY"):
            return "ROCKET_BODY"
        if raw_type:
            return "OTHER"

        name = (omm.get("OBJECT_NAME") or "").upper()
        if "DEB" in name:
            return "DEBRIS"
        if "R/B" in name:
            return "ROCKET_BODY"
        return "SATELLITE"

    def get_object(self, catalog_id: int) -> Optional[GPData]:
        omm = self._read_cache(catalog_id)
        if omm is None:
            omm = self._fetch_raw(catalog_id)  # raises CelesTrakError on failure
            self._write_cache(catalog_id, omm)

        return GPData(
            name=omm.get("OBJECT_NAME", f"OBJECT-{catalog_id}"),
            catalog_id=catalog_id,
            object_type=self._classify_object_type(omm),
            epoch=omm.get("EPOCH", ""),
            source="CELESTRAK",
            omm_fields=omm,
        )

    def get_objects(self, catalog_ids: list) -> list:
        results = []
        for cid in catalog_ids:
            try:
                obj = self.get_object(cid)
                if obj is not None:
                    results.append(obj)
            except CelesTrakError:
                # A single bad catalog_id should not abort the whole batch.
                continue
        return results
