"""The live helpers read old CAS names from servers before and after the renames."""

from testflows.core import *
from testflows.asserts import error

from cas.soak_tests.oracle.events import events_delta
from cas.soak_tests.oracle.verdict import SKIPPED, ScenarioResult
from cas.soak_tests.steps import card as C
from cas.soak_tests.steps import observe as O
from cas.tests.steps import compat

MARKERS = {
    compat.OLD: "table:cas_mounts\nevent:CASEventDroppedContextExpired",
    compat.NEW: (
        "table:cas_disks\nevent:CASFsckRunsFailed\ncolumn:cas_gc.phases_in_round\n"
        "column:cas_gc.last_round_status:LowCardinality(Nullable(String))\n"
        "column:cas_gc.too_few_changes_rounds"
    ),
}


class FakeHttpNode:
    """Answers by the first registered SQL fragment the query contains."""

    def __init__(self, name, shape, answers):
        self.name = name
        self.container = name
        self.answers = [(compat.SHAPE_PROBE, MARKERS[shape])] + list(answers)
        self.queries = []

    def query(self, sql, timeout=None, settings=None):
        self.queries.append(sql)
        for fragment, answer in self.answers:
            if fragment in sql:
                return answer() if callable(answer) else answer
        raise AssertionError(f"unexpected query: {sql}")

    def command(self, sql, timeout=None, settings=None):
        self.query(sql, timeout=timeout, settings=settings)


class FakeCluster:
    def __init__(self, *nodes):
        self.node1 = nodes[0]
        self._nodes = list(nodes)

    def nodes(self):
        return self._nodes


def fresh_shapes():
    compat._shapes.clear()


@TestScenario
@Name("counters a new server does not count are not read as zero")
def counters_not_counted_on_new_servers(self):
    fresh_shapes()
    node = FakeHttpNode("new1", compat.NEW, [])
    cluster = FakeCluster(node)
    values = C.counter_values(cluster, {"CASRootGet": 2}, ("CASRootGet", "CASGCDelete", "CASGCGet"))
    assert values["CASRootGet"] == 2, error()
    for name in ("CASGCDelete", "CASGCGet"):
        assert values[name].startswith(f"not counted: {name}"), error(values)


@TestScenario
@Name("a new server round that deleted gc keys is not idle")
def new_server_round_that_deleted_gc_keys_is_not_idle(self):
    fresh_shapes()
    cluster = FakeCluster(FakeHttpNode("new1", compat.NEW, []))
    names = ("CASRootList", "CASRootGet", "CASGCGet", "CASGCDelete")
    last = C.counter_values(cluster, {compat.GC_DELETES_AT_MOST: 3}, names)
    assert last[compat.GC_DELETES_AT_MOST] == 3, error(last)
    assert not C.idle_round(last), error(last)
    assert C.idle_round(C.counter_values(cluster, {}, names)), error()
    assert not C.idle_round({"CASGCDelete": "not counted: x", "CASRootGet": 0}), error()


@TestScenario
@Name("blob reuse is unknown when only an uncounted term could show it")
def blob_reuse_with_an_uncounted_term(self):
    fresh_shapes()
    old = FakeCluster(FakeHttpNode("old1", compat.OLD, []))
    assert C.blob_reuse(old, {"CASBlobBodyPutAvoided": 2})[0] is True, error()
    assert C.blob_reuse(old, {"CASBlobPut": 3})[0] is False, error()
    fresh_shapes()
    new = FakeCluster(FakeHttpNode("new1", compat.NEW, []))
    assert C.blob_reuse(new, {"CASBlobPutDeduplicated": 1})[0] is True, error()
    # CASBlobsReused bounds the avoided body puts: 0 proves none, a positive value proves nothing.
    reused, values = C.blob_reuse(new, {"CASBlobPut": 3})
    assert reused is False, error(values)
    assert values["CASBlobBodyPutAvoided"].startswith("not counted"), error(values)
    assert values[compat.BODY_PUTS_AVOIDED_AT_MOST] == 0, error(values)
    bounded = {"CASBlobPut": 3, compat.BODY_PUTS_AVOIDED_AT_MOST: 2}
    assert C.blob_reuse(new, bounded)[0] is None, error()
    assert C.blob_reuse(old, compat.UnmeasuredCounters("ch2: x"))[0] is None, error()
    measured = compat.UnmeasuredCounters("ch2: x", {"CASBlobPutDeduplicated": 1})
    assert C.blob_reuse(old, measured)[0] is True, error()


