"""Record what the whole host was doing, for runs where the runner dies.

Two of the first CI runs of S01 full ended with "the self-hosted runner lost communication
with the server" and left no logs. ``disk_capture`` already records disk, memory and I/O
pressure. This adds what else can take a runner down:

``host-samples.log`` (tab separated, one line per interval; ``#`` lines are comments)
  ts, load1, cpu_busy_pct, cpu_steal_pct, iowait_pct, top_rss
  ``cpu_steal_pct`` is time the hypervisor gave the vCPU to someone else. On a shared-vCPU
  server it is the first thing to check if the machine slows to a crawl. ``top_rss`` is the
  five largest processes by resident memory, ``name:MB`` separated by spaces.

``kernel-tail.log`` (overwritten every interval)
  The last lines of the kernel log. An out-of-memory kill, a hung-task warning or a disk
  error shows up here. Needs ``sudo -n dmesg``; if that is refused the file says so.

Both land in ``store_capture/``, which ``live_upload`` syncs while the run is going.
Nothing here raises.
"""

import os
import threading
import time

from cas.soak_tests.steps.disk_capture import read_text
from cas.soak_tests.steps.store_capture import run_cmd

COLUMNS = ("ts", "load1", "cpu_busy_pct", "cpu_steal_pct", "iowait_pct", "top_rss")
KERNEL_LINES = 300


def parse_cpu(text):
    """``(total, idle, iowait, steal)`` jiffies from the aggregate ``cpu`` line, or ``None``."""
    for line in text.splitlines():
        f = line.split()
        if f and f[0] == "cpu" and len(f) >= 8:
            try:
                v = [int(x) for x in f[1:9]]
            except ValueError:
                return None
            user, nice, system, idle, iowait, irq, softirq, steal = v
            return (sum(v), idle, iowait, steal)
    return None


def cpu_rates(prev, cur):
    """``(busy_pct, steal_pct, iowait_pct)`` between two ``parse_cpu`` values, or ``None``."""
    if prev is None or cur is None:
        return None
    total = cur[0] - prev[0]
    if total <= 0:
        return None
    idle, iowait, steal = cur[1] - prev[1], cur[2] - prev[2], cur[3] - prev[3]
    busy = 100.0 * (total - idle - iowait) / total
    return busy, 100.0 * steal / total, 100.0 * iowait / total


def parse_load1(text):
    f = text.split()
    try:
        return float(f[0])
    except (IndexError, ValueError):
        return None


def format_top_rss(ps_output, n=5):
    """``name:MB`` for the n biggest processes, from ``ps -eo rss,comm --sort=-rss``."""
    out = []
    for line in ps_output.splitlines():
        f = line.split(None, 1)
        if len(f) != 2 or not f[0].isdigit():
            continue
        out.append(f"{f[1].strip().replace(' ', '_')}:{int(f[0]) // 1024}")
        if len(out) >= n:
            break
    return " ".join(out) if out else "-"


def _fmt(v, spec):
    return "-" if v is None else format(v, spec)


def format_line(stamp, load1, rates, top):
    busy, steal, iowait = rates if rates else (None, None, None)
    return "\t".join(
        [stamp, _fmt(load1, ".2f"), _fmt(busy, ".0f"), _fmt(steal, ".1f"), _fmt(iowait, ".1f"), top]
    ) + "\n"


class HostSampler(threading.Thread):
    def __init__(
        self, dest_dir, interval_s=30.0, read=read_text, run=run_cmd,
        now=time.gmtime,
    ):
        super().__init__(daemon=True, name="host-sampler")
        self.dest_dir = dest_dir
        self.interval_s = interval_s
        self._read = read
        self._run = run
        self._now = now
        self._stop_evt = threading.Event()

    def sample(self, prev_cpu):
        """One step. Returns ``(line, kernel_text, cpu_state)``."""
        cur = parse_cpu(self._read("/proc/stat"))
        stamp = time.strftime("%Y-%m-%d %H:%M:%S", self._now())
        line = format_line(
            stamp,
            parse_load1(self._read("/proc/loadavg")),
            cpu_rates(prev_cpu, cur),
            format_top_rss(self._run(["ps", "-eo", "rss,comm", "--sort=-rss"], timeout=20)),
        )
        kernel = self._run(["sudo", "-n", "dmesg", "-T"], timeout=20)
        lines = kernel.splitlines()[-KERNEL_LINES:]
        return line, "\n".join(lines) + "\n", cur

    def run(self):
        path = os.path.join(self.dest_dir, "host-samples.log")
        kpath = os.path.join(self.dest_dir, "kernel-tail.log")
        try:
            os.makedirs(self.dest_dir, exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write("# " + "\t".join(COLUMNS) + "\n")
        except OSError:
            return
        prev = None
        while True:
            try:
                line, kernel, prev = self.sample(prev)
                with open(path, "a", encoding="utf-8") as f:
                    f.write(line)
                with open(kpath, "w", encoding="utf-8") as f:
                    f.write(kernel)
            except Exception as e:
                try:
                    with open(path, "a", encoding="utf-8") as f:
                        f.write(f"# sampler error: {e}\n")
                except OSError:
                    pass
            if self._stop_evt.wait(self.interval_s):
                return

    def stop(self):
        self._stop_evt.set()
        self.join(timeout=60)


def start_host_sampler(dest_dir, interval_s=30.0):
    os.makedirs(dest_dir, exist_ok=True)
    sampler = HostSampler(dest_dir, interval_s)
    sampler.start()
    return sampler
