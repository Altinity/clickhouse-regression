"""Record what the host's block devices were doing during a soak run.

A RustFS drive can be marked faulty because a small commit rename waits behind a large
write on the same disk. ``store_capture`` records the store's view of that. This module
records the disk's view, so a run can show whether the disk was saturated when the
store stalled.

It reads ``/proc`` only, so it needs no ``sysstat`` and works on a CI runner.

``disk-samples.log`` is tab separated, one line per device per interval. Lines that
start with ``#`` are comments. Columns:

  ts           UTC time of the sample
  dev          block device name (whole disks and dm devices; no partitions)
  r_iops       reads completed per second
  w_iops       writes completed per second
  r_mb_s       MB read per second
  w_mb_s       MB written per second
  w_await_ms   mean time a write took, queue plus service (the number to watch)
  util_pct     percent of the interval the device had I/O in flight
  inflight     I/O requests in flight when sampled
  psi_some     host-wide: percent of time some task waited on I/O (avg10), from
               /proc/pressure/io. Same value on every line of one sample.
  psi_full     host-wide: percent of time all tasks waited on I/O (avg10)
  dirty_mb     host-wide: dirty page cache not yet written (/proc/meminfo)
  writeback_mb host-wide: page cache being written back right now
  mem_avail_mb host-wide: MemAvailable. A value near zero is what an out-of-memory kill
               looks like from outside.
  swap_free_mb host-wide: SwapFree
  root_free_gb free space on / (a full disk is the other way a runner dies)

Nothing here raises. A source that cannot be read gives ``-``.
"""

import os
import threading
import time

COLUMNS = (
    "ts", "dev", "r_iops", "w_iops", "r_mb_s", "w_mb_s", "w_await_ms",
    "util_pct", "inflight", "psi_some", "psi_full", "dirty_mb", "writeback_mb",
    "mem_avail_mb", "swap_free_mb", "root_free_gb",
)
SECTOR = 512
_SKIP_PREFIXES = ("loop", "ram", "zram", "fd", "sr")