@TestScenario
@Name("S13 cas_log sums say what was not read")
def s13_cas_log_sums_say_what_was_not_read(self):
    from cas.soak_tests.cards import s13

    fresh_shapes()

    def refused():
        raise ConnectionRefusedError("connection refused")

    down = FakeCluster(FakeHttpNode("ch1", compat.NEW, [("system.cas_log", refused)]))
    assert s13._ca_event_sum(down, None, ("precommit",)) is None, error()
    fresh_shapes()
    up = FakeCluster(
        FakeHttpNode("ch1", compat.NEW, [("system.cas_log", "PrecommitAdd\tOk\t\t2")])
    )
    sums = s13._ca_event_sum(up, None, ("precommit", "gc_recheck_verdict"))
    assert sums["precommit"] == 2, error(sums)
    assert sums["gc_recheck_verdict"].startswith("not counted: gc_recheck_verdict"), error(sums)


@TestScenario
@Name("a node that went away gives no counter values")
def events_snapshot_of_a_node_that_went_away(self):
    fresh_shapes()

    def refused():
        raise ConnectionRefusedError("connection refused")

    up = FakeHttpNode("ch1", compat.OLD, [("event LIKE 'CAS%'", "CASBlobPut\t3")])
    down = FakeHttpNode("ch2", compat.OLD, [("event LIKE 'CAS%'", refused)])
    cluster = FakeCluster(up, down)
    finish = C.counters_window(cluster)
    delta = finish()
    for key in ("ch2", "_total"):
        try:
            delta[key].get("CASBlobPut", 0)
        except compat.CountersUnavailable as e:
            assert "ch2" in str(e), error()
        else:
            assert False, error(f"{key} read a counter of a node that did not answer")
    assert delta["ch1"].get("CASBlobPut", 0) == 0, error()


@TestScenario
@Name("a node down before its shape probe gives no counter values")
def node_down_before_its_shape_probe(self):
    fresh_shapes()

    class Refusing(FakeHttpNode):
        def query(self, sql, timeout=None, settings=None):
            raise ConnectionRefusedError("connection refused")

    snap = C.events_snapshot(Refusing("ch1", compat.OLD, []))
    assert isinstance(snap, compat.UnmeasuredCounters), error()
    assert "connection refused" in str(snap), error()


@TestScenario
@Name("a shape the suite does not know is a run error")
def unknown_shape_is_a_run_error(self):
    fresh_shapes()

    class Unknown(FakeHttpNode):
        def query(self, sql, timeout=None, settings=None):
            return "table:cas_disks" if sql == compat.SHAPE_PROBE else ""

    try:
        C.events_snapshot(Unknown("ch1", compat.OLD, []))
    except AssertionError as e:
        assert "matches no CAS name shape" in str(e), error()
    else:
        assert False, error("a snapshot of a server of no known shape was returned")


@TestScenario
@Name("cluster checks take the shape of a node that answers")
def cluster_shape_of_a_node_that_answers(self):
    fresh_shapes()

    class Refusing(FakeHttpNode):
        def query(self, sql, timeout=None, settings=None):
            raise ConnectionRefusedError("connection refused")

    cluster = FakeCluster(Refusing("ch1", compat.NEW, []), FakeHttpNode("ch2", compat.NEW, []))
    assert C.removed_event_reason(cluster, "CASBlobGet").startswith("CASBlobGet"), error()
    assert C.per_query_absence_reason(cluster, ("CASBlobPut",)), error()


