#!/usr/bin/env python3
"""Original confounding witness: policy-stratified vs pooled treatment contrasts."""
from collections import defaultdict
from fractions import Fraction
from itertools import product
import json

POLICIES = ("low", "high")
ARMS = ("control", "treatment")
# Replicate at the seed-block level, not the event level.
EXPLORE = (1, 2, 3, 4)
HOLDOUT = (5, 6)


def require(condition, label):
    if not condition:
        raise ValueError(label)


def expected(seeds):
    return set(product(seeds, POLICIES, ARMS))


def paired(rows, seeds):
    mapping = {}
    for seed, policy, arm, outcome in rows:
        key = seed, policy, arm
        require(key not in mapping, "duplicate cell")
        require(type(outcome) is int, "non-integer synthetic outcome")
        mapping[key] = outcome
    require(set(mapping) == expected(seeds), "wrong/missing factorial cell")
    return {policy: Fraction(sum(mapping[seed, policy, "treatment"] - mapping[seed, policy, "control"]
                                 for seed in seeds), len(seeds)) for policy in POLICIES}


def generate(seeds, effect):
    return [(seed, policy, arm, 10 + (70 if policy == "high" else 0) + seed % 3 + (effect if arm == "treatment" else 0))
            for seed, policy, arm in product(seeds, POLICIES, ARMS)]


def pooled(rows):
    out = defaultdict(list)
    for _, _, arm, value in rows:
        out[arm].append(value)
    return Fraction(sum(out["treatment"]), len(out["treatment"])) - Fraction(sum(out["control"]), len(out["control"]))


def expect_reject(rows, seeds):
    try:
        paired(rows, seeds)
    except ValueError:
        return
    raise ValueError("invalid input accepted")


def main():
    controls = 0
    result = {"evidence_tier": "SYNTHETIC_METHOD", "partitions": {}}
    for label, seeds in (("explore", EXPLORE), ("holdout", HOLDOUT)):
        rows = generate(seeds, 5)
        effects = paired(rows, seeds)
        require(effects == {p: 5 for p in POLICIES}, "known effect recovery"); controls += 1
        require(pooled(rows) == 5, "balanced pooled positive control"); controls += 1
        require(paired(generate(seeds, 0), seeds) == {p: 0 for p in POLICIES}, "null effect"); controls += 1
        # Observe nine copies of low-policy treatment/high-policy control events.
        # These are deliberately dependent observations, not extra independent replicates.
        biased = [r for r in rows for _ in range(9 if (r[1], r[2]) in (("low", "treatment"), ("high", "control")) else 1)]
        require(pooled(biased) == -51, "pooled confounding sign reversal"); controls += 1
        expect_reject(biased, seeds); controls += 1
        expect_reject(rows[:-1], seeds); controls += 1
        expect_reject(rows + [rows[0]], seeds); controls += 1
        expect_reject(rows[:-1] + [(999, *rows[-1][1:])], seeds); controls += 1
        require(paired(list(reversed(rows)), seeds) == effects, "order invariance"); controls += 1
        result["partitions"][label] = {"seed_blocks": len(seeds), "factorial_cells": len(rows),
          "dependent_observations": len(biased), "matched_effect_by_policy": {p: float(v) for p, v in effects.items()},
          "balanced_pooled_effect": float(pooled(rows)), "biased_pooled_effect": float(pooled(biased))}
    require(not set(EXPLORE) & set(HOLDOUT), "holdout seed leakage"); controls += 1
    result["controls"] = controls
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
