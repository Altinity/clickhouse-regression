"""Cap how fast the ClickHouse nodes may write to the host disk.

Opt in with ``--ch-write-limit-mbps N``. Off by default, so a CI run is unchanged.

Why: on one shared disk, a node's large writes can make RustFS's small commit renames
wait until RustFS's own 30 s timeout marks its drive faulty. Capping the nodes' write
rate is one way to test that, without a second disk.

How: cgroup v2 ``io.max`` on each node's container, set from a short privileged helper
container, because the host cgroup tree is root-owned. The limit is on the whole disk
that holds the suite's ``_instances`` directory (a partition is mapped to its disk).

Caveat: this can make things worse. A write cap slows how fast a node's dirty pages
drain. If RustFS shares a journalled filesystem with the nodes, its fsync can wait for
that backlog. Read ``disk-samples.log`` (``w_await_ms``, ``dirty_mb``) next to the
RustFS 503 count before trusting a pass.

Nothing here raises. Every failure comes back as a status line.
"""

import os

from cas.soak_tests.steps.store_capture import _service_container, run_cmd

_HELPER = (
    'for p in "/cg/system.slice/docker-$CID.scope" "/cg/docker/$CID"; do '
    '[ -d "$p" ] && { echo "$LINE" > "$p/io.max" && echo "set $p: $(cat $p/io.max)"; exit 0; }; '
    "done; echo 'no cgroup directory for this container'; exit 1"
)


def whole_device(major, minor, sys_root="/sys"):
    """Map a device number to its whole disk. A partition resolves to its parent disk."""
    node = os.path.realpath(f"{sys_root}/dev/block/{major}:{minor}")
    if os.path.exists(os.path.join(node, "partition")):
        parent = os.path.dirname(node)
        try:
            with open(os.path.join(parent, "dev"), encoding="utf-8") as f:
                a, b = f.read().strip().split(":")
            return int(a), int(b)
        except (OSError, ValueError):
            pass
    return major, minor


def io_max_line(major, minor, mbps):
    return f"{major}:{minor} wbps={int(mbps * 1_000_000)}"


def device_of(path):
    st = os.stat(path)
    return os.major(st.st_dev), os.minor(st.st_dev)


def apply_write_limit(
    mbps, services, instances_dir, run=run_cmd, device=device_of, resolve=whole_device
):
    """Cap writes of each service's container. Returns status lines."""
    if not mbps or mbps <= 0:
        return []
    try:
        major, minor = resolve(*device(instances_dir))
    except OSError as e:
        return [f"io limit: cannot find the disk under {instances_dir}: {e}"]
    line = io_max_line(major, minor, mbps)
    statuses = []
    for service in services:
        cid = _service_container(service, run)
        if cid is None:
            statuses.append(f"io limit {service}: container not found")
            continue
        full = run(["docker", "inspect", "-f", "{{.Id}}|{{.Config.Image}}", cid]).strip()
        if "|" not in full or full.startswith(("unavailable", "exit")):
            statuses.append(f"io limit {service}: cannot inspect: {full}")
            continue
        full_id, image = full.split("|", 1)
        out = run(
            [
                "docker", "run", "--rm", "--privileged", "-v", "/sys/fs/cgroup:/cg",
                "-e", f"CID={full_id}", "-e", f"LINE={line}", "--entrypoint", "sh",
                image, "-c", _HELPER,
            ],
            timeout=120,
        )
        statuses.append(f"io limit {service} ({line}): {out.strip()}")
    return statuses