@TestScenario
@Name("GC fanout growth measured on the nodes that answered is growth")
def gc_fanout_growth_with_a_node_down(self):
    gap = "not read: ch2: connection refused"
    first = {"CASRootGet": 0}

    def grew(a, b):
        return b > a

    assert C.root_gets_grew(first, {"CASRootGet": gap, "CASRootGet at least": 1}, grew) is True, error()
    assert C.root_gets_grew(first, {"CASRootGet": gap, "CASRootGet at least": 0}, grew) is None, error()
    assert C.root_gets_grew(first, {"CASRootGet": 0}, grew) is False, error()
    partial_first = {"CASRootGet": gap, "CASRootGet at least": 5}
    assert C.root_gets_grew(partial_first, {"CASRootGet": 0}, grew) is False, error()
    assert C.root_gets_grew(partial_first, {"CASRootGet": 8}, lambda a, b: b > a * 1.5) is None, error()
    assert C.root_gets_grew(partial_first, {"CASRootGet": 7}, lambda a, b: b > a * 1.5) is False, error()


@TestScenario
@Name("a counter limit is decided by what the nodes that answered measured")
def counter_limit_with_a_node_down(self):
    gap = "not read: ch2: connection refused"
    over = {"CASBlobList": gap, "CASBlobList at least": 17}
    assert C.counter_at_most(over, "CASBlobList", 16) == (False, f"at least 17 ({gap})"), error()
    under = {"CASBlobList": gap, "CASBlobList at least": 3}
    assert C.counter_at_most(under, "CASBlobList", 16)[0] is None, error()
    assert C.counter_at_most({"CASBlobList": 3}, "CASBlobList", 16) == (True, 3), error()
    assert C.counter_at_least(over, "CASBlobList", 1) == (True, f"at least 17 ({gap})"), error()
    removed = {"CASBlobList": "not counted: x"}
    assert C.counter_at_least(removed, "CASBlobList", 1)[0] is None, error()


@TestScenario
@Name("S42 totals skip a node that did not answer")
def s42_totals_with_a_node_down(self):
    from cas.soak_tests.cards import s42

    gap = compat.UnmeasuredCounters("ch2: connection refused")
    snap = {"ch1": {"CASRefNeedsRecovery": 2}, "ch2": gap}
    assert s42._event_total(snap, "CASRefNeedsRecovery") == 2, error()
    assert s42._not_read(snap) == ["not read: ch2: connection refused"], error()


@TestScenario
@Name("S13 cas_log sums do not probe a node that is down")
def s13_cas_log_sums_with_node1_down(self):
    fresh_shapes()
    from cas.soak_tests.cards import s13

    class Refusing(FakeHttpNode):
        def query(self, sql, timeout=None, settings=None):
            raise ConnectionRefusedError("connection refused")

    up = FakeHttpNode("ch2", compat.NEW, [("system.cas_log", "PrecommitAdd\tOk\t\t2")])
    sums = s13._ca_event_sum(FakeCluster(Refusing("ch1", compat.NEW, []), up), None, ("precommit",))
    assert sums == {"precommit": 2}, error(sums)


@TestScenario
@Name("events snapshot of a new server carries the old request names")
def events_snapshot_new_server(self):
    fresh_shapes()
    cells = {"value": "blob\tput\tok\t3\nref\tget\tmiss\t2\n"}
    node = FakeHttpNode(
        "new1",
        compat.NEW,
        [
            ("event LIKE 'CAS%'", "CASGCFoldsSuppressed\t5\nCASBlobsReused\t5\nS3PutObject\t9"),
            (compat.REQUEST_CELLS_QUERY, lambda: cells["value"]),
        ],
    )
    before = C.events_snapshot(node)
    cells["value"] = "blob\tput\tok\t7\nref\tget\tmiss\t2\nref\tget\tok\t4\n"
    after = C.events_snapshot(node)
    delta = events_delta(before, after)
    assert after["CASGCClampSuppressedPasses"] == 5, error()
    assert "CASBlobBodyPutAvoided" not in after, error(after)
    assert after["S3PutObject"] == 9, error()
    assert delta["CASBlobPut"] == 4 and delta["CASRootGet"] == 4, error(delta)
    assert "CASConditionalWriteCommitted" not in after, error(after)
    assert "CASRootHead" not in delta, error(delta)
    assert C.blob_body_puts(delta) == 4, error()


