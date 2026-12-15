#!/usr/bin/env python3
"""Pick the baseline release for a build version.

Usage: baseline.py <version>        e.g. 26.8.39.20001.altinityantalya

Rule: the last release a user of that line would have installed.
  - The line (major.minor) already has a release older than <version>
    -> the newest such release of the same line (patch / dev build).
  - Otherwise -> the newest release of the previous line (first release of a line).
Only tags of the same family (altinityantalya, altinitystable, ...) count.
Releases come from Docker Hub altinity/clickhouse-server (release tags never move).

Prints JSON: baseline, image, compat, reason, same_line.
"""
import json
import re
import sys
import urllib.request


def vkey(v):
    return tuple(int(x) for x in re.match(r"(\d+)\.(\d+)\.(\d+)\.(\d+)", v).groups())


def tags(family):
    url = f"https://hub.docker.com/v2/repositories/altinity/clickhouse-server/tags?page_size=100&name={family}"
    out = []
    while url:
        with urllib.request.urlopen(url, timeout=60) as r:
            d = json.load(r)
        out += [t["name"] for t in d["results"]]
        url = d.get("next")
    pat = re.compile(r"^\d+\.\d+\.\d+\.\d+\." + re.escape(family) + "$")
    return sorted({t for t in out if pat.match(t)}, key=vkey)


def main(version):
    family = version.split(".", 4)[4]
    v = vkey(version)
    rel = [t for t in tags(family) if vkey(t) < v]
    same = [t for t in rel if vkey(t)[:2] == v[:2]]
    if same:
        b, reason = same[-1], f"newest {v[0]}.{v[1]} release older than {version}"
    else:
        prev = [t for t in rel if vkey(t)[:2] < v[:2]]
        if not prev:
            sys.exit(f"no {family} release older than {version}")
        b, reason = prev[-1], f"no {v[0]}.{v[1]} release yet; newest release of the previous line"
    print(json.dumps({
        "baseline": b,
        "image": f"altinity/clickhouse-server:{b}",
        "compat": b,
        "same_line": bool(same),
        "reason": reason,
    }, indent=1))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
