#!/usr/bin/env python3
"""Fail-closed R10 preflight tests, stdlib-only (no runtimes downloaded)."""
import math
import unittest
from .bench import (
    BenchmarkFailure, CANONICAL, FRAMEWORKS, parse_time, schedule, summarize,
)


def valid_rows():
    return [
        {"round": round_number, "position": position, "framework": name,
         "cases": 4374, "canonical_sha256": CANONICAL,
         "wall_seconds": 1.0 + round_number, "user_seconds": 0.9,
         "system_seconds": 0.1, "peak_rss_kib": 12345}
        for round_number, names in enumerate(schedule())
        for position, name in enumerate(names)
    ]


class R10Controls(unittest.TestCase):
    def test_round_balance(self):
        matrix = schedule()
        self.assertEqual(len(matrix), 4)
        self.assertEqual({name for row in matrix for name in row}, set(FRAMEWORKS))
        for name in FRAMEWORKS:
            self.assertEqual(sorted(row.index(name) for row in matrix), [0, 1, 2, 3])
        self.assertEqual(matrix, schedule())
        with self.assertRaises(BenchmarkFailure):
            schedule(rounds=3)

    def test_valid_summary_and_order_neutrality(self):
        rows = valid_rows()
        result = summarize(rows)
        self.assertEqual(set(result), set(FRAMEWORKS))
        for name in FRAMEWORKS:
            self.assertEqual(result[name]["wall_seconds"]["median"], 2.5)
            self.assertEqual(len(result[name]["peak_rss_kib"]["values"]), 4)
        self.assertEqual(summarize(list(reversed(rows))), result)

    def test_missing_and_duplicate_cell_rejected(self):
        rows = valid_rows()
        with self.assertRaises(BenchmarkFailure):
            summarize(rows[1:])
        duplicate = [dict(x) for x in rows]
        duplicate[0] = dict(duplicate[1])
        with self.assertRaises(BenchmarkFailure):
            summarize(duplicate)

    def test_wrong_digest_and_case_count_rejected(self):
        rows = valid_rows()
        rows[0]["canonical_sha256"] = "0" * 64
        with self.assertRaises(BenchmarkFailure):
            summarize(rows)
        rows[0]["canonical_sha256"] = CANONICAL
        rows[0]["cases"] = 4373
        with self.assertRaises(BenchmarkFailure):
            summarize(rows)

    def test_nonfinite_or_zero_memory_rejected(self):
        rows = valid_rows()
        rows[0]["wall_seconds"] = math.nan
        with self.assertRaises(BenchmarkFailure):
            summarize(rows)
        rows[0]["wall_seconds"] = 1.0
        rows[0]["peak_rss_kib"] = 0
        with self.assertRaises(BenchmarkFailure):
            summarize(rows)

    def test_gnu_time_format_and_exit_status(self):
        self.assertEqual(parse_time("1.23\t0.90\t0.20\t4096\t0\n")["peak_rss_kib"], 4096)
        for malformed in ["", "1.2\t0.9\t0.2\t2048", "nan\t0.9\t0.2\t1000\t0",
                          "0.01\t0.0\t0.0\t-1\t0", "0.10\t0.0\t0.0\t1000\t1",
                          "0.1\t0.0\t0.0\t0\t0"]:
            with self.subTest(malformed=malformed), self.assertRaises(BenchmarkFailure):
                parse_time(malformed)


if __name__ == "__main__":
    unittest.main()
