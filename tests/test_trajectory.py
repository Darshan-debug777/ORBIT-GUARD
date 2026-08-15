"""
--------------------------------------------------------------------
TESTS: trajectory.py
--------------------------------------------------------------------
Covers: trajectory length, invalid parameters.
--------------------------------------------------------------------
"""

import sys
import os
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from simulation.providers.mock import MockProvider
from simulation.space_object import SpaceObject
from simulation.trajectory import generate_trajectory, TrajectoryError


class TestTrajectory(unittest.TestCase):

    def setUp(self):
        provider = MockProvider()
        self.iss = SpaceObject.from_gp_data(provider.get_object(25544))
        self.epoch = datetime.fromisoformat(self.iss.orbital_data.epoch).replace(tzinfo=timezone.utc)

    def test_trajectory_has_expected_number_of_points(self):
        # duration=3600, step=10 -> points at 0,10,...,3600 inclusive = 361 points
        trajectory = generate_trajectory(self.iss, self.epoch, duration_seconds=3600, step_seconds=10)
        self.assertEqual(len(trajectory), 361)

    def test_trajectory_points_have_required_fields(self):
        trajectory = generate_trajectory(self.iss, self.epoch, duration_seconds=60, step_seconds=10)
        for point in trajectory:
            self.assertIn("timestamp", point)
            self.assertIn("seconds_from_start", point)
            self.assertIn("position", point)
            self.assertIn("velocity", point)
            self.assertEqual(len(point["position"]), 3)
            self.assertEqual(len(point["velocity"]), 3)

    def test_negative_duration_raises_error(self):
        with self.assertRaises(TrajectoryError):
            generate_trajectory(self.iss, self.epoch, duration_seconds=-10, step_seconds=10)

    def test_zero_step_raises_error(self):
        with self.assertRaises(TrajectoryError):
            generate_trajectory(self.iss, self.epoch, duration_seconds=100, step_seconds=0)

    def test_naive_start_time_raises_error(self):
        naive = datetime(2024, 1, 1)
        with self.assertRaises(TrajectoryError):
            generate_trajectory(self.iss, naive, duration_seconds=100, step_seconds=10)


if __name__ == "__main__":
    unittest.main()
