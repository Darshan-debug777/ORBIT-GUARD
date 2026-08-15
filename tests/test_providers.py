"""
--------------------------------------------------------------------
TESTS: providers (MockProvider + CelesTrakProvider)
--------------------------------------------------------------------
Covers: valid provider response, invalid provider response,
network failure, mock provider.
--------------------------------------------------------------------
"""

import sys
import os
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from simulation.providers.mock import MockProvider
from simulation.providers.celestrak import CelesTrakProvider, CelesTrakError


class TestMockProvider(unittest.TestCase):
    """MockProvider must work with zero network access."""

    def test_valid_object_returns_gp_data(self):
        provider = MockProvider()
        gp = provider.get_object(25544)  # ISS mock entry
        self.assertIsNotNone(gp)
        self.assertEqual(gp.catalog_id, 25544)
        self.assertEqual(gp.object_type, "SATELLITE")
        self.assertEqual(gp.source, "MOCK")

    def test_unknown_object_returns_none(self):
        provider = MockProvider()
        gp = provider.get_object(999999999)
        self.assertIsNone(gp)

    def test_get_objects_skips_unknowns(self):
        provider = MockProvider()
        results = provider.get_objects([25544, 999999999, 90001])
        ids = [r.catalog_id for r in results]
        self.assertIn(25544, ids)
        self.assertIn(90001, ids)
        self.assertEqual(len(results), 2)  # unknown id silently skipped

    def test_debris_object_type_classified_correctly(self):
        provider = MockProvider()
        gp = provider.get_object(90001)
        self.assertEqual(gp.object_type, "DEBRIS")


class TestCelesTrakProvider(unittest.TestCase):
    """CelesTrakProvider must handle network failure and bad data safely."""

    def test_network_failure_raises_celestrak_error(self):
        provider = CelesTrakProvider(cache_dir="/tmp/orbitguard_test_cache_1")
        with patch("simulation.providers.celestrak.requests.get") as mock_get:
            import requests
            mock_get.side_effect = requests.exceptions.ConnectionError("no internet")
            with self.assertRaises(CelesTrakError):
                provider.get_object(25544)

    def test_bad_http_status_raises_celestrak_error(self):
        provider = CelesTrakProvider(cache_dir="/tmp/orbitguard_test_cache_2")
        with patch("simulation.providers.celestrak.requests.get") as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 404
            mock_get.return_value = mock_response
            with self.assertRaises(CelesTrakError):
                provider.get_object(25544)

    def test_malformed_json_raises_celestrak_error(self):
        provider = CelesTrakProvider(cache_dir="/tmp/orbitguard_test_cache_3")
        with patch("simulation.providers.celestrak.requests.get") as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.side_effect = ValueError("bad json")
            mock_get.return_value = mock_response
            with self.assertRaises(CelesTrakError):
                provider.get_object(25544)

    def test_empty_result_raises_celestrak_error(self):
        provider = CelesTrakProvider(cache_dir="/tmp/orbitguard_test_cache_4")
        with patch("simulation.providers.celestrak.requests.get") as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = []
            mock_get.return_value = mock_response
            with self.assertRaises(CelesTrakError):
                provider.get_object(25544)

    def test_missing_required_field_raises_celestrak_error(self):
        provider = CelesTrakProvider(cache_dir="/tmp/orbitguard_test_cache_5")
        with patch("simulation.providers.celestrak.requests.get") as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            # Missing MEAN_MOTION and other required fields
            mock_response.json.return_value = [{"NORAD_CAT_ID": 25544, "OBJECT_NAME": "ISS"}]
            mock_get.return_value = mock_response
            with self.assertRaises(CelesTrakError):
                provider.get_object(25544)

    def test_valid_response_returns_gp_data(self):
        provider = CelesTrakProvider(cache_dir="/tmp/orbitguard_test_cache_6")
        valid_record = {
            "OBJECT_NAME": "ISS (ZARYA)", "OBJECT_TYPE": "PAYLOAD",
            "NORAD_CAT_ID": 25544, "OBJECT_ID": "1998-067A",
            "EPOCH": "2024-01-01T00:00:00.000000",
            "MEAN_MOTION": 15.4956, "ECCENTRICITY": 0.00045,
            "INCLINATION": 51.64, "RA_OF_ASC_NODE": 120.0,
            "ARG_OF_PERICENTER": 90.0, "MEAN_ANOMALY": 270.0,
            "MEAN_MOTION_DOT": 0.0000218, "MEAN_MOTION_DDOT": 0.0,
            "BSTAR": 0.00021, "ELEMENT_SET_NO": 999, "REV_AT_EPOCH": 1,
            "CLASSIFICATION_TYPE": "U", "EPHEMERIS_TYPE": 0,
        }
        with patch("simulation.providers.celestrak.requests.get") as mock_get:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = [valid_record]
            mock_get.return_value = mock_response

            gp = provider.get_object(25544)
            self.assertEqual(gp.catalog_id, 25544)
            self.assertEqual(gp.object_type, "SATELLITE")
            self.assertEqual(gp.source, "CELESTRAK")


if __name__ == "__main__":
    unittest.main()
