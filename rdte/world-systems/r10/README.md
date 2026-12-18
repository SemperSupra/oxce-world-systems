# R10 — one-host, end-to-end ABM process cost qualification

Research-only source-safe candidate. This is NOT a native OXCE benchmark, native engine modification, Studio handoff, production runtime admission, economic/military DIME simulation, or human gameplay validation. Do not equate any synthetic test pass with those gates.

## Scope / decision question

R9 already established *exact* equal-law and ordered-event parity across Go, actual Mesa 3.5.4, NetLogo 7.0.4 and Agents.jl 7.0.3 for a finite original 3-site resource-allocation model. R10 asks the narrower question: **on one standard Linux public CI host, what are the whole-process time and peak resident memory costs of running the same 4,374-case qualified contract?**

This deliberately does **not** attempt to measure steady-state in-process agent throughput. Go starts as a prebuilt executable, Mesa starts a fresh Python process, NetLogo starts a fresh JVM and BehaviorSpace process, and Agents.jl starts a fresh Julia process/JIT. All engines emit their actual 4,374-case event journals. The timing includes process startup, JIT compilation and journal output; installation/download, original independent-oracle generation, result conversion, comparator and metric summarization are *outside* the timed command.

## Reused source, independent controls

No source adapter from R6 or R9 is forked or edited. Parent is the public source-verified R9 head (which itself stacks on R6). Each result is checked against the separate R6 independent Python/Go oracle with **full** per-agent allocation and event ordering; row set must contain all 4,374 original finite tuples and the immutable canonical digest:

    f94ec0774a41ef6013c906f0b24a19543d0f78e2ec1725d5868a383119010da0

Only full-trace-successful runs enter the summary. A wrong or missing event, unverified version/archive, process failure, timeout, malformed measurement, duplicate/missing trial or broken control fails the job. The separate standard-library negative tests exercise these admissions.

## DOE / TRIZ protocol

* Design: four randomized balanced cyclic rounds, one process per engine per round. Each engine occupies each ordinal position once; stable seed 20261209. The 16 processes **are not 16 independently sampled worlds**. They are repeated measurements of the same deterministic workload with possible CI-host variability.
* Primary estimand: median whole-process elapsed seconds from a nanosecond-resolution monotonic clock around command launch/wait, with Q1/Q3 and IQR. GNU time's coarser hundredth-second wall value is retained separately as a cross-check because the qualified Go test can round to 0.00 seconds. Secondary metrics: CPU user/system time and GNU time reported process peak RSS (KiB). The high-resolution wrapper includes small command-launch measurement overhead and must not be interpreted as algorithm-only throughput. Raw measurements are retained alongside summaries; memory figures are observational, not an isolated profiler trace.
* Exclusion: unmeasured installation, download, comparison and JSONL conversion. Inclusion: runtime start, interpreter/compiler/JIT and original engine-native output journal. The overhead composition is unequal by construction: only whole-process task cost may be compared, not "per simulation step" algorithm superiority.
* Stop: first parity or runner failure; no partial success, optional exclusion or imputation.
* TRIZ contradiction: convenient high-level authoring and observability versus executable cost and portability. Blue: preserve shared causal semantics and benchmark operating cost. Red: reject ranking from different hosts, setup-only durations, JIT warmup mislabeled as steady throughput, or missing agent effects.

Because all observed runtimes share **one hosted machine** but not controlled OS scheduling, report each raw timed trace and host environment, with bounded within-run median/IQR. Do not extrapolate to larger maps, agents, multi-tick worlds, simulation scaling, DIME, production games or human usability. No new generic DOE framework or scheduler is introduced.

## Replay

From this checkout, on Python 3.12+ with stdlib:

    cd rdte/world-systems/r10
    python3 -m unittest -v tools.test_bench
    python3 -m py_compile tools/*.py
    python3 tools/bench.py --help

The public **world-systems-r10.yml** workflow performs pinned Mesa/NetLogo/Agents setup and the original Go/Python independent reference preflight. It executes 16 full runs on a **single** standard ubuntu-24.04 runner, writes exact per-run comparator receipts and resource measurements, prints a GitHub job summary, and retains short-lived public-safe source-free evidence. No private GitHub Actions minutes, secrets, commercial media or user data are required.

For locally pre-installed runtimes, the only application-specific arguments to the harness are:

    python3 tools/bench.py \
      --go-exe /absolute/path/to/compiled-r6-go \
      --mesa-python /absolute/path/to/mesa-python \
      --julia-exe /absolute/path/to/julia \
      --julia-project /absolute/path/to/Agents-7.0.3-project \
      --netlogo-exe /absolute/path/to/NetLogo_Console \
      --oracle /absolute/path/to/independent-r6-oracle.jsonl \
      --output /new/empty-parent/r10-results

The output path must not exist, so a failed run and its first error remain available without overwriting earlier evidence. Do not treat paths as authority to inspect or publish licensed content.

## Pending external validation

Source files and local negative checks are only preflight candidates until an **actual** public runner finishes. Even a fully green GHA run supports only this bounded synthetic *whole-process* estimate. Native factor bindings, fair steady-state model-step comparison, larger/sparser/higher-dimensional world families, multi-agent strategy adaptation, production architecture promotion, and genuine player playtesting remain **NOT_RUN / separately admitted**. The private research DLE makes science and governance decisions; this public draft only carries reviewed original reproducible source.
