"""
Tests for the SIMPLIFIED PROTOTYPE maneuver engine and the staged
maneuver-demo scenario. These only cover the new maneuver code; the
existing simulation tests are untouched.
"""

import unittest

from simulation.closest_approach import calculate_closest_approach
from simulation.risk import classify_risk
from simulation.maneuver import (
    ManeuverDirection,
    generate_candidates,
    simulate_maneuver,
    evaluate_maneuver,
    run_maneuver_analysis,
    DEFAULT_DELTA_V_MPS,
    DV_EFFECT_SCALE,
)
from simulation.maneuver.simulator import ManeuverSimulationError
from simulation.maneuver.demo_scenario import (
    build_maneuver_demo_scenario,
    TARGET_MISS_DISTANCE_KM,
    CONJUNCTION_TIME_SECONDS,
)

TRAJECTORY_KEYS = {"timestamp", "seconds_from_start", "position", "velocity"}


class TestCandidateGenerator(unittest.TestCase):

    def test_default_grid_is_four_directions_by_three_delta_vs(self):
        candidates = generate_candidates()
        self.assertEqual(len(candidates), 12)
        self.assertEqual(
            {c.direction for c in candidates},
            {
                ManeuverDirection.PROGRADE,
                ManeuverDirection.RETROGRADE,
                ManeuverDirection.RADIAL_IN,
                ManeuverDirection.RADIAL_OUT,
            },
        )
        self.assertEqual({c.delta_v_mps for c in candidates}, set(DEFAULT_DELTA_V_MPS))

    def test_ids_are_unique_and_deterministic(self):
        first = [c.maneuver_id for c in generate_candidates()]
        second = [c.maneuver_id for c in generate_candidates()]
        self.assertEqual(first, second)
        self.assertEqual(len(set(first)), len(first))

    def test_rejects_non_positive_delta_v(self):
        with self.assertRaises(ValueError):
            generate_candidates(delta_vs_mps=[0.0])


class TestManeuverSimulator(unittest.TestCase):

    def setUp(self):
        self.scenario = build_maneuver_demo_scenario()
        self.trajectory = self.scenario["target_trajectory"]

    def test_prototype_scale_is_unmodified_physics(self):
        self.assertEqual(DV_EFFECT_SCALE, 1.0)

    def test_output_preserves_trajectory_format_and_timestamps(self):
        candidate = generate_candidates()[0]
        result = simulate_maneuver(self.trajectory, candidate)

        self.assertEqual(len(result), len(self.trajectory))
        for original, moved in zip(self.trajectory, result):
            self.assertEqual(set(moved.keys()), TRAJECTORY_KEYS)
            self.assertEqual(moved["timestamp"], original["timestamp"])
            self.assertEqual(moved["seconds_from_start"], original["seconds_from_start"])
            self.assertEqual(len(moved["position"]), 3)
            self.assertEqual(len(moved["velocity"]), 3)

    def test_burn_point_itself_is_not_displaced(self):
        candidate = generate_candidates()[0]
        result = simulate_maneuver(self.trajectory, candidate)
        for axis in range(3):
            self.assertAlmostEqual(
                result[0]["position"][axis], self.trajectory[0]["position"][axis], places=9
            )

    def test_displacement_grows_with_delta_v(self):
        def displacement(delta_v):
            candidates = generate_candidates(
                directions=[ManeuverDirection.PROGRADE], delta_vs_mps=[delta_v]
            )
            moved = simulate_maneuver(self.trajectory, candidates[0])[-1]
            base = self.trajectory[-1]
            return sum(
                (moved["position"][i] - base["position"][i]) ** 2 for i in range(3)
            ) ** 0.5

        self.assertGreater(displacement(5.0), displacement(1.0))

    def test_rejects_empty_trajectory(self):
        with self.assertRaises(ManeuverSimulationError):
            simulate_maneuver([], generate_candidates()[0])


