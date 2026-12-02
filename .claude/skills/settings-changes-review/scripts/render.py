#!/usr/bin/env python3
"""Render the settings review report (.md) and the snapshot lines.

Usage: render.py <workdir> <out.md>

Reads <workdir>/rows.json (analyze.py + attribute.py) and <workdir>/review.json, which
you write after classifying:

{
  "mode": "dev" | "release",
  "target_label": "antalya-26.8",            # title: "<target_label> vs <baseline_label>"
  "baseline_label": "antalya-26.6",
  "build": "26.8.39.20001.altinityantalya",
  "sha": "<40 hex>", "ref": "antalya-26.8", "run_id": "45297178056",   # run_id optional
  "report_url": "https://.../ci_run_report.html",                      # optional
  "date": "2026-12-02",
  "class": {"<setting>": "attention" | "optimization" | "no" | "obsolete"},
  "defects": {"<setting>": "<one short sentence: which criterion fails and why>"},
  "pr_override": {"<setting>": {"repo": "ClickHouse/ClickHouse", "number": 1, "origin": null}}
}

Every row with behav=True needs a class. Rows without one default to "no".
Also writes <workdir>/snapshot_lines.txt: the suite's snapshot entries for the failed settings.
"""
import json
import os
import sys

UP, AL = "ClickHouse/ClickHouse", "Altinity/ClickHouse"
ORDER = {"attention": 0, "optimization": 1, "no": 2, "obsolete": 3}
RISK = {
    "attention": "**Attention**",
    "optimization": "Optimization on by default",
    "no": "No (default keeps old behavior)",
    "obsolete": "No (obsolete, no effect)",
}


def link(repo, n):
    short = "ClickHouse" if repo == UP else "Altinity"
    return f"[{short}#{n}](https://github.com/{repo}/pull/{n})"


def pr_cell(r, override):
    p = override.get(r["name"]) or r.get("pr") or {}
    if not p.get("number"):
        return "—"
    repo, n, orig = p["repo"], p["number"], p.get("origin")
    if orig and repo == UP:          # upstream backport PR: cite the original
        return link(UP, orig)
    cell = link(repo, n)
    if orig:
        cell += f" (← {link(UP, orig)})"
    return cell


def val(v):
    v = (v or "").strip("'").replace("\n", "\\n").replace("\t", "\\t").replace("|", "\\|")
    return f"`{v}`" if v else "`''`"


