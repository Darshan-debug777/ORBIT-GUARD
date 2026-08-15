"""
--------------------------------------------------------------------
TESTS: space_object.py + propagator.py (SGP4 propagation)
--------------------------------------------------------------------
Covers: object creation, SGP4 propagation.
--------------------------------------------------------------------
"""

import sys
import os
import unittest
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from simulation.providers.mock import MockProvider
from simulation.space_object import SpaceObject, SpaceObjectError
from simulation.propagator import propagate_object, PropagationError


class TestSpaceObjectCreation(unittest.TestCase):

    def test_valid_gp_data_creates_space_object(self):
        provider = MockProvider()
        gp = provider.get_object(25544)
        obj = SpaceObject.from_gp_data(gp)
        self.assertEqual(obj.name, gp.name)
        self.assertEqual(obj.catalog_id, 25544)
        self.assertEqual(obj.object_type, "SATELLITE")

    def test_unknown_object_type_falls_back_to_other(self):
        provider = MockProvider()
        gp = provider.get_object(25544)
        gp.object_type = "SOMETHING_WEIRD"
        obj = SpaceObject.from_gp_data(gp)
        self.assertEqual(obj.object_type, "OTHER")


class TestPropagation(unittest.TestCase):

    def setUp(self):
        provider = MockProvider()
        self.iss = SpaceObject.from_gp_data(provider.get_object(25544))

    def test_propagate_at_epoch_returns_position_and_velocity(self):
        epoch = datetime.fromisoformat(self.iss.orbital_data.epoch).replace(tzinfo=timezone.utc)
        position, velocity = propagate_object(self.iss, epoch)
        self.assertEqual(len(position), 3)
        self.assertEqual(len(velocity), 3)
        # ISS orbits at roughly 6700-6900 km from Earth's center.
        distance_from_center = sum(c ** 2 for c in position) ** 0.5
        self.assertTrue(6600 < distance_from_center < 7100)

    def test_naive_datetime_raises_error(self):
        naive_time = datetime(2024, 1, 1, 0, 0, 0)  # no tzinfo
        with self.assertRaises(PropagationError):
            propagate_object(self.iss, naive_time)

    def test_propagation_an_hour_later_gives_different_position(self):
        from datetime import timedelta
        epoch = datetime.fromisoformat(self.iss.orbital_data.epoch).replace(tzinfo=timezone.utc)
        pos1, _ = propagate_object(self.iss, epoch)
        pos2, _ = propagate_object(self.iss, epoch + timedelta(hours=1))
        self.assertNotEqual(pos1, pos2)


if __name__ == "__main__":
    unittest.main()
