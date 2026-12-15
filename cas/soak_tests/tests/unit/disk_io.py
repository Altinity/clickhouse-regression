import os
import tempfile
from testflows.core import *
from testflows.asserts import error

from cas.soak_tests.steps.disk_capture import (
    DiskSampler,
    delta_row,
    parse_diskstats,
    parse_meminfo_mb,
    parse_psi,
)
from cas.soak_tests.steps.io_limit import apply_write_limit, io_max_line, whole_device

# fields: major minor name reads merged rsectors rms writes merged wsectors wms inflight io_ms ...
_STATS = (
    "   7       0 loop0 5 0 10 1 0 0 0 0 0 1 1 0 0 0 0 0 0\n"
    " 259       0 nvme0n1 100 0 2000 50 200 0 4000 400 3 500 450 0 0 0 0 0 0\n"
    " 259       3 nvme0n1p3 100 0 2000 50 200 0 4000 400 3 500 450 0 0 0 0 0 0\n"
    " 254       0 dm-0 90 0 1800 40 200 0 4000 600 1 500 640 0 0 0 0 0 0\n"
)
_WHOLE = {"nvme0n1", "dm-0"}


@TestScenario
@Name("diskstats keeps whole disks and drops loop and partitions")
def diskstats_filter(self):
    got = parse_diskstats(_STATS, lambda n: n in _WHOLE)
    assert sorted(got) == ["dm-0", "nvme0n1"], error()
    assert got["nvme0n1"] == (100, 2000, 200, 4000, 400, 500, 3), error()


@TestScenario
@Name("delta row gives MB/s, mean write wait and utilisation")
def delta_rates(self):
    prev = (100, 2000, 200, 4000, 400, 500, 3)
    cur = (110, 2400, 400, 4000 + 2_000_000, 400 + 4000, 500 + 5000, 7)
    row = delta_row(prev, cur, 10.0)
    assert row["w_iops"] == 20.0, error()
    assert abs(row["w_mb_s"] - 2_000_000 * 512 / 1e6 / 10) < 1e-6, error()
    assert row["w_await_ms"] == 4000 / 200, error()
    assert row["util_pct"] == 50.0, error()
    assert row["inflight"] == 7, error()
    assert delta_row(prev, cur, 0) is None, error()
    idle = delta_row(prev, prev, 5.0)
    assert idle["w_await_ms"] == 0.0 and idle["util_pct"] == 0.0, error()


@TestScenario
@Name("psi and meminfo parse, and missing input gives no value")
def psi_meminfo(self):
    psi = "some avg10=1.50 avg60=0.40 avg300=0.10 total=123\nfull avg10=0.75 avg60=0.2 avg300=0.0 total=9\n"
    assert parse_psi(psi) == (1.5, 0.75), error()
    assert parse_psi("") == (None, None), error()
    mem = parse_meminfo_mb("MemTotal: 100 kB\nDirty: 2048 kB\nWriteback: 1024 kB\n")
    assert mem == {"Dirty": 2.0, "Writeback": 1.0}, error()