class TestManeuverEvaluator(unittest.TestCase):

    def setUp(self):
        self.scenario = build_maneuver_demo_scenario()
        self.baseline = calculate_closest_approach(
            self.scenario["target_trajectory"],
            self.scenario["threat_trajectory"],
        )["closest_approach_km"]

    def test_evaluation_uses_real_closest_approach(self):
        candidate = generate_candidates(
            directions=[ManeuverDirection.PROGRADE], delta_vs_mps=[5.0]
        )[0]
        evaluation = evaluate_maneuver(
            candidate=candidate,
            target_trajectory=self.scenario["target_trajectory"],
            threat_trajectory=self.scenario["threat_trajectory"],
            baseline_distance_km=self.baseline,
        )

        moved = simulate_maneuver(self.scenario["target_trajectory"], candidate)
        expected = calculate_closest_approach(
            moved, self.scenario["threat_trajectory"]
        )["closest_approach_km"]

        self.assertAlmostEqual(evaluation.new_distance_km, round(expected, 3), places=3)
        self.assertEqual(evaluation.new_risk, classify_risk(expected))
        self.assertAlmostEqual(
            evaluation.improvement_km,
            round(expected - self.baseline, 3),
            places=3,
        )

    def test_rejects_zero_baseline(self):
        with self.assertRaises(ValueError):
            evaluate_maneuver(
                candidate=generate_candidates()[0],
                target_trajectory=self.scenario["target_trajectory"],
                threat_trajectory=self.scenario["threat_trajectory"],
                baseline_distance_km=0.0,
            )


class TestDemoScenario(unittest.TestCase):

    def setUp(self):
        self.scenario = build_maneuver_demo_scenario()

    def test_trajectories_use_the_standard_format(self):
        for key in ("target_trajectory", "threat_trajectory"):
            for point in self.scenario[key]:
                self.assertEqual(set(point.keys()), TRAJECTORY_KEYS)

    def test_baseline_is_a_genuine_high_risk_conjunction(self):
        approach = calculate_closest_approach(
            self.scenario["target_trajectory"],
            self.scenario["threat_trajectory"],
        )
        distance = approach["closest_approach_km"]

        # Designed band: 1-5 km, and classified HIGH by the existing risk.py.
        self.assertGreaterEqual(distance, 1.0)
        self.assertLessEqual(distance, 5.0)
        self.assertEqual(classify_risk(distance), "HIGH")

        # The minimum is designed to land exactly on a sampled step,
        # so the sampled answer is the true analytic minimum.
        self.assertAlmostEqual(distance, TARGET_MISS_DISTANCE_KM, places=2)
        self.assertEqual(
            approach["time_to_closest_approach_seconds"], CONJUNCTION_TIME_SECONDS
        )

    def test_scenario_is_deterministic(self):
        other = build_maneuver_demo_scenario()
        self.assertEqual(
            self.scenario["target_trajectory"][123]["position"],
            other["target_trajectory"][123]["position"],
        )

    def test_target_name_carries_exactly_one_mock_tag(self):
        self.assertEqual(self.scenario["target_name"].count("[MOCK]"), 1)


class TestDecisionEngine(unittest.TestCase):

    def setUp(self):
        scenario = build_maneuver_demo_scenario()
        self.analysis = run_maneuver_analysis(
            target_trajectory=scenario["target_trajectory"],
            threat_trajectory=scenario["threat_trajectory"],
            target_name=scenario["target_name"],
            threat_name=scenario["threat_name"],
        )

    def test_baseline_is_high(self):
        self.assertEqual(self.analysis["baseline"]["risk"], "HIGH")

    def test_all_twelve_candidates_reported_with_every_field(self):
        self.assertEqual(self.analysis["candidates_evaluated"], 12)
        self.assertEqual(len(self.analysis["evaluations"]), 12)
        required = {
            "maneuver_id", "direction", "delta_v_mps",
            "baseline_distance_km", "new_distance_km",
            "improvement_km", "improvement_percent",
            "baseline_risk", "new_risk", "score",
        }
        for row in self.analysis["evaluations"]:
            self.assertTrue(required.issubset(row.keys()))

    def test_evaluations_are_ranked_by_score(self):
        scores = [row["score"] for row in self.analysis["evaluations"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_at_least_one_candidate_improves_and_reduces_risk(self):
        improving = [r for r in self.analysis["evaluations"] if r["improvement_km"] > 0]
        self.assertTrue(improving)
        self.assertTrue(any(r["risk_reduced"] for r in self.analysis["evaluations"]))

    def test_recommendation_is_a_genuinely_improving_maneuver(self):
        recommendation = self.analysis["recommendation"]
        self.assertEqual(recommendation["action"], "EXECUTE_MANEUVER")
        self.assertEqual(recommendation["risk_before"], "HIGH")
        self.assertIn(recommendation["risk_after"], {"WARNING", "SAFE"})
        self.assertTrue(recommendation["risk_reduced"])
        self.assertGreater(
            recommendation["closest_approach_after_km"],
            recommendation["closest_approach_before_km"],
        )
        self.assertTrue(recommendation["reason"])

    def test_result_is_json_serializable(self):
        import json
        json.dumps(self.analysis)


if __name__ == "__main__":
    unittest.main()
