from testflows.core import *
from testflows.asserts import error

from cas.soak_tests.oracle.fsck import (
    fsck_count,
    parse_dryrun,
    parse_fsck_stdout,
    parse_fsck_summary,
    stale_edge_verdict,
)

SUMMARY_LINE = (
    "reachable=120 dangling=0 unreachable=7 pending_gc=3 awaiting_gc=4 unaccounted=0 "
    "stale_edge=0 physical_bytes=4096 "
    "referenced_logical_bytes=8192 distinct_blobs=120 total_blob_refs=456 dedup_ratio=3.8"
)


@TestScenario
@Name("parse fsck summary")
def parse_fsck_summary_integers_and_ratio(self):
    line = (
        "reachable=18432 dangling=0 unreachable=211 physical_bytes=5500000000 "
        "referenced_logical_bytes=8200000000 distinct_blobs=12000 total_blob_refs=18000 "
        "dedup_ratio=1.5"
    )
    r = parse_fsck_summary(line)
    assert r["dangling"] == 0 and r["unreachable"] == 211 and r["reachable"] == 18432, error()
    assert r["distinct_blobs"] == 12000, error()


@TestScenario
@Name("parse fsck summary partial reason")
def parse_fsck_summary_partial(self):
    line = (
        "reachable=100 dangling=0 unreachable=0 pending_gc=0 awaiting_gc=0 unaccounted=0 "
        "physical_bytes=0 referenced_logical_bytes=0 distinct_blobs=0 total_blob_refs=0 "
        "dedup_ratio=0 partial=1 reason='fsck: exceeded the deadline during "
        "'walking refs' — run against a QUIESCED pool or raise --timeout.'"
    )
    r = parse_fsck_summary(line)
    assert r["partial"] == 1, error()
    assert r["reachable"] == 100, error()
    assert "exceeded the deadline" in r["reason"], error()


@TestScenario
@Name("parse dryrun")
def parse_dryrun_entries(self):
    out = (
        "preview_deletes=2\n"
        "unreachable\tpool/blobs/ab/abcd\t100\n"
        "unreachable\tpool/trees/cd/cdef\t40\n"
    )
    r = parse_dryrun(out)
    assert r["count"] == 2, error()
    assert {e["key"] for e in r["entries"]} == {
        "pool/blobs/ab/abcd",
        "pool/trees/cd/cdef",
    }, error()


@TestScenario
@Name("parse fsck summary ignores cursor color")
def parse_fsck_summary_ignores_cursor_color(self):
    colored = (
        "\x1b[01;31m\x1b[Kreachable=\x1b[m\x1b[K120 dangling=\x1b[m\x1b[K0 "
        "unreachable=7 pending_gc=3\n"
    )
    r = parse_fsck_stdout(colored, exit_code=0, detail=False)
    assert r["reachable"] == 120 and r["dangling"] == 0 and r["unreachable"] == 7, error()


@TestScenario
@Name("parse fsck stdout collects detail rows")
def parse_fsck_stdout_detail(self):
    stdout = (
        f"{SUMMARY_LINE}\n"
        "reachable\tpool/blobs/aa/aaa\t10\n"
        "unreachable\tpool/blobs/bb/bbb\t20\n"
    )
    r = parse_fsck_stdout(stdout, exit_code=0, detail=True)
    assert r["dangling"] == 0, error()
    assert r["exit_code"] == 0, error()
    classes = {row["class"] for row in r["detail"]}
    assert classes == {"reachable", "unreachable"}, error()


@TestScenario
@Name("summary line carries stale_edge")
def summary_line_carries_stale_edge(self):
    parsed = parse_fsck_summary(SUMMARY_LINE)
    assert parsed["stale_edge"] == 0, error()
    assert parsed["unreachable"] == 7, error()


@TestScenario
@Name("missing stale_edge key fails closed")
def missing_key_fails_closed(self):
    verdict, why = stale_edge_verdict(
        {"reachable": 1, "unreachable": 0, "dangling": 0}, detail=True
    )
    assert verdict == "absent", error()
    assert "predates" in why, error()


@TestScenario
@Name("missing key fails closed even on a clean summary")
def missing_key_fails_closed_even_on_a_clean_summary(self):
    verdict, _ = stale_edge_verdict({"unreachable": 0, "dangling": 0}, detail=False)
    assert verdict == "absent", error()


