"""Unit tests for the CAS counter helpers in cas.tests.steps.metrics.

Run from the repository root:

    python3 -m unittest discover -s cas/tests/steps/tests -t .

The fake servers answer the shape probe with the markers of one build,
``system.events`` with the counters of that build and ``cas_requests_total``
with the cells they are given.
"""

import json
import os
import unittest
from unittest import mock

from cas.tests.steps import compat
from cas.tests.steps import metrics

ROWS = os.path.join(os.path.dirname(__file__), "gc_run_rows")

MARKERS = {
    compat.OLD: "table:cas_mounts\nevent:CASEventDroppedContextExpired\n",
    compat.NEW: (
        "table:cas_disks\nevent:CASFsckRunsFailed\ncolumn:cas_gc.phases_in_round\n"
        "column:cas_gc.last_round_status:LowCardinality(Nullable(String))\n"
        "column:cas_gc.too_few_changes_rounds\n"
    ),
}


class Result:
    def __init__(self, output):
        self.output = output


class FakeServer:
    """Answers the queries the helpers send; records them in ``queries``."""

    def __init__(self, name, shape, events, cells=None):
        self.name = name
        self.shape = shape
        self.events = dict(events)
        self.cells = dict(cells or {})
        self.queries = []

    def query(self, sql, settings=None):
        self.queries.append(sql)
        if sql == compat.SHAPE_PROBE:
            return Result(MARKERS[self.shape])
        if sql == compat.REQUEST_CELLS_QUERY:
            return Result(
                "".join(
                    f"{obj}\t{request}\t{outcome}\t{value}\n"
                    for (obj, request, outcome), value in self.cells.items()
                )
            )
        if "event LIKE 'CAS%'" in sql:
            return Result(
                "".join(f"{name}\t{value}\n" for name, value in self.events.items())
            )
        if "FROM system.metrics WHERE metric LIKE 'CAS%'" in sql:
            return Result("")
        if "FROM system.events WHERE event = '" in sql:
            name = sql.split("event = '")[1].split("'")[0]
            return Result(f"{self.events[name]}\n" if name in self.events else "")
        raise AssertionError(f"unexpected query: {sql}")


def all_zero(shape):
    return {name: 0 for name in compat.PROFILE_EVENTS[shape]}


class Skipped(Exception):
    pass


def fake_skip(reason=None, message=None):
    raise Skipped(reason)


def captured_reports(file):
    with open(os.path.join(ROWS, f"{file}.jsonl")) as rows:
        return [{"row": json.loads(line)} for line in rows.read().splitlines()]


