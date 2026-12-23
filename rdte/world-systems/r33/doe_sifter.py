#!/usr/bin/env python3
"""R33 end-to-end sift over the committed corpus.

Runs the sifter (sifter.py) over the default committed corpus -- the
stellar viewer's bundle of 48 precomputed R18 cells, the only committed
file holding full ledgers for an ensemble of runs -- and writes
chronicle.json plus the static per-colony page chronicle-page.html next
to this script. Output is deterministic: same corpus, byte-identical
chronicle.json (no timestamps anywhere in the outputs).

Corpus substitution, recorded in README.md: the design record named the
R23 DOE results file as the test corpus, but that file's rows carry
event counts and ledger digests, not the ledgers themselves, so it
cannot be sifted. The bundle is the closest committed equivalent.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import sifter as s  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="End-to-end R33 sift over the committed corpus.")
    parser.add_argument("--out", type=Path, default=HERE / "chronicle.json")
    parser.add_argument("--page-out", type=Path,
                        default=HERE / "chronicle-page.html")
    parser.add_argument("--corpus", action="append", type=Path,
                        help="Override the corpus (repeatable).")
    args = parser.parse_args(argv)
    corpus = args.corpus if args.corpus else s.DEFAULT_CORPUS
    chronicle, page = s.run(corpus, HERE / "patterns.json")
    args.out.write_bytes(s.chronicle_bytes(chronicle))
    if page is not None:
        args.page_out.write_text(page, encoding="utf-8")
    print(f"cells scanned: {chronicle['corpus']['cells']} "
          f"(events: {chronicle['corpus']['events']})")
    for row in chronicle["patterns"]:
        print(f"pattern {row['id']} {row['name']}: {row['matches']} matches "
              f"in {row['cells_matched']} cells [{row['status']}]")
    pages = sum(1 for r in chronicle["cells"] if r["earns_chronicle"])
    print(f"cells earning a chronicle page: {pages}")
    print(f"wrote {args.out}")
    if page is not None:
        print(f"wrote {args.page_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
