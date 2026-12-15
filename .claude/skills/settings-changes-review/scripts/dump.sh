#!/usr/bin/env bash
# Dump session settings from the target binary and the baseline image.
#
# Usage: dump.sh <target_binary_dir> <baseline_image> <compat_version> <workdir>
#
# Writes to <workdir>:
#   base.jsonl     baseline: name, default, type, tier            (system.settings)
#   target.jsonl   target:   name, default, type, tier, is_obsolete, snapshot (snapshot = the suite's JSON value)
#   compat.jsonl   target after SET compatibility=<compat_version>: name, value
#   changes.jsonl  target system.settings_changes (Session only): version, name, previous, new, reason
set -euo pipefail
bin=$1 image=$2 compat=$3 out=$4
mkdir -p "$out"
case "$(uname -m)" in arm64|aarch64) platform=linux/arm64 ;; *) platform=linux/amd64 ;; esac
tgt() { docker run --rm --platform "$platform" -v "$bin:/ch:ro" ubuntu:24.04 /ch/clickhouse local -q "$1"; }

docker run --rm --entrypoint clickhouse "$image" local -q \
  "SELECT name, default, type, toString(tier) FROM system.settings ORDER BY name FORMAT JSONCompactEachRow" > "$out/base.jsonl"
tgt "SELECT name, default, type, toString(tier), is_obsolete,
            trimRight(formatRow('JSONEachRow', default AS default)) FROM system.settings ORDER BY name FORMAT JSONCompactEachRow" > "$out/target.jsonl"
tgt "SET compatibility='$compat'; SELECT name, value FROM system.settings ORDER BY name FORMAT JSONCompactEachRow" > "$out/compat.jsonl"
tgt "SELECT version, c.name, c.previous_value, c.new_value, c.reason FROM system.settings_changes
     ARRAY JOIN changes AS c WHERE type = 'Session' FORMAT JSONCompactEachRow" > "$out/changes.jsonl"
wc -l "$out"/*.jsonl >&2