class CounterHelpers(unittest.TestCase):
    def setUp(self):
        compat._shapes.clear()

    def server(self, shape, **changes):
        events = all_zero(shape)
        events.update(changes)
        return FakeServer(f"node_{shape}", shape, events)

    def test_snapshot_carries_the_server_shape(self):
        for shape in compat.SHAPES:
            snapshot = metrics.cas_events_snapshot(self.server(shape))
            self.assertEqual(snapshot.shape, shape)

    def test_registry_lists_the_server_names(self):
        # The registry check compares these names with the server's own list, so
        # suite names added for counter checks must not be in it.
        for shape in compat.SHAPES:
            events, _ = metrics.cas_metrics(self.server(shape))
            self.assertEqual(sorted(events), sorted(compat.PROFILE_EVENTS[shape]))

    def test_blob_uploads_of_old_server(self):
        node = self.server(compat.OLD)
        before = metrics.cas_events_snapshot(node)
        node.events.update(
            CASBlobPut=3, CASBlobPutDeduplicated=1, CASBlobBodyPutAvoided=2
        )
        delta = metrics.cas_events_delta(before, metrics.cas_events_snapshot(node))
        self.assertEqual(metrics.blob_body_puts(delta), 3)
        self.assertEqual(metrics.blob_puts_avoided_or_deduped(delta), 3)

    def test_blob_uploads_of_new_server(self):
        node = self.server(compat.NEW)
        node.cells[("blob", "put", "ok")] = 10
        before = metrics.cas_events_snapshot(node)
        node.cells[("blob", "put", "ok")] = 14
        node.cells[("blob", "put", "exists")] = 1
        node.cells[("manifest", "put", "ok")] = 3
        node.events.update(CASBlobsWritten=9, CASBlobsReused=5)
        delta = metrics.cas_events_delta(before, metrics.cas_events_snapshot(node))
        self.assertEqual(metrics.blob_body_puts(delta), 4)
        # New servers do not count avoided body uploads apart from trusted adoption.
        self.assertIsNone(metrics.blob_puts_avoided_or_deduped(delta))

    def test_snapshot_without_the_reuse_counter_fails(self):
        node = self.server(compat.OLD)
        del node.events["CASBlobBodyPutAvoided"]
        with self.assertRaisesRegex(AssertionError, "CASBlobBodyPutAvoided"):
            metrics.cas_events_snapshot(node)

    def test_delta_of_two_shapes_fails(self):
        old = metrics.cas_events_snapshot(self.server(compat.OLD))
        new = metrics.cas_events_snapshot(self.server(compat.NEW))
        with self.assertRaisesRegex(AssertionError, "shape"):
            metrics.cas_events_delta(old, new)

    def test_delta_without_shape_fails(self):
        with self.assertRaisesRegex(AssertionError, "cas_events_snapshot"):
            metrics.blob_body_puts({"CASBlobPut": 1})

    def test_event_is_read_by_its_name_on_the_server(self):
        node = self.server(compat.NEW, CASGCFoldsSuppressed=7)
        self.assertEqual(metrics.cas_event(node, "CASGCClampSuppressedPasses"), 7)
        self.assertIn("event = 'CASGCFoldsSuppressed'", node.queries[-1])
        old = self.server(compat.OLD, CASBlobPut=6)
        self.assertEqual(metrics.cas_event(old, "CASBlobPut"), 6)

    def test_request_event_is_read_from_its_cell(self):
        node = self.server(compat.NEW, CASBlobsWritten=99)
        node.cells[("blob", "put", "ok")] = 7
        node.cells[("blob", "put", "exists")] = 2
        node.cells[("manifest", "put", "ok")] = 5
        self.assertEqual(metrics.cas_event(node, "CASBlobPut"), 7)
        self.assertEqual(node.queries[-1], compat.REQUEST_CELLS_QUERY)

    def test_failure_names_the_counter_on_the_server(self):
        node = self.server(compat.NEW)
        node.cells[("blob", "put", "ok")] = 2
        with self.assertRaisesRegex(
            AssertionError,
            r"CASBlobPut \(cas_requests_total blob/put/ok on new servers\)",
        ):
            metrics.cas_event_unchanged(node, "CASBlobPut", 1)

    def test_avoided_body_puts_are_not_read_on_new_servers(self):
        node = self.server(compat.NEW, CASBlobsReused=2)
        self.assertIsNone(metrics.cas_event_if_counted(node, "CASBlobBodyPutAvoided"))

    def test_counters_new_servers_cannot_tell_apart_are_not_read(self):
        # Rejected writes, blob uploads and HEAD reuse would make these grow on a
        # new server without the event they stand for.
        node = self.server(compat.NEW, CASBlobsReused=5)
        node.cells.update(
            {
                ("blob", "put", "ok"): 4,
                ("ref", "compare_and_swap", "conflict"): 3,
                ("manifest", "put", "exists"): 4,
            }
        )
        for name in ("CASConditionalWriteCommitted", "CASBlobAdoptTrusted"):
            self.assertIsNone(metrics.cas_event_if_counted(node, name), name)
            self.assertIn(name, compat.absence_reason(compat.NEW, compat.EVENT, name))

    @mock.patch.object(metrics, "skip", side_effect=fake_skip)
    def test_redeletes_are_the_answered_deletes_of_the_gc_reports(self, _):
        # Old servers counted every answered re-delete, a replaced blob included:
        # blob_deletes_answered on new servers, not CASBlobsDeleted.
        node = self.server(compat.NEW, CASBlobsDeleted=0)
        reports = captured_reports("typed")
        self.assertEqual(
            metrics.check_event_grew(node, "CASGCRetiredRedeleted", None, gc_reports=reports),
            1,
        )

    def test_unrenamed_event_is_read_on_both_shapes(self):
        for shape in compat.SHAPES:
            node = self.server(shape, CASRefBatchFlushes=2)
            self.assertEqual(metrics.cas_event(node, "CASRefBatchFlushes"), 2)

    def test_request_cells_are_summed(self):
        node = self.server(compat.NEW)
        node.cells.update(
            {
                ("other", "head", "ok"): 4,
                ("intent", "head", "ok"): 3,
                ("intent", "head", "miss"): 100,
                ("other", "head", "error"): 100,
                ("ref", "head", "ok"): 100,
            }
        )
        self.assertEqual(metrics.cas_event(node, "CASOtherHead"), 7)

    def test_request_cells_of_one_object_are_summed(self):
        node = self.server(compat.NEW)
        node.cells.update(
            {
                ("ref", "get", "ok"): 4,
                ("ref", "get", "miss"): 1,
                ("ref", "head", "ok"): 100,
                ("manifest", "get", "ok"): 100,
            }
        )
        self.assertEqual(metrics.cas_event(node, "CASRootGet"), 5)

    def test_removed_event_fails_naming_it(self):
        node = self.server(compat.NEW)
        with self.assertRaisesRegex(
            AssertionError, "CASConditionalWriteAttempts does not exist on new servers"
        ):
            metrics.cas_event(node, "CASConditionalWriteAttempts")

    def test_event_missing_from_the_server_fails(self):
        node = self.server(compat.NEW)
        del node.events["CASRefBatchFlushes"]
        with self.assertRaisesRegex(AssertionError, "CASRefBatchFlushes"):
            metrics.cas_event(node, "CASRefBatchFlushes")

    def test_counted_or_none(self):
        node = self.server(compat.NEW, CASGCFoldsSuppressed=1)
        self.assertEqual(metrics.cas_event_if_counted(node, "CASGCClampSuppressedPasses"), 1)
        self.assertIsNone(metrics.cas_event_if_counted(node, "CASBlobUploadFanoutTasks"))
        self.assertIsNone(metrics.cas_event_if_counted(node, "CASGCRetiredGraduated"))
        old = self.server(compat.OLD, CASGCRetiredGraduated=4)
        self.assertEqual(metrics.cas_event_if_counted(old, "CASGCRetiredGraduated"), 4)

    def test_meta_events_are_absent_on_both_shapes(self):
        for shape in compat.SHAPES:
            node = self.server(shape)
            self.assertIsNone(metrics.cas_event_if_counted(node, "CASMetaPut"))

    @mock.patch.object(metrics, "skip", side_effect=fake_skip)
    def test_removed_event_check_is_skipped_with_its_reason(self, _):
        node = self.server(compat.NEW)
        with self.assertRaisesRegex(Skipped, "CASBlobUploadFanoutBatches is removed"):
            metrics.check_event_grew(node, "CASBlobUploadFanoutBatches", None)

    @mock.patch.object(metrics, "skip", side_effect=fake_skip)
    def test_event_check_on_old_server_reads_the_event(self, _):
        node = self.server(compat.OLD, CASBlobUploadFanoutBatches=2)
        self.assertEqual(
            metrics.check_event_grew(node, "CASBlobUploadFanoutBatches", 1), 2
        )
        with self.assertRaises(AssertionError):
            metrics.check_event_grew(node, "CASBlobUploadFanoutBatches", 2)

    def test_gc_count_is_summed_from_the_gc_run_rows(self):
        node = self.server(compat.NEW)
        reports = captured_reports("typed")
        self.assertEqual(
            metrics.check_event_grew(
                node, "CASGCRetiredGraduated", None, gc_reports=reports
            ),
            1,
        )

    def test_walk_plans_are_the_planning_rounds_of_the_gc_reports(self):
        # New servers build the plan of a round before deciding to defer it, so
        # every Ok or TooFewChanges round built one; a NotLeader round did not.
        node = self.server(compat.NEW)
        reports = captured_reports("typed")
        planning = [r for r in reports if r["row"]["status"] in ("Ok", "TooFewChanges")]
        self.assertTrue(planning and len(planning) < len(reports))
        self.assertEqual(
            metrics.check_event_grew(node, "CASGCRefWalkPlansBuilt", None, gc_reports=reports),
            len(planning),
        )
        followers = [r for r in reports if r["row"]["status"] == "NotLeader"]
        with self.assertRaisesRegex(AssertionError, "CASGCRefWalkPlansBuilt"):
            metrics.check_event_grew(node, "CASGCRefWalkPlansBuilt", None, gc_reports=followers)

    def test_gc_count_of_zero_fails(self):
        node = self.server(compat.NEW)
        reports = captured_reports("typed")[:1]
        with self.assertRaisesRegex(AssertionError, "blobs_scheduled_for_deletion"):
            metrics.check_event_grew(
                node, "CASGCRetiredGraduated", None, gc_reports=reports
            )

    def test_gc_count_without_reports_fails(self):
        node = self.server(compat.NEW)
        with self.assertRaisesRegex(AssertionError, "SYSTEM CAS GC RUN"):
            metrics.check_event_grew(node, "CASGCRetiredCondemned", None)

    def test_gc_condemned_count_needs_the_renamed_column(self):
        node = self.server(compat.NEW)
        reports = captured_reports("typed")
        with self.assertRaisesRegex(AssertionError, "blobs_newly_condemned"):
            metrics.check_event_grew(
                node, "CASGCRetiredCondemned", None, gc_reports=reports
            )
        for report in reports:
            report["row"]["blobs_newly_condemned"] = report["row"].pop(
                "blobs_condemned"
            )
        self.assertEqual(
            metrics.check_event_grew(
                node, "CASGCRetiredCondemned", None, gc_reports=reports
            ),
            1,
        )


if __name__ == "__main__":
    unittest.main()