@TestScenario
@Name("nonzero stale_edge on a detail scan is a hard finding")
def nonzero_on_a_detail_scan_is_a_hard_finding(self):
    parsed = parse_fsck_summary(SUMMARY_LINE.replace("stale_edge=0", "stale_edge=5"))
    verdict, why = stale_edge_verdict(parsed, detail=True)
    assert verdict == "found", error()
    assert "5" in why, error()


@TestScenario
@Name("zero stale_edge on a detail scan is clean")
def zero_on_a_detail_scan_is_clean(self):
    verdict, _ = stale_edge_verdict(parse_fsck_summary(SUMMARY_LINE), detail=True)
    assert verdict == "clean", error()


@TestScenario
@Name("summary zero with unreferenced blobs is unchecked")
def summary_zero_with_unreferenced_blobs_is_unchecked_not_clean(self):
    verdict, why = stale_edge_verdict(parse_fsck_summary(SUMMARY_LINE), detail=False)
    assert verdict == "unchecked", error()
    assert "structural" in why, error()


@TestScenario
@Name("summary zero with no unreferenced blobs is clean")
def summary_zero_with_no_unreferenced_blobs_is_genuinely_clean(self):
    line = SUMMARY_LINE.replace("unreachable=7", "unreachable=0")
    verdict, _ = stale_edge_verdict(parse_fsck_summary(line), detail=False)
    assert verdict == "clean", error()


NEW_SUMMARY_LINE = (
    "status=Ok first_failure_reason= is_partial=0 blobs_missing=0 "
    "manifests_missing_or_mismatched=0 namespaces_chain_broken=0 gc_runs_corrupted=0 "
    "keys_unparsable=0 namespaces_unchecked=0 ref_records_walked=9 intents_stored_bytes=96 "
    "blobs_listed_stored_bytes=4000 blobs_reachable=120 blobs_referenced=120 "
    "blob_references=456 blob_references_payload_bytes=8192 blobs_unreferenced=5 "
    "blobs_unreferenced_scheduled_for_deletion=3 blobs_awaiting_fold=2 blobs_unaccounted=0 "
    "manifests_unreferenced=2"
)


@TestScenario
@Name("a count the scan did not measure is none, not zero")
def unmeasured_count_is_none(self):
    r = parse_fsck_summary(NEW_SUMMARY_LINE.replace(" blobs_unreferenced=5", ""))
    assert fsck_count(r, "unreachable") is None, error()
    assert fsck_count(r, "dangling") == 0, error()
    assert fsck_count({}, "dangling") is None, error()
    assert fsck_count(None, "dangling") is None, error()


@TestScenario
@Name("new fsck summary gets the old keys")
def new_summary_gets_the_old_keys(self):
    r = parse_fsck_stdout(
        "cas-fsck: walking refs: 9 refs\n" + NEW_SUMMARY_LINE + "\n", exit_code=0, detail=False
    )
    assert r["status"] == "Ok" and r["reachable"] == 120, error()
    assert r["dangling"] == 0 and r["unreachable"] == 7, error()
    assert r["pending_gc"] == 3 and r["awaiting_gc"] == 2 and r["unaccounted"] == 0, error()
    assert r["physical_bytes"] == 4096 and r["referenced_logical_bytes"] == 8192, error()
    assert r["distinct_blobs"] == 120 and r["total_blob_refs"] == 456, error()
    assert r["partial"] == 0 and "reason" not in r, error()


@TestScenario
@Name("new partial fsck summary carries the failure reason")
def new_partial_summary_reason(self):
    line = NEW_SUMMARY_LINE.replace(
        "status=Ok first_failure_reason= is_partial=0",
        "status=Failed first_failure_reason=ScanPartial is_partial=1",
    )
    r = parse_fsck_summary(line)
    assert r["partial"] == 1 and r["reason"] == "ScanPartial", error()


@TestScenario
@Name("new fsck detail classes get the old names")
def new_detail_classes_get_the_old_names(self):
    out = (
        NEW_SUMMARY_LINE + "\n"
        "missing\tpool/blobs/aa/1\t10\n"
        "manifest-unreferenced\tpool/cas/manifests/ns/m1\t20\treclaimable-pre-precommit\n"
        "pending-gc\tpool/blobs/bb/2\t30\n"
    )
    r = parse_fsck_stdout(out, exit_code=1, detail=True)
    assert [row["class"] for row in r["detail"]] == ["dangling", "unreachable", "pending-gc"], error()
    assert "unknown_detail_classes" not in r, error()