def read_text(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def parse_diskstats(text, is_whole_device):
    """``{name: (reads, read_sectors, writes, write_sectors, write_ms, io_ms, inflight)}``."""
    out = {}
    for line in text.splitlines():
        f = line.split()
        if len(f) < 14:
            continue
        name = f[2]
        if name.startswith(_SKIP_PREFIXES) or not is_whole_device(name):
            continue
        try:
            out[name] = (
                int(f[3]), int(f[5]), int(f[7]), int(f[9]),
                int(f[10]), int(f[12]), int(f[11]),
            )
        except ValueError:
            continue
    return out


def parse_psi(text):
    """``(some_avg10, full_avg10)`` from /proc/pressure/io, ``None`` where missing."""
    vals = {}
    for line in text.splitlines():
        f = line.split()
        if not f:
            continue
        for item in f[1:]:
            if item.startswith("avg10="):
                try:
                    vals[f[0]] = float(item.split("=", 1)[1])
                except ValueError:
                    pass
    return vals.get("some"), vals.get("full")


def parse_meminfo_mb(text, keys=("Dirty", "Writeback", "MemAvailable", "SwapFree")):
    out = {}
    for line in text.splitlines():
        f = line.split()
        if len(f) >= 2 and f[0].rstrip(":") in keys:
            try:
                out[f[0].rstrip(":")] = int(f[1]) / 1024.0
            except ValueError:
                pass
    return out


def delta_row(prev, cur, seconds):
    """Rates for one device between two ``parse_diskstats`` values."""
    if seconds <= 0:
        return None
    r0, rs0, w0, ws0, wms0, io0, _ = prev
    r1, rs1, w1, ws1, wms1, io1, inflight = cur
    writes = w1 - w0
    return {
        "r_iops": (r1 - r0) / seconds,
        "w_iops": writes / seconds,
        "r_mb_s": (rs1 - rs0) * SECTOR / 1e6 / seconds,
        "w_mb_s": (ws1 - ws0) * SECTOR / 1e6 / seconds,
        "w_await_ms": (wms1 - wms0) / writes if writes > 0 else 0.0,
        "util_pct": min(100.0, (io1 - io0) / (seconds * 10.0)),
        "inflight": inflight,
    }


def _fmt(value, spec):
    return "-" if value is None else format(value, spec)


def format_rows(stamp, rows, psi, mem, root_free_gb=None):
    some, full = psi
    dirty, wb = mem.get("Dirty"), mem.get("Writeback")
    lines = []
    for dev in sorted(rows):
        r = rows[dev]
        lines.append(
            "\t".join(
                [
                    stamp, dev,
                    _fmt(r["r_iops"], ".0f"), _fmt(r["w_iops"], ".0f"),
                    _fmt(r["r_mb_s"], ".1f"), _fmt(r["w_mb_s"], ".1f"),
                    _fmt(r["w_await_ms"], ".1f"), _fmt(r["util_pct"], ".0f"),
                    str(r["inflight"]),
                    _fmt(some, ".2f"), _fmt(full, ".2f"),
                    _fmt(dirty, ".0f"), _fmt(wb, ".0f"),
                    _fmt(mem.get("MemAvailable"), ".0f"), _fmt(mem.get("SwapFree"), ".0f"),
                    _fmt(root_free_gb, ".1f"),
                ]
            )
            + "\n"
        )
    return "".join(lines)


def _is_whole_device(name):
    return os.path.isdir(f"/sys/block/{name}")


def _root_free_gb():
    try:
        st = os.statvfs("/")
        return st.f_bavail * st.f_frsize / 1e9
    except OSError:
        return None


class DiskSampler(threading.Thread):
    """Append one line per device per interval to ``path`` until stopped."""

    def __init__(
        self, path, interval_s=5.0, read=read_text, is_whole_device=_is_whole_device,
        clock=time.monotonic, now=time.gmtime, root_free=_root_free_gb,
    ):
        super().__init__(daemon=True, name="disk-sampler")
        self.path = path
        self.interval_s = interval_s
        self._read = read
        self._whole = is_whole_device
        self._clock = clock
        self._now = now
        self._root_free = root_free
        self._stop_evt = threading.Event()

    def sample(self, prev, prev_t):
        """One step. Returns ``(text, state, state_time)``; ``text`` is empty on the first call."""
        cur = parse_diskstats(self._read("/proc/diskstats"), self._whole)
        t = self._clock()
        text = ""
        if prev is not None:
            rows = {}
            for dev, c in cur.items():
                if dev in prev:
                    row = delta_row(prev[dev], c, t - prev_t)
                    if row is not None:
                        rows[dev] = row
            stamp = time.strftime("%Y-%m-%d %H:%M:%S", self._now())
            text = format_rows(
                stamp, rows,
                parse_psi(self._read("/proc/pressure/io")),
                parse_meminfo_mb(self._read("/proc/meminfo")),
                self._root_free(),
            )
        return text, cur, t

    def run(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write("# " + "\t".join(COLUMNS) + "\n")
        except OSError:
            return
        prev, prev_t = None, 0.0
        while True:
            try:
                text, prev, prev_t = self.sample(prev, prev_t)
                if text:
                    with open(self.path, "a", encoding="utf-8") as f:
                        f.write(text)
            except Exception as e:
                try:
                    with open(self.path, "a", encoding="utf-8") as f:
                        f.write(f"# sampler error: {e}\n")
                except OSError:
                    pass
            if self._stop_evt.wait(self.interval_s):
                return

    def stop(self):
        self._stop_evt.set()
        self.join(timeout=30)


def start_disk_sampler(dest_dir, interval_s=5.0):
    os.makedirs(dest_dir, exist_ok=True)
    sampler = DiskSampler(os.path.join(dest_dir, "disk-samples.log"), interval_s)
    sampler.start()
    return sampler
