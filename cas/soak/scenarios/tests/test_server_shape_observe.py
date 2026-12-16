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


def test_events_snapshot_of_a_new_server_carries_the_old_request_names():
    node = Node(compat.NEW, {
        "system.events": "CASBlobsReused\t3\nCASRefBatchFlushes\t2",
        "cas_requests_total": "blob\tput\tok\t5\nblob\tput\texists\t1\nref\tget\tok\t4",
    })
    snap = observe.events_snapshot(node)
    assert snap["CASBlobPut"] == 5
    assert snap["CASBlobPutDeduplicated"] == 1
    assert snap["CASRootGet"] == 4
    assert snap["CASBlobBodyPutAvoided"] == 3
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
        "RefRepoint\tOk\t\t1")})
    counts = observe.ca_event_counts(node)
    assert counts["by_event_type"] == {"blob_put": 5, "read_missing": 2}
    assert counts["rows"] == 8
    assert counts["bad"] == {"read_missing": 2}
    assert "corrupt_decode" in counts["unmapped_bad"]
    assert "read_missing" not in counts["unmapped_bad"]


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
    assert "corrupt_decode" in skipped[0].name and "corrupt_decode" in skipped[0].note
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
        assert not _common.skip_if_removed(result, cluster, "CASBlobBodyPutAvoided", "reuse")


def test_per_query_counts_of_request_events_exist_only_on_old_servers():
    from scenarios.cards import _common

    assert _common.per_query_absence_reason(Cluster(Node(compat.OLD, {})), ["CASBlobPut"]) == ""
    compat._shapes.clear()
    reason = _common.per_query_absence_reason(
        Cluster(Node(compat.NEW, {})), ["CASBlobPut", "CASBlobBodyPutAvoided", "CASBlobGet"])
    assert reason.startswith("CASBlobPut, CASBlobGet not counted per query")
