#!/usr/bin/env python3
"""R33 chronicle/sifter, slice 1: post-run story sifting over committed ledgers.

Pipeline: ledger JSON -> normalize -> pattern match -> score -> chronicle.

The sifter is a post-run pass only. It consumes committed result JSON and
never modifies engines, ledgers, or any other package's files. Patterns are
data (see patterns.json): each implemented pattern names one of the matcher
primitives in this module plus its parameters, and the matchers share three
primitives -- variable binding over event/colony fields, count/descendant
aggregates, and unless-style negation over the event stream.

Scoring follows the design record in README.md: a pattern's surprise is its
rarity across the input corpus of cells (base rate), and a match's
within-cell importance comes from descendant propagation with the origin
colony at 1.0. Chronicle lines order by importance, ties by surprise.

Methodology note: the sifting-pattern idea follows Kreminski et al. (Felt /
Winnow) and the surprise-scoring design follows Select the Unexpected and
Fabula's scorer. Felt and Winnow are unlicensed (all rights reserved), so
nothing here derives from their code; this module is an independent
implementation written for this repository. Fabula is MIT but is not a
dependency; only its scoring idea is borrowed.
"""
import argparse
import html
import json
import math
import sys
from pathlib import Path

SCHEMA_PATTERNS = "public.world-systems.r33.patterns.v1"
SCHEMA_CHRONICLE = "public.world-systems.r33.chronicle.v1"
PAGE_SURPRISE_THRESHOLD_BITS = 1.0

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
DEFAULT_CORPUS = [REPO_ROOT / "viewer" / "data" / "bundle.json"]
DEFAULT_PATTERNS = HERE / "patterns.json"


# --------------------------------------------------------------------------
# Normalization: one shared event shape for R18-style and typed ledgers.
# --------------------------------------------------------------------------

def event_time(ev):
    """The one event-time rule for the whole sifter: an event's time is
    its ``arrive`` when it carries one, else its ``at``, else its
    ``depart``. This is the same rule the ledger sort uses, so pattern
    comparisons and event ordering can never disagree."""
    return ev.get("arrive", ev.get("at", ev.get("depart", 0)))


def _event_sort_key(ev):
    when = event_time(ev)
    return (when, ev.get("type", ""), ev.get("from", ""), ev.get("to", ""),
            ev.get("colony", ""))


def normalize_ledger(raw, cell_id):
    """Normalize one raw ledger dict into the shared sifter shape.

    R18-style records carry no event ``type``; every such record is one
    completed founding, so ``type: "SETTLE"`` is synthesized. Typed ledgers
    (R23 and later) pass through unchanged. Colony records keep their
    fields; ``generation`` is None when the substrate does not carry it.
    """
    if not isinstance(raw, dict) or "events" not in raw or "colonies" not in raw:
        raise ValueError(f"cell {cell_id!r}: not a ledger (needs events + colonies)")
    events = []
    for ev in raw["events"]:
        ev = dict(ev)
        if "type" not in ev:
            ev["type"] = "SETTLE"
        events.append(ev)
    events.sort(key=_event_sort_key)
    colonies = {}
    for col in raw["colonies"]:
        colonies[col["id"]] = {
            "id": col["id"],
            "parent": col.get("parent", ""),
            "arrived": col.get("arrived"),
            "mature": col.get("mature"),
            "generation": col.get("generation"),
        }
    end_year = raw.get("end_year")
    if end_year is None and isinstance(raw.get("params"), dict):
        end_year = raw["params"].get("end_year")
    origin = None
    for cid in sorted(colonies):
        if colonies[cid]["parent"] == "":
            origin = cid
            break
    return {
        "cell": cell_id,
        "end_year": end_year,
        "events": events,
        "colonies": colonies,
        "origin": origin,
    }


