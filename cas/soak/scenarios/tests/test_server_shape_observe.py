"""The observers read old and new servers and give the cards the old names."""

import pytest

from soak import compat
from scenarios.framework import assertions, observe
from scenarios.framework.report import SKIPPED, ScenarioResult


class Node:
    """Answers the shape probe for `shape` and every other query from `answers` by a SQL fragment."""

    def __init__(self, shape, answers, container="ch1"):
        self.shape = shape
        self.answers = answers
        self.container = container
        self.queries = []

    def query(self, sql, timeout=None, settings=None):
        self.queries.append(sql)
        if sql == compat.SHAPE_PROBE:
            return "\n".join(sorted(compat.SHAPE_MARKERS[self.shape]))
        for fragment, answer in self.answers.items():
            if fragment in sql:
                return answer
        raise AssertionError(f"unexpected query: {sql}")

    def command(self, sql, timeout=None, settings=None):
        self.queries.append(sql)

    def __repr__(self):
        return f"Node({self.container})"


class Cluster:
    def __init__(self, *nodes):
        self._nodes = nodes

    def nodes(self):
        return list(self._nodes)


class DownNode(Node):
    """A node that answered the shape probe and then went away."""

    def query(self, sql, timeout=None, settings=None):
        if sql == compat.SHAPE_PROBE:
            return super().query(sql, timeout, settings)
        raise ConnectionRefusedError("connection refused")


def test_a_node_that_went_away_gives_no_counter_values():
    compat._shapes.clear()
    up = Node(compat.OLD, {"system.events": "CASBlobPut\t3"}, container="ch1")
    down = DownNode(compat.OLD, {}, container="ch2")
    cluster = Cluster(up, down)
    before = observe.cluster_events_snapshot(cluster)
    after = observe.cluster_events_snapshot(cluster)
    delta = observe.cluster_events_delta(before, after)
    with pytest.raises(compat.CountersUnavailable, match="ch2"):
        delta["ch2"].get("CASBlobPut", 0)
    with pytest.raises(compat.CountersUnavailable, match="ch2"):
        delta["_total"].get("CASBlobPut", 0)
    assert delta["ch1"].get("CASBlobPut", 0) == 0


class RefusingNode(Node):
    """A node that refuses every query, the shape probe included."""

    def query(self, sql, timeout=None, settings=None):
        raise ConnectionRefusedError("connection refused")


def test_a_node_down_before_its_shape_probe_gives_no_counter_values():
    compat._shapes.clear()
    snap = observe.events_snapshot(RefusingNode(compat.OLD, {}, container="ch1"))
    assert isinstance(snap, compat.UnmeasuredCounters)
    assert "connection refused" in str(snap)


def test_a_shape_the_suite_does_not_know_is_a_run_error():
    compat._shapes.clear()

    class Unknown(Node):
        def query(self, sql, timeout=None, settings=None):
            return "table:cas_disks" if sql == compat.SHAPE_PROBE else ""

    with pytest.raises(AssertionError, match="matches no CAS name shape"):
        observe.events_snapshot(Unknown(compat.OLD, {}))


def test_cluster_checks_take_the_shape_of_a_node_that_answers():
    from scenarios.cards import _common

    compat._shapes.clear()
    cluster = Cluster(RefusingNode(compat.NEW, {}, container="ch1"), Node(compat.NEW, {}, container="ch2"))
    assert _common.removed_event_reason(cluster, "CASBlobGet").startswith("CASBlobGet")
    result = ScenarioResult("S99", "title", "P1", 1)
    assert _common.skip_if_removed(result, cluster, "CASBlobGet", "blob gets")
    assert _common.cas_log_type_absence(cluster, ["gc_lease_steal"])


def test_s42_counters_of_a_node_down_before_its_shape_probe_are_not_read():
    from scenarios.cards import s42_alloc_faults as s42

    compat._shapes.clear()
    assert isinstance(s42._events(RefusingNode(compat.OLD, {})), compat.UnmeasuredCounters)


