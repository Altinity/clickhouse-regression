"""Unit tests for the CAS name table and the server shape probe in cas.tests.steps.compat.

Run from the repository root:

    python3 -m unittest discover -s cas/tests/steps/tests -t .
"""

import json
import os
import unittest

from cas.tests.steps import compat
from cas.tests.steps.compat import EVENT, GC_RUN_COLUMN, NEW, OLD, SYSTEM_TABLE

ROWS = os.path.join(os.path.dirname(__file__), "gc_run_rows")


class Result:
    def __init__(self, output):
        self.output = output


class ProbedServer:
    def __init__(self, name, output):
        self.name = name
        self.output = output
        self.calls = []

    def query(self, sql, settings=None):
        self.calls.append((sql, settings))
        return Result(self.output)


def captured_row(file, index):
    with open(os.path.join(ROWS, f"{file}.jsonl")) as rows:
        return json.loads(rows.read().splitlines()[index])


class ShapeProbe(unittest.TestCase):
    def setUp(self):
        compat._shapes.clear()

    def test_markers_of_each_shape(self):
        for shape, markers in compat.SHAPE_MARKERS.items():
            self.assertEqual(compat.shape_from_markers(markers), shape)

    def test_markers_of_two_shapes_fail(self):
        mixed = {"table:cas_disks", "event:CASEventDroppedContextExpired"}
        with self.assertRaisesRegex(AssertionError, "matches no CAS name shape"):
            compat.shape_from_markers(mixed)

    def test_partial_markers_fail(self):
        for markers in (set(), {"table:cas_disks"}, {"table:cas_mounts"}):
            with self.assertRaises(AssertionError):
                compat.shape_from_markers(markers)

    def test_extra_marker_fails(self):
        markers = set(compat.SHAPE_MARKERS[NEW]) | {"table:cas_mounts"}
        with self.assertRaises(AssertionError):
            compat.shape_from_markers(markers)

    def test_server_is_probed_once(self):
        node = ProbedServer("n1", "table:cas_disks\ncolumn:cas_gc.phases_in_round\n")
        self.assertEqual(compat.server_shape(node), NEW)
        self.assertEqual(compat.server_shape(node), NEW)
        self.assertEqual(len(node.calls), 1)
        sql, settings = node.calls[0]
        self.assertEqual(sql, compat.SHAPE_PROBE)
        # Without it a counter that never moved is not listed.
        self.assertIn(("system_events_show_zero_values", 1), settings)

    def test_forget_probes_again(self):
        node = ProbedServer("n2", "event:CASEventDroppedContextExpired\ntable:cas_mounts\n")
        self.assertEqual(compat.server_shape(node), OLD)
        compat.forget_server_shape(node)
        node.output = "table:cas_disks\ncolumn:cas_gc.phases_in_round\n"
        self.assertEqual(compat.server_shape(node), NEW)

    def test_probe_names_every_marker(self):
        for markers in compat.SHAPE_MARKERS.values():
            for marker in markers:
                self.assertIn(marker.split(":", 1)[1].split(".")[-1], compat.SHAPE_PROBE)


class NameTable(unittest.TestCase):
    def test_event_rows_name_events_of_their_shape(self):
        for item in compat.NAMES:
            if item.kind != EVENT:
                continue
            for shape, value in ((OLD, item.old), (NEW, item.new)):
                if isinstance(value, str):
                    self.assertIn(value, compat.PROFILE_EVENTS[shape], item)

    def test_missing_items_have_a_reason_naming_them(self):
        for item in compat.NAMES:
            if item.old is None or item.new is None:
                self.assertIn(item.suite_name, item.reason, item)

    def test_gc_run_sources_name_gc_run_columns(self):
        for item in compat.NAMES:
            if isinstance(item.new, compat.FromGcRunColumn):
                self.assertIsInstance(
                    compat.lookup(NEW, GC_RUN_COLUMN, item.new.column), str
                )

    def test_profile_event_lists(self):
        for shape in compat.SHAPES:
            names = compat.PROFILE_EVENTS[shape]
            self.assertEqual(len(names), len(set(names)))
            self.assertTrue(all(name.startswith("CAS") for name in names))
        self.assertIn("CASBlobPut", compat.PROFILE_EVENTS[OLD])
        self.assertNotIn("CASBlobPut", compat.PROFILE_EVENTS[NEW])
        self.assertIn("CASBlobsWritten", compat.PROFILE_EVENTS[NEW])

    def test_name_without_a_row_is_unchanged(self):
        for shape in compat.SHAPES:
            self.assertEqual(
                compat.server_name(shape, EVENT, "CASRefBatchFlushes"),
                "CASRefBatchFlushes",
            )

    def test_renamed_event(self):
        self.assertEqual(compat.server_name(OLD, EVENT, "CASBlobPut"), "CASBlobPut")
        self.assertEqual(compat.server_name(NEW, EVENT, "CASBlobPut"), "CASBlobsWritten")

    def test_removed_item_fails_naming_it(self):
        with self.assertRaisesRegex(
            AssertionError, "system table cas_mounts does not exist on new servers"
        ):
            compat.server_name(NEW, SYSTEM_TABLE, "cas_mounts")
        self.assertEqual(compat.absence_reason(OLD, SYSTEM_TABLE, "cas_mounts"), "")

    def test_item_read_from_another_source_fails_by_name(self):
        with self.assertRaisesRegex(AssertionError, "is read from"):
            compat.server_name(NEW, EVENT, "CASGCRetiredGraduated")

    def test_unknown_shape_fails(self):
        with self.assertRaises(AssertionError):
            compat.lookup("future", EVENT, "CASBlobPut")

    def test_state_tables(self):
        self.assertIn("cas_mounts", compat.CAS_STATE_TABLES[OLD])
        self.assertNotIn("cas_mounts", compat.CAS_STATE_TABLES[NEW])


class GcRunColumns(unittest.TestCase):
    def test_columns_of_the_legacy_row(self):
        row = captured_row("legacy", 1)
        self.assertEqual(compat.row_value(row, OLD, GC_RUN_COLUMN, "entries_condemned"), 1)
        self.assertEqual(
            compat.row_value(row, OLD, GC_RUN_COLUMN, "entries_intent_confirmed"), 1
        )

    def test_columns_of_the_typed_row(self):
        row = captured_row("typed", 1)
        self.assertEqual(
            compat.row_value(row, NEW, GC_RUN_COLUMN, "entries_intent_confirmed"), 1
        )

    def test_missing_column_fails_instead_of_reading_zero(self):
        # The captured typed rows predate the rename to blobs_newly_condemned.
        row = captured_row("typed", 1)
        with self.assertRaisesRegex(AssertionError, "blobs_newly_condemned"):
            compat.row_value(row, NEW, GC_RUN_COLUMN, "entries_condemned")


if __name__ == "__main__":
    unittest.main()
