"""
--------------------------------------------------------------------
ORBITGUARD - ORBITAL SIMULATION / PREDICTION ENGINE - DEMO
--------------------------------------------------------------------
Run with:

    python demo.py                   # REAL MODE  (tries CelesTrak, needs internet)
    python demo.py --mock            # TEST MODE  (deterministic, fully offline)
    python demo.py --maneuver-demo   # MANEUVER ENGINE DEMO (staged scenario)

WHAT THIS SCRIPT DOES:
    1. Loads a real public orbital object (ISS) via CelesTrakProvider,
       falling back automatically to MockProvider if the network is
       unavailable (or if --mock is passed explicitly).
    2. Loads other tracked objects (debris / rocket bodies) the same way.
    3. Generates future trajectories for all of them (SGP4 propagation).
    4. Calculates closest approach between the target and every other object.
    5. Calculates a prototype proximity-risk classification.
    6. Prints a clear, human-readable summary of the results.

WHAT --maneuver-demo DOES (and why it is separate):
    Real tracked objects are, thankfully, thousands of kilometres
    apart, so the normal run can never demonstrate the maneuver
    engine - every conjunction is already SAFE. --maneuver-demo
    therefore builds ONE deterministic, clearly-labelled synthetic
    high-risk conjunction (see simulation/maneuver/demo_scenario.py)
    and runs the real maneuver engine against it.

    The staged part is the GEOMETRY only. Every distance, risk band
    and score printed below is computed by the existing
    calculate_closest_approach(), classify_risk() and maneuver-engine
    code - none of it is hardcoded output.

    This is a simplified prototype model for demonstration. It is NOT
    operational spacecraft guidance.
--------------------------------------------------------------------
"""

import sys

from simulation import (
    CelesTrakProvider, CelesTrakError, MockProvider,
    SpaceObject, SpaceObjectError, run_simulation,
)
from simulation.maneuver import generate_candidates, run_maneuver_analysis
from simulation.maneuver.demo_scenario import build_maneuver_demo_scenario

# NORAD catalog numbers used for the demo.
ISS_CATALOG_ID = 25544
MOCK_OTHER_CATALOG_IDS = [90001, 90002]  # only exist in MockProvider

# Real public objects to try in REAL MODE (ISS + a couple of common
# tracked debris/rocket-body objects). If CelesTrak or these specific
# IDs are unreachable, we fall back to MOCK MODE automatically.
REAL_OTHER_CATALOG_IDS = [48274, 25400]  # example tracked objects


def load_target_and_others(force_mock: bool):
    """
    Returns (mode_label, target_space_object, other_space_objects).

    Tries CelesTrakProvider first (unless force_mock=True). Falls
    back to MockProvider automatically if CelesTrak is unreachable
    or the data is malformed - this is the offline-fallback
    requirement in action.
    """
    if not force_mock:
        try:
            provider = CelesTrakProvider()
            target_gp = provider.get_object(ISS_CATALOG_ID)
            if target_gp is None:
                raise CelesTrakError("ISS not found in CelesTrak response.")

            other_gps = provider.get_objects(REAL_OTHER_CATALOG_IDS)
            if len(other_gps) == 0:
                raise CelesTrakError("No comparison objects found via CelesTrak.")

            target = SpaceObject.from_gp_data(target_gp)
            others = [SpaceObject.from_gp_data(g) for g in other_gps]
            return "REAL MODE (CelesTrak - latest publicly available orbital data)", target, others

        except (CelesTrakError, SpaceObjectError) as exc:
            print(f"[!] CelesTrak REAL MODE unavailable ({exc}). Falling back to TEST MODE.\n")

    provider = MockProvider()
    target = SpaceObject.from_gp_data(provider.get_object(ISS_CATALOG_ID))
    others = [SpaceObject.from_gp_data(g) for g in provider.get_objects(MOCK_OTHER_CATALOG_IDS)]
    return "TEST MODE (deterministic offline mock data)", target, others


def print_report(mode_label: str, result: dict):
    print("=" * 50)
    print("ORBITGUARD ORBITAL SIMULATION")
    print("=" * 50)
    print()
    print("TARGET:")
    print(f"  {result['target']['name']}  (catalog_id={result['target']['catalog_id']})")
    print()
    print("DATA:")
    print(f"  {mode_label}")
    print()
    print("SIMULATION:")
    minutes = result["simulation"]["duration_seconds"] // 60
    print(f"  {minutes} minutes, step={result['simulation']['step_seconds']}s, "
          f"start={result['simulation']['start_time']}")
    print(f"  Objects checked: {result['objects_checked']}")
    print("-" * 50)

    if not result["threats"]:
        print("No comparison objects produced a valid closest-approach result.")
    else:
        for threat in result["threats"]:
            print()
            print(f"OBJECT: {threat['object']}  [{threat['object_type']}]")
            print(f"CLOSEST APPROACH:")
            print(f"  Distance: {threat['distance_km']} km")
            t = threat["time_to_closest_approach_seconds"]
            print(f"  Time: {t // 60} minutes {t % 60} seconds into simulation")
            print(f"RISK: {threat['risk']}")

    print("-" * 50)
    print()
    print(f"Trajectory generated: YES")
    print(f"Closest approach calculated: {'YES' if result['threats'] else 'NO (see above)'}")
    print()
    print("NOTE:", result["data_disclaimer"])
    print("=" * 50)