@TestScenario
@Name("unread request cells keep the events that were read")
def unread_request_cells_keep_the_events(self):
    from cas.soak_tests.cards import s38

    fresh_shapes()
    state = {"events": "", "cells": "ref\tget\tok\t1\n"}

    def cells():
        if state["cells"] is None:
            raise TimeoutError("cells timed out")
        return state["cells"]

    node = FakeHttpNode(
        "ch1",
        compat.NEW,
        [("event LIKE 'CAS%'", lambda: state["events"]), (compat.REQUEST_CELLS_QUERY, cells)],
    )
    cluster = FakeCluster(node)
    finish = C.counters_window(cluster)
    state["events"] = "CASRefRecoveryStreamHole\t1\nCASRefRecoveryEpochSealed\t1"
    state["cells"] = None
    values = C.counter_values(cluster, finish()["_total"], ("CASRefRecoveryStreamHole", "CASRootGet"))
    assert values["CASRefRecoveryStreamHole"] == 1, error(values)
    assert C.counter_at_most(values, "CASRefRecoveryStreamHole", 0)[0] is False, error(values)
    assert "cells timed out" in values["CASRootGet"], error(values)
    assert C.counter_at_most(values, "CASRootGet", 0)[0] is None, error(values)
    assert s38._sealed(cluster) == (True, 1), error()


@TestScenario
@Name("S14 window reads a node not read before the restart from its start")
def restart_window_reads_a_node_from_its_start(self):
    fresh_shapes()
    state = {"down": True}

    def ch2_events():
        if state["down"]:
            raise ConnectionRefusedError("connection refused")
        return "CASBlobList\t17"

    ch1 = FakeHttpNode("ch1", compat.OLD, [("event LIKE 'CAS%'", "CASBlobList\t2")])
    ch2 = FakeHttpNode("ch2", compat.OLD, [("event LIKE 'CAS%'", ch2_events)])
    finish = C.counters_window(FakeCluster(ch1, ch2))
    state["down"] = False
    values = C.counter_values(FakeCluster(ch1), finish(restarted=True)["_total"], ("CASBlobList",))
    assert C.counter_at_most(values, "CASBlobList", 16) == (False, 17), error(values)


@TestScenario
@Name("S03 idle budget waits for fsck dangling")
def s03_idle_budget_waits_for_fsck(self):
    from cas.soak_tests.cards import s03_s05

    assert s03_s05._idle_budget({"CASGCGet": 50}, None) == (None, 50), error()
    assert s03_s05._idle_budget({"CASGCGet": 50}, 0) == (False, 50), error()
    assert s03_s05._idle_budget({"CASGCGet": 3}, 0) == (True, 3), error()
    gap = {"CASGCGet": "not read: ch2: x", "CASGCGet at least": 50}
    assert s03_s05._idle_budget(gap, 0)[0] is False, error()


@TestScenario
@Name("events snapshot of an old server reads system.events only")
def events_snapshot_old_server(self):
    fresh_shapes()
    node = FakeHttpNode("old1", compat.OLD, [("event LIKE 'CAS%'", "CASBlobPut\t3")])
    assert C.events_snapshot(node) == {"CASBlobPut": 3}, error()
    assert compat.REQUEST_CELLS_QUERY not in node.queries, error()


@TestScenario
@Name("removed counter has a reason only on new servers")
def removed_counter_reason(self):
    fresh_shapes()
    new = FakeCluster(FakeHttpNode("new2", compat.NEW, []))
    old = FakeCluster(FakeHttpNode("old2", compat.OLD, []))
    assert "CASRefRepoint is removed" in C.removed_event_reason(new, "CASRefRepoint"), error()
    assert C.removed_event_reason(old, "CASRefRepoint") == "", error()
    assert C.removed_event_reason(new, "CASBlobPut") == "", error()


