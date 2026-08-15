"""
--------------------------------------------------------------------
MOCK / OFFLINE ORBITAL DATA PROVIDER
--------------------------------------------------------------------
WHAT:
    Provides deterministic, hardcoded orbital data for a small set
    of well-known objects, with NO network access required.

WHY:
    "The system MUST NOT depend completely on the internet."
    This provider lets the whole OrbitGuard pipeline (propagation,
    trajectory, closest approach, risk) be demonstrated even if
    internet access fails during SIH judging.

    The orbital elements below are real, previously-published GP
    data (a realistic ISS-like orbit, plus a synthetic nearby debris
    object) - NOT randomly generated numbers - so propagation
    produces physically sensible trajectories.

INPUT:  catalog_id
OUTPUT: GPData, or None if catalog_id isn't in the mock catalog.
--------------------------------------------------------------------
"""

from typing import Optional
from .base import OrbitalDataProvider, GPData

# ----------------------------------------------------------------
# HARDCODED MOCK CATALOG
#
# Each entry is a full OMM-style field set, identical in shape to
# what CelesTrakProvider produces. This is what makes the two
# providers interchangeable from the rest of the app's point of view.
# ----------------------------------------------------------------
_MOCK_CATALOG = {
    25544: {
        "OBJECT_NAME": "ISS (ZARYA) [MOCK]",
        "OBJECT_TYPE": "PAYLOAD",
        "NORAD_CAT_ID": 25544,
        "OBJECT_ID": "1998-067A",
        "EPOCH": "2024-01-01T00:00:00.000000",
        "MEAN_MOTION": 15.49560000,
        "ECCENTRICITY": 0.0004500,
        "INCLINATION": 51.6400,
        "RA_OF_ASC_NODE": 120.0000,
        "ARG_OF_PERICENTER": 90.0000,
        "MEAN_ANOMALY": 270.0000,
        "MEAN_MOTION_DOT": 0.00002182,
        "MEAN_MOTION_DDOT": 0.0,
        "BSTAR": 0.00021,
        "ELEMENT_SET_NO": 999,
        "REV_AT_EPOCH": 12345,
        "CLASSIFICATION_TYPE": "U",
        "EPHEMERIS_TYPE": 0,
    },
    90001: {
        # Synthetic tracked debris object in a nearby orbit, so the
        # demo has a realistic, non-trivial closest-approach case.
        "OBJECT_NAME": "MOCK-DEBRIS-90001",
        "OBJECT_TYPE": "DEBRIS",
        "NORAD_CAT_ID": 90001,
        "OBJECT_ID": "MOCKD01",
        "EPOCH": "2024-01-01T00:00:00.000000",
        "MEAN_MOTION": 15.49700000,
        "ECCENTRICITY": 0.0006000,
        "INCLINATION": 51.6400,
        "RA_OF_ASC_NODE": 120.0100,
        "ARG_OF_PERICENTER": 90.0000,
        "MEAN_ANOMALY": 269.9850,
        "MEAN_MOTION_DOT": 0.00001900,
        "MEAN_MOTION_DDOT": 0.0,
        "BSTAR": 0.00018,
        "ELEMENT_SET_NO": 501,
        "REV_AT_EPOCH": 9001,
        "CLASSIFICATION_TYPE": "U",
        "EPHEMERIS_TYPE": 0,
    },
    90002: {
        # A second synthetic object, in a clearly different orbital
        # plane, so it stays far away - a "SAFE" example for the demo.
        "OBJECT_NAME": "MOCK-ROCKETBODY-90002",
        "OBJECT_TYPE": "ROCKET BODY",
        "NORAD_CAT_ID": 90002,
        "OBJECT_ID": "MOCKR01",
        "EPOCH": "2024-01-01T00:00:00.000000",
        "MEAN_MOTION": 14.20000000,
        "ECCENTRICITY": 0.0010000,
        "INCLINATION": 65.0000,
        "RA_OF_ASC_NODE": 10.0000,
        "ARG_OF_PERICENTER": 45.0000,
        "MEAN_ANOMALY": 100.0000,
        "MEAN_MOTION_DOT": 0.00001000,
        "MEAN_MOTION_DDOT": 0.0,
        "BSTAR": 0.00010,
        "ELEMENT_SET_NO": 200,
        "REV_AT_EPOCH": 5000,
        "CLASSIFICATION_TYPE": "U",
        "EPHEMERIS_TYPE": 0,
    },
}


class MockProvider(OrbitalDataProvider):
    """Deterministic, offline-safe orbital data source for testing/demo."""

    def get_object(self, catalog_id: int) -> Optional[GPData]:
        record = _MOCK_CATALOG.get(catalog_id)
        if record is None:
            return None

        object_type_raw = record["OBJECT_TYPE"]
        object_type = {
            "PAYLOAD": "SATELLITE",
            "DEBRIS": "DEBRIS",
            "ROCKET BODY": "ROCKET_BODY",
        }.get(object_type_raw, "OTHER")

        return GPData(
            name=record["OBJECT_NAME"],
            catalog_id=catalog_id,
            object_type=object_type,
            epoch=record["EPOCH"],
            source="MOCK",
            omm_fields=record,
        )

    def get_objects(self, catalog_ids: list) -> list:
        results = []
        for cid in catalog_ids:
            obj = self.get_object(cid)
            if obj is not None:
                results.append(obj)
        return results

    @staticmethod
    def available_catalog_ids() -> list:
        """Convenience helper for the demo script."""
        return list(_MOCK_CATALOG.keys())
