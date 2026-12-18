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
4. confirm that no server process is left in either container, killing it if needed
5. delete everything in the object-store bucket (the CAS pools)
6. delete the local scratch the tables leave behind (``shadow``, ``tmp``, extra local disks)
7. start both nodes and wait until they answer ``/ping``

Steps 5 and 6 run only when step 4 confirmed both servers are gone. A server that is
still alive keeps writing blobs and manifests into a pool that was just emptied, and the
next start then refuses it with ``Code: 668`` ("missing _pool_meta over a non-empty pool
prefix"). That is what broke S14, S21, S38, S41 and S46 after an earlier scenario's
cleanup failed to stop ``clickhouse1``. Every other step is tried even when an earlier
one failed, and nothing here raises. Each step's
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

# Seconds to wait for the server process to exit after the stop, then after SIGKILL.
STOP_WAIT_S = 30
KILL_WAIT_S = 30

# Steps that delete data under a running server's feet if the server is not stopped.
NEEDS_STOPPED_NODES = ("wipe_bucket", "wipe_local_scratch")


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


def server_running_command(container):
    """Exit status 0 when a ``clickhouse server`` process exists in the container."""
    return ["docker", "exec", container, "pgrep", "-f", "^clickhouse server"]


def kill_server_command(container):
    return ["docker", "exec", container, "pkill", "-9", "-f", "^clickhouse server"]


def _server_running(container):
    return subprocess.run(server_running_command(container), capture_output=True).returncode == 0


def confirm_stopped(
    containers,
    running=_server_running,
    kill=None,
    sleep=time.sleep,
    clock=time.monotonic,
    stop_wait_s=STOP_WAIT_S,
    kill_wait_s=KILL_WAIT_S,
):
    """Wait for the server in each container to exit; SIGKILL it if it does not.

    Raises when a server is still there after the kill, so the caller does not wipe
    the pool under it.
    """
    if kill is None:
        kill = lambda c: subprocess.run(kill_server_command(c), capture_output=True)

    def wait(container, seconds):
        end = clock() + seconds
        while running(container):
            if clock() >= end:
                return False
            sleep(1)
        return True

    still = []
    for container in containers:
        if wait(container, stop_wait_s):
            continue
        kill(container)
        if not wait(container, kill_wait_s):
            still.append(container)
    if still:
        raise RuntimeError(f"server still running after SIGKILL in {', '.join(still)}")


def _fresh_shells():
    """Drop the cached ``docker exec`` shells: a stopped or killed container kills them."""
    from cas.soak_tests.steps.chaos import refresh_node_shells

    refresh_node_shells()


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

        _fresh_shells()

        _ensure_cleanup_daemons()

    def drop_tables(self):
        variants._drop_user_tables(self.context)

    def stop_nodes(self):
        _fresh_shells()
        variants._stop_pair(self.context)

    def ensure_stopped(self):
        confirm_stopped([variants._container(1), variants._container(2)])

    def wipe_bucket(self):
        _run(wipe_bucket_command())

    def wipe_local_scratch(self):
        _run(wipe_local_scratch_command(self.instances_dir))

    def start_nodes(self):
        _fresh_shells()
        variants._start_pair(self.context)

    def wait_ready(self):
        variants._wait_ping(8123)
        variants._wait_ping(8124)


_ORDER = (
    ("restore variant", "restore_variant"),
    ("start killed replicas", "start_killed_replicas"),
    ("drop tables", "drop_tables"),
    ("stop nodes", "stop_nodes"),
    ("confirm nodes stopped", "ensure_stopped"),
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
    stopped = True
    for label, attr in _ORDER:
        if attr in NEEDS_STOPPED_NODES and not stopped:
            steps.append(Step(label, False, "skipped: nodes not confirmed stopped"))
            continue
        try:
            getattr(ops, attr)()
            steps.append(Step(label, True))
        except Exception as e:
            steps.append(Step(label, False, f"{type(e).__name__}: {e}"[:300]))
            if attr == "ensure_stopped":
                stopped = False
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