@TestScenario
@Name("check of a removed counter is skipped only on new servers")
def check_of_removed_counter_is_skipped(self):
    fresh_shapes()
    new = FakeCluster(FakeHttpNode("new5", compat.NEW, []))
    result = ScenarioResult(scenario="S99", title="t", priority="P0", seed=1)
    assert C.skip_if_removed(result, new, "CASRefRepoint", "repoints == 0") is True, error()
    assert result.verdicts[-1].status == SKIPPED, error()
    assert "CASRefRepoint" in result.verdicts[-1].note, error()
    old = FakeCluster(FakeHttpNode("old5", compat.OLD, []))
    result = ScenarioResult(scenario="S99", title="t", priority="P0", seed=1)
    assert C.skip_if_removed(result, old, "CASRefRepoint", "repoints == 0") is False, error()
    assert C.skip_if_removed(result, new, "CASBlobPut", "puts > 0") is False, error()
    assert result.verdicts == [], error()


@TestScenario
@Name("per-query request counters are missing only on new servers")
def per_query_request_counters(self):
    fresh_shapes()
    new = FakeCluster(FakeHttpNode("new6", compat.NEW, []))
    old = FakeCluster(FakeHttpNode("old6", compat.OLD, []))
    reason = C.per_query_absence_reason(new, ("CASBlobPut", "CASRefBatchFlushes", "CASBlobBodyPutAvoided"))
    assert reason.startswith("CASBlobPut, CASBlobBodyPutAvoided not counted per query"), error(reason)
    assert C.per_query_absence_reason(new, ("CASRefBatchFlushes",)) == "", error()
    assert C.per_query_absence_reason(old, ("CASBlobPut",)) == "", error()


@TestScenario
@Name("a per-query value a new server does not count is not zero")
def per_query_value_not_counted(self):
    fresh_shapes()
    new = FakeCluster(FakeHttpNode("new7", compat.NEW, []))
    old = FakeCluster(FakeHttpNode("old7", compat.OLD, []))
    assert C.per_query_value(new, {}, "CASBlobPut").startswith("not counted per query: CASBlobPut"), error()
    assert C.per_query_value(new, {"CASRefBatchFlushes": 2}, "CASRefBatchFlushes") == 2, error()
    assert C.per_query_value(old, {}, "CASBlobBodyPutAvoided") == 0, error()


@TestScenario
@Name("disk state of a new server reads as the old lifecycle")
def disk_state_query(self):
    sql = compat.DISK_LIFECYCLE_QUERY[compat.NEW].format(disk="ca")
    assert "FROM system.cas_disks WHERE disk_name = 'ca'" in sql, error(sql)
    assert "state = 'PoolForgotten', 'vanished(forgotten)'" in sql, error(sql)
    assert "state = 'PoolReplaced', 'vanished(replaced)'" in sql, error(sql)
    assert "FROM system.cas_mounts WHERE disk = 'ca'" in compat.DISK_LIFECYCLE_QUERY[compat.OLD].format(disk="ca"), error()


@TestScenario
@Name("cas_log counts of a new server use the old types")
def cas_log_counts_new_server(self):
    fresh_shapes()
    node = FakeHttpNode(
        "new3",
        compat.NEW,
        [
            (
                "GROUP BY event_type, status, reason",
                "ManifestRead\tFailed\tObjectAbsent\t2\nBlobWrite\tOk\t\t3\nBuildStart\tOk\t\t4",
            )
        ],
    )
    counts = O.ca_event_counts_all(FakeCluster(node))
    assert counts["bad_total"] == {"read_missing": 2}, error()
    assert counts["rows_total"] == 9, error()
    assert O.event_total(counts, "blob_put") == 3, error()
    assert "corrupt_decode" not in counts["unmapped_bad"], error()
    assert "snap_journal_incoherent" in counts["unmapped_bad"], error()
    result = ScenarioResult(scenario="S99", title="t", priority="P0", seed=1)
    O.skip_unmapped_bad_types(result, counts, "no bad CA-log events")
    assert result.verdicts[-1].status == SKIPPED, error()
    assert "snap_journal_incoherent" in result.verdicts[-1].name, error()
    assert "corrupt_decode" not in result.verdicts[-1].name, error()


