#!/usr/bin/env python3
"""Read-only static report and emergent-history viewer for oxce-world-systems.

Reads committed DOE result artifacts (r24, r26, r27) and emits either a
deterministic terminal/JSON summary or a self-contained, offline, accessible
static HTML explorer.
"""
import argparse
import html
import json
import sys
from pathlib import Path

WS_DIR = Path(__file__).resolve().parent

EXCLUDED = {
    # Map relative paths under rdte/world-systems/ to a one-line exclusion reason.
}


def _census_sort_key(path, ws_dir):
    rel = str(path.relative_to(ws_dir)).replace("\\", "/")
    parts = rel.split("/")
    wc = parts[0]
    num = int(wc[1:]) if wc.startswith("r") and wc[1:].isdigit() else 9999
    return (num, parts[-1])


def discover_artifacts(ws_dir=WS_DIR):
    """Census-scan workcell directories for all results*.json not in EXCLUDED."""
    found = []
    for path in sorted(ws_dir.rglob("results*.json"), key=lambda p: _census_sort_key(p, ws_dir)):
        rel = str(path.relative_to(ws_dir)).replace("\\", "/")
        if rel.startswith("cabin/dist/") or rel in EXCLUDED:
            continue
        parts = rel.split("/")
        wc = parts[0]
        stem = path.stem
        key = wc if stem == "results" else f"{wc}-{stem.removeprefix('results-')}"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(data, dict) or not _has_results_structure(data):
            continue
        title = data.get("title") or (f"{wc.upper()} {stem.removeprefix('results-').replace('-', ' ').title()}" if stem != "results" else f"{wc.upper()} Results")
        found.append((key, title, path))
    return found


def _artifact_rows(d):
    for key in ("rows", "studies", "rotations", "cases"):
        if key in d and isinstance(d[key], list):
            return d[key]
    if "verdict" in d and "scenario_id" in d:
        return [d]
    return []


def _has_results_structure(d):
    return bool(_artifact_rows(d)) or "cells" in d or "parity_executions" in d


def _row_id(row):
    for field in ("study", "case", "cell"):
        if row.get(field):
            return str(row[field])
    if row.get("rotation") is not None:
        return f"rotation {row['rotation']}"
    if row.get("scenario_id"):
        return str(row["scenario_id"])
    return "row"


def _artifact_status(d):
    """Status shown in summary.json, cards, and section badges (WP-12 / S-2).

    A top-level ``status`` in the result file is used verbatim. Files that
    carry none (R29 feasibility / dark-age / rotations, R31 knowledge) get a
    status derived from the artifact's own rows instead of the bare string
    ``"unknown"``: per-row verdicts are named with their row ids, so headline
    verdicts (e.g. R29 study K4, INFEASIBLE-IN-SPACE) are visible from
    summary.json alone; pass-flag rows collapse to an ALL_PASS/PARTIAL_PASS
    count. This fallback is the single derivation route — generators do not
    emit a separate status for these artifacts.
    """
    status = d.get("status")
    if status:
        return str(status)
    if d.get("verdict"):
        return str(d["verdict"])
    rows = _artifact_rows(d)
    verdict_rows = [r for r in rows if isinstance(r, dict) and r.get("verdict")]
    if verdict_rows:
        if len(verdict_rows) <= 12:
            return "; ".join(f"{_row_id(r)}: {r['verdict']}" for r in verdict_rows)
        counts = {}
        for r in verdict_rows:
            counts[str(r["verdict"])] = counts.get(str(r["verdict"]), 0) + 1
        return "verdicts: " + ", ".join(f"{v} x{n}" for v, n in sorted(counts.items()))
    pass_rows = [r for r in rows if isinstance(r, dict) and isinstance(r.get("pass"), bool)]
    if pass_rows:
        n_pass = sum(1 for r in pass_rows if r["pass"])
        label = "ALL_PASS" if n_pass == len(pass_rows) else "PARTIAL_PASS"
        return f"{label} ({n_pass}/{len(pass_rows)} rows pass)"
    return "status not recorded in artifact"