def print_maneuver_demo():
    """
    Runs the staged high-risk conjunction through the real maneuver
    engine and prints the full candidate table plus a recommendation.
    """
    scenario = build_maneuver_demo_scenario()

    candidates = generate_candidates()
    analysis = run_maneuver_analysis(
        target_trajectory=scenario["target_trajectory"],
        threat_trajectory=scenario["threat_trajectory"],
        target_name=scenario["target_name"],
        threat_name=scenario["threat_name"],
        candidates=candidates,
    )

    baseline = analysis["baseline"]
    recommendation = analysis["recommendation"]

    print("=" * 118)
    print("ORBITGUARD MANEUVER ENGINE DEMO")
    print("=" * 118)
    print()
    print("SCENARIO:")
    print(f"  {scenario['label']}")
    print(f"  Protected object: {scenario['target_name']}")
    print(f"  Threat object:    {scenario['threat_name']}  "
          f"[{scenario['threat_object_type']}]")
    minutes = scenario["duration_seconds"] // 60
    print(f"  Window: {minutes} minutes, step={scenario['step_seconds']}s, "
          f"start={scenario['start_time']}")
    print()
    print("BASELINE CONJUNCTION (no maneuver):")
    print(f"  Closest approach:  {baseline['closest_approach_km']} km")
    t = baseline["time_to_closest_approach_seconds"]
    print(f"  Time of approach:  {t // 60} minutes {t % 60} seconds into the window")
    print(f"  Samples compared:  {baseline['samples_compared']}")
    print(f"  Prototype risk:    {baseline['risk']}")
    print()
    print(f"CANDIDATE MANEUVERS EVALUATED: {analysis['candidates_evaluated']} "
          f"(ranked best first)")
    print("-" * 118)

    header = (
        f"{'ID':<7} {'DIRECTION':<11} {'DELTA-V':>9} {'BASELINE':>10} "
        f"{'NEW':>10} {'IMPROVE':>10} {'IMPROVE':>9} {'RISK':>8} {'RISK':>8} {'SCORE':>9}"
    )
    units = (
        f"{'':<7} {'/ TYPE':<11} {'(m/s)':>9} {'(km)':>10} "
        f"{'(km)':>10} {'(km)':>10} {'(%)':>9} {'BEFORE':>8} {'AFTER':>8} {'':>9}"
    )
    print(header)
    print(units)
    print("-" * 118)

    for row in analysis["evaluations"]:
        print(
            f"{row['maneuver_id']:<7} "
            f"{row['direction']:<11} "
            f"{row['delta_v_mps']:>9.1f} "
            f"{row['baseline_distance_km']:>10.3f} "
            f"{row['new_distance_km']:>10.3f} "
            f"{row['improvement_km']:>+10.3f} "
            f"{row['improvement_percent']:>+9.2f} "
            f"{row['baseline_risk']:>8} "
            f"{row['new_risk']:>8} "
            f"{row['score']:>9.3f}"
        )

    print("-" * 118)
    print()
    print("RECOMMENDATION:")

    if recommendation["action"] == "EXECUTE_MANEUVER":
        print(f"  BEST MANEUVER:            {recommendation['maneuver_id']} "
              f"({recommendation['direction']})")
        print(f"  Delta-v:                  {recommendation['delta_v_mps']:.1f} m/s")
    else:
        print("  BEST MANEUVER:            none - no candidate improved the conjunction")
        print("  Delta-v:                  n/a")

    print(f"  Closest approach before:  "
          f"{recommendation['closest_approach_before_km']:.3f} km")
    print(f"  Closest approach after:   "
          f"{recommendation['closest_approach_after_km']:.3f} km")
    print(f"  Risk before:              {recommendation['risk_before']}")
    print(f"  Risk after:               {recommendation['risk_after']}")
    print(f"  Risk reduced:             "
          f"{'YES' if recommendation['risk_reduced'] else 'NO'}")
    print(f"  Reason:                   {recommendation['reason']}")
    print()

    after_km = recommendation["closest_approach_after_km"]
    risk_after = recommendation["risk_after"]
    if risk_after == "SAFE":
        print(f"  Outcome: the post-maneuver closest approach of {after_km:.3f} km sits "
              f"within the safe range of the prototype classifier.")
    elif risk_after == "WARNING":
        print(f"  Outcome: the post-maneuver closest approach of {after_km:.3f} km is no "
              f"longer HIGH, but it is still short of the safe range and stays worth "
              f"monitoring.")
    else:
        print(f"  Outcome: the post-maneuver closest approach of {after_km:.3f} km remains "
              f"in the HIGH band, well outside the safe range.")

    print()
    print("NOTE:", analysis["disclaimer"])
    print("=" * 118)


def main():
    if "--maneuver-demo" in sys.argv:
        print_maneuver_demo()
        return

    force_mock = "--mock" in sys.argv

    mode_label, target, others = load_target_and_others(force_mock)

    result = run_simulation(
        target_object=target,
        other_objects=others,
        duration_seconds=3600,   # 60 minutes
        step_seconds=10,
    )

    print_report(mode_label, result)


if __name__ == "__main__":
    main()