@TestScenario
@Name("cas_log counts of an old server need no skip")
def cas_log_counts_old_server(self):
    fresh_shapes()
    node = FakeHttpNode(
        "old3", compat.OLD, [("GROUP BY event_type ORDER BY", "read_missing\t1\nblob_put\t3")]
    )
    counts = O.ca_event_counts_all(FakeCluster(node))
    assert counts["bad_total"] == {"read_missing": 1}, error()
    assert counts["unmapped_bad"] == {}, error()
    result = ScenarioResult(scenario="S99", title="t", priority="P0", seed=1)
    O.skip_unmapped_bad_types(result, counts, "no bad CA-log events")
    assert result.verdicts == [], error()


@TestScenario
@Name("gc log rows of a new server carry the old columns and values")
def gc_log_rows_new_server(self):
    fresh_shapes()
    node = FakeHttpNode(
        "new4",
        compat.NEW,
        [
            ("SYSTEM FLUSH LOGS", ""),
            (
                "event_type='RoundFinish'",
                "2026-12-16 10:00:00\tg1\tScheduled\t7\tSuccess\t4\t1\t2\t3\t15\t",
            ),
        ],
    )
    rows = O.gc_log_rows(node, poll_tries=1)
    sql = node.queries[-1]
    assert "status = 'TooFewChanges', gc_round_number - 1, status IN ('Failed', 'Cancelled') AND gc_generation IS NOT NULL, gc_round_number, 0) AS round" in sql, error(sql)
    assert "blobs_deleted - blobs_already_absent AS objects_deleted" in sql, error(sql)
    assert rows[0]["round"] == 7 and rows[0]["objects_deleted"] == 4, error(rows)
    assert rows[0]["duration_ms"] == 15, error(rows)
    assert O.gc_log_all(FakeCluster(node))["summary"]["success"] == 1, error()


@TestScenario
@Name("gc log rows of an old server read the old columns")
def gc_log_rows_old_server(self):
    fresh_shapes()
    node = FakeHttpNode(
        "old4",
        compat.OLD,
        [
            ("SYSTEM FLUSH LOGS", ""),
            ("event_type='Finish'", "2026-12-16 10:00:00\tg1\tScheduled\t7\tError\t4\t1\t2\t3\t15\tboom"),
        ],
    )
    rows = O.gc_log_rows(node, poll_tries=1)
    assert "round, outcome, objects_deleted" in node.queries[-1], error()
    assert rows[0]["outcome"] == "Error", error(rows)


@TestScenario
@Name("counter values of a window with a node down say not read")
def counter_values_of_unmeasured_window(self):
    fresh_shapes()
    cluster = FakeCluster(FakeHttpNode("ch1", compat.OLD, []))
    gap = compat.UnmeasuredCounters("ch2: connection refused", {"CASBlobList": 17})
    values = C.counter_values(cluster, gap, ("CASRootList", "CASBlobList"))
    assert values == {
        "CASRootList": "not read: ch2: connection refused",
        "CASRootList at least": 0,
        "CASBlobList": "not read: ch2: connection refused",
        "CASBlobList at least": 17,
    }, error(values)
    assert compat.floor_of(values, "CASBlobList") == 17, error()


@TestScenario
@Name("S13 cas_log sums of nodes without rows are not read")
def s13_cas_log_sums_without_rows(self):
    from cas.soak_tests.cards import s13

    fresh_shapes()

    from cas.soak_tests.steps.http import QueryError

    def missing():
        raise QueryError("ch1", 404, "Code: 60. DB::Exception: Table system.cas_log does not exist.", "SELECT")

    cluster = FakeCluster(FakeHttpNode("ch1", compat.OLD, [("system.cas_log", missing)]))
    assert s13._ca_event_sum(cluster, None, ("precommit",)) is None, error()
    fresh_shapes()
    empty = FakeCluster(FakeHttpNode("ch1", compat.OLD, [("system.cas_log", "")]))
    assert s13._ca_event_sum(empty, None, ("precommit",)) is None, error()


@TestScenario
@Name("a check an unread counter could decide is inconclusive")
def decided_waits_for_an_unread_counter(self):
    from cas.soak_tests.oracle.verdict import FAIL, INCONCLUSIVE, PASS

    assert C.decided("x", "0", "at least 0 (not read: ch2)", None).status == INCONCLUSIVE, error()
    assert C.decided("x", "0", "at least 3 (not read: ch2)", False).status == FAIL, error()
    assert C.decided("x", "0", 0, True).status == PASS, error()