def test_events_snapshot_of_a_new_server_carries_the_old_request_names():
    node = Node(compat.NEW, {
        "system.events": "CASGCFoldsSuppressed\t3\nCASRefBatchFlushes\t2",
        "cas_requests_total": "blob\tput\tok\t5\nblob\tput\texists\t1\nref\tget\tok\t4",
    })
    snap = observe.events_snapshot(node)
    assert snap["CASBlobPut"] == 5
    assert snap["CASBlobPutDeduplicated"] == 1
    assert snap["CASRootGet"] == 4
    assert snap["CASGCClampSuppressedPasses"] == 3
    assert "CASBlobBodyPutAvoided" not in snap
    assert snap["CASRefBatchFlushes"] == 2
    # No successor: absent, so a check must skip it rather than read a zero.
    assert "CASBlobGet" not in snap
    assert "CASRefRepoint" not in snap


def test_events_snapshot_of_an_old_server_reads_system_events_only():
    node = Node(compat.OLD, {"system.events": "CASBlobPut\t7"})
    assert observe.events_snapshot(node) == {"CASBlobPut": 7}
    assert not any("cas_requests_total" in q for q in node.queries)


_GC_ROW = "\t".join([
    "2026-12-16 10:00:00", "gc1", "Manual", "4", "Success", "2", "3", "1", "0", "0", "1", "2", "1",
    "3", "0", "0", "17", ""])


def test_gc_log_rows_of_a_new_server_carry_the_old_columns_and_values():
    node = Node(compat.NEW, {"FROM system.cas_gc_log": _GC_ROW})
    rows = observe.gc_log_rows(node, "2026-12-16 09:00:00", poll_tries=1)
    sql = [q for q in node.queries if "cas_gc_log" in q][0]
    assert "event_type='RoundFinish'" in sql
    assert "blobs_newly_condemned AS candidates_marked" in sql
    assert "blobs_scheduled_for_deletion AS entries_graduated" in sql
    assert "mounts_fenced AS fence_outs" in sql
    assert "status = 'TooFewChanges', 'Deferred'" in sql
    assert rows[0]["outcome"] == "Success"
    assert rows[0]["candidates_marked"] == 2
    assert rows[0]["duration_ms"] == 17


def test_gc_log_rows_of_an_old_server_read_the_old_columns():
    node = Node(compat.OLD, {"FROM system.cas_gc_log": _GC_ROW})
    rows = observe.gc_log_rows(node, poll_tries=1)
    sql = [q for q in node.queries if "cas_gc_log" in q][0]
    assert "event_type='Finish'" in sql
    assert "candidates_marked, objects_deleted" in sql
    assert rows[0]["objects_deleted"] == 3


def test_cas_log_counts_of_a_new_server_use_the_old_types():
    node = Node(compat.NEW, {"FROM system.cas_log": (
        "BlobWrite\tOk\t\t5\n"
        "ManifestRead\tFailed\tObjectAbsent\t2\n"
        "ManifestRead\tFailed\tManifestNamespaceMismatch\t1\n"
        "BlobHeaderValidate\tFailed\tVersionUnrecognized\t1\n"
        "RefRepoint\tOk\t\t1")})
    counts = observe.ca_event_counts(node)
    assert counts["by_event_type"] == {"blob_put": 5, "read_missing": 2, "corrupt_decode": 2}
    assert counts["rows"] == 10
    assert counts["bad"] == {"read_missing": 2, "corrupt_decode": 2}
    assert "snap_journal_incoherent" in counts["unmapped_bad"]
    assert "read_missing" not in counts["unmapped_bad"]
    assert "corrupt_decode" not in counts["unmapped_bad"]


def test_cas_log_counts_of_an_old_server_have_no_unmapped_types():
    node = Node(compat.OLD, {"FROM system.cas_log": "blob_put\t5\ncorrupt_decode\t1"})
    counts = observe.ca_event_counts(node)
    assert counts["bad"] == {"corrupt_decode": 1}
    assert counts["unmapped_bad"] == {}


def test_event_audit_skips_the_bad_types_a_new_server_cannot_count():
    node = Node(compat.NEW, {"FROM system.cas_log": "BlobWrite\tOk\t\t5"})
    events = observe.ca_event_counts_all(Cluster(node))
    result = ScenarioResult(scenario="S99", title="t", priority="P0", seed=1)
    assertions.assert_event_audit(result, events)
    skipped = [v for v in result.verdicts if v.status == SKIPPED]
    assert len(skipped) == 1
    assert "snap_journal_incoherent" in skipped[0].name
    assert "snap_journal_incoherent" in skipped[0].note
    assert "corrupt_decode" not in skipped[0].name
    assert any(v.name == "event audit (no bad rows)" and v.status == "pass" for v in result.verdicts)


