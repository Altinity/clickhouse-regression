#!/usr/bin/env python3
"""Diff target vs baseline settings and run the mechanical checks (Q3).

Usage: analyze.py <workdir> <baseline_version> [failed_name ...]

Reads base.jsonl, target.jsonl, compat.jsonl, changes.jsonl (from dump.sh).
Writes <workdir>/rows.json and prints a summary.

Per setting:
  kind        new | changed | removed
  behav       True when SET compatibility=<baseline> gives a value different from the
              new default, i.e. the history says the default changes behavior.
  entries     system.settings_changes entries newer than the baseline
  q3          ok | DEFECT:<why> | check:<why>   (mechanical part of question 3)
  suggest     no | review     (review = behav change: Attention or Optimization, you decide)
"""
import json
import os
import re
import sys

# Never reported: their auto(N) default depends on the machine's CPU count.
IGNORE = {"max_threads", "max_alter_threads", "max_final_threads", "max_parsing_threads"}


def vkey(v):
    return tuple(int(x) for x in re.findall(r"\d+", v.split(".altinity")[0]))


def norm(v):
    v = (v or "").strip()
    if len(v) >= 2 and v[0] == v[-1] == "'":
        v = v[1:-1]
    return v


def load(path):
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            out[p[0]] = p[1:]
    return out


def main(d, baseline, failed):
    base = load(os.path.join(d, "base.jsonl"))
    tgt = load(os.path.join(d, "target.jsonl"))
    comp = load(os.path.join(d, "compat.jsonl"))
    bk = vkey(baseline)
    hist = {}
    with open(os.path.join(d, "changes.jsonl"), encoding="utf-8") as f:
        for line in f:
            ver, name, prev, new, reason = json.loads(line)
            hist.setdefault(name, []).append({"version": ver, "previous": prev, "new": new, "reason": reason})

    rows = []
    names = (set(tgt) | set(base)) - IGNORE
    for n in sorted(names):
        if n in tgt and n in base:
            if norm(tgt[n][0]) == norm(base[n][0]):
                continue
            kind = "changed"
        elif n in tgt:
            kind = "new"
        else:
            kind = "removed"
        dt = tgt[n][0] if n in tgt else None
        db = base[n][0] if n in base else None
        c = comp[n][0] if n in comp else None
        newer = sorted((h for h in hist.get(n, []) if vkey(h["version"]) > bk),
                       key=lambda h: vkey(h["version"]), reverse=True)
        older = [h for h in hist.get(n, []) if vkey(h["version"]) <= bk]
        behav = kind != "removed" and norm(c) != norm(dt)
        obsolete = n in tgt and bool(tgt[n][3])
        if obsolete:
            behav = False
            q3 = "ok:obsolete, no effect (compat does not apply to obsolete settings)"
        elif kind == "changed":
            if norm(c) == norm(db):
                q3 = "ok"
            elif not newer:
                q3 = "DEFECT:change not recorded in settings_changes_history; compat keeps the new value"
                if older:
                    q3 += f" (entry sits in bucket {older[-1]['version']}, not newer than the baseline: edited in place?)"
            elif any(norm(h["previous"]) == norm(c) for h in newer):
                q3 = (f"check:compat gives {c!r}, baseline default is {db!r}; history records previous {c!r}. "
                      "Confirm the value's meaning changed (old value behaves like the compat value), else DEFECT")
            else:
                q3 = f"DEFECT:compat gives {c!r}, baseline default is {db!r}"
        elif kind == "new":
            q3 = "ok" if behav else "check:new setting, compat keeps the default; confirm the default keeps the old behavior"
        else:
            q3 = "check:removed setting; confirm it was made obsolete (MAKE_OBSOLETE) rather than deleted"
        auto_eq = norm(dt).startswith("auto(") and norm(newer[0]["new"] if newer else "") in ("0", "auto")
        if newer and kind != "removed" and not obsolete and not auto_eq and norm(newer[0]["new"]) != norm(dt):
            q3 += f" | check:newest history entry says new value {newer[0]['new']!r}, default is {dt!r}"
        rows.append({
            "name": n, "kind": kind, "base": db, "target": dt, "compat": c,
            "type": tgt[n][1] if n in tgt else base[n][1],
            "tier": tgt[n][2] if n in tgt else base[n][2],
            "snapshot": tgt[n][4] if n in tgt else None, "obsolete": obsolete,
            "behav": behav, "entries": newer, "q3": q3,
            "suggest": "review" if behav else "no",
            "failed": n in failed,
        })
    json.dump({"baseline": baseline, "rows": rows, "failed": sorted(failed)},
              open(os.path.join(d, "rows.json"), "w"), indent=1)

    cnt = lambda f: sum(1 for r in rows if f(r))
    print(f"new {cnt(lambda r: r['kind'] == 'new')}, changed {cnt(lambda r: r['kind'] == 'changed')}, "
          f"removed {cnt(lambda r: r['kind'] == 'removed')}; behavior change {cnt(lambda r: r['behav'])}")
    missing = sorted(set(failed) - {r["name"] for r in rows} - IGNORE)
    if missing:
        print("failed in the report but equal to the baseline (snapshot older than baseline?):", missing)
    quiet = sum(1 for r in rows if r["q3"].startswith("check:new setting") and not r["failed"])
    print(f"{quiet} other new settings keep their default under compat (q3 'check:new setting'): "
          "skim rows.json for any whose default could change behavior")
    for r in rows:
        if r["failed"] or not (r["q3"].startswith("ok") or r["q3"].startswith("check:new setting")):
            print(f"  {r['name']}: {r['kind']} {r['base']!r} -> {r['target']!r}, compat {r['compat']!r}: {r['q3']}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], set(sys.argv[3:]))