def load_corpus(paths):
    """Load a corpus of normalized cells from committed JSON files.

    Each file is either a bundle ({"cells": [ledger, ...]}), a single
    ledger, or a DOE summary. DOE summaries carry event *counts*, not
    ledgers, and are rejected: sifting needs the events themselves.
    """
    cells = []
    sources = []
    for path in paths:
        path = Path(path)
        doc = json.loads(path.read_text(encoding="utf-8"))
        try:
            rel = path.resolve().relative_to(REPO_ROOT).as_posix()
        except ValueError:
            rel = path.name
        sources.append(rel)
        if isinstance(doc, dict) and isinstance(doc.get("cells"), list):
            for i, cell_doc in enumerate(doc["cells"]):
                cid = cell_doc.get("id", f"{path.stem}-{i}")
                cells.append(normalize_ledger(cell_doc, cid))
        elif isinstance(doc, dict) and "rows" in doc:
            raise ValueError(
                f"{rel}: DOE summary rows carry event counts, not ledgers; "
                "point the sifter at a file containing full ledgers")
        else:
            cells.append(normalize_ledger(doc, path.stem))
    cells.sort(key=lambda c: c["cell"])
    return cells, sources


# --------------------------------------------------------------------------
# Shared matcher primitives: binding, aggregates, unless-negation.
# --------------------------------------------------------------------------

def events_of_type(cell, type_name):
    return [e for e in cell["events"] if e["type"] == type_name]


def count_by(events, field):
    counts = {}
    for ev in events:
        key = ev.get(field)
        if key is not None:
            counts[key] = counts.get(key, 0) + 1
    return counts


def children_map(cell):
    children = {cid: [] for cid in cell["colonies"]}
    for cid, col in cell["colonies"].items():
        parent = col["parent"]
        if parent in children and parent != cid:
            children[parent].append(cid)
    for cid in children:
        children[cid].sort()
    return children


def descendants_map(cell):
    """colony id -> set of all descendant colony ids (via parent chains)."""
    children = children_map(cell)
    result = {}

    def walk(cid, seen):
        out = set()
        for child in children.get(cid, []):
            if child in seen:
                continue
            seen.add(child)
            out.add(child)
            out |= walk(child, seen)
        return out

    for cid in cell["colonies"]:
        result[cid] = walk(cid, {cid})
    return result


def descendant_depth(cell, root):
    children = children_map(cell)

    def depth(cid, seen):
        best = 0
        for child in children.get(cid, []):
            if child in seen:
                continue
            best = max(best, 1 + depth(child, seen | {child}))
        return best

    return depth(root, {root})


def unless_event(cell, predicate):
    """Unless-style negation: True when no event in the cell satisfies it."""
    return not any(predicate(e) for e in cell["events"])


# --------------------------------------------------------------------------
# Pattern matchers. Each takes (cell, params) and yields binding dicts.
# --------------------------------------------------------------------------

def match_daughter_surpasses_parent(cell, params):
    out_counts = count_by(events_of_type(cell, "SETTLE"), "from")
    matches = []
    for cid in sorted(cell["colonies"]):
        col = cell["colonies"][cid]
        parent = col["parent"]
        if not parent or parent not in cell["colonies"]:
            continue
        colony_out = out_counts.get(cid, 0)
        parent_out = out_counts.get(parent, 0)
        if colony_out > parent_out:
            matches.append({
                "colony": cid,
                "parent": parent,
                "colony_out": colony_out,
                "parent_out": parent_out,
                "arrive": col["arrived"],
            })
    return matches


def match_phoenix(cell, params):
    settles_by_target = {}
    for ev in events_of_type(cell, "SETTLE"):
        settles_by_target.setdefault(ev["to"], []).append(ev)
    expires_by_colony = {}
    for ev in events_of_type(cell, "EXPIRE"):
        expires_by_colony.setdefault(ev["colony"], []).append(ev)
    matches = []
    for target in sorted(settles_by_target):
        settles = settles_by_target[target]  # already time-sorted
        if len(settles) < 2:
            continue
        expires = expires_by_colony.get(target, [])
        for idx in range(1, len(settles)):
            prev, cur = settles[idx - 1], settles[idx]
            bracketing = [e for e in expires
                          if prev["arrive"] < e["at"] < cur["arrive"]]
            if bracketing:
                matches.append({
                    "system": target,
                    "arrived1": prev["arrive"],
                    "at": bracketing[-1]["at"],
                    "arrived2": cur["arrive"],
                    "parent2": cur["from"],
                    "generation": idx + 1,
                })
    return matches