@TestScenario
@Name("a sum over windows keeps what the nodes that answered measured")
def counter_values_sum_with_a_node_down(self):
    fresh_shapes()
    cluster = FakeCluster(FakeHttpNode("ch1", compat.OLD, []))
    gap = compat.UnmeasuredCounters("ch2: connection refused", {"CASBlobPut": 3})
    values = C.counter_values_sum(cluster, ({"CASBlobPut": 2}, gap), "CASBlobPut")
    assert values == {"CASBlobPut": "not read: ch2: connection refused", "CASBlobPut at least": 5}, error(values)
    assert C.counter_at_most(values, "CASBlobPut", 4)[0] is False, error()
    both = C.counter_values_sum(cluster, ({"CASBlobPut": 2}, {"CASBlobPut": 1}), "CASBlobPut")
    assert both == {"CASBlobPut": 3}, error(both)


@TestScenario
@Name("S23 round ops with a node down are a lower bound")
def s23_round_ops_with_a_node_down(self):
    from cas.soak_tests.cards import s23_s27

    gap = compat.UnmeasuredCounters("ch2: connection refused", {"S3GetObject": 4})
    ops = s23_s27._s3_api_ops(gap)
    assert ops == {"S3GetObject": 4, "not read": "not read: ch2: connection refused"}, error(ops)
    assert s23_s27._op_count(ops) == 4, error()
    assert s23_s27._s3_api_ops({"S3GetObject": 2, "S3PutObject": 0}) == {"S3GetObject": 2}, error()


@TestScenario
@Name("S38 seal on a node that did not answer is not decided")
def s38_seal_with_node1_down(self):
    from cas.soak_tests.cards import s38

    class Refusing(FakeHttpNode):
        def query(self, sql, timeout=None, settings=None):
            raise ConnectionRefusedError("connection refused")

    fresh_shapes()
    ok, shown = s38._sealed(FakeCluster(Refusing("ch1", compat.OLD, [])))
    assert ok is None and "not read" in shown, error((ok, shown))
    fresh_shapes()
    sealed = FakeCluster(FakeHttpNode("ch1", compat.OLD, [("event LIKE 'CAS%'", "CASRefRecoveryEpochSealed\t1")]))
    assert s38._sealed(sealed) == (True, 1), error()


def _s41_leg(profile_events):
    return {
        "wall_s": 2.0,
        "query_log": {"profile_events": profile_events, "query_duration_ms": 2000, "written_bytes": 1 << 20},
        "trace_real_buckets": {"s3_network": 3, "_total": 4},
        "trace_real_thread_spread": {"top_fraction": 0.5},
        "parts": {"new_parts": 2},
    }


@TestScenario
@Name("S41 verdicts run on both server shapes")
def s41_verdicts_run_on_both_shapes(self):
    from types import SimpleNamespace

    from cas.soak_tests.cards.s41 import S41

    for shape, put in ((compat.OLD, 3), (compat.NEW, "not counted per query")):
        fresh_shapes()
        ctx = SimpleNamespace(cluster=FakeCluster(FakeHttpNode("ch1", shape, [])))
        result = ScenarioResult(scenario="S41", title="t", priority="P1", seed=1)
        S41()._verdicts(ctx, result, _s41_leg({"S3PutObject": 1}), _s41_leg({"CASBlobPut": 3}), 10)
        observed = result.observations["dedup_head_gate"]["CASBlobPut"]
        assert observed == put if isinstance(put, int) else str(observed).startswith(put), error(observed)
        statuses = {v.name: v.status for v in result.verdicts}
        expected = "pass" if shape == compat.OLD else SKIPPED
        assert statuses["(d) HEAD-before-PUT dedup-gate share"] == expected, error(statuses)
        assert statuses["(e) S3 op budget (CA leg)"] == expected, error(statuses)