def load_artifacts(artifacts=None, ws_dir=WS_DIR):
    """Load existing committed result JSON files without mutating them."""
    loaded = []
    for key, title, path in (artifacts if artifacts is not None else discover_artifacts(ws_dir)):
        if not path.is_file():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        loaded.append({
            "key": key,
            "title": title,
            "relpath": str(path.relative_to(ws_dir)).replace("\\", "/"),
            "data": data,
        })
    return loaded


def build_summary(loaded):
    """Build a deterministic structured summary across all loaded artifacts."""
    items = []
    total_cells = 0
    total_parity = 0
    for entry in loaded:
        d = entry["data"]
        cells = int(d.get("cells", len(_artifact_rows(d))))
        parity = int(d.get("parity_executions", 0))
        total_cells += cells
        total_parity += parity
        gates = d.get("gates") or ({"gate": d["gate"]} if "gate" in d else {})
        items.append({
            "key": entry["key"],
            "title": entry["title"],
            "relpath": entry["relpath"],
            "schema": d.get("schema", "unknown"),
            "status": _artifact_status(d),
            "cells": cells,
            "parity_executions": parity,
            "gates": gates,
            "not_run": d.get("not_run", []),
        })
    return {
        "schema": "public.world-systems.report-viewer.v1",
        "artifacts": len(items),
        "total_cells": total_cells,
        "total_parity_executions": total_parity,
        "items": items,
    }


def _row_context(row):
    for field in ("scenario", "arm", "posture", "carrier_mode", "polity"):
        if field in row and row[field] is not None:
            return f"{field}={row[field]}"
    return "-"


def _row_human_timeline(row):
    """Build a concise one-line human timeline from existing row fields."""
    years = []
    for k in ("start_year", "first_launch_year", "first_daughter_launch_year", "first_expire_year", "end_year"):
        v = row.get(k)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            years.append(int(round(v)))
    span = ""
    if years:
        lo, hi = min(years), max(years)
        if lo == hi and hi >= 2400:
            span = f"2400–{hi}" if hi > 2400 else f"{hi}"
        elif lo == hi:
            span = f"{lo}"
        else:
            span = f"{lo}–{hi}"

    ev = row.get("events")
    if isinstance(ev, dict) and ev:
        non_zero = [str(k) for k, v in ev.items() if v]
        milestones = (non_zero or [str(k) for k in ev.keys()])[:3]
        total = sum(v for v in ev.values() if isinstance(v, int)) if all(isinstance(v, int) for v in ev.values()) else len(ev)
        parts = ([span] if span else []) + [f"milestones: {', '.join(milestones)}", f"{total} events"]
        return " · ".join(parts)

    note = _row_timeline_note(row)
    if span and note != "-":
        return f"{span} · {note}"
    return note


def _row_timeline_note(row):
    if "secessions" in row and isinstance(row["secessions"], list):
        return f"secessions: {len(row['secessions'])}"
    if "membership_events" in row and isinstance(row["membership_events"], list):
        return f"membership_events: {len(row['membership_events'])}"
    if "events" in row and isinstance(row["events"], dict):
        # Count of distinct event-type keys; the human timeline carries the
        # summed event total, so label this for what it counts (WP-12 / S-3).
        return f"event types: {len(row['events'])}"
    if "firing_pair_relations" in row and isinstance(row["firing_pair_relations"], list):
        return f"firing_pairs: {len(row['firing_pair_relations'])}"
    if "unlock_causes" in row and isinstance(row["unlock_causes"], dict):
        return f"unlock_causes: {len(row['unlock_causes'])}"
    if "transmission_rescues" in row:
        return f"rescues: {row['transmission_rescues']}, corrupt: {row.get('held_corrupt', 0)}"
    if "tech_lost" in row:
        return f"lost: {row['tech_lost']}, recoveries: {row.get('recoveries', 0)}, depth: {row.get('max_depth', 0)}"
    if "verdict" in row:
        return f"verdict: {row['verdict']}, diag: {row.get('diagnostic_class', row.get('reason') or '-')}"
    if "pass" in row:
        return f"pass: {row['pass']}"
    return "-"