def test_object_lifetime_of_a_new_server_matches_the_blob_hash():
    node = Node(compat.NEW, {"FROM system.cas_log": ""})
    assert observe.object_lifetime(node, object_hash="ab12") == []
    sql = [q for q in node.queries if "cas_log" in q][0]
    assert "endsWith(blob_hash, ':ab12')" in sql
    assert "object_hash" not in sql
    with pytest.raises(AssertionError, match="token"):
        observe.object_lifetime(node, token="etag")


def test_check_of_a_removed_counter_is_skipped_only_on_new_servers():
    from scenarios.cards import _common

    for shape, skipped in ((compat.OLD, False), (compat.NEW, True)):
        compat._shapes.clear()
        result = ScenarioResult(scenario="S99", title="t", priority="P0", seed=1)
        cluster = Cluster(Node(shape, {}))
        assert _common.skip_if_removed(result, cluster, "CASRefRepoint", "repoints") is skipped
        assert [v.status for v in result.verdicts] == ([SKIPPED] if skipped else [])
        if skipped:
            assert "CASRefRepoint" in result.verdicts[0].note
        # A renamed counter is read, not skipped.
        assert not _common.skip_if_removed(result, cluster, "CASGCClampSuppressedPasses", "folds")


def test_per_query_counts_of_request_events_exist_only_on_old_servers():
    from scenarios.cards import _common

    assert _common.per_query_absence_reason(Cluster(Node(compat.OLD, {})), ["CASBlobPut"]) == ""
    compat._shapes.clear()
    reason = _common.per_query_absence_reason(
        Cluster(Node(compat.NEW, {})), ["CASBlobPut", "CASBlobBodyPutAvoided", "CASBlobGet"])
    assert reason.startswith("CASBlobPut, CASBlobBodyPutAvoided, CASBlobGet not counted per query")


def test_a_per_query_value_a_new_server_does_not_count_is_not_zero():
    from scenarios.cards import _common

    compat._shapes.clear()
    new = Cluster(Node(compat.NEW, {}))
    assert _common.per_query_value(new, {}, "CASBlobPut").startswith("not counted per query: CASBlobPut")
    assert _common.per_query_value(new, {"CASRefBatchFlushes": 2}, "CASRefBatchFlushes") == 2
    compat._shapes.clear()
    assert _common.per_query_value(Cluster(Node(compat.OLD, {})), {}, "CASBlobBodyPutAvoided") == 0


def test_observed_counter_values_say_what_was_not_counted():
    from scenarios.cards import _common

    cluster = Cluster(Node(compat.NEW, {}))
    values = _common.counter_values(cluster, {"CASBlobPut": 3}, (
        "CASBlobPut", "CASBlobHead", "CASBlobDelete", "CASRootCompareSwap"))
    assert values["CASBlobPut"] == 3
    assert values["CASBlobHead"] == 0
    assert values["CASBlobDelete"].startswith("not counted: CASBlobDelete is removed")
    assert values["CASRootCompareSwap"].startswith("not counted: CASRootCompareSwap is removed")
    compat._shapes.clear()
    old = _common.counter_values(Cluster(Node(compat.OLD, {})), {}, ("CASRootCompareSwap",))
    assert old == {"CASRootCompareSwap": 0}


def test_an_idle_round_needs_its_counted_counters_at_zero():
    from scenarios.cards import _common

    assert _common.idle_round({"CASGCDelete": 0, "CASRootGet": 0})
    assert not _common.idle_round({"CASGCDelete": 1, "CASRootGet": 0})
    assert not _common.idle_round({"CASGCDelete": "not counted: x", "CASRootGet": 0})
    assert not _common.idle_round({"CASGCDelete": "not counted: x", "CASRootGet": 2})
    bound = compat.GC_DELETES_AT_MOST
    assert _common.idle_round({"CASGCDelete": "not counted: x", bound: 0, "CASRootGet": 0})
    assert not _common.idle_round({"CASGCDelete": "not counted: x", bound: 1, "CASRootGet": 0})
    assert not _common.idle_round({"CASGCDelete": "not read: x", "CASRootGet": "not read: x"})