@TestScenario
@Name("disk sampler writes a header, then one line per device per interval")
def sampler_writes(self):
    files = {
        "/proc/diskstats": [
            " 259 0 nvme0n1 100 0 2000 50 200 0 4000 400 0 500 450 0 0 0 0 0 0\n",
            " 259 0 nvme0n1 100 0 2000 50 300 0 24000 900 2 1500 1450 0 0 0 0 0 0\n",
        ],
        "/proc/pressure/io": "some avg10=2.00 avg60=0 avg300=0 total=1\nfull avg10=1.00 avg60=0 avg300=0 total=1\n",
        "/proc/meminfo": "Dirty: 10240 kB\nWriteback: 0 kB\nMemAvailable: 2097152 kB\nSwapFree: 1024 kB\n",
    }
    calls = {"n": 0}

    def read(path):
        v = files[path]
        if path == "/proc/diskstats":
            v = v[min(calls["n"], 1)]
            calls["n"] += 1
        return v

    ticks = iter([0.0, 10.0])
    s = DiskSampler(
        "/unused", read=read, is_whole_device=lambda n: True,
        clock=lambda: next(ticks), now=lambda: (2026, 12, 1, 12, 0, 0, 0, 0, 0),
        root_free=lambda: 123.4,
    )
    text, state, t = s.sample(None, 0.0)
    assert text == "", error()
    text, state, t = s.sample(state, t)
    f = text.rstrip("\n").split("\t")
    assert f[1] == "nvme0n1", error()
    assert f[3] == "10", error()
    assert f[6] == "5.0", error()
    assert f[7] == "10", error()
    assert f[9:] == ["2.00", "1.00", "10", "0", "2048", "1", "123.4"], error()


def _fake_run(responses, log):
    def run(args, timeout=60):
        log.append(args)
        key = args[1] if len(args) > 1 else ""
        return responses.get(key, "")

    return run


@TestScenario
@Name("write limit is off unless asked for")
def limit_off(self):
    log = []
    assert apply_write_limit(0, ("clickhouse1",), "/x", run=_fake_run({}, log)) == [], error()
    assert log == [], error()


@TestScenario
@Name("write limit line uses bytes per second on the whole disk")
def limit_line(self):
    assert io_max_line(259, 0, 300) == "259:0 wbps=300000000", error()


@TestScenario
@Name("a partition maps to its parent disk")
def partition_maps_to_disk(self):
    with tempfile.TemporaryDirectory() as root:
        disk = os.path.join(root, "devices", "nvme0n1")
        part = os.path.join(disk, "nvme0n1p3")
        os.makedirs(part)
        with open(os.path.join(disk, "dev"), "w") as f:
            f.write("259:0\n")
        with open(os.path.join(part, "dev"), "w") as f:
            f.write("259:3\n")
        open(os.path.join(part, "partition"), "w").close()
        os.makedirs(os.path.join(root, "dev", "block"))
        os.symlink(part, os.path.join(root, "dev", "block", "259:3"))
        os.symlink(disk, os.path.join(root, "dev", "block", "259:0"))
        assert whole_device(259, 3, sys_root=root) == (259, 0), error()
        assert whole_device(259, 0, sys_root=root) == (259, 0), error()


@TestScenario
@Name("write limit runs the helper once per node and reports each")
def limit_applies(self):
    log = []

    def run(args, timeout=60):
        log.append(args)
        if args[:2] == ["docker", "ps"]:
            return "abc123\n"
        if args[:2] == ["docker", "inspect"]:
            return "deadbeef|img:tag\n"
        return "set /cg/x: 259:0 wbps=300000000\n"

    out = apply_write_limit(
        300, ("clickhouse1", "clickhouse2"), "/x",
        run=run, device=lambda p: (259, 3), resolve=lambda a, b: (259, 0),
    )
    assert len(out) == 2, error()
    assert all("259:0 wbps=300000000" in line for line in out), error()
    helpers = [a for a in log if a[:2] == ["docker", "run"]]
    assert len(helpers) == 2, error()
    assert "--privileged" in helpers[0] and "CID=deadbeef" in helpers[0], error()
    assert "img:tag" in helpers[0], error()


@TestScenario
@Name("write limit reports a missing container instead of raising")
def limit_missing_container(self):
    out = apply_write_limit(
        300, ("clickhouse1",), "/x", run=lambda a, timeout=60: "",
        device=lambda p: (259, 3), resolve=lambda a, b: (259, 0),
    )
    assert out == ["io limit clickhouse1: container not found"], error()


@TestFeature
@Name("disk io")
def feature(self):
    """Disk sampler and write limit. No cluster, no docker."""
    for sc in loads(current_module(), Scenario):
        Scenario(run=sc)
