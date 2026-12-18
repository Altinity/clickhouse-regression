from testflows.core import *
from testflows.asserts import error

from cas.soak_tests.steps import reset
from cas.soak_tests.steps.reset import Operations, cleanup, reset_environment, summarize


class _Fake:
    """Records the order of calls. ``fail`` names steps that raise."""

    def __init__(self, fail=()):
        self.calls = []
        self.fail = set(fail)

    def __getattr__(self, name):
        def call():
            self.calls.append(name)
            if name in self.fail:
                raise RuntimeError(f"{name} broke")

        return call


@TestScenario
@Name("reset runs every step in order")
def order(self):
    ops = _Fake()
    steps, before, after, secs = reset_environment(ops, free=lambda: 50.0, clock=iter([0, 7]).__next__)
    assert ops.calls == [
        "restore_variant", "start_killed_replicas", "drop_tables", "stop_nodes",
        "ensure_stopped", "wipe_bucket", "wipe_local_scratch", "start_nodes", "wait_ready",
    ], error()
    assert all(s.ok for s in steps), error()
    assert (before, after, secs) == (50.0, 50.0, 7), error()


@TestScenario
@Name("a failed step does not stop the later ones")
def keeps_going(self):
    ops = _Fake(fail=["drop_tables", "wipe_bucket"])
    steps, *_ = reset_environment(ops, free=lambda: 50.0)
    assert len(ops.calls) == 9, error()
    bad = [s.name for s in steps if not s.ok]
    assert bad == ["drop tables", "wipe bucket"], error()
    assert "wipe_bucket broke" in steps[5].detail, error()


@TestScenario
@Name("the pool is not wiped when a server could not be stopped")
def no_wipe_under_live_server(self):
    ops = _Fake(fail=["ensure_stopped"])
    steps, *_ = reset_environment(ops, free=lambda: 50.0)
    assert "wipe_bucket" not in ops.calls and "wipe_local_scratch" not in ops.calls, error(ops.calls)
    assert ops.calls[-2:] == ["start_nodes", "wait_ready"], error(ops.calls)
    by_name = {s.name: s for s in steps}
    assert not by_name["confirm nodes stopped"].ok, error()
    for name in ("wipe bucket", "wipe local scratch"):
        assert not by_name[name].ok and "skipped" in by_name[name].detail, error()


@TestScenario
@Name("confirm_stopped waits, then kills, then gives up")
def confirm_stopped_paths(self):
    clock = iter(range(0, 1000)).__next__

    # exits by itself
    states = {"a": [True, True, False]}
    killed = []
    reset.confirm_stopped(
        ["a"], running=lambda c: states[c].pop(0), kill=killed.append,
        sleep=lambda s: None, clock=clock,
    )
    assert killed == [], error()

    # needs the kill
    states = {"a": [True] * 40 + [False]}
    killed = []
    reset.confirm_stopped(
        ["a"], running=lambda c: states[c].pop(0) if states[c] else False,
        kill=killed.append, sleep=lambda s: None, clock=clock,
        stop_wait_s=3, kill_wait_s=100,
    )
    assert killed == ["a"], error()

    # survives the kill
    try:
        reset.confirm_stopped(
            ["a", "b"], running=lambda c: c == "b", kill=lambda c: None,
            sleep=lambda s: None, clock=clock, stop_wait_s=2, kill_wait_s=2,
        )
        assert False, error("did not raise")
    except RuntimeError as e:
        assert "b" in str(e) and "a," not in str(e), error(str(e))


@TestScenario
@Name("summary lists failed steps and low free space")
def summary(self):
    ops = _Fake(fail=["stop_nodes"])
    steps, before, after, secs = reset_environment(ops, free=lambda: 5.0, clock=iter([0, 12]).__next__)
    line, problems = summarize("S13", steps, before, after, secs)
    assert line.startswith("cleanup S13: free 5.0 -> 5.0 GB in 12s | problems:"), error(line)
    assert any(p.startswith("stop nodes:") for p in problems), error()
    assert any("only 5.0 GB free" in p for p in problems), error()
    clean, none = summarize("S01", [reset.Step("x", True)], 40.0, 90.5, 3)
    assert clean == "cleanup S01: free 40.0 -> 90.5 GB in 3s" and none == [], error(clean)


@TestScenario
@Name("summary copes with unreadable free space")
def unknown_free(self):
    line, problems = summarize("p", [], None, None, 1)
    assert line == "cleanup p: free ? -> ? GB in 1s" and problems == [], error(line)


@TestScenario
@Name("cleanup never raises")
def never_raises(self):
    class Boom:
        def __getattr__(self, name):
            raise ValueError("no such step")

    line, problems = cleanup(None, "x", ops=Boom(), free=lambda: 90.0)
    assert problems and "problems:" in line, error(line)


@TestScenario
@Name("commands keep the bucket and empty only what the tables leave behind")
def commands(self):
    b = reset.wipe_bucket_command("rfs")
    assert b[:4] == ["docker", "exec", "rfs", "sh"], error()
    assert "find /data/warehouse -mindepth 1 -maxdepth 1" in b[-1] and "-exec rm -rf" in b[-1], error()
    l = reset.wipe_local_scratch_command("/x/_instances")
    assert l[:6] == ["docker", "run", "--rm", "-v", "/x/_instances:/i", "alpine"], error()
    script = l[-1]
    for node in ("clickhouse1", "clickhouse2"):
        for d in ("shadow", "tmp", "local_disks"):
            assert f"/i/{node}/database/{d}/*" in script, error(script)
    assert "store" not in script and "metadata" not in script, error(script)


@TestFeature
@Name("reset")
def feature(self):
    """Cleanup between phases and scenarios. No cluster."""
    for sc in loads(current_module(), Scenario):
        Scenario(run=sc)
