from testflows.core import *
from testflows.asserts import error

from cas.soak_tests.steps.host_capture import (
    HostSampler,
    cpu_rates,
    format_top_rss,
    parse_cpu,
    parse_load1,
)

_STAT0 = "cpu  100 0 100 700 50 0 0 0 0 0\ncpu0 1 1 1 1 1 1 1 1\n"
_STAT1 = "cpu  300 0 200 1100 100 0 0 100 0 0\n"


@TestScenario
@Name("cpu line parses and rates give busy, steal and iowait")
def cpu_parse_and_rates(self):
    assert parse_cpu(_STAT0) == (950, 700, 50, 0), error()
    assert parse_cpu("") is None and parse_cpu("cpu x y") is None, error()
    r = cpu_rates(parse_cpu(_STAT0), parse_cpu(_STAT1))
    # total delta 850, idle 400, iowait 50, steal 100
    assert abs(r[0] - 100 * 400 / 850) < 1e-9, error()
    assert abs(r[1] - 100 * 100 / 850) < 1e-9 and abs(r[2] - 100 * 50 / 850) < 1e-9, error()
    assert cpu_rates(None, parse_cpu(_STAT1)) is None, error()
    assert cpu_rates(parse_cpu(_STAT1), parse_cpu(_STAT1)) is None, error()


@TestScenario
@Name("load average and top processes parse")
def load_and_top(self):
    assert parse_load1("12.50 8.00 3.10 2/400 1234\n") == 12.5, error()
    assert parse_load1("") is None, error()
    ps = "  RSS COMMAND\n 4194304 clickhouse\n 1048576 rustfs\n  2048 bash\n"
    assert format_top_rss(ps, n=2) == "clickhouse:4096 rustfs:1024", error()
    assert format_top_rss("") == "-", error()
    assert format_top_rss("1024 Runner Listener\n") == "Runner_Listener:1", error()


@TestScenario
@Name("host sampler gives a line and the kernel tail, and tolerates failing commands")
def sampler_step(self):
    files = {"/proc/stat": [_STAT0, _STAT1], "/proc/loadavg": "3.00 1 1 1/1 1\n"}
    n = {"i": 0}

    def read(path):
        if path == "/proc/stat":
            v = files[path][min(n["i"], 1)]
            n["i"] += 1
            return v
        return files[path]

    def run(args, timeout=60):
        if args[0] == "ps":
            return " RSS COMMAND\n 2097152 clickhouse\n"
        if args[:3] == ["sudo", "-n", "dmesg"]:
            return "\n".join(f"line{i}" for i in range(500))
        return ""

    s = HostSampler("/unused", read=read, run=run, now=lambda: (2026, 12, 1, 12, 0, 0, 0, 0, 0))
    line, kernel, cpu = s.sample(None)
    f = line.rstrip("\n").split("\t")
    assert f[1] == "3.00" and f[2:5] == ["-", "-", "-"] and f[5] == "clickhouse:2048", error()
    assert len(kernel.splitlines()) == 300 and kernel.splitlines()[-1] == "line499", error()
    line, kernel, cpu = s.sample(cpu)
    f = line.rstrip("\n").split("\t")
    assert f[2:5] == ["47", "11.8", "5.9"], error(f)

    refused = HostSampler(
        "/unused", read=read, run=lambda a, timeout=60: "unavailable: sudo", now=lambda: (2026, 12, 1, 12, 0, 0, 0, 0, 0)
    )
    line, kernel, _ = refused.sample(None)
    assert f[0] != "" and "unavailable" in kernel, error()


@TestFeature
@Name("host capture")
def feature(self):
    for sc in loads(current_module(), Scenario):
        Scenario(run=sc)