@TestScenario
@Name("S13 precommit verdict needs a reclaim when precommits were added")
def s13_precommit_verdict(self):
    from cas.soak_tests.cards import s13

    for added, reclaimed, status in ((0, 0, "pass"), (2, 1, "pass"), (2, 0, "inconclusive")):
        result = ScenarioResult(scenario="S13", title="t", priority="P0", seed=1)
        s13._precommit_verdict(
            result, {"precommit": added, "precommit_reclaim": reclaimed, "precommit_removed": 0}
        )
        assert result.verdicts[0].status == status, error((added, reclaimed))


@TestScenario
@Name("S23 idle rounds count S3 API ops per round")
def s23_idle_rounds_count_ops(self):
    from cas.soak_tests.cards import s23_s27

    fresh_shapes()
    calls = {"n": 0}

    def events():
        calls["n"] += 1
        return f"S3GetObject\t{calls['n'] * 2}"

    cluster = FakeCluster(FakeHttpNode("ch1", compat.OLD, [("event LIKE 'CAS%'", events)]))
    drive = C.gc_drive_round
    C.gc_drive_round = lambda *args, **kwargs: None
    try:
        rounds = s23_s27._idle_rounds(cluster, 2, 0, print)
    finally:
        C.gc_drive_round = drive
    assert [r["s3_ops"] for r in rounds] == [2, 2], error(rounds)


@TestScenario
@Name("S39 watermark renew count reads the renamed cas_log rows")
def s39_watermark_renew_count(self):
    from cas.soak_tests.cards import s39

    class ScalarNode(FakeHttpNode):
        def scalar(self, sql, timeout=None, settings=None):
            return self.query(sql, timeout=timeout, settings=settings)

    for shape in (compat.OLD, compat.NEW):
        fresh_shapes()
        node = ScalarNode("ch1", shape, [("SYSTEM FLUSH LOGS", ""), ("system.cas_log", "3")])
        assert s39._watermark_renew_count(node, "2026-01-01 00:00:00", "failed") == 3, error()
        condition = compat.cas_log_condition(shape, "watermark_renew", "failed")
        assert any(condition in q for q in node.queries), error(node.queries)
    fresh_shapes()
    refused = ScalarNode("ch1", compat.OLD, [])
    assert s39._watermark_renew_count(refused, "2026-01-01 00:00:00", "failed") == -1, error()


@TestScenario
@Name("S42 events read every counter, or not read for a node down")
def s42_events(self):
    from cas.soak_tests.cards import s42

    node = FakeHttpNode("ch1", compat.OLD, [("system.events", "CASRefNeedsRecovery\t2")])
    values = s42._events(node)
    assert values["CASRefNeedsRecovery"] == 2 and values["QueryMemoryLimitExceeded"] == 0, error(values)
    assert set(values) == set(s42._EVENTS), error(values)

    def refused():
        raise ConnectionRefusedError("connection refused")

    down = s42._events(FakeHttpNode("ch2", compat.OLD, [("system.events", refused)]))
    assert isinstance(down, compat.UnmeasuredCounters), error()


@TestScenario
@Name("S42 unaccounted poll runs GC rounds until fsck settles")
def s42_unaccounted_poll(self):
    from cas.soak_tests.cards import s42

    fresh_shapes()
    reports = [{"unaccounted": 2}, {"unaccounted": 1}, {"unaccounted": 0}]
    gc_rounds = []
    saved = (C.gc_round, C.run_cas_fsck, s42._UNACCOUNTED_PAUSE_S)
    C.gc_round = lambda node, timeout=None: gc_rounds.append(node.name)
    C.run_cas_fsck = lambda detail=False: reports.pop(0)
    s42._UNACCOUNTED_PAUSE_S = 0
    try:
        last, samples = s42._fsck_once_unaccounted_settles(FakeCluster(FakeHttpNode("ch1", compat.OLD, [])), print)
    finally:
        C.gc_round, C.run_cas_fsck, s42._UNACCOUNTED_PAUSE_S = saved
    assert samples == [2, 1, 0] and last == {"unaccounted": 0}, error(samples)
    assert gc_rounds == ["ch1", "ch1"], error(gc_rounds)


@TestFeature
@Name("names")
def feature(self):
    for scenario in loads(current_module(), Scenario):
        scenario()
