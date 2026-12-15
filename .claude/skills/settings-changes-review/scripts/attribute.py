#!/usr/bin/env python3
"""Find the PR that added or changed each setting.

Usage: attribute.py <workdir> <clickhouse_repo> <sha> [--only-failed]

For each row in rows.json:
  - Setting with a history entry newer than the baseline: locate the entry line in
    src/Core/SettingsChangesHistory.cpp at <sha> (inside the bucket of that version),
    then take two candidates: `git blame` of the line and the oldest `git log -S` commit
    that introduced the exact line.
  - New setting without history: oldest `git log -S` adding `<name>,` to the settings sources.
Each commit is resolved to a PR through the GitHub API (ClickHouse/ClickHouse first, then
Altinity/ClickHouse). "Backport #N" commits cite the original upstream PR.

Adds row["pr"] = {repo, number, title, author, origin, commit, how, needs_check} to rows.json.
needs_check is True when blame and log -S disagree or nothing resolved: verify by hand.
"""
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HIST = "src/Core/SettingsChangesHistory.cpp"
SOURCES = ["src/Core/Settings.cpp", "src/Core/FormatFactorySettings.h"]
UP, AL = "ClickHouse/ClickHouse", "Altinity/ClickHouse"


def git(repo, *a):
    return subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True).stdout


