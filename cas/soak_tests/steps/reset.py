"""Put the cluster back to a clean, empty state between scenarios and phases.

A full run is hours long on a runner with a 150 GB disk. One CAS pool that nobody
garbage-collects, a detached part, a ``shadow`` copy or a killed replica is enough to
starve the next scenario. In run 47390264159 the root disk reached 0 GB free at the end of
phase 3, again before S11, and for an hour during S13. S13 failed, the cluster did not
come back, and S14 to S45 failed in milliseconds on a ZooKeeper "DNS error".

``reset_environment`` runs these steps, in this order:

1. start any replica that a card killed
2. drop every user table on both nodes
3. stop both nodes
4. delete everything in the object-store bucket (the CAS pools)
5. delete the local scratch the tables leave behind (``shadow``, ``tmp``, extra local disks)
6. start both nodes and wait until they answer ``/ping``

Every step is tried even when an earlier one failed, and nothing here raises. Each step's
outcome comes back as a ``Step`` so the caller can note it. ``free_gb`` is read before and
after, so the run log shows what the reset recovered and whether the disk is still short.

The 2-node default variant is restored first, so the extra replicas of the ten-node variant
are stopped before the bucket is wiped under them.
"""

import os
import subprocess
import time
from dataclasses import dataclass

from cas.soak_tests.steps import variants

_SUITE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Leftover free space below this after a reset is reported as a problem.
LOW_FREE_GB = 20.0

# Under /var/lib/clickhouse. Removed while the servers are stopped.
LOCAL_SCRATCH = ("shadow", "tmp", "local_disks")


@dataclass
class Step:
    name: str
    ok: bool
    detail: str = ""


def free_gb(path="/"):
    try:
        st = os.statvfs(path)
        return st.f_bavail * st.f_frsize / 1e9
    except OSError:
        return None


def wipe_bucket_command(container=variants._RUSTFS):
    """Delete the contents of the bucket and keep the bucket itself."""
    return [
        "docker", "exec", container, "sh", "-c",
        "find /data/warehouse -mindepth 1 -maxdepth 1 -exec rm -rf {} +",
    ]


def wipe_local_scratch_command(instances_dir, nodes=("clickhouse1", "clickhouse2")):
    """A throwaway container that empties the scratch directories of the stopped nodes."""
    paths = " ".join(
        f"/i/{n}/database/{d}/* /i/{n}/database/{d}/.[!.]*"
        for n in nodes
        for d in LOCAL_SCRATCH
    )
    return [
        "docker", "run", "--rm", "-v", f"{instances_dir}:/i", "alpine",
        "sh", "-c", f"rm -rf {paths}",
    ]


def _run(cmd, timeout=600):
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout or "")[-300:].strip() or f"exit {proc.returncode}")


class Operations:
    """What the reset does to the cluster. Tests replace these."""

    def __init__(self, context, instances_dir=None):
        self.context = context
        self.instances_dir = instances_dir or os.path.join(_SUITE_DIR, "_instances")

    def restore_variant(self):
        variants.restore(self.context)

    def start_killed_replicas(self):
        from cas.soak_tests.tests.scenarios import _ensure_cleanup_daemons

        _ensure_cleanup_daemons()

    def drop_tables(self):
        variants._drop_user_tables(self.context)

    def stop_nodes(self):
        variants._stop_pair(self.context)

    def wipe_bucket(self):
        _run(wipe_bucket_command())

    def wipe_local_scratch(self):
        _run(wipe_local_scratch_command(self.instances_dir))

    def start_nodes(self):
        variants._start_pair(self.context)

    def wait_ready(self):
        variants._wait_ping(8123)
        variants._wait_ping(8124)


_ORDER = (
    ("restore variant", "restore_variant"),
    ("start killed replicas", "start_killed_replicas"),
    ("drop tables", "drop_tables"),
    ("stop nodes", "stop_nodes"),
    ("wipe bucket", "wipe_bucket"),
    ("wipe local scratch", "wipe_local_scratch"),
    ("start nodes", "start_nodes"),
    ("wait ready", "wait_ready"),
)


def reset_environment(ops, free=free_gb, clock=time.monotonic):
    """Run every reset step. Returns ``(steps, free_before, free_after, seconds)``."""
    started = clock()
    before = free()
    steps = []
    for label, attr in _ORDER:
        try:
            getattr(ops, attr)()
            steps.append(Step(label, True))
        except Exception as e:
            steps.append(Step(label, False, f"{type(e).__name__}: {e}"[:300]))
    return steps, before, free(), clock() - started


def summarize(label, steps, before, after, seconds):
    """One line for the run log, and the problems found (empty when the reset was clean)."""
    problems = [f"{s.name}: {s.detail}" for s in steps if not s.ok]
    if after is not None and after < LOW_FREE_GB:
        problems.append(f"only {after:.1f} GB free after reset (< {LOW_FREE_GB:.0f} GB)")

    def fmt(v):
        return "?" if v is None else f"{v:.1f}"

    line = f"cleanup {label}: free {fmt(before)} -> {fmt(after)} GB in {seconds:.0f}s"
    if problems:
        line += " | problems: " + "; ".join(problems)
    return line, problems


def cleanup(context, label, ops=None, free=free_gb):
    """Reset and return ``(log_line, problems)``. Never raises."""
    try:
        steps, before, after, seconds = reset_environment(ops or Operations(context), free=free)
        return summarize(label, steps, before, after, seconds)
    except Exception as e:
        return f"cleanup {label}: failed to run: {type(e).__name__}: {e}", [str(e)]
