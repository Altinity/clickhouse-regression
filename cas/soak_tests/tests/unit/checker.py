from testflows.core import *
from testflows.asserts import error

from cas.soak_tests.oracle.checker import (
    CheckpointFailure,
    compare_aggregates,
    deletion_pipeline_idle,
    dryrun_subset_applicable,
    dryrun_subset_check,
    gc_fixpoint_reached,
    is_genuine_hang,
    parse_aggregates,
    settle_unaccounted,
    wait_for_pool_consistent,
)


def _hang(**over):
    base = dict(
        backlog_flat=True,
        active_merges=0,
        errored_queue=0,
        grace_exceeded=True,
        budget_exceeded=True,
        absolute_cap_exceeded=False,
    )
    base.update(over)
    return is_genuine_hang(**base)


@TestScenario
@Name("parse aggregates empty table")
def parse_aggregates_empty(self):
    got = parse_aggregates("0\t0\t0\t0\t0\t\\N\t\\N")
    assert got["count"] == 0, error()
    assert got["min_op"] is None and got["max_op"] is None, error()


@TestScenario
@Name("parse aggregates nonempty")
def parse_aggregates_nonempty(self):
    got = parse_aggregates("3\t10\t2\t4\t5\t0\t1")
    assert got == {
        "count": 3,
        "sum_fp": 10,
        "uniq_keys": 2,
        "sum_v": 4,
        "sum_version": 5,
        "min_op": 0,
        "max_op": 1,
    }, error()


@TestScenario
@Name("compare aggregates match")
def compare_aggregates_match(self):
    exp = {
        "count": 10,
        "sum_fp": 123,
        "uniq_keys": 9,
        "sum_v": 5,
        "sum_version": 10,
        "min_op": 0,
        "max_op": 3,
    }
    assert compare_aggregates(exp, exp, exp) is None, error()


@TestScenario
@Name("compare aggregates mismatch raises with detail")
def compare_aggregates_mismatch_raises_with_detail(self):
    exp = {
        "count": 10,
        "sum_fp": 123,
        "uniq_keys": 9,
        "sum_v": 5,
        "sum_version": 10,
        "min_op": 0,
        "max_op": 3,
    }
    got = dict(exp)
    got["count"] = 9
    try:
        compare_aggregates(exp, got, exp)
        assert False, error("expected CheckpointFailure")
    except CheckpointFailure as e:
        assert "count" in str(e) and "node1" in str(e), error()


@TestScenario
@Name("gc fixpoint two stable rounds")
def gc_fixpoint_two_stable_rounds(self):
    assert gc_fixpoint_reached([100, 90, 80, 80], stable=2) is True, error()
    assert gc_fixpoint_reached([100, 90, 80, 70], stable=2) is False, error()
    assert gc_fixpoint_reached([80], stable=2) is False, error()


@TestScenario
@Name("pool consistent waits for stable dangling zero")
def pool_consistent_waits_for_stable_dangling_zero(self):
    readings = [
        {"dangling": 3, "exit_code": 0},
        {"dangling": 0, "exit_code": 0},
        {"dangling": 0, "exit_code": 0},
    ]

    def fsck_fn():
        return readings.pop(0)

    got = wait_for_pool_consistent(
        fsck_fn, timeout_s=10, stable=2, interval_s=0, sleep_fn=lambda s: None
    )
    assert got["dangling"] == 0, error()


@TestScenario
@Name("pool consistent persistent dangling fails")
def pool_consistent_persistent_dangling_fails(self):
    clock = {"t": 0}

    def fsck_fn():
        return {"dangling": 4, "exit_code": 0}

    try:
        wait_for_pool_consistent(
            fsck_fn,
            timeout_s=1,
            stable=2,
            interval_s=1,
            sleep_fn=lambda s: clock.__setitem__("t", clock["t"] + s),
            monotonic_fn=lambda: clock["t"],
        )
        assert False, error("expected CheckpointFailure")
    except CheckpointFailure as e:
        assert "dangling=4" in str(e), error()


@TestScenario
@Name("hang flat idle is hang")
def hang_flat_idle_with_grace_and_budget_spent_is_hang(self):
    assert _hang() == (True, "idle-flat"), error()


@TestScenario
@Name("hang flat but active merge is not a hang")
def hang_flat_but_active_merge_is_not_a_hang(self):
    assert _hang(active_merges=1) == (False, ""), error()


@TestScenario
@Name("hang errored queue fails fast")
def hang_errored_queue_fails_fast_even_with_active_merge(self):
    assert _hang(active_merges=2, errored_queue=1) == (True, "errored"), error()


@TestScenario
@Name("hang progressing backlog is not a hang")
def hang_progressing_backlog_not_a_hang(self):
    assert _hang(backlog_flat=False) == (False, ""), error()


@TestScenario
@Name("hang absolute cap when idle is capped")
def hang_absolute_cap_when_idle_is_capped(self):
    assert _hang(grace_exceeded=False, budget_exceeded=False, absolute_cap_exceeded=True) == (
        True,
        "capped",
    ), error()


@TestScenario
@Name("dryrun empty no failure")
def dryrun_empty_no_failure(self):
    detail = [{"key": "pool/blobs/aa/aaa", "class": "reachable"}]
    assert dryrun_subset_check(detail, []) == 0, error()


@TestScenario
@Name("dryrun all in pipeline no failure")
def dryrun_all_in_pipeline_no_failure(self):
    detail = [
        {"key": "pool/blobs/aa/aaa", "class": "unreachable"},
        {"key": "pool/blobs/bb/bbb", "class": "pending-gc"},
        {"key": "pool/trees/cc/ccc", "class": "awaiting-gc"},
    ]
    dryrun = [
        {"key": "pool/blobs/aa/aaa"},
        {"key": "pool/blobs/bb/bbb"},
        {"key": "pool/trees/cc/ccc"},
    ]
    assert dryrun_subset_check(detail, dryrun) == 0, error()


