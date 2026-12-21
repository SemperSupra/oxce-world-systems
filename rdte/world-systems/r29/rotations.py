#!/usr/bin/env python3
"""R29 Iterative Feasibility Rotations & Diagnostic Consumer Contract.

Implements repeated reasoning-driven feasibility rotations over r29/feasibility.py:
  narrative/spec -> dual-engine run & nearest misses -> 6-class diagnostic
  classification -> minimal candidate delta -> paired ablation & reproducibility
  -> evidence-based next rotation.

Never mutates baseline catalogs and never conflates UNDECIDED (unsupported/
unexplored) with INFEASIBLE-IN-SPACE.
"""
from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import feasibility as f

DIAGNOSTIC_CLASSES = (
    "target-contradiction",
    "calibration-evidence-gap",
    "binding-modeled-law",
    "missing-mechanism-vocabulary",
    "fixture-implementation-defect",
    "search-exhaustion",
)


def classify_rotation_outcome(report: dict[str, Any], *, spec_error: str | None = None) -> dict[str, Any]:
    """Map an R29 study report (or Stage-0 SpecError) to one of the 6 diagnostic classes."""
    if spec_error is not None:
        return {
            "diagnostic_class": "target-contradiction",
            "rationale": spec_error,
            "verdict": "REJECTED-SPEC",
            "reason": "spec-error",
        }

    verdict = report["verdict"]
    reason = report.get("reason")

    if verdict == "UNDECIDED":
        if reason == "vocabulary-pending":
            return {
                "diagnostic_class": "missing-mechanism-vocabulary",
                "rationale": "Pattern references events not emitted by host engine.",
                "verdict": verdict,
                "reason": reason,
            }
        if reason in ("parity-halt", "sandbox-unavailable"):
            return {
                "diagnostic_class": "fixture-implementation-defect",
                "rationale": f"Host engine parity or sandbox defect: {reason}",
                "verdict": verdict,
                "reason": reason,
            }
        # budget-boundary / no-gradient: unexplored, NOT infeasible
        return {
            "diagnostic_class": "search-exhaustion",
            "rationale": f"Search budget exhausted ({reason}); boundary cells remain unexplored.",
            "verdict": verdict,
            "reason": reason,
        }

    if verdict == "FEASIBLE":
        return {
            "diagnostic_class": "binding-modeled-law",
            "rationale": "Baseline model satisfies target; binding_constraints record sensitive axes.",
            "verdict": verdict,
            "reason": None,
        }

    if verdict == "FEASIBLE-WITH-BREAKTHROUGHS":
        return {
            "diagnostic_class": "calibration-evidence-gap",
            "rationale": "Baseline nearest misses closed only under sandboxed breakthrough delta.",
            "verdict": verdict,
            "reason": None,
        }

    # INFEASIBLE-IN-SPACE
    gaps = report.get("gaps", [])
    if gaps:
        return {
            "diagnostic_class": "binding-modeled-law",
            "rationale": f"Declared space exhausted; nearest misses blocked by {gaps[0]['class']} ({gaps[0]['signature']}).",
            "verdict": verdict,
            "reason": None,
        }
    return {
        "diagnostic_class": "search-exhaustion",
        "rationale": "Declared search space exhausted without feasible witness.",
        "verdict": verdict,
        "reason": None,
    }


@dataclass
class RotationRecord:
    rotation_index: int
    spec_digest: str
    verdict: str
    reason: str | None
    diagnostic_class: str
    feasible_cells: list[str]
    nearest_misses: list[dict[str, Any]]
    gaps: list[dict[str, Any]]
    breakthroughs: list[dict[str, Any]]
    delta_applied: dict[str, Any] | None
    reproducible: bool


@dataclass
class RotationSession:
    """Multi-rotation feasibility loop preserving full provenance without mutating baseline."""
    go_binary: Path
    history: list[RotationRecord] = field(default_factory=list)

    def run_rotation(
        self,
        spec: dict[str, Any],
        *,
        delta_applied: dict[str, Any] | None = None,
        engine_vocab_override: set[str] | None = None,
        verify_reproducibility: bool = True,
    ) -> RotationRecord:
        idx = len(self.history) + 1
        spec_dig = f.sha256_obj(spec)
        try:
            rep1 = f.run_study(
                spec,
                self.go_binary,
                engine_vocab_override=engine_vocab_override,
                repo_head=f"rotation-{idx}",
            )
            repro = True
            if verify_reproducibility:
                rep2 = f.run_study(
                    spec,
                    self.go_binary,
                    engine_vocab_override=engine_vocab_override,
                    repo_head=f"rotation-{idx}",
                )
                repro = (f.canon(rep1) == f.canon(rep2))
            diag = classify_rotation_outcome(rep1)
            rec = RotationRecord(
                rotation_index=idx,
                spec_digest=spec_dig,
                verdict=rep1["verdict"],
                reason=rep1.get("reason"),
                diagnostic_class=diag["diagnostic_class"],
                feasible_cells=[c["cell_id"] for c in rep1["feasible_region"]["cells"]],
                nearest_misses=rep1["nearest_misses"],
                gaps=rep1["gaps"],
                breakthroughs=rep1["breakthroughs"],
                delta_applied=copy.deepcopy(delta_applied),
                reproducible=repro,
            )
        except f.SpecError as exc:
            diag = classify_rotation_outcome({}, spec_error=str(exc))
            rec = RotationRecord(
                rotation_index=idx,
                spec_digest=spec_dig,
                verdict=diag["verdict"],
                reason=diag["reason"],
                diagnostic_class=diag["diagnostic_class"],
                feasible_cells=[],
                nearest_misses=[],
                gaps=[],
                breakthroughs=[],
                delta_applied=copy.deepcopy(delta_applied),
                reproducible=True,
            )
        self.history.append(rec)
        return rec

    def run_sequence(
        self,
        initial_spec: dict[str, Any],
        propose_delta: Callable[[RotationRecord, dict[str, Any]], tuple[dict[str, Any], dict[str, Any]] | None],
        *,
        max_rotations: int = 3,
        engine_vocab_override: set[str] | None = None,
    ) -> list[RotationRecord]:
        cur_spec = copy.deepcopy(initial_spec)
        delta: dict[str, Any] | None = None
        for _ in range(max_rotations):
            rec = self.run_rotation(
                cur_spec,
                delta_applied=delta,
                engine_vocab_override=engine_vocab_override,
            )
            if rec.verdict in ("FEASIBLE", "FEASIBLE-WITH-BREAKTHROUGHS"):
                break
            nxt = propose_delta(rec, cur_spec)
            if nxt is None:
                break
            cur_spec, delta = nxt
        return list(self.history)

    def summary(self) -> dict[str, Any]:
        rows = [
            {
                "rotation": r.rotation_index,
                "spec_digest": r.spec_digest,
                "verdict": r.verdict,
                "reason": r.reason,
                "diagnostic_class": r.diagnostic_class,
                "feasible_cells": r.feasible_cells,
                "nearest_misses_count": len(r.nearest_misses),
                "gaps_count": len(r.gaps),
                "delta_applied": r.delta_applied,
                "reproducible": r.reproducible,
            }
            for r in self.history
        ]
        return {
            "schema": "public.world-systems.r29.rotations.v1",
            "rotations": rows,
            "digest": hashlib.sha256(f.canon(rows).encode("utf-8")).hexdigest(),
        }
