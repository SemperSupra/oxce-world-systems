# R13 — saved-state sufficiency and arrival-triggered maintenance re-entry

**Status:** independent, original **source-informed synthetic RDT&E only**. Never treat these results as proof of engine runtime, game load, save/reload acceptance, causal DIME dynamics, full refueling equivalence or human playability. The owning research DLE and parent integration DLE retain acceptance and native-runtime authority; this public draft only provides reviewable original code and synthetic evidence. Public draft research artifacts are not authority to change the stock game.

## Independent workcells

**A — Lost-state counterexamples.** Reuse the exact original *public* R12 2,240-case Go refuel fixture and independent Python oracle without editing or copying either file. First require their full strict comparator and immutable `bcf4ef4502b213764dfef31a63641bfa166f5327b732f6945df87a27960ff2c1` canonical digest. Then partition inputs into alternative projections and count where identical projected inputs produce different one-step observable events/status, as well as differing full internal state. Full input projection is the zero-alias control. This evaluates only the selected source-inspired function at toy inputs, not all reachable native saves or a future multi-tick bisimulation.

**B — Re-entry on fuel/ammunition arrivals.** Independently authored Go and Python finite state-transition models exercise five initial maintenance status categories, synthetic fuel/ammo levels 0..2, disabled-weapon flag and six short arrival sequences. `5×3×3×2×6 = 540` deterministic cases. The full state and ordered transition journal must agree, with frozen canonical digest, missing/duplicate/illegal negative controls, and higher-priority status invariance.

## Commands (Go 1.22+, Python 3.12+ standard library)

Start from a checkout containing R12 and R13 as siblings (R13 public PR is stacked only on the already public R12 draft):

```bash
cd rdte/world-systems/r12
go run ./cmd/priority > /tmp/r13-go-priority.jsonl
python3 tools/priority_oracle.py > /tmp/r13-py-priority.jsonl
python3 tools/compare.py priority /tmp/r13-go-priority.jsonl /tmp/r13-py-priority.jsonl
cd ../r13
python3 tools/abstraction.py /tmp/r13-go-priority.jsonl
python3 -m unittest -v tools.test_abstraction

go test ./...
go vet ./...
go run ./cmd/reentry > /tmp/r13-go-reentry.jsonl
python3 tools/reentry_oracle.py > /tmp/r13-py-reentry.jsonl
python3 tools/compare_reentry.py /tmp/r13-go-reentry.jsonl /tmp/r13-py-reentry.jsonl
python3 -m unittest -v tools.test_compare_reentry
```

All generated JSONL streams should stay in temporary local scratch, not Git. The bounded public workflow runs A and B in **independent read-only Ubuntu standard public CPU jobs**, no private hosted Actions spend, secrets, commercial media or external Python packages.

## Audience and scientific controls

Humans: inspect `docs/SOURCE_TRACE.md`, aggregate alias counts, first counterexample IDs and the limits of each claim. Automation: strict JSON input/digests, `status=PASS`, separately recorded provider receipts and deterministic exit codes. Agents: run each independent source-safe workcell, stop at the first incorrect oracle or illegal state, reconcile the existing owning DLE, never silently change native gates.

TRIZ: efficient coarse model representation vs intervention-relevant historical state; organizational response latency vs accurate event-driven maintenance priorities. **Red:** synthetic aliases are not proof native engine states are mutually reachable, source-defined persistence does not prove a specific loaded save, and one-step outcome equality is weaker than future-equivalence. **Blue:** explicitly label actor-visible versus privileged diagnostic state and preserve enough state for the requested intervention policy, while separating high-priority item re-entry from fuel level. Native OXCE source→runtime confirmation and human experience remain separate gates.
