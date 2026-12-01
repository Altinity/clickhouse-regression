"""Capture what the object store and the fault proxy were doing during a soak run.

A failed soak run used to leave only ClickHouse's view of S3 ("503", "UNCERTAIN").
That cannot say whether RustFS refused the request, ran out of disk, restarted,
or whether the fault proxy injected the error. This module keeps the other side.

Everything is written to ``store_capture/`` under the suite directory, which the
runner user owns. ``_instances`` is created by the containers as root, so the
server error logs are copied out from here too.

Files:
  rustfs-samples.log     one block per interval: container state, CPU/memory,
                         ``df``/``du`` of /data, proxy ``/stats``
  rustfs-container.log   ``docker logs`` of the RustFS container (final dump)
  <node>.err.log         tail of each ClickHouse node's server error log
  <node>.503.log         every ``Response status: 503`` line from that node

Nothing here raises. A command that fails is recorded in the file and the run goes on.
"""

import os
import subprocess
import threading
import time
import urllib.request

RUSTFS_CONTAINER = "cas_soak_tests_rustfs"
PROXY_STATS_URL = "http://127.0.0.1:8474/stats"
DEFAULT_NODES = ("clickhouse1", "clickhouse2")
ERR_LOG = "/var/log/clickhouse-server/clickhouse-server.err.log"
_SERVER_LOG = "/var/log/clickhouse-server/clickhouse-server.log"


def run_cmd(args, timeout=60):
    """Run a command, return its output, or a one-line reason it produced none."""
    try:
        p = subprocess.run(
            args, capture_output=True, text=True, errors="replace", timeout=timeout
        )
    except Exception as e:
        return f"unavailable: {e}"
    out = (p.stdout or "") + (p.stderr or "")
    return out if p.returncode == 0 else f"exit {p.returncode}: {out.strip()}"


def fetch_url(url, timeout=5):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.read().decode("utf-8", "replace")
    except Exception as e:
        return f"unavailable: {e}"


def sample_once(run=run_cmd, fetch=fetch_url, container=RUSTFS_CONTAINER):
    """One text block describing the store right now."""
    inspect = (
        "{{.State.Status}} oom={{.State.OOMKilled}} exit={{.State.ExitCode}} "
        "restarts={{.RestartCount}} started={{.State.StartedAt}}"
    )
    parts = [
        ("state", run(["docker", "inspect", "-f", inspect, container])),
        (
            "stats",
            run(
                [
                    "docker", "stats", "--no-stream", "--format",
                    "cpu={{.CPUPerc}} mem={{.MemUsage}} net={{.NetIO}} pids={{.PIDs}}",
                    container,
                ]
            ),
        ),
        ("df /data", run(["docker", "exec", container, "df", "-h", "/data"])),
        (
            "du /data",
            run(["docker", "exec", container, "du", "-s", "-m", "/data"], timeout=120),
        ),
        ("proxy /stats", fetch(PROXY_STATS_URL)),
    ]
    stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime())
    lines = [f"=== {stamp} UTC ==="]
    for label, text in parts:
        lines.append(f"[{label}] {text.strip()}")
    return "\n".join(lines) + "\n"


class StoreSampler(threading.Thread):
    """Append ``sample_once()`` to a file every ``interval_s`` until stopped."""

    def __init__(self, path, interval_s=30.0, sample=sample_once):
        super().__init__(daemon=True, name="store-sampler")
        self.path = path
        self.interval_s = interval_s
        self._sample = sample
        self._stop_evt = threading.Event()

    def run(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        while True:
            try:
                block = self._sample()
            except Exception as e:
                block = f"=== sampler error: {e} ===\n"
            try:
                with open(self.path, "a", encoding="utf-8") as f:
                    f.write(block)
            except OSError:
                pass
            if self._stop_evt.wait(self.interval_s):
                return

    def stop(self):
        self._stop_evt.set()
        self.join(timeout=30)


def start_store_sampler(dest_dir, interval_s=30.0):
    os.makedirs(dest_dir, exist_ok=True)
    sampler = StoreSampler(os.path.join(dest_dir, "rustfs-samples.log"), interval_s)
    sampler.start()
    return sampler


def _service_container(service, run=run_cmd):
    out = run(
        [
            "docker", "ps", "-aq", "--filter",
            f"label=com.docker.compose.service={service}",
        ]
    ).split()
    return out[0] if out and not out[0].startswith(("unavailable", "exit")) else None


def dump_store_logs(dest_dir, nodes=DEFAULT_NODES, run=run_cmd, tail_lines=2000):
    """Final dump: RustFS container log and each node's error log. Returns status lines."""
    os.makedirs(dest_dir, exist_ok=True)
    statuses = []

    def write(name, text):
        path = os.path.join(dest_dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        statuses.append(f"{name}: {len(text)} chars")

    try:
        write(
            "rustfs-container.log",
            run(["docker", "logs", "--timestamps", RUSTFS_CONTAINER], timeout=300),
        )
    except OSError as e:
        statuses.append(f"rustfs-container.log: {e}")

    for node in nodes:
        cid = _service_container(node, run)
        if cid is None:
            statuses.append(f"{node}: container not found")
            continue
        try:
            write(
                f"{node}.err.log",
                run(["docker", "exec", cid, "tail", "-n", str(tail_lines), ERR_LOG]),
            )
            write(
                f"{node}.503.log",
                run(
                    [
                        "docker", "exec", cid, "sh", "-c",
                        f"grep -h 'Response status: 503' {_SERVER_LOG}* 2>/dev/null || true",
                    ],
                    timeout=300,
                ),
            )
        except OSError as e:
            statuses.append(f"{node}: {e}")
    return statuses