def test_a_new_server_round_that_deleted_gc_keys_is_not_idle():
    from scenarios.cards import _common

    cells = {("gc_state", "delete", "ok"): 2, ("blob", "delete", "ok"): 5}
    values = compat.suite_event_values(compat.NEW, {}, cells)
    assert values[compat.GC_DELETES_AT_MOST] == 2
    cluster = Cluster(Node(compat.NEW, {}))
    last = _common.counter_values(cluster, {compat.GC_DELETES_AT_MOST: 2, "CASRootList": 1},
                                  ("CASRootList", "CASRootGet", "CASGCGet", "CASGCDelete"))
    assert last[compat.GC_DELETES_AT_MOST] == 2
    assert not _common.idle_round(last)
    compat._shapes.clear()
    last = _common.counter_values(cluster, {"CASRootList": 1},
                                  ("CASRootList", "CASRootGet", "CASGCGet", "CASGCDelete"))
    assert _common.idle_round(last)


def test_cas_log_types_without_a_successor_are_named_on_new_servers():
    from scenarios.cards import _common

    types = ("blob_put", "gc_lease_acquire", "gc_recheck_verdict", "watermark_renew", "ref_publish")
    assert _common.cas_log_type_absence(Cluster(Node(compat.OLD, {})), types) == {}
    compat._shapes.clear()
    absent = _common.cas_log_type_absence(Cluster(Node(compat.NEW, {})), types)
    assert set(absent) == {"gc_lease_acquire", "gc_recheck_verdict", "watermark_renew", "ref_publish"}
    assert "BlobSpare" in absent["gc_recheck_verdict"]
    assert absent["ref_publish"] == "ref_publish has no successor and no build wrote it"


def test_ref_drop_is_counted_on_new_servers():
    assert compat.cas_log_counts(compat.NEW, "RefDrop\tOk\t\t3\n")["ref_drop"] == 3


def test_per_query_profile_events_of_a_new_server_carry_renamed_counters_by_old_name():
    from scenarios.cards import s41_wide_insert_baseline as s41

    pe = {"CASBlobsReused": 5, "CASRefBatchFlushes": 2}
    out = s41._with_old_event_names(Cluster(Node(compat.NEW, {})), pe)
    assert "CASBlobBodyPutAvoided" not in out
    assert out["CASRefBatchFlushes"] == 2
    assert "CASBlobPut" not in out
    compat._shapes.clear()
    assert s41._with_old_event_names(Cluster(Node(compat.OLD, {})), pe) == pe


def test_card_bad_event_checks_skip_the_types_a_new_server_cannot_count():
    from scenarios.cards import _common

    result = ScenarioResult(scenario="S99", title="t", priority="P0", seed=1)
    _common.skip_uncounted_bad_types(result, {"unmapped_bad": {"exception": "exception is gone"}}, "no bad")
    assert [(v.name, v.status, v.note) for v in result.verdicts] == [
        ("no bad: exception", SKIPPED, "exception is gone")]
    _common.skip_uncounted_bad_types(result, {"unmapped_bad": {}}, "no bad")
    assert len(result.verdicts) == 1


def test_s42_dangling_finding_of_a_new_server_fails_the_fsck_verdict():
    from scenarios.cards import s42_alloc_faults as s42

    found = compat.fsck_summary_as_old({"blobs_missing": 1, "keys_unparsable": 0})
    verdict = s42._fsck_clean_verdict("post-restart", found)
    assert verdict.status == "fail" and "blobs_missing=1" in verdict.observed, verdict
    unmeasured = compat.fsck_summary_as_old({"blobs_missing": 0, "keys_unparsable": 0})
    assert s42._fsck_clean_verdict("post-restart", unmeasured).status == "inconclusive"
    assert s42._fsck_clean_verdict("pre-restart", {}).status == "inconclusive"
    assert s42._fsck_clean_verdict("pre-restart", {"dangling": 0, "unaccounted": 0}).status == "pass"


def test_s42_reads_its_counters_by_the_server_name():
    from scenarios.cards import s42_alloc_faults as s42

    node = Node(compat.NEW, {"system.events": "CASRefSnapshotPublishBackoffs\t5\nCASRefNeedsRecovery\t1"})
    values = s42._events(node)
    sql = [q for q in node.queries if "system.events" in q][-1]
    assert "'CASRefSnapshotPublishBackoffs'" in sql
    assert "CASRefAppendDefiniteFailure" not in sql
    assert values["CASRefSnapshotPublishBackoff"] == 5
    assert values["CASRefNeedsRecovery"] == 1
    assert values["QueryMemoryLimitExceeded"] == 0
    assert "CASRefAppendDefiniteFailure" not in values