def match_last_ship_of_a_failed_line(cell, params):
    losses_by_from = {}
    for ev in events_of_type(cell, "SHIP_LOST"):
        losses_by_from.setdefault(ev["from"], []).append(ev)
    expires = events_of_type(cell, "EXPIRE")
    matches = []
    for cid in sorted(losses_by_from):
        last = losses_by_from[cid][-1]  # events are time-sorted
        # Event-time rule: a SHIP_LOST is timed at its `arrive` -- the
        # moment the loss is recorded (R23 emits both depart and arrive;
        # the ledger itself is ordered by arrive). Both comparisons below
        # use event_time() against that single boundary, so an event
        # falling between the lost ship's depart and its arrive is NOT
        # after the loss.
        loss_time = event_time(last)
        # Unless-negation: the line emits no further SETTLE after the loss.
        if not unless_event(
                cell,
                lambda e, c=cid, t=loss_time:
                    e["type"] == "SETTLE" and e.get("from") == c
                    and event_time(e) > t):
            continue
        later_expiry = [e["at"] for e in expires
                        if e["colony"] == cid and event_time(e) > loss_time]
        matches.append({
            "colony": cid,
            "to": last["to"],
            "depart": last["depart"],
            "strong_form": bool(later_expiry),
            "expire_at": later_expiry[-1] if later_expiry else None,
        })
    return matches


def match_matriarch(cell, params):
    if not cell["colonies"]:
        return []
    desc = descendants_map(cell)
    best = max(len(s) for s in desc.values())
    if best == 0:
        return []
    return [{
        "colony": cid,
        "descendants": len(desc[cid]),
        "depth": descendant_depth(cell, cid),
    } for cid in sorted(desc) if len(desc[cid]) == best]


def match_stillborn_frontier(cell, params):
    end_year = cell["end_year"]
    if end_year is None:
        return []
    launched_from = {e.get("from") for e in cell["events"]}
    matches = []
    for cid in sorted(cell["colonies"]):
        col = cell["colonies"][cid]
        if col["mature"] is None or col["mature"] <= end_year:
            continue
        if cid in launched_from:
            continue
        matches.append({
            "colony": cid,
            "arrived": col["arrived"],
            "mature": col["mature"],
            "end_year": end_year,
        })
    return matches


MATCHERS = {
    "daughter-surpasses-parent": match_daughter_surpasses_parent,
    "phoenix": match_phoenix,
    "last-ship-of-a-failed-line": match_last_ship_of_a_failed_line,
    "matriarch": match_matriarch,
    "stillborn-frontier": match_stillborn_frontier,
}


# --------------------------------------------------------------------------
# Scoring: ensemble base rates (surprise) + descendant importance.
# --------------------------------------------------------------------------

def importance_map(cell):
    """Origin is 1.0; every colony scales by its share of descendants."""
    desc = descendants_map(cell)
    origin = cell["origin"]
    if origin is not None and origin in desc:
        denom = 1 + len(desc[origin])
    elif desc:
        denom = 1 + max(len(s) for s in desc.values())
    else:
        denom = 1
    return {cid: round((1 + len(desc[cid])) / denom, 6) for cid in desc}


def match_importance(bindings, imp):
    best = 0.0
    for key in ("colony", "parent", "system", "parent2"):
        cid = bindings.get(key)
        if cid in imp:
            best = max(best, imp[cid])
    return best


