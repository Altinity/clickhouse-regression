"""The signal reader and the fsck parsers read old and new servers under the old names."""

import json
import subprocess
from pathlib import Path

import pytest

from soak import compat, fsck
from soak.signals import (
    CAS_SIGNAL_EVENTS,
    LatePutFencing,
    SignalTracker,
    SignalsUnsupported,
    format_phase_summary,
    parse_phase_summary,
    phase_summary_sql,
    preflight_signals,
    read_signal_events,
    summarize_phases,
    unavailable_signals,
)


class Node:
    def __init__(self, shape, answer):
        self.shape = shape
        self.answer = answer
        self.queries = []

    def query(self, sql, timeout=None, settings=None):
        self.queries.append(sql)
        if sql == compat.SHAPE_PROBE:
            return "\n".join(sorted(compat.SHAPE_MARKERS[self.shape]))
        return self.answer(sql) if callable(self.answer) else self.answer

    def command(self, sql, timeout=None, settings=None):
        self.queries.append(sql)

    def __repr__(self):
        return f"Node({self.shape})"


class Cluster:
    def __init__(self, *nodes):
        self._nodes = nodes

    def nodes(self):
        return list(self._nodes)


def _registry(shape):
    """`system.events` with zero values shown: every CAS event the build has."""
    return "\n".join(f"{e}\t0" for e in compat.PROFILE_EVENTS[shape])


# ---------------------------------------------------------------------------
# system.events
# ---------------------------------------------------------------------------

def test_new_server_counters_are_read_by_their_new_names():
    node = Node(compat.NEW, _registry(compat.NEW).replace("CASGCFoldsSuppressed\t0",
                                                          "CASGCFoldsSuppressed\t4"))
    values = read_signal_events(node)
    sql = node.queries[-1]
    assert "'CASGCFoldsSuppressed'" in sql and "CASGCClampSuppressedPasses" not in sql
    assert values["CASGCClampSuppressedPasses"] == 4
    for removed in ("CASRefAppendPreAttemptRefused", "CASRefAppendSealRejected",
                    "CASRefRecoveryStragglerAdopted", "CASGCCondemnMarkerUnconfirmedCarry"):
        assert removed not in values
        assert removed not in sql


def test_old_server_reads_every_counter_it_has():
    node = Node(compat.OLD, _registry(compat.OLD))
    values = read_signal_events(node)
    assert values["CASRefAppendSealRejected"] == 0
    # Not in the old build either: asking for it would fail the preflight of every run.
    assert "CASGCCondemnMarkerUnconfirmedCarry" not in values


def test_preflight_of_a_new_server_passes_and_names_what_is_not_read():
    cluster = Cluster(Node(compat.NEW, _registry(compat.NEW)))
    baseline = preflight_signals(cluster)
    assert set(baseline["Node(new)"]) == set(CAS_SIGNAL_EVENTS) - set(unavailable_signals(cluster))
    unavailable = unavailable_signals(cluster)
    assert set(unavailable) == {"CASRefAppendPreAttemptRefused", "CASRefAppendSealRejected",
                                "CASRefRecoveryStragglerAdopted", "CASGCCondemnMarkerUnconfirmedCarry"}
    for event, reason in unavailable.items():
        assert event in reason


def test_preflight_still_fails_on_a_counter_the_server_lacks():
    registry = _registry(compat.NEW).replace("CASRefNeedsRecovery\t0\n", "")
    with pytest.raises(SignalsUnsupported, match="CASRefNeedsRecovery"):
        preflight_signals(Cluster(Node(compat.NEW, registry)))


def test_reports_say_a_counter_was_not_read_instead_of_zero():
    unavailable = {"CASRefAppendSealRejected": "CASRefAppendSealRejected is removed: x"}
    tracker = SignalTracker(unavailable=unavailable)
    lines = tracker.report_lines()
    assert any("CASRefAppendSealRejected not read: CASRefAppendSealRejected is removed" in ln
               for ln in lines)
    assert not any("CASRefAppendSealRejected peak=" in ln for ln in lines)
    tracker.observe("Node(new)", {"CASRefNeedsRecovery": 0})
    assert "CASRefAppendSealRejected=not-read" in tracker.format_latest()
    fencing = LatePutFencing(unavailable=unavailable)
    text = "\n".join(fencing.report_lines())
    assert "CASRefAppendSealRejected=not-read" in text
    assert "CASRefAppendSealRejected=0" not in text


# ---------------------------------------------------------------------------
# Per-phase GC log
# ---------------------------------------------------------------------------

# The `phase_metrics` keys each phase of a new server publishes, from `gcPublishedPhaseKeys`.
PUBLISHED_PHASE_KEYS = json.loads(
    (Path(__file__).resolve().parents[2] / "tests" / "steps" / "tests" / "server_fixtures"
     / "gc_phases.json").read_text())["new_published_phase_keys"]


def test_phase_summary_sql_of_a_new_server():
    sql = phase_summary_sql(1770000000, compat.NEW)
    assert "event_type = 'PhaseFinish'" in sql
    assert "uniqExact(gc_round_attempt_id)" in sql
    assert "sum(duration_microseconds) AS total_us" in sql
    assert "sum(phase_metrics['ref_logs_applied']) AS logs_applied" in sql
    for unpublished in ("ref_logs_accounted", "is_ref_folding_aborted", "transactions_unapplied"):
        assert unpublished not in sql


def _new_row(phase, **detectors):
    """A summed row of `phase` as a new server answers it: the published keys, each counted once."""
    row = {"phase": phase, "rounds": "1", "calls": "1", "total_us": "10", "max_us": "10",
           "metrics": {k: "1" for k in PUBLISHED_PHASE_KEYS[phase]}, "events": {}}
    row.update(detectors)
    return row


