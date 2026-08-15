# OrbitGuard - Orbital Simulation / Prediction Engine

This is the **Orbital Simulation / Prediction Engine** module of the
OrbitGuard Smart India Hackathon prototype.

**Scope:** answers "given the latest available orbital data for a
satellite/debris/rocket-body, where will it be in the future, and how
close will it come to other tracked objects?"

This module does NOT build the frontend, backend/API, maneuver planning,
or any other part of OrbitGuard - see the "DO NOT BUILD" note in the
original spec. It exposes a clean JSON-style output contract (see
`simulation/simulation.py`) for the rest of the team to consume.

## Install

```bash
pip install -r requirements.txt
```

## Run the demo

```bash
python demo.py           # REAL MODE: tries CelesTrak (needs internet),
                          #            falls back to TEST MODE automatically
python demo.py --mock    # TEST MODE: fully offline, deterministic
```

## Run the tests

```bash
python -m unittest discover -s tests -v
```

## Project structure

```
orbitguard/
├── simulation/
│   ├── providers/         # OrbitalDataProvider interface + CelesTrak/Mock
│   ├── space_object.py    # SpaceObject model (SATELLITE/DEBRIS/ROCKET_BODY/OTHER)
│   ├── propagator.py      # SGP4 propagation (uses the `sgp4` library, not custom physics)
│   ├── trajectory.py      # generate_trajectory()
│   ├── closest_approach.py# calculate_closest_approach()
│   ├── risk.py             # prototype SAFE/WARNING/HIGH classifier
│   └── simulation.py       # run_simulation() - the main entry point
├── tests/                  # unit tests for every piece above
└── demo.py                 # end-to-end demo script
```

## Your part is complete when...

`python demo.py --mock` runs successfully offline and prints a closest
approach + risk classification, AND `python -m unittest discover -s
tests` passes all tests, AND `run_simulation()` returns the documented
JSON output contract that K.V. and Rohit can consume directly.
