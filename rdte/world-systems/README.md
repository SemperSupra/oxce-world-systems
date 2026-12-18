# Computational world systems: synthetic controls

Two independent, original, deterministic fixtures test methodological failure modes in world-system modeling. They contain no engine code, game data, private inputs or native runtime claims.

- `abstraction.py`: enumerate a small service-system state graph, compare passive and active observation equivalence, and cross-check partition refinement with an independent product-graph search.
- `policy_mix.py`: demonstrate a reversal from policy/event pooling, then recover the known effect from seed-blocked factorial comparisons. Reject malformed or duplicate cells.

Run with Python 3.10+ and the standard library only:

    python3 abstraction.py
    python3 policy_mix.py
    python3 -O abstraction.py
    python3 -O policy_mix.py

Each command emits deterministic JSON and exits nonzero when a control fails. The paired normal and optimized outputs should be byte-identical. All states, interventions and observations are artificial. The seed labels are deterministic fixture identifiers; this is not a statistical power study or evidence of actual OXCE gameplay, human experience, or product release qualification.
