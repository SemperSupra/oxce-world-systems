#!/usr/bin/env python3
"""R10: matched-host whole-process ABM benchmark; synthetic contract ONLY.

No external dependencies. Runs immutable R6/R9 source adapters, never model
rewrites. Every execution is checked against the independently qualified R6
Go/Python canonical oracle before metrics are eligible for reporting.
"""
import argparse
import json
import math
import os
import platform
import random
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

FRAMEWORKS = ("go", "mesa", "netlogo", "agents")
CANONICAL = "f94ec0774a41ef6013c906f0b24a19543d0f78e2ec1725d5868a383119010da0"
SCHEMA = "oxce.synthetic.r10.whole-process-benchmark.v1"
WORLD = Path(__file__).resolve().parents[2]
R6 = WORLD / "r6"
R9 = WORLD / "r9"


class BenchmarkFailure(RuntimeError):
    pass


def schedule(seed=20261209, rounds=4):
    """Balanced randomized cyclic order: each of four engines at each position."""
    if type(rounds) is not int or rounds != 4:
        raise BenchmarkFailure("Only preregistered four-round Latin square admitted")
    names = list(FRAMEWORKS)
    random.Random(seed).shuffle(names)
    return [[names[(j + i) % 4] for j in range(4)] for i in range(4)]


def parse_time(line):
    """GNU time -f: elapsed user system maxrss_kib exitcode."""
    parts = line.strip().split("\t")
    if len(parts) != 5:
        raise BenchmarkFailure("Incomplete GNU time measurement")
    try:
        elapsed, user, system = [float(x) for x in parts[:3]]
        rss = int(parts[3])
        exit_code = int(parts[4])
    except ValueError as exc:
        raise BenchmarkFailure("Invalid GNU time measurement") from exc
    if not all(math.isfinite(x) and x >= 0 for x in (elapsed, user, system)):
        raise BenchmarkFailure("Nonfinite/negative timing")
    if rss <= 0 or exit_code != 0:
        raise BenchmarkFailure("Zero/missing peak RSS or unsuccessful measured command")
    return {"wall_seconds": elapsed, "user_seconds": user,
            "system_seconds": system, "peak_rss_kib": rss}


def summarize(rows, rounds=4):
    if len(rows) != len(FRAMEWORKS) * rounds:
        raise BenchmarkFailure("Missing or surplus benchmark rows")
    observed = set()
    grouped = {name: [] for name in FRAMEWORKS}
    for row in rows:
        key = (row["round"], row["framework"])
        if key in observed or row["framework"] not in grouped or not 0 <= row["round"] < rounds:
            raise BenchmarkFailure("Duplicate/unexpected measured cell")
        observed.add(key)
        if row.get("canonical_sha256") != CANONICAL or row.get("cases") != 4374:
            raise BenchmarkFailure("Unqualified model output")
        for field in ("wall_seconds", "user_seconds", "system_seconds", "peak_rss_kib"):
            val = row.get(field)
            if type(val) not in (int, float) or not math.isfinite(val) or val < 0:
                raise BenchmarkFailure("Invalid resource metric: " + field)
        if row["peak_rss_kib"] <= 0:
            raise BenchmarkFailure("Missing measured peak RSS")
        grouped[row["framework"]].append(row)
    if any(len(grouped[name]) != rounds for name in FRAMEWORKS):
        raise BenchmarkFailure("Incomplete per-engine replication")
    results = {}
    for name in FRAMEWORKS:
        # Canonical round order keeps receipt summaries independent of input row order.
        grouped[name].sort(key=lambda row: row["round"])
        results[name] = {}
        for field in ("wall_seconds", "user_seconds", "system_seconds", "peak_rss_kib"):
            values = [row[field] for row in grouped[name]]
            q1, q3 = statistics.quantiles(values, n=4, method="inclusive")[0::2]
            results[name][field] = {
                "median": statistics.median(values), "q1": q1,
                "q3": q3, "iqr": q3 - q1, "values": values,
            }
    return results


def process(cmd, cwd, out, err, timing, timeout):
    with out.open("wb") as o, err.open("wb") as e:
        try:
            start_ns = time.perf_counter_ns()
            completed = subprocess.run(
                ["/usr/bin/time", "-f", "%e\t%U\t%S\t%M\t%x", "-o", str(timing), *cmd],
                cwd=str(cwd), stdout=o, stderr=e, timeout=timeout, check=False,
            )
            elapsed_ns = time.perf_counter_ns() - start_ns
        except subprocess.TimeoutExpired as exc:
            raise BenchmarkFailure("Timeout for " + cmd[0]) from exc
    if completed.returncode:
        last = err.read_text(errors="replace")[-2000:]
        raise BenchmarkFailure(f"Process exited {completed.returncode}: {last}")
    sampled = parse_time(timing.read_text(encoding="utf-8"))
    # GNU time %e is quantized to hundredths; Go's short model run
    # legitimately printed 0.00 on the real first provider run. Use the
    # monotonic wrapper clock for primary wall time and retain GNU's
    # coarse independent clock separately (not a speed ranking).
    sampled["gnu_wall_seconds_rounded"] = sampled["wall_seconds"]
    sampled["wall_seconds"] = elapsed_ns / 1_000_000_000
    if not math.isfinite(sampled["wall_seconds"]) or sampled["wall_seconds"] <= 0:
        raise BenchmarkFailure("Invalid high-resolution monotonic elapsed time")
    if sampled["gnu_wall_seconds_rounded"] > sampled["wall_seconds"] + 0.02:
        raise BenchmarkFailure("Independent clock contradiction")
    return sampled


