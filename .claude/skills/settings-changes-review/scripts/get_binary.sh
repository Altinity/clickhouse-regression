#!/usr/bin/env bash
# Download the exact clickhouse binary built for a commit, from the CI artifacts.
#
# Usage: get_binary.sh <s3_prefix> <version> <sha>
#   s3_prefix  REFs/<branch>/<sha> or PRs/<pr>/<sha>   (from resolve.py)
#
# Prints the directory that holds ./clickhouse. Cached in ~/.cache/settings-review/<sha>.
# Never use the altinityinfra 0-<version> Docker tag for this: it moves on every merge.
set -euo pipefail
prefix=$1 version=$2 sha=$3
case "$(uname -m)" in
  arm64|aarch64) job=build_arm_release arch=arm64 platform=linux/arm64 ;;
  *)             job=build_amd_release arch=amd64 platform=linux/amd64 ;;
esac
dir="$HOME/.cache/settings-review/$sha"
mkdir -p "$dir"
if [ ! -x "$dir/clickhouse" ]; then
  url="https://altinity-build-artifacts.s3.amazonaws.com/$prefix/$job/clickhouse-common-static-$version-$arch.tgz"
  echo "downloading $url" >&2
  curl -fsSL "$url" -o "$dir/pkg.tgz"
  tar -xzf "$dir/pkg.tgz" -C "$dir" --strip-components=3 --wildcards '*/usr/bin/clickhouse' 2>/dev/null \
    || tar -xzf "$dir/pkg.tgz" -C "$dir" --strip-components=3 '*/usr/bin/clickhouse'
  rm -f "$dir/pkg.tgz"
fi
hash=$(docker run --rm --platform "$platform" -v "$dir:/ch:ro" ubuntu:24.04 \
  /ch/clickhouse local -q "SELECT value FROM system.build_options WHERE name='GIT_HASH'")
if [ "$hash" != "$sha" ]; then
  echo "GIT_HASH mismatch: binary $hash, expected $sha" >&2
  exit 1
fi
echo "GIT_HASH ok ($hash)" >&2
echo "$dir"