def render_html(loaded):
    """Render a self-contained, offline, accessible static HTML report."""
    summary = build_summary(loaded)
    cards_html = []
    sections_html = []
    filter_buttons = [
        '<button type="button" class="filter-btn active" aria-pressed="true" data-filter="all">All (' + str(summary["artifacts"]) + ")</button>"
    ]

    for entry in loaded:
        key = html.escape(entry["key"])
        title = html.escape(entry["title"])
        d = entry["data"]
        status = html.escape(_artifact_status(d))
        schema = html.escape(str(d.get("schema", "unknown")))
        cells = int(d.get("cells", len(_artifact_rows(d))))
        parity = int(d.get("parity_executions", 0))
        not_run = d.get("not_run", [])

        filter_buttons.append(
            f'<button type="button" class="filter-btn" aria-pressed="false" data-filter="{key}">{key}</button>'
        )
        cards_html.append(
            f'<div class="card" data-key="{key}">'
            f'<div class="card-title">{title}</div>'
            f'<div class="card-meta"><code>{html.escape(entry["relpath"])}</code></div>'
            f'<div class="card-stats">Status: <strong>{status}</strong> | Cells: <strong>{cells}</strong> | Parity runs: <strong>{parity}</strong></div>'
            f"</div>"
        )

        rows_html = []
        for row in _artifact_rows(d):
            cell_id = html.escape(str(row.get("cell") or row.get("study") or row.get("case") or row.get("rotation") or "-"))
            ctx = html.escape(_row_context(row))
            settled = html.escape(str(row.get("settled", "-")))
            matured = html.escape(str(row.get("matured", "-")))
            digest = str(row.get("ledger_sha256", "-"))
            digest_short = html.escape(digest[:12] + "..." if len(digest) > 12 else digest)
            digest_full = html.escape(digest)
            timeline = html.escape(_row_timeline_note(row))
            human_timeline = html.escape(_row_human_timeline(row))
            raw_json = html.escape(json.dumps(row, indent=2, sort_keys=True))
            search_blob = html.escape(f"{key} {cell_id} {ctx} {timeline} {human_timeline}".lower())
            # Human timeline lives in the Events / History cell (WP-12 / S-3);
            # the machine note rides under it only when it adds information
            # the timeline does not already carry. Raw stays in Raw.
            note_html = ""
            if timeline != "-" and timeline != human_timeline and not human_timeline.endswith(timeline):
                note_html = f'<div class="muted">{timeline}</div>'
            rows_html.append(
                f'<tr data-search="{search_blob}">'
                f"<td><code>{cell_id}</code></td>"
                f"<td>{ctx}</td>"
                f"<td>{settled}</td>"
                f"<td>{matured}</td>"
                f'<td><div class="row-timeline">{human_timeline}</div>{note_html}</td>'
                f"<td><code>{digest_short}</code></td>"
                f'<td><details><summary>Inspect</summary><p class="digest-full">Ledger SHA-256: <code>{digest_full}</code></p><pre>{raw_json}</pre></details></td>'
                f"</tr>"
            )

        not_run_html = ""
        if not_run:
            items_li = "".join(f"<li>{html.escape(str(x))}</li>" for x in not_run)
            not_run_html = f"<details class=\"not-run\"><summary>NOT_RUN ({len(not_run)})</summary><ul>{items_li}</ul></details>"

        sections_html.append(
            f'<section class="artifact-section" data-key="{key}">'
            f"<h2>{title} <span class=\"badge\">{status}</span></h2>"
            f'<p class="muted">Schema: <code>{schema}</code> | Source: <code>{html.escape(entry["relpath"])}</code> | Cells: {cells} | Parity executions: {parity}</p>'
            f"{not_run_html}"
            f'<div class="table-wrap"><table><thead><tr>'
            f'<th scope="col">Cell</th><th scope="col">Context</th>'
            f'<th scope="col">Settled</th><th scope="col">Matured</th>'
            f'<th scope="col">Events / History</th><th scope="col">Ledger SHA256</th>'
            f'<th scope="col">Raw</th>'
            f"</tr></thead><tbody>{''.join(rows_html)}</tbody></table></div>"
            f"</section>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>OXCE World Systems — Read-Only DOE &amp; History Explorer</title>
<style>
  :root {{ color-scheme: light dark; --bg: #0f172a; --fg: #e2e8f0; --card: #1e293b; --border: #334155; --accent: #7fd4ff; --muted: #9db4cc; }}
  :focus-visible {{ outline: 3px solid #7fd4ff; outline-offset: 2px; }}
  @media (prefers-color-scheme: light) {{ :root {{ --bg: #f8fafc; --fg: #0f172a; --card: #ffffff; --border: #cbd5e1; --accent: #0369a1; --muted: #475569; }} :focus-visible {{ outline-color: #0369a1; }} }}
  body {{ font-family: system-ui, -apple-system, sans-serif; margin: 0; padding: 1.5rem; background: var(--bg); color: var(--fg); line-height: 1.5; }}
  main {{ max-width: 1200px; margin: 0 auto; }}
  h1, h2 {{ margin-top: 0; }}
  .muted {{ color: var(--muted); font-size: 0.92rem; }}
  .controls {{ display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; margin: 1rem 0 1.5rem; }}
  .filter-btn {{ min-height: 44px; padding: 0.4rem 0.8rem; border: 1px solid var(--border); background: var(--card); color: var(--fg); border-radius: 6px; cursor: pointer; }}
  .filter-btn.active {{ border-color: var(--accent); outline: 2px solid var(--accent); }}
  #search {{ min-height: 44px; padding: 0.45rem 0.75rem; border: 1px solid var(--border); border-radius: 6px; background: var(--card); color: var(--fg); min-width: 240px; margin-left: auto; }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 0.75rem; margin-bottom: 1.5rem; }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 0.85rem; }}
  .card-title {{ font-weight: 600; }}
  .card-meta, .card-stats {{ font-size: 0.88rem; color: var(--muted); margin-top: 0.25rem; }}
  .artifact-section {{ background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 1rem; margin-bottom: 1.25rem; }}
  .badge {{ font-size: 0.78rem; padding: 0.15rem 0.5rem; border-radius: 999px; border: 1px solid var(--accent); color: var(--accent); vertical-align: middle; }}
  .table-wrap {{ overflow-x: auto; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.9rem; }}
  th, td {{ text-align: left; padding: 0.45rem 0.6rem; border-bottom: 1px solid var(--border); vertical-align: top; }}
  pre {{ max-width: 460px; max-height: 240px; overflow: auto; font-size: 0.78rem; background: rgba(127,127,127,0.1); padding: 0.5rem; border-radius: 4px; }}
  .hidden {{ display: none; }}
  .visually-hidden {{ position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }}
  .row-timeline {{ font-size: 0.85rem; margin-bottom: 0.25rem; }}
  .digest-full {{ font-size: 0.78rem; color: var(--muted); word-break: break-all; margin: 0.35rem 0; }}
  .empty-state {{ background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 1rem; margin-bottom: 1.25rem; }}
  .clear-btn {{ min-height: 44px; padding: 0.4rem 0.8rem; border: 1px solid var(--border); background: var(--card); color: var(--fg); border-radius: 6px; cursor: pointer; }}
</style>
</head>
<body>
<main>
  <h1>OXCE World Systems — Read-Only DOE &amp; History Explorer</h1>
  <p class="muted">Offline static view over committed DOE artifacts ({summary["artifacts"]} slices, {summary["total_cells"]} cells, {summary["total_parity_executions"]} parity executions). Research controls only; not a released game UI.</p>
  <div class="controls" role="region" aria-label="Filters">
    {''.join(filter_buttons)}
    <label for="search" class="visually-hidden">Search cells</label>
    <input id="search" type="search" placeholder="Filter cells, polities, scenarios...">
  </div>
  <p id="result-count" class="muted" aria-live="polite"></p>
  <div id="empty-state" class="empty-state hidden">
    <p>No cells match. Clear the search or choose a different filter.</p>
    <button type="button" id="clear-search" class="clear-btn">Clear search</button>
  </div>
  <section class="cards" aria-label="Summary cards">{''.join(cards_html)}</section>
  {''.join(sections_html)}
</main>
<script>
(function() {{
  const buttons = document.querySelectorAll('.controls .filter-btn');
  const sections = document.querySelectorAll('.artifact-section');
  const cards = document.querySelectorAll('.card');
  const search = document.getElementById('search');
  const resultCount = document.getElementById('result-count');
  const emptyState = document.getElementById('empty-state');
  const clearBtn = document.getElementById('clear-search');
  let activeKey = 'all';
  function applyFilters() {{
    const q = search.value.trim().toLowerCase();
    let matchedRows = 0;
    for (const el of sections) {{
      const matchKey = activeKey === 'all' || el.dataset.key === activeKey;
      let sectionMatched = 0;
      if (matchKey) {{
        for (const row of el.querySelectorAll('tbody tr')) {{
          const hit = q === '' || row.dataset.search.includes(q);
          row.classList.toggle('hidden', !hit);
          if (hit) {{ sectionMatched++; matchedRows++; }}
        }}
      }}
      el.classList.toggle('hidden', !matchKey || (q !== '' && sectionMatched === 0));
    }}
    for (const c of cards) {{
      c.classList.toggle('hidden', activeKey !== 'all' && c.dataset.key !== activeKey);
    }}
    resultCount.textContent = matchedRows + ' cells match';
    emptyState.classList.toggle('hidden', matchedRows > 0);
  }}
  for (const btn of buttons) {{
    btn.addEventListener('click', function() {{
      for (const b of buttons) {{
        b.classList.remove('active');
        b.setAttribute('aria-pressed', 'false');
      }}
      btn.classList.add('active');
      btn.setAttribute('aria-pressed', 'true');
      activeKey = btn.dataset.filter;
      applyFilters();
    }});
  }}
  clearBtn.addEventListener('click', function() {{
    search.value = '';
    applyFilters();
    search.focus();
  }});
  search.addEventListener('input', applyFilters);
  applyFilters();
}})();
</script>
</body>
</html>
"""


def run_self_test(ws_dir=WS_DIR):
    """Verify census coverage, deterministic loading, JSON summary, and HTML rendering."""
    loaded = load_artifacts(ws_dir=ws_dir)
    loaded_rels = {entry["relpath"] for entry in loaded}
    for path in sorted(ws_dir.rglob("results*.json")):
        rel = str(path.relative_to(ws_dir)).replace("\\", "/")
        if rel.startswith("cabin/dist/"):
            continue
        if rel not in loaded_rels and rel not in EXCLUDED:
            raise AssertionError(f"Unregistered results file not in census or EXCLUDED: {rel}")

    if len(loaded) < 18:
        raise AssertionError(f"Expected >=18 committed result artifacts, got {len(loaded)}")
    summary = build_summary(loaded)
    if summary["total_cells"] <= 0 or summary["total_parity_executions"] <= 0:
        raise AssertionError(f"Unexpected empty summary: {summary}")
    unknown_status = [item["key"] for item in summary["items"] if item["status"] == "unknown"]
    if unknown_status:
        raise AssertionError(f"Bare 'unknown' status in summary for: {unknown_status} (WP-12 / S-2 guard)")
    doc = render_html(loaded)
    if "<!DOCTYPE html>" not in doc or "OXCE World Systems" not in doc:
        raise AssertionError("Rendered HTML missing expected header")
    if render_html(loaded) != doc:
        raise AssertionError("HTML rendering is not deterministic")
    print(f"PASS: report_viewer self-test ({summary['artifacts']} artifacts, {summary['total_cells']} cells, {summary['total_parity_executions']} parity runs, {len(doc)} HTML bytes)")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Read-only static report and emergent-history viewer for oxce-world-systems."
    )
    parser.add_argument("--format", choices=["summary", "json", "html"], default="summary")
    parser.add_argument("--output", type=Path, help="Optional output file path (defaults to stdout).")
    parser.add_argument("--self-test", action="store_true", help="Run deterministic self-test and exit.")
    args = parser.parse_args(argv)

    if args.self_test:
        run_self_test()
        return 0

    loaded = load_artifacts()
    if args.format == "json":
        text = json.dumps(build_summary(loaded), indent=2) + "\n"
    elif args.format == "html":
        text = render_html(loaded)
    else:
        s = build_summary(loaded)
        lines = [
            f"OXCE World Systems Report ({s['artifacts']} artifacts, {s['total_cells']} cells, {s['total_parity_executions']} parity runs)"
        ]
        for item in s["items"]:
            lines.append(
                f"- {item['key']}: {item['title']} | status={item['status']} | cells={item['cells']} | parity={item['parity_executions']} | {item['relpath']}"
            )
        text = "\n".join(lines) + "\n"

    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