@TestScenario
@Name("unmeasured stale_edge of a new server is unchecked")
def new_unmeasured_stale_edge_is_unchecked(self):
    r = parse_fsck_summary(NEW_SUMMARY_LINE)
    assert "stale_edge" not in r, error()
    for detail in (False, True):
        verdict, why = stale_edge_verdict(r, detail=detail)
        assert verdict == "unchecked", error()
        assert "blobs_with_stale_references" in why, error()


@TestScenario
@Name("new summary with no unreferenced objects is clean")
def new_summary_without_unreferenced_is_clean(self):
    line = NEW_SUMMARY_LINE.replace("blobs_unreferenced=5", "blobs_unreferenced=0").replace(
        "manifests_unreferenced=2", "manifests_unreferenced=0"
    )
    verdict, _ = stale_edge_verdict(parse_fsck_summary(line), detail=False)
    assert verdict == "clean", error()


@TestScenario
@Name("measured stale_edge of a new server is read")
def new_measured_stale_edge_is_read(self):
    r = parse_fsck_summary(NEW_SUMMARY_LINE + " blobs_with_stale_references=2")
    verdict, _ = stale_edge_verdict(r, detail=True)
    assert r["stale_edge"] == 2 and verdict == "found", error()


@TestScenario
@Name("parse dryrun refuses output it cannot trust")
def parse_dryrun_refuses_untrusted_output(self):
    for out in (
        "",
        "condemned\tpool/blobs/ab/abcd\t100\n",
        "blobs_previewed=1\nblobs_previewed=1\ncondemned\tpool/blobs/ab/abcd\t100\n",
        "blobs_previewed=2\ncondemned\tpool/blobs/ab/abcd\t100\n",
    ):
        try:
            parse_dryrun(out)
        except ValueError:
            continue
        assert False, error(f"parsed: {out!r}")


@TestScenario
@Name("parse dryrun of a new server")
def parse_dryrun_new_server(self):
    # The golden of CASDryRunOutput.RefusedShardLineCarriesStatusReasonCodeAndDetail
    # in src/Disks/tests/gtest_cas_command_output.cpp.
    out = (
        "blobs_previewed=4\n"
        "is_snapshot_adopted=1\n"
        "gc_shard=0 blobs_previewed=3 status=Ok reason_code=None\n"
        "gc_shard=1 status=Failed reason_code=GCRunCorrupted detail=CAS GC shard 1 (run key): a row is out of order\n"
        "gc_shard=2 blobs_previewed=1 status=Ok reason_code=None\n"
        "Unreachable\tblobs/aa\t40\n"
        "Standing\tblob-intents/bb\t24\n"
        "Pending\tblobs/cc\t50\n"
        "Candidate\tblobs/dd\t60\n"
    )
    r = parse_dryrun(out)
    assert r["count"] == 4, error()
    assert [e["key"] for e in r["entries"]] == ["blobs/aa", "blob-intents/bb", "blobs/cc", "blobs/dd"], error()
    assert [e["reason"] for e in r["entries"]] == ["Unreachable", "Standing", "Pending", "Candidate"], error()


@TestScenario
@Name("a failed dryrun keeps the rows it printed")
def failed_dryrun_keeps_printed_rows(self):
    from types import SimpleNamespace

    from cas.soak_tests.steps.checkpoint import cas_gc_dryrun

    class Node:
        name = "ch1"

        def __init__(self, output):
            self.output = output

        def command(self, cmd, timeout=None, no_checks=False):
            return SimpleNamespace(exitcode=1, output=self.output)

    old = (
        "preview_deletes=1\nsnapshot=adopted\nunreachable\tpool/blobs/ab/abcd\t100\n"
        "refused_shards=1\nrefused\tshard 1\n"
    )
    new = (
        "blobs_previewed=1\nis_snapshot_adopted=1\n"
        "gc_shard=1 blobs_previewed=NULL status=Failed reason_code=GCRunCorrupted detail=bad run\n"
        "Unreachable\tpool/blobs/ab/abcd\t100\n"
    )
    for out in (old, new):
        r = cas_gc_dryrun(node=Node(out))
        assert r["count"] is None and r["unavailable"], error(r)
        assert [e["key"] for e in r["entries"]] == ["pool/blobs/ab/abcd"], error(r)
        assert r["printed_count"] == 1, error(r)
    assert cas_gc_dryrun(node=Node(""))["entries"] is None, error()
    short = cas_gc_dryrun(node=Node(old.replace("preview_deletes=1", "preview_deletes=2")))
    assert short["printed_count"] is None and len(short["entries"]) == 1, error(short)


@TestFeature
@Name("fsck")
def feature(self):
    for scenario in loads(current_module(), Scenario):
        Scenario(run=scenario)