def gh(path):
    r = subprocess.run(["gh", "api", path], capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None


def session_lines(text):
    """(line_no, bucket, line) for entries of getSettingsChangesHistory (Session) only."""
    out, bucket, on = [], None, False
    for i, ln in enumerate(text.split("\n"), 1):
        if "getSettingsChangesHistory()" in ln:
            on = True
        elif "getMergeTreeSettingsChangesHistory" in ln:
            on = False
        if not on:
            continue
        m = re.search(r'addSettingsChanges\(\s*settings_changes_history,\s*"([^"]+)"', ln)
        if m:
            bucket = m.group(1)
        out.append((i, bucket, ln))
    return out


# Commits that move or re-sync lines rather than introduce them.
NOISE = re.compile(r"\bsync\b|merge|\bmove|duplicate|revert|clean ?up|rebase|conflict|fix (the )?build", re.I)


def split_top(s):
    """Split a C++ initializer on top-level commas (strings and brackets respected)."""
    parts, depth, cur, q, i = [], 0, "", None, 0
    while i < len(s):
        ch = s[i]
        if q:
            cur += ch
            if ch == "\\" and i + 1 < len(s):
                cur += s[i + 1]; i += 2; continue
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch; cur += ch
        elif ch in "([{":
            depth += 1; cur += ch
        elif ch in ")]}":
            depth -= 1; cur += ch
        elif ch == "," and depth == 0:
            parts.append(cur.strip()); cur = ""
        else:
            cur += ch
        i += 1
    if cur.strip():
        parts.append(cur.strip())
    return parts


_pr_cache = {}


def resolve_commit(sha):
    if sha in _pr_cache:
        return _pr_cache[sha]
    msg = git(REPO, "log", "-1", "--format=%s", sha).strip()
    res = None
    m = re.match(r"(?:Backport|Cherry pick) #(\d+) to [\w.-]+: (.*)", msg)
    if m:  # upstream robot backport: cite the original PR
        res = {"repo": UP, "number": int(m.group(1)), "title": m.group(2), "author": None, "origin": None}
    else:
        for repo in (UP, AL):
            pulls = [p for p in (gh(f"repos/{repo}/commits/{sha}/pulls") or []) if p.get("merged_at")]
            # The API also lists later PRs whose branch contains the commit; prefer the PR into
            # master/main, then the earliest merged.
            pulls.sort(key=lambda p: (p["base"]["ref"] not in ("master", "main"), p["merged_at"]))
            if pulls:
                p = pulls[0]
                res = {"repo": repo, "number": p["number"], "title": p["title"], "author": p["user"]["login"]}
                break
        if res is None:
            m = re.search(r"\(#(\d+)\)\s*$", msg) or re.search(r"Merge pull request #(\d+)", msg)
            if m:
                res = {"repo": AL if "Merge pull request" in msg else UP, "number": int(m.group(1)),
                       "title": msg, "author": None}
        if res is not None and res["repo"] == UP:
            m = re.match(r"(?:Backport|Cherry pick) #(\d+) to [\w.-]+: (.*)", res["title"])
            if m:  # upstream backport PR: cite the original
                res.update(number=int(m.group(1)), title=m.group(2))
        if res is not None:
            m = re.search(r"(?:[Bb]ackport|\bport)\b[^#]{0,12}#(\d+)", res["title"])
            res["origin"] = int(m.group(1)) if m and res["repo"] == AL else None
    if res is not None:
        res["history_only"] = bool(re.search(r"SettingsChangesHistory|settings.changes.history|compatibility history", msg, re.I))
    _pr_cache[sha] = res
    return res


def attribute(row):
    """New setting -> the PR that declared it. Changed default -> the PR that wrote the history entry."""
    name = row["name"]
    cands = {}
    if row["entries"]:
        ver = row["entries"][0]["version"]
        hit = [(i, ln) for i, b, ln in LINES if b == ver and re.search(r'\{\s*"%s"\s*,' % re.escape(name), ln)]
        if hit:
            i, ln = hit[0]
            cands["blame"] = git(REPO, "blame", "--porcelain", "-L", f"{i},{i}", SHA, "--", HIST).split(" ", 1)[0]
            f = split_top(ln.strip().lstrip("{"))
            needle = '{"%s", %s, %s,' % (name, f[1], f[2]) if len(f) >= 3 else ln.strip()
            logs = git(REPO, "log", "--format=%H", "-S", needle, SHA, "--", HIST).split()
            if logs:
                cands["history"] = logs[-1]
    if row["kind"] == "new":
        rx = r"DECLARE[A-Z_]*\([[:space:]]*[A-Za-z0-9_:]*,[[:space:]]*%s," % name
        logs = git(REPO, "log", "--format=%H", "-G", rx, SHA, "--", *SOURCES).split()
        if logs:
            cands["declare"] = logs[-1]
    order = ("declare", "history", "blame") if row["kind"] == "new" else ("history", "blame", "declare")
    commit = next((cands[k] for k in order if k in cands), None)
    pr = resolve_commit(commit) if commit else None
    prs = {k: resolve_commit(c) for k, c in cands.items()}
    keys = {(p["repo"], p["number"]) for p in prs.values() if p}
    noisy = bool(pr and NOISE.search(pr.get("title") or ""))
    needs = pr is None or len(keys) > 1 or noisy or bool(pr and pr.get("history_only"))
    alt = sorted({f"{p['repo']}#{p['number']}" for p in prs.values() if p} - ({f"{pr['repo']}#{pr['number']}"} if pr else set()))
    return name, dict(pr or {}, commit=commit, how=cands, others=alt, needs_check=needs)


def main(d, only_failed):
    global REPO, SHA, LINES
    rows = json.load(open(os.path.join(d, "rows.json")))
    if git(REPO, "cat-file", "-t", SHA).strip() != "commit":
        subprocess.run(["git", "-C", REPO, "fetch", "origin", SHA], check=True)
    LINES = session_lines(git(REPO, "show", f"{SHA}:{HIST}"))
    todo = [r for r in rows["rows"] if r["kind"] != "removed" and (r["failed"] or not only_failed)]
    with ThreadPoolExecutor(8) as ex:
        res = dict(ex.map(attribute, todo))
    for r in rows["rows"]:
        if r["name"] in res:
            r["pr"] = res[r["name"]]
    json.dump(rows, open(os.path.join(d, "rows.json"), "w"), indent=1)
    for n, p in sorted(res.items()):
        flag = f"  <-- check (also {', '.join(p['others'])})" if p["needs_check"] and p["others"] else "  <-- check" if p["needs_check"] else ""
        print(f"{n}\t{p.get('repo')}#{p.get('number')}\t{(p.get('title') or '')[:70]}{flag}")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    REPO, SHA = sys.argv[2], sys.argv[3]
    main(sys.argv[1], "--only-failed" in sys.argv)