def test_s3_error_rates_of_a_node_that_went_away_are_not_read():
    rates = observe.s3_error_rates(DownNode(compat.OLD, {}, container="ch2"))
    assert rates == {"read_errors": None, "read_requests": None, "write_errors": None,
                     "write_requests": None, "read_error_rate": None, "write_error_rate": None}


def test_counter_values_of_a_window_with_a_node_down_say_not_read():
    from scenarios.cards import _common

    gap = compat.UnmeasuredCounters("ch2: connection refused", {"CASBlobList": 17})
    values = _common.counter_values(Cluster(Node(compat.OLD, {})), gap, ("CASRootList", "CASBlobList"))
    assert values == {"CASRootList": "not read: ch2: connection refused", "CASRootList at least": 0,
                      "CASBlobList": "not read: ch2: connection refused", "CASBlobList at least": 17}
    assert compat.floor_of(values, "CASBlobList") == 17


def test_end_checkpoint_with_a_node_down_reaches_the_common_assertions(monkeypatch):
    from scenarios.framework import assertions as assertions_mod
    from scenarios.framework import checkpoint, gc as gc_mod, lifecycle

    monkeypatch.setattr(lifecycle, "fsck_container", lambda: "fsck")
    monkeypatch.setattr(lifecycle, "quiesce_cluster", lambda *a, **k: None)
    monkeypatch.setattr(lifecycle, "settle_fsck", lambda *a, **k: None)
    monkeypatch.setattr(lifecycle, "fsck_detail", lambda *a, **k: {"dangling": 0, "detail": []})
    monkeypatch.setattr(lifecycle, "dryrun", lambda *a, **k: {"count": 0, "entries": []})
    monkeypatch.setattr(gc_mod, "forced_gc_to_fixpoint", lambda *a, **k: (0, [0]))
    monkeypatch.setattr(observe, "gc_log_all", lambda *a, **k: {"summary": {}})
    monkeypatch.setattr(observe, "ca_event_counts_all", lambda *a, **k: {"bad_total": {}})
    monkeypatch.setattr(observe, "pool_shape", lambda *a, **k: {})
    monkeypatch.setattr(observe, "cluster_memory", lambda *a, **k: {})
    monkeypatch.setattr(observe, "container_samples", lambda *a, **k: {})
    monkeypatch.setattr(observe, "dump_standard_extracts", lambda *a, **k: None)
    reached = []
    monkeypatch.setattr(assertions_mod, "run_common_assertions", lambda *a, **k: reached.append(k))

    class Ctx:
        def log(self, msg):
            pass

        def write_json(self, name, data):
            pass

    up = Node(compat.OLD, {"system.events": "S3ReadRequestsCount\t10"}, container="ch1")
    for down in (DownNode(compat.OLD, {}, container="ch2"), RefusingNode(compat.OLD, {}, container="ch2")):
        compat._shapes.clear()
        reached.clear()
        result = ScenarioResult("S38", "title", "P1", 1)
        checkpoint.end_checkpoint(Ctx(), Cluster(up, down), result, [])
        assert reached, f"the end checkpoint stopped before its assertions with {type(down).__name__}"
        assert result.observations["s3_error_rates"]["ch2"]["read_requests"] is None


def test_a_report_with_unmeasured_counters_is_written(tmp_path):
    result = ScenarioResult("S13", "title", "P1", 1)
    result.observations["counters_total"] = compat.UnmeasuredCounters("ch2: connection refused")
    assert "not read: ch2: connection refused" in result.to_markdown()
    import json
    assert "not read: ch2: connection refused" in json.dumps(result.to_json(), default=str)


def test_blob_reuse_is_unknown_when_only_an_uncounted_term_could_show_it():
    from scenarios.cards import _common

    old = Cluster(Node(compat.OLD, {}))
    assert _common.blob_reuse(old, {"CASBlobBodyPutAvoided": 2})[0] is True
    assert _common.blob_reuse(old, {"CASBlobPut": 3})[0] is False
    compat._shapes.clear()
    new = Cluster(Node(compat.NEW, {}))
    assert _common.blob_reuse(new, {"CASBlobPutDeduplicated": 1})[0] is True
    # CASBlobsReused bounds the avoided body puts: 0 proves none, a positive value proves nothing.
    reused, values = _common.blob_reuse(new, {"CASBlobPut": 3})
    assert reused is False, values
    assert values["CASBlobBodyPutAvoided"].startswith("not counted: CASBlobBodyPutAvoided")
    assert values[compat.BODY_PUTS_AVOIDED_AT_MOST] == 0
    assert _common.blob_reuse(new, {"CASBlobPut": 3, compat.BODY_PUTS_AVOIDED_AT_MOST: 2})[0] is None
    gap = compat.UnmeasuredCounters("ch2: x")
    assert _common.blob_reuse(old, gap)[0] is None
    # What the nodes that answered measured still shows reuse.
    measured = compat.UnmeasuredCounters("ch2: x", {"CASBlobPutDeduplicated": 1})
    assert _common.blob_reuse(old, measured)[0] is True