@TestScenario
@Name("dryrun key absent from detail tolerated")
def dryrun_key_absent_from_detail_tolerated(self):
    detail = [
        {"key": "pool/blobs/aa/aaa", "class": "reachable"},
        {"key": "pool/blobs/bb/bbb", "class": "unreachable"},
    ]
    dryrun = [{"key": "pool/blobs/bb/bbb"}, {"key": "pool/blobs/cc/ccc"}]
    logs = []
    count = dryrun_subset_check(detail, dryrun, log_fn=logs.append)
    assert count == 1, error()
    assert "1 keys already deleted, pending fold" in logs[0], error()


@TestScenario
@Name("dryrun subset waits for an idle deletion pipeline")
def dryrun_subset_waits_for_an_idle_deletion_pipeline(self):
    assert deletion_pipeline_idle({}), error()
    assert deletion_pipeline_idle({"unreachable": 0, "pending_gc": 0, "awaiting_gc": 0}), error()
    assert not deletion_pipeline_idle({"unreachable": 2204, "pending_gc": 193, "awaiting_gc": 879}), error()
    assert not deletion_pipeline_idle({"unreachable": 0, "pending_gc": 1, "awaiting_gc": 0}), error()
    assert not deletion_pipeline_idle({"unreachable": 0, "pending_gc": 0, "awaiting_gc": 1}), error()


@TestScenario
@Name("a pipeline count a new server did not measure is not idle")
def unmeasured_pipeline_count_is_not_idle(self):
    from cas.soak_tests.oracle.fsck import parse_fsck_summary

    line = (
        "status=Ok first_failure_reason='' blobs_unreferenced=0 manifests_unreferenced=0 "
        "blobs_unreferenced_scheduled_for_deletion=0 keys_unparsable=0"
    )
    summary = parse_fsck_summary(line)
    assert "awaiting_gc" not in summary, error(summary)
    assert not deletion_pipeline_idle(summary), error()
    ok, why = dryrun_subset_applicable(summary)
    assert not ok and "awaiting_gc=None" in why, error(why)
    assert deletion_pipeline_idle(parse_fsck_summary(line + " blobs_awaiting_fold=0")), error()


@TestScenario
@Name("dryrun subset skips a truncated detail sample")
def dryrun_subset_skips_a_truncated_detail_sample(self):
    idle = {"unreachable": 0, "pending_gc": 0, "awaiting_gc": 0}
    ok, why = dryrun_subset_applicable(dict(idle))
    assert ok and why == "", error()
    truncated = dict(idle, detail_truncated=True, detail_line_count=3599)
    ok, why = dryrun_subset_applicable(truncated)
    assert ok is False, error()
    assert "3599" in why, error()
    busy = {"unreachable": 2204, "pending_gc": 0, "awaiting_gc": 0}
    ok, why = dryrun_subset_applicable(busy)
    assert ok is False and "2204" in why, error()


@TestScenario
@Name("dryrun key reachable in detail fails")
def dryrun_key_reachable_in_detail_fails(self):
    detail = [
        {"key": "pool/blobs/aa/aaa", "class": "reachable"},
        {"key": "pool/blobs/bb/bbb", "class": "unreachable"},
    ]
    dryrun = [{"key": "pool/blobs/bb/bbb"}, {"key": "pool/blobs/aa/aaa"}]
    try:
        dryrun_subset_check(detail, dryrun)
        assert False, error("expected CheckpointFailure")
    except CheckpointFailure as e:
        msg = str(e)
        assert "pool/blobs/aa/aaa" in msg, error()
        assert "fsck class='reachable'" in msg, error()


@TestScenario
@Name("dryrun key unaccounted in detail fails")
def dryrun_key_unaccounted_in_detail_fails(self):
    detail = [
        {"key": "pool/blobs/aa/aaa", "class": "unaccounted"},
        {"key": "pool/blobs/bb/bbb", "class": "unreachable"},
    ]
    dryrun = [{"key": "pool/blobs/bb/bbb"}, {"key": "pool/blobs/aa/aaa"}]
    try:
        dryrun_subset_check(detail, dryrun)
        assert False, error("expected CheckpointFailure")
    except CheckpointFailure as e:
        assert "fsck class='unaccounted'" in str(e), error()


@TestScenario
@Name("unaccounted settles when a later sample is zero")
def unaccounted_settles_when_a_later_sample_is_zero(self):
    keep, persistent = settle_unaccounted([], 4)
    assert keep and not persistent, error()
    keep, persistent = settle_unaccounted([139], 4)
    assert keep and not persistent, error()
    keep, persistent = settle_unaccounted([139, 40, 0], 4)
    assert not keep and not persistent, error()


@TestScenario
@Name("an unmeasured unaccounted count does not settle")
def unmeasured_unaccounted_does_not_settle(self):
    keep, persistent = settle_unaccounted([None], 4)
    assert keep and not persistent, error()
    keep, persistent = settle_unaccounted([139, None, None, None], 4)
    assert not keep and not persistent, error()


@TestScenario
@Name("unaccounted that survives the poll budget persists")
def unaccounted_that_survives_the_poll_budget_persists(self):
    keep, persistent = settle_unaccounted([139, 140, 192, 100], 4)
    assert not keep and persistent, error()


@TestFeature
@Name("checker")
def feature(self):
    for scenario in loads(current_module(), Scenario):
        Scenario(run=scenario)