def fmt_num(value):
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def render_line(pattern_name, b):
    """Chronicle line for one match, built from bound variables only.

    Patterns 1 and 2 use the design record's narrativization templates
    (pattern 1's template is stated for a margin of one; wider margins are
    rendered with the bound difference instead, so the line never claims
    more than the bindings hold). The other patterns use plain factual
    renderings of their bindings. No causes are invented anywhere: a
    reason for an event would be retrodiction, not sifting.
    """
    if pattern_name == "daughter-surpasses-parent":
        margin = b["colony_out"] - b["parent_out"]
        margin_text = "one more than" if margin == 1 else f"{margin} more than"
        return (
            f"{b['colony']} was founded from {b['parent']} in "
            f"{fmt_num(b['arrive'])}. It went on to launch "
            f"{b['colony_out']} colonies of its own \u2014 {margin_text} "
            f"{b['parent']} ever did. The frontier's center had moved.")
    if pattern_name == "phoenix":
        return (
            f"{b['system']} was first settled in {fmt_num(b['arrived1'])} "
            f"and expired in {fmt_num(b['at'])}. In "
            f"{fmt_num(b['arrived2'])} a ship from {b['parent2']} settled "
            f"it again \u2014 generation {b['generation']}. Whatever ended "
            f"the first {b['system']} is not in this record. "
            f"The second one is.")
    if pattern_name == "last-ship-of-a-failed-line":
        line = (
            f"{b['colony']}'s last recorded ship was lost en route to "
            f"{b['to']} (departed {fmt_num(b['depart'])}); "
            f"{b['colony']} launched no further settlements.")
        if b["strong_form"]:
            line += f" {b['colony']} itself expired in {fmt_num(b['expire_at'])}."
        return line
    if pattern_name == "matriarch":
        return (
            f"{b['colony']} is the matriarch of this cell: "
            f"{b['descendants']} colonies descend from it, "
            f"{b['depth']} generations deep.")
    if pattern_name == "stillborn-frontier":
        return (
            f"{b['colony']} arrived in {fmt_num(b['arrived'])} and would "
            f"not mature until {fmt_num(b['mature'])}, after this run's "
            f"horizon ({fmt_num(b['end_year'])}); it launched nothing.")
    raise ValueError(f"no line renderer for pattern {pattern_name!r}")


# --------------------------------------------------------------------------
# Sifting: match every implemented pattern in every cell, then score.
# --------------------------------------------------------------------------

def load_patterns(path):
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    if doc.get("schema") != SCHEMA_PATTERNS:
        raise ValueError(f"unexpected patterns schema {doc.get('schema')!r}")
    return doc["patterns"]