def test_gc_fanout_growth_measured_on_the_nodes_that_answered_is_growth():
    from scenarios.cards import _common

    gap = "not read: ch2: connection refused"
    first = {"CASRootGet": 0}
    def grew(a, b):
        return b > a
    assert _common.root_gets_grew(first, {"CASRootGet": gap, "CASRootGet at least": 1}, grew) is True
    assert _common.root_gets_grew(first, {"CASRootGet": gap, "CASRootGet at least": 0}, grew) is None
    assert _common.root_gets_grew(first, {"CASRootGet": 0}, grew) is False
    partial_first = {"CASRootGet": gap, "CASRootGet at least": 5}
    assert _common.root_gets_grew(partial_first, {"CASRootGet": 0}, grew) is False
    assert _common.root_gets_grew(partial_first, {"CASRootGet": 8}, lambda a, b: b > a * 1.5) is None
    assert _common.root_gets_grew(partial_first, {"CASRootGet": 7}, lambda a, b: b > a * 1.5) is False


def test_a_counter_limit_is_decided_by_what_the_nodes_that_answered_measured():
    from scenarios.cards import _common

    gap = "not read: ch2: connection refused"
    over = {"CASBlobList": gap, "CASBlobList at least": 17}
    assert _common.counter_at_most(over, "CASBlobList", 16) == (False, f"at least 17 ({gap})")
    assert _common.counter_at_most({"CASBlobList": gap, "CASBlobList at least": 3}, "CASBlobList", 16)[0] is None
    assert _common.counter_at_most({"CASBlobList": 3}, "CASBlobList", 16) == (True, 3)
    assert _common.counter_at_least(over, "CASBlobList", 1) == (True, f"at least 17 ({gap})")
    assert _common.counter_at_least({"CASBlobList": "not counted: x"}, "CASBlobList", 1)[0] is None


def test_s42_totals_skip_a_node_that_did_not_answer():
    from scenarios.cards import s42_alloc_faults as s42

    snap = {"ch1": {"CASRefNeedsRecovery": 2}, "ch2": compat.UnmeasuredCounters("ch2: connection refused")}
    assert s42._event_total(snap, "CASRefNeedsRecovery") == 2
    assert s42._not_read(snap) == ["not read: ch2: connection refused"]


def test_a_check_an_unread_counter_could_decide_is_inconclusive():
    from scenarios.cards import _common
    from scenarios.framework.report import FAIL, INCONCLUSIVE, PASS

    assert _common.decided("x", "0", "at least 0 (not read: ch2)", None).status == INCONCLUSIVE
    assert _common.decided("x", "0", "at least 3 (not read: ch2)", False).status == FAIL
    assert _common.decided("x", "0", 0, True).status == PASS


def test_a_sum_over_windows_keeps_what_the_nodes_that_answered_measured():
    from scenarios.cards import _common

    compat._shapes.clear()
    cluster = Cluster(Node(compat.OLD, {}, container="ch1"))
    gap = compat.UnmeasuredCounters("ch2: connection refused", {"CASBlobPut": 3})
    values = _common.counter_values_sum(cluster, ({"CASBlobPut": 2}, gap), "CASBlobPut")
    assert values == {"CASBlobPut": "not read: ch2: connection refused", "CASBlobPut at least": 5}
    assert _common.counter_at_most(values, "CASBlobPut", 4)[0] is False
    assert _common.counter_values_sum(cluster, ({"CASBlobPut": 2}, {"CASBlobPut": 1}), "CASBlobPut") == {
        "CASBlobPut": 3}


class NodeOneCluster(Cluster):
    @property
    def node1(self):
        return self._nodes[0]


