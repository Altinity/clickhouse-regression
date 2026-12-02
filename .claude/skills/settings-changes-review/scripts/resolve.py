#!/usr/bin/env python3
"""Resolve what to review from a CI report URL (or a branch + sha).

Usage:
  resolve.py <ci_run_report.html URL>
  resolve.py --ref <branch> <sha>
  resolve.py --pr <number> <sha>

Prints JSON: kind, branch/pr, sha, run_id, s3_prefix, version, failed (list of
setting names that failed `/settings/default values` in the report, [] when no
report was given).
"""
import json
import re
import sys
import urllib.request

BUCKET = "https://altinity-build-artifacts.s3.amazonaws.com"


def get(url):
    with urllib.request.urlopen(url, timeout=120) as r:
        return r.read().decode("utf-8", "replace")


def version_from_s3(prefix):
    for job in ("build_arm_release", "build_amd_release"):
        xml = get(f"{BUCKET}/?list-type=2&prefix={prefix}/{job}/")
        m = re.search(r"clickhouse-common-static-([0-9][^<]*?)-(?:arm64|amd64)\.tgz</Key>", xml)
        if m:
            return m.group(1)
    return None


def main(argv):
    out = {"failed": [], "run_id": None}
    if argv[0] == "--ref":
        out.update(kind="REF", branch=argv[1], sha=argv[2])
        out["s3_prefix"] = f"REFs/{argv[1]}/{argv[2]}"
    elif argv[0] == "--pr":
        out.update(kind="PR", pr=argv[1], sha=argv[2])
        out["s3_prefix"] = f"PRs/{argv[1]}/{argv[2]}"
    else:
        url = argv[0].split("#")[0]
        m = re.search(r"/(REFs|PRs)/(.+?)/([0-9a-f]{40})/(\d+)/ci_run_report\.html", url)
        if not m:
            sys.exit(f"not a ci_run_report.html URL: {url}")
        kind, name, sha, run = m.groups()
        out.update(kind=kind[:-1], sha=sha, run_id=run, s3_prefix=f"{kind}/{name}/{sha}")
        out["branch" if kind == "REFs" else "pr"] = name
        html = get(url)
        out["failed"] = sorted(set(re.findall(r"/settings/default values/([A-Za-z0-9_]+)", html)))
        tags = re.findall(r"clickhouse-server:([0-9A-Za-z._-]+)", html)
        if tags:
            out["report_image_tag"] = max(set(tags), key=tags.count)
    out["version"] = version_from_s3(out["s3_prefix"])
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