def sift(cells, patterns, sources):
    implemented = [p for p in patterns if p["status"] == "implemented"]
    per_cell_matches = {}
    cells_matched = {p["id"]: 0 for p in implemented}
    match_counts = {p["id"]: 0 for p in implemented}
    for cell in cells:
        imp = importance_map(cell)
        found = []
        for pattern in implemented:
            matcher = MATCHERS[pattern["kind"]]
            bindings_list = matcher(cell, pattern.get("params", {}))
            if bindings_list:
                cells_matched[pattern["id"]] += 1
                match_counts[pattern["id"]] += len(bindings_list)
            for bindings in bindings_list:
                found.append({
                    "pattern": pattern["id"],
                    "name": pattern["name"],
                    "bindings": bindings,
                    "importance": match_importance(bindings, imp),
                    "_sort": json.dumps(bindings, sort_keys=True),
                })
        per_cell_matches[cell["cell"]] = found

    total_cells = len(cells)
    pattern_rows = []
    surprise_by_id = {}
    for pattern in patterns:
        if pattern["status"] == "implemented":
            matched = cells_matched[pattern["id"]]
            base_rate = round(matched / total_cells, 6) if total_cells else 0.0
            surprise = round(-math.log2(base_rate), 6) if 0 < base_rate < 1 else 0.0
            surprise_by_id[pattern["id"]] = surprise
            pattern_rows.append({
                "id": pattern["id"],
                "name": pattern["name"],
                "status": pattern["status"],
                "cells_matched": matched,
                "matches": match_counts[pattern["id"]],
                "base_rate": base_rate,
                "surprise_bits": surprise,
            })
        else:
            pattern_rows.append({
                "id": pattern["id"],
                "name": pattern["name"],
                "status": pattern["status"],
                "cells_matched": 0,
                "matches": 0,
                "base_rate": None,
                "surprise_bits": None,
            })

    cell_rows = []
    for cell in cells:
        found = per_cell_matches[cell["cell"]]
        for entry in found:
            entry["surprise_bits"] = surprise_by_id[entry["pattern"]]
            entry["line"] = render_line(entry["name"], entry["bindings"])
        found.sort(key=lambda e: (-e["importance"], -e["surprise_bits"],
                                  e["pattern"], e["_sort"]))
        for entry in found:
            del entry["_sort"]
        cell_rows.append({
            "cell": cell["cell"],
            "end_year": cell["end_year"],
            "earns_chronicle": any(
                e["surprise_bits"] >= PAGE_SURPRISE_THRESHOLD_BITS
                for e in found),
            "matches": found,
        })

    return {
        "schema": SCHEMA_CHRONICLE,
        "corpus": {
            "sources": list(sources),
            "cells": total_cells,
            "events": sum(len(c["events"]) for c in cells),
        },
        "scoring": {
            "page_surprise_threshold_bits": PAGE_SURPRISE_THRESHOLD_BITS,
            "surprise": "-log2(base rate of the pattern across corpus cells); "
                        "0 when the pattern fires in every cell",
            "importance": "origin colony = 1.0; colony importance = "
                          "(1 + descendants) / (1 + origin descendants); "
                          "a match inherits the max importance of its "
                          "bound colonies",
            "ordering": "importance descending, ties by surprise descending, "
                        "then pattern id, then bindings",
        },
        "patterns": pattern_rows,
        "cells": cell_rows,
    }


def chronicle_bytes(chronicle):
    text = json.dumps(chronicle, indent=2, sort_keys=True) + "\n"
    return text.encode("utf-8")


# --------------------------------------------------------------------------
# One static per-colony chronicle page (plain, self-contained HTML).
# --------------------------------------------------------------------------

def pick_page_subject(chronicle, cells_by_id):
    """The (cell, colony) with the strongest chronicle presence.

    Ranked by total importance of its matches, then match count, then
    cell id, then colony id -- fully deterministic.
    """
    totals = {}
    for row in chronicle["cells"]:
        for entry in row["matches"]:
            colony = entry["bindings"].get("colony",
                                           entry["bindings"].get("system"))
            if colony is None:
                continue
            key = (row["cell"], colony)
            count, importance = totals.get(key, (0, 0.0))
            totals[key] = (count + 1, importance + entry["importance"])
    if not totals:
        return None
    best = sorted(totals.items(),
                  key=lambda kv: (-kv[1][1], -kv[1][0], kv[0][0], kv[0][1]))[0]
    return best[0]