def compare(oracle, candidate, receipt, timeout):
    with receipt.open("wb") as o:
        try:
            run = subprocess.run(
                [sys.executable, str(R6 / "tools" / "compare.py"), str(oracle), str(candidate)],
                cwd=str(R6), stdout=o, stderr=subprocess.PIPE, timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise BenchmarkFailure("Oracle check timed out") from exc
    if run.returncode:
        raise BenchmarkFailure("Semantic oracle rejected output: "
                               + run.stderr.decode(errors="replace")[-2000:])
    result = json.loads(receipt.read_text(encoding="utf-8"))
    if (result.get("rows") != 4374 or result.get("status") != "PASS"
            or result.get("canonical_rows_sha256") != CANONICAL):
        raise BenchmarkFailure("Wrong canonical digest or incomplete semantic coverage")
    return result


def execute(name, index, args, oracle):
    loc = args.output / f"r{index:02d}-{name}"
    loc.mkdir(parents=True, exist_ok=False)
    if name == "go":
        command = [str(args.go_exe)]
        cwd = loc
    elif name == "mesa":
        command = [str(args.mesa_python), str(R6 / "tools" / "mesa_spatial.py")]
        cwd = loc
    elif name == "agents":
        command = [str(args.julia_exe), "--project=" + str(args.julia_project),
                   str(R9 / "engines" / "agents.jl")]
        cwd = loc
    elif name == "netlogo":
        # NetLogo may resolve relative file-open paths to the model's directory.
        # Move only an exact byte-for-byte ORIGINAL model copy into disposable
        # run-local scratch; never mutate the authoritative R9 source or other
        # trials' event journals.
        source_model = R9 / "engines" / "model.nlogox"
        staged_model = loc / "model.nlogox"
        shutil.copyfile(source_model, staged_model)
        if staged_model.read_bytes() != source_model.read_bytes():
            raise BenchmarkFailure("Staged NetLogo model not byte-identical")
        command = [str(args.netlogo_exe), "--headless", "--model",
                   str(staged_model), "--experiment", "r9",
                   "--table", str(loc / "table.csv"), "--threads", "1"]
        cwd = loc
    else:
        raise BenchmarkFailure("Unrecognized framework")
    stdout, stderr = loc / "stdout.txt", loc / "stderr.txt"
    measurements = process(command, cwd, stdout, stderr, loc / "time.tsv", args.timeout)
    candidate = stdout
    if name == "netlogo":
        model_output = loc / "r9-netlogo-output.txt"
        if not model_output.is_file():
            raise BenchmarkFailure("NetLogo engine did not emit native event journal")
        candidate = loc / "converted.jsonl"
        with candidate.open("wb") as o:
            converted = subprocess.run(
                [sys.executable, str(R9 / "tools" / "netlogo_to_jsonl.py"), str(model_output)],
                stdout=o, stderr=subprocess.PIPE, timeout=args.timeout, check=False,
            )
        if converted.returncode:
            raise BenchmarkFailure("NetLogo journal conversion rejected: "
                                   + converted.stderr.decode(errors="replace")[-2000:])
    verdict = compare(oracle, candidate, loc / "parity.json", args.timeout)
    return {**measurements, "canonical_sha256": verdict["canonical_rows_sha256"],
            "cases": verdict["rows"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("go-exe", "mesa-python", "julia-exe", "julia-project", "netlogo-exe",
                "oracle", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    parser.add_argument("--timeout", type=int, default=540)
    args = parser.parse_args()
    args.output = args.output.absolute()
    if args.output.exists():
        raise BenchmarkFailure("Output directory must not already exist")
    args.output.mkdir(parents=True)
    for k in ("go_exe", "mesa_python", "julia_exe", "netlogo_exe", "oracle"):
        if not getattr(args, k).exists():
            raise BenchmarkFailure("Missing required real executable/fixture: " + k)
    if not args.julia_project.is_dir():
        raise BenchmarkFailure("Missing installed Julia project")
    if args.timeout < 10 or args.timeout > 600:
        raise BenchmarkFailure("Invalid per-execution budget")
    # Oracle itself must be structurally valid, complete and match known digest.
    compare(args.oracle, args.oracle, args.output / "source-oracle.json", args.timeout)
    cells = []
    order = schedule()
    for round_num, names in enumerate(order):
        for position, name in enumerate(names):
            result = execute(name, round_num * 4 + position, args, args.oracle)
            row = {"round": round_num, "position": position, "framework": name, **result}
            cells.append(row)
            print("R10_MEASURED_PARITY_PASS " + json.dumps(row, sort_keys=True), flush=True)
    summary = summarize(cells)
    receipt = {"schema": SCHEMA, "status": "PASS_CONTRACT_BOUND_WHOLE_PROCESS_ONLY",
               "run_design": "four-round-balanced-fresh-processes",
               "schedule": order, "repetitions_per_framework": 4,
               "canonical_sha256": CANONICAL, "cases_per_execution": 4374,
               "host": {"platform": platform.platform(), "architecture": platform.machine(),
                        "logical_cpus": os.cpu_count()},
               "measurements": cells, "summary": summary,
               "limits": ["single hosted runner; shared host not isolated",
                          "startup/JVM/Julia compilation/output journaling INCLUDED",
                          "framework installation/download excluded",
                          "not steady-state agent-step throughput",
                          "one synthetic three-site law, no OXCE native or human validity",
                          "no globally preferred runtime or performance extrapolation"]}
    target = args.output / "receipt.json"
    target.write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print("R10_MATCHED_HOST_CONTRACT_PASS " + str(target), flush=True)


if __name__ == "__main__":
    try:
        main()
    except (BenchmarkFailure, OSError, ValueError, KeyError) as exc:
        print("R10_FAIL_CLOSED: " + str(exc), file=sys.stderr)
        sys.exit(1)