def main(d, out):
    data = json.load(open(os.path.join(d, "rows.json")))
    rv = json.load(open(os.path.join(d, "review.json")))
    base = data["baseline"]
    cls, defects, ov = rv.get("class", {}), rv.get("defects", {}), rv.get("pr_override", {})
    rows = [r for r in data["rows"] if r["kind"] != "removed"]
    removed = [r["name"] for r in data["rows"] if r["kind"] == "removed"]

    def line(r):
        c = cls.get(r["name"], "no")
        change = f"new, {val(r['target'])}" if r["kind"] == "new" else f"{val(r['base'])} → {val(r['target'])}"
        if r["name"] in defects:
            hist = "❌ see Defects"
        elif c == "obsolete":
            hist = "✅ (recorded; obsolete)"
        else:
            hist = "✅"
        return ORDER[c], r["name"], f"| `{r['name']}` | {change} | {pr_cell(r, ov)} | {RISK[c]} | {hist} |"

    dev = rv.get("mode") == "dev"
    shown = [r for r in rows if r["failed"] or r["name"] in defects] if dev else rows
    for r in shown:
        if r.get("obsolete"):
            cls.setdefault(r["name"], "obsolete")
    unclassified = [r["name"] for r in shown if r["behav"] and r["name"] not in cls]
    if unclassified:
        sys.exit(f"classify these behavior changes first (review.json 'class'): {unclassified}")
    mech = [r["name"] for r in rows if r["q3"].startswith("DEFECT") and r["name"] not in defects]
    if mech:
        sys.exit(f"analyze.py marked these DEFECT; add them to review.json 'defects' or explain why not: {mech}")
    table = sorted(line(r) for r in shown)
    n_new = sum(r["kind"] == "new" for r in rows)
    n_chg = len(rows) - n_new

    build = f"`{rv['build']}`, commit [`{rv['sha'][:11]}`](https://github.com/Altinity/ClickHouse/commit/{rv['sha']}) (`{rv['ref']}`)"
    if rv.get("run_id"):
        build += f", [CI run {rv['run_id']}](https://github.com/Altinity/ClickHouse/actions/runs/{rv['run_id']})"
    detected = "`/settings/default values`"
    if rv.get("report_url"):
        detected += f" ([CI report]({rv['report_url']}))"
    kind = "development build" if dev else "release"
    md = [f"# Settings changes review: {rv['target_label']} vs {rv['baseline_label']}", "",
          "| | |", "|---|---|",
          f"| **Build** | {build} ({kind}) |",
          f"| **Compared with** | `{base}` (`altinity/clickhouse-server:{base}`) |",
          f"| **Detected by** | {detected} |",
          f"| **Reviewed by** | QA, {rv['date']} |", "",
          "## Settings" if dev else "## All settings", ""]
    if dev:
        md.append(f"{len(shown)} settings failed the snapshot check in this run. "
                  f"In total, {len(rows)} settings differ from `{base}` ({n_new} new, {n_chg} changed); "
                  "the release review covers all of them.")
    else:
        rem = f"{len(removed)} were removed: {', '.join(f'`{x}`' for x in removed)}." if removed else "None was removed."
        md.append(f"{len(rows)} settings are new ({n_new}) or changed their default ({n_chg}). {rem}")
    md += ["", "| Setting | Change | PR | Risk on upgrade | History / compatibility |",
           "|---|---|---|---|---|"] + [t[2] for t in table] + [""]

    if defects:
        md.append(f"**{len(defects)} defect{'s' if len(defects) > 1 else ''} found.** See *Defects*.")
    else:
        md += ["**No defects found.** Every change is recorded in `SettingsChangesHistory`, and",
               f"`SET compatibility = '{base}'` restores the old value for all of them."]
    md += ["", "## Defects", ""]
    if defects:
        for n, why in sorted(defects.items()):
            md.append(f"- `{n}`: {why}")
        md.append("")
    else:
        md.append("None. A setting goes here when it fails one of the criteria in the legend: its change isn't recorded")
        md.append("in `SettingsChangesHistory`, `compatibility` doesn't restore the old value, or it changes behavior")
        md.append("without a clear, documented reason.")
        md.append("")
    md += [
        "## Legend", "",
        "Each setting answers three questions:", "",
        "1. **Source:** which PR added or changed it. The *PR* column: `ClickHouse#` is upstream, `Altinity#` is Altinity.",
        f"2. **Risk:** can it affect users who upgrade from `{base}`? The *Risk on upgrade* column.",
        f"3. **History:** is it recorded in `SettingsChangesHistory`, so that `SET compatibility = '{base}'` restores the old value? The *History / compatibility* column.",
        "", "*Risk on upgrade* values:", "",
        "- **Attention:** the default changes behavior in a way users can notice: different results, output, errors or resource use. The change is intended and documented in the PR and in `SettingsChangesHistory`, and `compatibility` reverts it.",
        "- **Optimization on by default:** the default turns on a new optimization. Query results shouldn't change. The risk is a bug or a slowdown in a new code path. `compatibility` turns it off.",
        "- **No:** the default keeps the old behavior.",
        "", "A setting is a defect, and goes to *Defects*, when its change isn't recorded, when `compatibility` doesn't restore",
        "the old value, or when it changes behavior without a clear, documented reason.", "",
        "## How this was checked", "",
        f"- Defaults were read from `system.settings` with `clickhouse local`: the baseline from `altinity/clickhouse-server:{base}`,",
        f"  the build from the `clickhouse-common-static` package of commit `{rv['sha'][:11]}` (`GIT_HASH` verified).",
        f"- On the build, every setting was read again after `SET compatibility = '{base}'` and compared with the baseline default.",
        "- Each setting was matched to its `system.settings_changes` entry. The PR comes from the commit that added that entry",
        "  in `src/Core/SettingsChangesHistory.cpp` (`git log -S` and `git blame`), resolved through the GitHub API. For backports, the table cites the original PR.",
        "",
    ]
    open(out, "w", encoding="utf-8").write("\n".join(md))

    with open(os.path.join(d, "snapshot_lines.txt"), "w", encoding="utf-8") as f:
        for r in sorted(rows, key=lambda r: r["name"]):
            if r["failed"] and r["snapshot"] is not None:
                f.write(f"{r['name']} = r\"\"\"'{r['snapshot'].rstrip()}'\"\"\"\n\n")
    print(f"{out}: {len(table)} rows, {len(defects)} defects")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
