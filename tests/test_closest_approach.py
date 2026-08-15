"""
--------------------------------------------------------------------
TESTS: closest_approach.py + risk.py + simulation.py
--------------------------------------------------------------------
Covers: distance calculation, closest approach, risk classification,
complete simulation.
--------------------------------------------------------------------
"""

import sys
import os
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from simulation.closest_approach import calculate_closest_approach, ClosestApproachError, _distance_km
from simulation.risk import classify_risk, RiskThresholds
from simulation.providers.mock import MockProvider
from simulation.space_object import SpaceObject
from simulation.simulation import run_simulation


class TestDistanceCalculation(unittest.TestCase):

    def test_distance_between_identical_points_is_zero(self):
        self.assertEqual(_distance_km((1, 2, 3), (1, 2, 3)), 0.0)

    def test_distance_matches_known_pythagorean_case(self):
        # (0,0,0) to (3,4,0) should be exactly 5.0
        self.assertAlmostEqual(_distance_km((0, 0, 0), (3, 4, 0)), 5.0)


class TestClosestApproach(unittest.TestCase):

    def test_finds_the_actual_minimum(self):
        traj_a = [
            {"seconds_from_start": 0, "timestamp": "t0", "position": [0, 0, 0]},
            {"seconds_from_start": 10, "timestamp": "t1", "position": [0, 0, 0]},
            {"seconds_from_start": 20, "timestamp": "t2", "position": [0, 0, 0]},
        ]
        traj_b = [
            {"seconds_from_start": 0, "timestamp": "t0", "position": [10, 0, 0]},
            {"seconds_from_start": 10, "timestamp": "t1", "position": [1, 0, 0]},  # closest
            {"seconds_from_start": 20, "timestamp": "t2", "position": [10, 0, 0]},
        ]
        result = calculate_closest_approach(traj_a, traj_b, "A", "B")
        self.assertEqual(result["closest_approach_km"], 1.0)
        self.assertEqual(result["time_to_closest_approach_seconds"], 10)

    def test_empty_trajectories_raise_error(self):
        with self.assertRaises(ClosestApproachError):
            calculate_closest_approach([], [], "A", "B")

    def test_misaligned_timestamps_raise_error(self):
        traj_a = [{"seconds_from_start": 0, "timestamp": "t0", "position": [0, 0, 0]}]
        traj_b = [{"seconds_from_start": 99, "timestamp": "t99", "position": [0, 0, 0]}]
        with self.assertRaises(ClosestApproachError):
            calculate_closest_approach(traj_a, traj_b, "A", "B")


class TestRiskClassification(unittest.TestCase):

    def test_default_thresholds_safe(self):
        self.assertEqual(classify_risk(100.0), "SAFE")

    def test_default_thresholds_warning(self):
        self.assertEqual(classify_risk(10.0), "WARNING")

    def test_default_thresholds_high(self):
        self.assertEqual(classify_risk(1.0), "HIGH")

    def test_negative_distance_raises_error(self):
        with self.assertRaises(ValueError):
            classify_risk(-5.0)

    def test_custom_thresholds_are_respected(self):
        thresholds = RiskThresholds(warning_km=1000.0, high_km=500.0)
        self.assertEqual(classify_risk(600.0, thresholds), "WARNING")
        self.assertEqual(classify_risk(400.0, thresholds), "HIGH")

    def test_invalid_thresholds_raise_error(self):
        with self.assertRaises(ValueError):
            RiskThresholds(warning_km=5.0, high_km=10.0)  # high must be < warning


class TestFullSimulation(unittest.TestCase):

    def test_run_simulation_end_to_end_with_mock_data(self):
        provider = MockProvider()
        target = SpaceObject.from_gp_data(provider.get_object(25544))
        others = [SpaceObject.from_gp_data(g) for g in provider.get_objects([90001, 90002])]

        result = run_simulation(target, others, duration_seconds=600, step_seconds=10)

        self.assertEqual(result["target"]["catalog_id"], 25544)
        self.assertEqual(result["objects_checked"], 2)
        self.assertEqual(len(result["threats"]), 2)
        # threats should be sorted closest-first
        distances = [t["distance_km"] for t in result["threats"]]
        self.assertEqual(distances, sorted(distances))
        # every threat needs a risk label
        for threat in result["threats"]:
            self.assertIn(threat["risk"], ("SAFE", "WARNING", "HIGH"))

    def test_run_simulation_with_no_other_objects(self):
        provider = MockProvider()
        target = SpaceObject.from_gp_data(provider.get_object(25544))
        result = run_simulation(target, [], duration_seconds=600, step_seconds=10)
        self.assertEqual(result["objects_checked"], 0)
        self.assertEqual(result["threats"], [])


if __name__ == "__main__":
    unittest.main()