def render_page(chronicle, cells_by_id):
    subject = pick_page_subject(chronicle, cells_by_id)
    if subject is None:
        return None
    cell_id, colony_id = subject
    cell = cells_by_id[cell_id]
    col = cell["colonies"][colony_id]
    children = children_map(cell)
    descendants = sorted(descendants_map(cell)[colony_id])
    ancestors = []
    cursor = col["parent"]
    seen = set()
    while cursor and cursor in cell["colonies"] and cursor not in seen:
        seen.add(cursor)
        ancestors.append(cursor)
        cursor = cell["colonies"][cursor]["parent"]
    row = next(r for r in chronicle["cells"] if r["cell"] == cell_id)
    own = [e for e in row["matches"]
           if e["bindings"].get("colony", e["bindings"].get("system")) == colony_id]

    def esc(value):
        return html.escape(str(value), quote=True)

    facts = [
        ("Cell", cell_id),
        ("Parent", col["parent"] or "(origin)"),
        ("Arrived", fmt_num(col["arrived"])),
        ("Mature", fmt_num(col["mature"])),
        ("Generation", col["generation"] if col["generation"] is not None else "n/a"),
        ("Direct daughters", ", ".join(children[colony_id]) or "none"),
        ("Descendants", f"{len(descendants)}" + (f" ({', '.join(descendants)})" if descendants else "")),
        ("Ancestors", ", ".join(ancestors) or "none"),
    ]
    fact_rows = "\n".join(
        f"      <tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>" for k, v in facts)
    if own:
        items = "\n".join(
            "      <li><strong>{}</strong> (importance {}, surprise {} bits)"
            "<br>{}</li>".format(
                esc(e["name"]), esc(e["importance"]), esc(e["surprise_bits"]),
                esc(e["line"]))
            for e in own)
        lines_block = f"    <ul>\n{items}\n    </ul>"
    else:
        lines_block = "    <p>No pattern matches name this colony.</p>"
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        f"<title>Chronicle of {esc(colony_id)} \u2014 cell {esc(cell_id)}</title>\n"
        "<style>\n"
        "  body { background: #0f172a; color: #e2e8f0; "
        "font-family: Georgia, 'Times New Roman', serif; "
        "margin: 2rem auto; max-width: 44rem; padding: 0 1rem; "
        "line-height: 1.5; }\n"
        "  h1 { font-size: 1.6rem; }\n"
        "  table { border-collapse: collapse; margin: 1rem 0; }\n"
        "  th, td { border: 1px solid #334155; padding: 0.3rem 0.7rem; "
        "text-align: left; }\n"
        "  th { color: #7fd4ff; font-weight: normal; }\n"
        "  li { margin-bottom: 0.8rem; }\n"
        "  strong { color: #7fd4ff; font-weight: normal; }\n"
        "</style>\n"
        "</head>\n"
        "<body>\n"
        f"  <h1>Chronicle of {esc(colony_id)}</h1>\n"
        "  <p>One colony's page from the sifted chronicle: every line below "
        "is rendered from pattern-match bindings over the committed "
        "ledger. Nothing is narrated beyond those bindings.</p>\n"
        "  <table>\n"
        f"{fact_rows}\n"
        "  </table>\n"
        "  <h2>Chronicle lines</h2>\n"
        f"{lines_block}\n"
        "</body>\n"
        "</html>\n"
    )


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def run(corpus_paths, patterns_path):
    patterns = load_patterns(patterns_path)
    cells, sources = load_corpus(corpus_paths)
    chronicle = sift(cells, patterns, sources)
    cells_by_id = {c["cell"]: c for c in cells}
    page = render_page(chronicle, cells_by_id)
    return chronicle, page


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Sift committed world-systems ledgers into a chronicle.")
    parser.add_argument("--corpus", action="append", type=Path,
                        help="Committed ledger JSON (repeatable). "
                             "Defaults to the viewer bundle.")
    parser.add_argument("--patterns", type=Path, default=DEFAULT_PATTERNS)
    parser.add_argument("--out", type=Path, default=HERE / "chronicle.json")
    parser.add_argument("--page-out", type=Path,
                        default=HERE / "chronicle-page.html")
    args = parser.parse_args(argv)
    corpus = args.corpus if args.corpus else DEFAULT_CORPUS
    chronicle, page = run(corpus, args.patterns)
    args.out.write_bytes(chronicle_bytes(chronicle))
    if page is not None:
        args.page_out.write_text(page, encoding="utf-8")
    print(f"cells scanned: {chronicle['corpus']['cells']}")
    for row in chronicle["patterns"]:
        print(f"pattern {row['id']} {row['name']}: "
              f"{row['matches']} matches in {row['cells_matched']} cells "
              f"[{row['status']}]")
    print(f"wrote {args.out}")
    if page is not None:
        print(f"wrote {args.page_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
