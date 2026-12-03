#!/usr/bin/env python3
"""Build failure matrices for a release branch from the CI database (DB-first).

This supersedes the HTML-parsing flow (fetch_runs.sh + parse_report.py +
cross_reference.py). It is being built incrementally:

  Step 1 (this file, so far): resolve the MasterCI runs to analyze via `gh`.
  Step 2: Stateless/Integration test x run matrix from `gh-data`.checks.
  Step 3: Regression scenario x run matrix from `gh-data`.clickhouse_regression_results.
  Step 4: optional CVE section + CONSISTENT/FLAKY verdict.

Usage:
    branch_matrix.py <branch> [--last N] [--exclude 849,845]

`gh` must be authenticated to Altinity/ClickHouse.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

DB_HOST = "https://github-checks.internal.tenant-a.staging.altinity.cloud:8443"
DB_USER = "robot"

# A "real" test name is a Stateless (NNNNN_...) or Integration (test.py::) test.
# Everything else in checks-fails (e.g. "Server died", "Hung check failed",
# "Killed by signal", "Fatal message ...") is run-level instability, shown apart.
_STATELESS_RE = re.compile(r"^\d{5}_")


def _is_real_test(name: str) -> bool:
    return bool(_STATELESS_RE.match(name)) or "test.py::" in name or name.startswith("test_")


def db_query(sql: str, password: str) -> list[list[str]]:
    """Run a query over the CI DB HTTP API and return rows as lists of cells."""
    out = subprocess.check_output([
        "curl", "-sk", f"{DB_HOST}/?user={DB_USER}&password={password}",
        "--data-binary", sql + "\nFORMAT TabSeparated",
    ]).decode("utf-8", errors="replace")
    return [line.split("\t") for line in out.splitlines() if line]


def resolve_runs(branch: str, last: int, exclude: set[int]) -> list[dict]:
    """Return the runs to analyze, newest first.

    Strategy: pull recent MasterCI (master.yml) runs, drop still-running ones,
    take the newest `last` completed runs (the analysis window), then remove any
    run numbers in `exclude`. Exclusion is applied AFTER taking the window, so
    `--last 6 --exclude 849` yields the 6-run window minus #849 (== 5 runs).
    """
    per_page = max(last + 10, 20)
    raw = subprocess.check_output([
        "gh", "api", "-H", "Accept: application/vnd.github+json",
        f"repos/Altinity/ClickHouse/actions/workflows/master.yml/runs"
        f"?branch={branch}&per_page={per_page}",
    ])
    payload = json.loads(raw)
    runs = [
        {
            "number": r["run_number"],
            "id": r["id"],
            "sha": r["head_sha"],
            "created_at": r["created_at"],
            "status": r["status"],
            "conclusion": r.get("conclusion") or "in_progress",
            "title": r["display_title"],
        }
        for r in payload.get("workflow_runs", [])
    ]
    # Newest first (the API already returns this order, but be explicit).
    runs.sort(key=lambda r: r["created_at"], reverse=True)

    completed = [r for r in runs if r["status"] == "completed"]
    skipped_in_progress = [r for r in runs if r["status"] != "completed"]

    window = completed[:last]
    selected = [r for r in window if r["number"] not in exclude]
    dropped = [r for r in window if r["number"] in exclude]

    return {
        "selected": selected,
        "dropped": dropped,
        "skipped_in_progress": skipped_in_progress,
    }


def _sql_in(values) -> str:
    return ", ".join("'" + v.replace("'", "") + "'" for v in values)


# The `checks` table has NO run_id — it is keyed by commit_sha, and a commit can be
# built/tested by several workflows (MasterCI, ReleaseBranchCI, ...) sharing the same
# head SHA. The workflow name lives in report_url as `name_0=<workflow>`, so we scope
# to MasterCI to avoid pulling e.g. ReleaseBranchCI's darwin build failures into a run.
MASTERCI_FILTER = "report_url LIKE '%name_0=MasterCI%'"


def checks_matrix(runs: list[dict], password: str) -> dict:
    """Query `gh-data`.checks for the selected runs and build test x run data.

    Returns dict with:
      cell[(sha, test_name)] = (fails, oks)   for every test that FAILed in >=1 run
      job_fail[(sha, check_name)] = True       job-level failures with no failing test
    """
    shas = [r["sha"] for r in runs]
    in_shas = _sql_in(shas)

    rows = db_query(
        f"""
        SELECT commit_sha, test_name,
               sum(test_status='FAIL') AS fails,
               sum(test_status='OK')   AS oks
        FROM `gh-data`.checks
        WHERE commit_sha IN ({in_shas}) AND {MASTERCI_FILTER}
          AND test_name IN (
              SELECT test_name FROM `gh-data`.checks
              WHERE commit_sha IN ({in_shas}) AND {MASTERCI_FILTER}
                AND test_status='FAIL' AND test_name != ''
          )
        GROUP BY commit_sha, test_name
        """,
        password,
    )
    cell: dict[tuple[str, str], tuple[int, int]] = {}
    tests: set[str] = set()
    for sha, test, fails, oks in rows:
        cell[(sha, test)] = (int(fails), int(oks))
        tests.add(test)

    # Job-level failures with no failing test row (e.g. "Install packages (arm_release)").
    job_rows = db_query(
        f"""
        SELECT commit_sha, check_name
        FROM `gh-data`.checks
        WHERE commit_sha IN ({in_shas}) AND {MASTERCI_FILTER}
          AND check_status IN ('failure','error')
        GROUP BY commit_sha, check_name
        HAVING sum(test_status='FAIL') = 0
        """,
        password,
    )
    job_fail: dict[tuple[str, str], bool] = {}
    jobs: set[str] = set()
    for sha, check in job_rows:
        job_fail[(sha, check)] = True
        jobs.add(check)

    return {"cell": cell, "tests": tests, "job_fail": job_fail, "jobs": jobs}


def _state(fails: int, oks: int) -> str:
    """Cell state code: F=failed, P=passed, N=not run."""
    if fails > 0:
        return "F"
    if oks > 0:
        return "P"
    return "N"


# Cell glyphs per output format. txt uses width-1 glyphs + ANSI color so columns
# align in a monospace terminal (the md emojis ❌/✅ are width-2 and break alignment).
_SYM = {
    "md": {"F": "❌", "P": "✅", "N": "—"},
    "txt": {"F": "\033[31m✗\033[0m", "P": "\033[32m✓\033[0m", "N": "\033[2m·\033[0m"},
}
LEGEND = {"md": "Legenda: ❌ Falhou · ✅ Passou · — não rodou.",
          "txt": "Legenda: \033[31m✗\033[0m Falhou  \033[32m✓\033[0m Passou  \033[2m·\033[0m não rodou."}


def render_grid(label_headers: list[str], col_headers: list[str],
                rows: list[tuple[list[str], list[str]]], fmt: str) -> str:
    """Render a grid. rows = [(label_values, state_codes), ...]. fmt = 'md' | 'txt'."""
    sym = _SYM[fmt]
    if fmt == "md":
        out = ["| " + " | ".join(label_headers + col_headers) + " |"]
        out.append("|" + "|".join(["---"] * (len(label_headers) + len(col_headers))) + "|")
        if not rows:
            out.append("| _nenhum_ |" + " |" * (len(label_headers) + len(col_headers) - 1))
        for labels, states in rows:
            lbl = [f"`{x}`" for x in labels]
            out.append("| " + " | ".join(lbl + [sym[s] for s in states]) + " |")
        return "\n".join(out)

    # txt: fixed-width columns, everything LEFT-aligned so the header char and the
    # symbol below it start at the same offset (symbols carry zero-width ANSI codes,
    # so pad by their VISIBLE width of 1, not len()).
    GAP = "  "
    lw = [max(len(label_headers[i]), max((len(r[0][i]) for r in rows), default=0))
          for i in range(len(label_headers))]
    fw = max((len(h) for h in col_headers), default=1)

    def line(label_cells: list[str], col_cells: list[str]) -> str:
        lp = GAP.join(label_cells[i].ljust(lw[i]) for i in range(len(lw)))
        return lp + GAP + GAP.join(col_cells)

    out = [line(label_headers, [h.ljust(fw) for h in col_headers])]
    if not rows:
        out.append("  (nenhum)")
    for labels, states in rows:
        col_cells = [sym[s] + " " * (fw - 1) for s in states]  # glyph vis-width = 1
        out.append(line(labels, col_cells))
    return "\n".join(out)


def render_checks(runs: list[dict], data: dict, fmt: str = "txt") -> str:
    cols = runs  # newest first
    col_headers = [f"#{r['number']}" for r in cols]

    def rows_for(names: set[str]) -> list[tuple[list[str], list[str]]]:
        def failcount(t):
            return sum(1 for r in cols if data["cell"].get((r["sha"], t), (0, 0))[0] > 0)
        rows = []
        for t in sorted(names, key=lambda t: (-failcount(t), t)):
            states = [_state(*data["cell"].get((r["sha"], t), (0, 0))) for r in cols]
            rows.append(([t], states))
        return rows

    real = {t for t in data["tests"] if _is_real_test(t)}
    pseudo = data["tests"] - real

    lines = ["## Tabela 1 — Stateless / Integration (teste × run)", "", LEGEND[fmt], ""]
    lines.append(render_grid(["Teste"], col_headers, rows_for(real), fmt))

    if pseudo:
        lines += ["", "### Instabilidade de run (server died / hung / signals — não é teste específico)", ""]
        lines.append(render_grid(["Teste"], col_headers, rows_for(pseudo), fmt))

    if data["jobs"]:
        lines += ["", "### Falhas em nível de job (sem teste — ex. install/build)", ""]
        jrows = []
        for j in sorted(data["jobs"]):
            states = ["F" if data["job_fail"].get((r["sha"], j)) else "N" for r in cols]
            jrows.append(([j], states))
        lines.append(render_grid(["Job"], col_headers, jrows, fmt))

    return "\n".join(lines)


def _leaves(paths: list[str]) -> list[str]:
    """Return paths that are not a strict prefix (P + '/') of any other path.

    The regression table stores every level of the test tree (ancestors as
    'Error', leaves as 'Fail'); the report shows only the leaves.
    """
    return [p for p in paths if not any(q != p and q.startswith(p + "/") for q in paths)]


def regression_matrix(runs: list[dict], password: str) -> dict:
    """Query clickhouse_regression_results and build (arch, scenario) x run data.

    Rows are tied to a run by the run_id embedded in job_url (NOT commit_hash).
    """
    ids = [str(r["id"]) for r in runs]
    in_ids = _sql_in(ids)
    extract = "extract(job_url, 'runs/([0-9]+)')"

    # Keep only the LAST attempt of each job (run, arch, job_name) -> max(job_retry),
    # so a scenario fixed on a rerun is not reported as failed.
    last_attempt = f"""({extract}, architecture, job_name, job_retry) IN (
            SELECT {extract}, architecture, job_name, max(job_retry)
            FROM `gh-data`.clickhouse_regression_results
            WHERE {extract} IN ({in_ids})
            GROUP BY {extract}, architecture, job_name
        )"""

    # Pass 1: all failing nodes (Fail or Error) per run/arch/job, last attempt only.
    fail_rows = db_query(
        f"""
        SELECT {extract} AS run_id, architecture, job_name, test_name
        FROM `gh-data`.clickhouse_regression_results
        WHERE {extract} IN ({in_ids}) AND result IN ('Fail','Error') AND test_name != ''
          AND {last_attempt}
        GROUP BY run_id, architecture, job_name, test_name
        """,
        password,
    )
    # Reduce to leaves per (run, arch, job).
    groups: dict[tuple[str, str, str], list[str]] = {}
    for run_id, arch, job, test in fail_rows:
        groups.setdefault((run_id, arch, job), []).append(test)

    failing_leaf: set[tuple[str, str, str, str]] = set()  # (run_id, arch, job, leaf)
    rows: set[tuple[str, str, str]] = set()               # (arch, job, leaf)
    leaf_paths: set[str] = set()
    for (run_id, arch, job), paths in groups.items():
        for leaf in _leaves(paths):
            failing_leaf.add((run_id, arch, job, leaf))
            rows.add((arch, job, leaf))
            leaf_paths.add(leaf)

    # Pass 2: OK vs fail counts for those leaf paths, to tell "passed" from "not run".
    cell: dict[tuple[str, str, str, str], tuple[int, int]] = {}
    if leaf_paths:
        cnt_rows = db_query(
            f"""
            SELECT {extract} AS run_id, architecture, job_name, test_name,
                   sum(result IN ('Fail','Error')) AS fails,
                   sum(result = 'OK')               AS oks
            FROM `gh-data`.clickhouse_regression_results
            WHERE {extract} IN ({in_ids}) AND test_name IN ({_sql_in(leaf_paths)})
              AND {last_attempt}
            GROUP BY run_id, architecture, job_name, test_name
            """,
            password,
        )
        for run_id, arch, job, test, fails, oks in cnt_rows:
            cell[(run_id, arch, job, test)] = (int(fails), int(oks))

    return {"cell": cell, "rows": rows, "failing_leaf": failing_leaf}


def _reg_states(runs: list[dict], data: dict, arch: str, job: str, leaf: str) -> list[str]:
    states = []
    for r in runs:
        key = (str(r["id"]), arch, job, leaf)
        if key in data["failing_leaf"]:
            states.append("F")
        else:
            f, o = data["cell"].get(key, (0, 0))
            states.append(_state(f, o))
    return states


def render_regression(runs: list[dict], data: dict, fmt: str = "txt") -> str:
    cols = runs
    col_headers = [f"#{r['number']}" for r in cols]

    def failcount(arch, job, leaf):
        return sum(1 for r in cols if (str(r["id"]), arch, job, leaf) in data["failing_leaf"])

    rows = []
    for arch, job, leaf in sorted(data["rows"], key=lambda k: (-failcount(*k), k[0], k[2])):
        rows.append(([arch, leaf], _reg_states(runs, data, arch, job, leaf)))

    lines = ["## Tabela 2 — Regression / TestFlows (cenário × run)", "",
             LEGEND[fmt] + "  (só folhas da árvore)", ""]
    lines.append(render_grid(["Arch", "Cenário"], col_headers, rows, fmt))
    return "\n".join(lines)


def classify(states: list[str]) -> str | None:
    """Classify a newest->oldest vector of 'F'/'P'/'N' state codes.

    Returns one of CONSISTENTE / REGRESSÃO RECENTE / FLAKY / ISOLADA, or None if
    it never failed. 'N' (not run) cells are ignored for the pattern.
    """
    nn = [s for s in states if s != "N"]
    fails = nn.count("F")
    if fails == 0:
        return None
    if fails == len(nn):
        return "CONSISTENTE"
    # Recent regression: fails in the >=2 newest runs, then cleanly passes in older
    # ones. A single newest-run failure is indistinguishable from isolated, so it
    # needs at least two consecutive recent failures to qualify.
    first_ok = next((i for i, s in enumerate(nn) if s == "P"), None)
    if fails >= 2 and nn[0] == "F" and first_ok is not None and all(s == "P" for s in nn[first_ok:]):
        return "REGRESSÃO RECENTE"
    if fails >= 2:
        return "FLAKY"
    return "ISOLADA"


def render_summary(runs: list[dict], checks: dict, reg: dict) -> str:
    cols = runs
    buckets: dict[str, list[str]] = {
        "CONSISTENTE": [], "REGRESSÃO RECENTE": [], "FLAKY": [], "ISOLADA": [],
    }

    # Stateless/Integration real tests.
    for t in {x for x in checks["tests"] if _is_real_test(x)}:
        states = [_state(*checks["cell"].get((r["sha"], t), (0, 0))) for r in cols]
        cat = classify(states)
        if cat:
            buckets[cat].append(f"teste `{t}`")

    # Regression leaves.
    for arch, job, leaf in reg["rows"]:
        cat = classify(_reg_states(cols, reg, arch, job, leaf))
        if cat:
            buckets[cat].append(f"regression [{arch}] `{leaf}`")

    n = len(cols)
    lines = ["## Veredito\n"]
    order = [
        ("CONSISTENTE", f"Falharam em TODAS as {n} runs — provável regressão/bug, tratar antes do release"),
        ("REGRESSÃO RECENTE", "Falham nas runs recentes mas passavam nas mais antigas — regressão introduzida na janela; achar o commit"),
        ("FLAKY", "Falham de forma intermitente — monitorar / candidato a xfail"),
        ("ISOLADA", "Falharam uma vez só — registrar e comparar na próxima run"),
    ]
    any_out = False
    for cat, desc in order:
        items = sorted(buckets[cat])
        lines.append(f"### {cat} ({len(items)}) — {desc}")
        if items:
            any_out = True
            lines.extend(f"- {it}" for it in items)
        else:
            lines.append("- _nenhum_")
        lines.append("")
    if not any_out:
        lines.append("_Nenhuma falha em nenhuma run analisada._")
    return "\n".join(lines)


def _parse_exclude(value: str | None) -> set[int]:
    if not value:
        return set()
    return {int(x) for x in value.replace(" ", "").split(",") if x}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("branch", help="release branch, e.g. stable-25.8")
    ap.add_argument("--last", type=int, default=6, help="size of the run window (default 6)")
    ap.add_argument("--exclude", help="comma-separated run NUMBERS to drop, e.g. 849,845")
    ap.add_argument("--db-password", help="CI DB password (or set CH_CI_PASSWORD env)")
    ap.add_argument("--runs-only", action="store_true", help="only resolve runs (Step 1), skip DB queries")
    ap.add_argument("--format", choices=["txt", "md"], default="txt",
                    help="txt = aligned monospace for the terminal (default); md = markdown tables")
    args = ap.parse_args()

    res = resolve_runs(args.branch, args.last, _parse_exclude(args.exclude))

    for r in res["skipped_in_progress"]:
        print(f"skipped (in_progress): #{r['number']}  {r['id']}  {r['title'][:50]}", file=sys.stderr)
    for r in res["dropped"]:
        print(f"excluded by --exclude:  #{r['number']}  {r['conclusion']}  {r['title'][:50]}", file=sys.stderr)

    runs = res["selected"]
    fmt = args.format

    print(f"# Monitor de falhas MasterCI — {args.branch} (mais recente → mais antiga)\n")
    if fmt == "md":
        print("| # | run_id | commit | data | conclusion |")
        print("|---|--------|--------|------|------------|")
        for r in runs:
            url = f"https://github.com/Altinity/ClickHouse/actions/runs/{r['id']}"
            print(f"| [{r['number']}]({url}) | `{r['id']}` | `{r['sha'][:9]}` | {r['created_at'][:10]} | {r['conclusion']} |")
    else:
        print(f"{'#':>5}  {'run_id':<12}  {'commit':<10}  {'data':<10}  conclusion")
        for r in runs:
            print(f"{r['number']:>5}  {r['id']:<12}  {r['sha'][:9]:<10}  {r['created_at'][:10]:<10}  {r['conclusion']}")

    if args.runs_only:
        return

    password = args.db_password or os.environ.get("CH_CI_PASSWORD")
    if not password:
        print("\n(!) DB password not provided; skipping tables. Pass --db-password or set CH_CI_PASSWORD.", file=sys.stderr)
        return

    data = checks_matrix(runs, password)
    print("\n" + render_checks(runs, data, fmt))

    reg = regression_matrix(runs, password)
    print("\n" + render_regression(runs, reg, fmt))

    print("\n" + render_summary(runs, data, reg))


if __name__ == "__main__":
    main()