def test_new_phase_rows_carry_old_phase_names_and_no_unmeasured_detector():
    intake = _new_row("ReadRefChanges", logs_applied="7")
    intake["metrics"]["ref_logs_applied"] = "7"
    text = "\n".join(json.dumps(r) for r in (
        intake,
        _new_row("GroupRefObjects", logs_applied="0"),
        _new_row("ReduceBlobReferences", logs_applied="0"),
        _new_row("WritePoolStatistics", logs_applied="0"),
    ))
    rows = parse_phase_summary(text, compat.NEW)
    assert [r["phase"] for r in rows] == [
        "fold_ref_intake", "fold_ref_group", "fold_reduce", "WritePoolStatistics"]
    assert rows[0]["logs_accounted"] is None and rows[0]["transactions_unapplied"] is None
    s = summarize_phases(rows, shape=compat.NEW)
    assert s["detector"] == {"fold_ref_intake.logs_applied": 7}
    assert s["intake_mismatch"] is None
    assert sorted(s["detector_unavailable"]) == sorted([
        "fold_ref_group.ref_folding_aborted", "fold_ref_intake.logs_accounted",
        "fold_reduce.transactions_unapplied"])
    line = format_phase_summary(s)
    assert "logs_accounted-logs_applied=n/a" in line
    assert "fold_ref_group.ref_folding_aborted, fold_ref_intake.logs_accounted" in line


def test_a_new_server_missing_its_own_detector_key_fails_closed():
    row = _new_row("ReadRefChanges", logs_applied="0")
    del row["metrics"]["ref_logs_applied"]
    with pytest.raises(SignalsUnsupported, match="ref_logs_applied"):
        summarize_phases(parse_phase_summary(json.dumps(row), compat.NEW), shape=compat.NEW)


# ---------------------------------------------------------------------------
# cas-fsck and cas-gc-dryrun
# ---------------------------------------------------------------------------

NEW_SUMMARY = ("status=Ok first_failure_reason='' is_partial=0 blobs_reachable=10 blobs_missing=1 "
               "manifests_missing_or_mismatched=2 blobs_unreferenced=3 manifests_unreferenced=4 "
               "blobs_unreferenced_scheduled_for_deletion=0 blobs_awaiting_fold=0 blobs_unaccounted=0 "
               "blobs_listed_stored_bytes=100 intents_stored_bytes=5 blobs_referenced=7 "
               "blob_references=9 blob_references_payload_bytes=80 keys_unparsable=0")


def test_new_fsck_summary_gets_the_old_keys():
    r = fsck.parse_fsck_summary(NEW_SUMMARY)
    assert r["reachable"] == 10
    assert r["dangling"] == 3
    assert r["unreachable"] == 7
    assert r["physical_bytes"] == 105
    assert r["distinct_blobs"] == 7
    assert r["partial"] == 0
    # Printed only by a --detail scan; not measured here, so not zero.
    assert "stale_edge" not in r
    # An unparsable key changes what the old counts count.
    r = fsck.parse_fsck_summary(NEW_SUMMARY.replace("keys_unparsable=0", "keys_unparsable=1"))
    assert "unreachable" not in r and "physical_bytes" not in r
    assert r["dangling"] == 3


def test_new_fsck_summary_scan_without_stale_edge_is_unchecked_not_absent():
    r = fsck.parse_fsck_summary(NEW_SUMMARY)
    assert fsck.stale_edge_verdict(r, detail=False)[0] == "unchecked"
    clean = fsck.parse_fsck_summary(NEW_SUMMARY.replace("blobs_unreferenced=3 manifests_unreferenced=4",
                                                        "blobs_unreferenced=0 manifests_unreferenced=0"))
    assert fsck.stale_edge_verdict(clean, detail=False)[0] == "clean"
    assert fsck.stale_edge_verdict(fsck.parse_fsck_summary("reachable=1 dangling=0"),
                                   detail=False)[0] == "absent"


def test_new_dryrun_count_line():
    out = "blobs_previewed=2\nis_snapshot_adopted=1\nUnreachable\tpool/blobs/ab/abcd\t100\n" \
          "gc_shard=0 blobs_previewed=2 status=Ok reason_code=None\nPending\tpool/blobs/cd/cdef\t40\n"
    r = fsck.parse_dryrun(out)
    assert r["count"] == 2
    assert [e["key"] for e in r["entries"]] == ["pool/blobs/ab/abcd", "pool/blobs/cd/cdef"]


def test_run_fsck_reads_a_new_summary_and_renamed_detail_classes(monkeypatch):
    stdout = (f"{NEW_SUMMARY}\nmissing\tpool/blobs/aa/a1\t10\nmanifest-unreferenced\tpool/cas/manifests/x\t5\n"
              "key-unparsable\tpool/blobs/zz\t1\nreachable\tpool/blobs/bb/b1\t3\n")

    def fake_run(cmd, capture_output, text, timeout):
        return subprocess.CompletedProcess(cmd, 1, stdout=stdout, stderr="")

    monkeypatch.setattr(fsck.subprocess, "run", fake_run)
    r = fsck.run_fsck("ch1", detail=True)
    assert r["dangling"] == 3
    assert [(d["class"], d["key"]) for d in r["detail"]] == [
        ("dangling", "pool/blobs/aa/a1"), ("unreachable", "pool/cas/manifests/x"),
        ("reachable", "pool/blobs/bb/b1")]
    # Old servers print this class as `lifeless-key`, which the parser does not know either.
    assert r["unknown_detail_classes"] == ["lifeless-key"]