def test_s38_seal_on_a_node_that_did_not_answer_is_not_decided():
    from scenarios.cards import s38_late_put_injection as s38

    compat._shapes.clear()
    ok, shown = s38._sealed(NodeOneCluster(RefusingNode(compat.OLD, {}, container="ch1")))
    assert ok is None
    assert "not read" in shown
    sealed = NodeOneCluster(Node(compat.OLD, {"system.events": "CASRefRecoveryEpochSealed\t1"}, container="ch1"))
    compat._shapes.clear()
    assert s38._sealed(sealed) == (True, 1)


def test_an_incomplete_dryrun_fails_on_a_printed_violation_and_never_passes():
    fsck_detail = {"detail": [{"key": "pool/blobs/aa", "class": "unreachable"},
                              {"key": "pool/blobs/bb", "class": "reachable"}]}
    partial = {"count": None, "unavailable": "cas-gc-dryrun exited with 1: CORRUPTED_DATA"}

    result = ScenarioResult("S99", "t", "P1", 1)
    [v] = assertions.assert_dryrun_subset(result, fsck_detail, {**partial, "entries": [{"key": "pool/blobs/bb"}]})
    assert v.status == "fail"
    result = ScenarioResult("S99", "t", "P1", 1)
    [v] = assertions.assert_dryrun_subset(result, fsck_detail, {**partial, "entries": [{"key": "pool/blobs/aa"}]})
    assert v.status == "inconclusive" and "incomplete" in v.note
    result = ScenarioResult("S99", "t", "P1", 1)
    [v] = assertions.assert_dryrun_subset(result, fsck_detail, {"count": 1, "entries": [{"key": "pool/blobs/aa"}]})
    assert v.status == "pass"


def test_a_restart_window_reads_a_node_not_read_before_from_its_start():
    from types import SimpleNamespace

    from scenarios.cards import _common

    compat._shapes.clear()
    ch1 = Node(compat.OLD, {"system.events": "CASBlobList\t2"}, container="ch1")
    ch2 = DownNode(compat.OLD, {"system.events": "CASBlobList\t17"}, container="ch2")
    ctx = SimpleNamespace(cluster=Cluster(ch1, ch2))
    finish = _common.counters_window(ctx)
    ch2.__class__ = Node
    values = _common.counter_values(ctx.cluster, finish(restarted=True)["_total"], ("CASBlobList",))
    assert _common.counter_at_most(values, "CASBlobList", 16) == (False, 17)


class CellsDownNode(Node):
    """A new server whose `system.events` answers and whose request cells time out."""

    def query(self, sql, timeout=None, settings=None):
        if sql == compat.REQUEST_CELLS_QUERY:
            raise TimeoutError("cells timed out")
        return super().query(sql, timeout, settings)


def test_unread_request_cells_keep_the_events_that_were_read():
    from scenarios.cards import _common, s38_late_put_injection as s38

    compat._shapes.clear()
    node = CellsDownNode(compat.NEW, {"system.events": "CASRefRecoveryStreamHole\t1\nCASRefRecoveryEpochSealed\t1"})
    cluster = Cluster(node)
    cluster.node1 = node
    start = {"ch1": observe.events_snapshot(Node(compat.NEW, {"system.events": "", compat.REQUEST_CELLS_QUERY: ""}))}
    delta = observe.cluster_events_delta(start, observe.cluster_events_snapshot(cluster))
    values = _common.counter_values(cluster, delta["_total"], ("CASRefRecoveryStreamHole", "CASRootGet"))
    assert values["CASRefRecoveryStreamHole"] == 1
    assert _common.counter_at_most(values, "CASRefRecoveryStreamHole", 0)[0] is False
    assert values["CASRootGet"].startswith("not read:") and "cells timed out" in values["CASRootGet"]
    assert _common.counter_at_most(values, "CASRootGet", 0)[0] is None
    assert s38._sealed(cluster) == (True, 1)


def test_s03_idle_budget_waits_for_fsck_dangling():
    from scenarios.cards import s03_s05_scale as s03

    assert s03._idle_budget({"CASGCGet": 50}, None) == (None, 50)
    assert s03._idle_budget({"CASGCGet": 50}, 0) == (False, 50)
    assert s03._idle_budget({"CASGCGet": 3}, 0) == (True, 3)
    assert s03._idle_budget({"CASGCGet": "not read: ch2: x", "CASGCGet at least": 50}, 0)[0] is False
