"""Unit tests for the CAS name table and the server shape probe in cas.tests.steps.compat.

Run from the repository root:

    python3 -m unittest discover -s cas/tests/steps/tests -t .
"""

import json
import os
import re
import unittest

from cas.tests.steps import compat
from cas.tests.steps.compat import EVENT, GC_RUN_COLUMN, NEW, OLD, SYSTEM_TABLE

ROWS = os.path.join(os.path.dirname(__file__), "gc_run_rows")
FIXTURES = os.path.join(os.path.dirname(__file__), "server_fixtures")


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


# What the probe returns on a new server.
NEW_PROBE_ANSWER = (
    "table:cas_disks\n"
    "event:CASFsckRunsFailed\n"
    "column:cas_gc.phases_in_round\n"
    "column:cas_gc.last_round_status:LowCardinality(Nullable(String))\n"
    "column:cas_gc.too_few_changes_rounds\n"
)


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
        mixed = {"table:cas_disks", "event:CASBlobPut"}
        with self.assertRaisesRegex(AssertionError, "matches no CAS name shape"):
            compat.shape_from_markers(mixed)

    def test_partial_markers_fail(self):
        for markers in (set(), {"table:cas_disks"}, {"table:cas_mounts"}):
            with self.assertRaises(AssertionError):
                compat.shape_from_markers(markers)

    # Markers of builds between the two shapes, read from their source: tables
    # attached in attachSystemTables.cpp, events in ProfileEvents.cpp, columns of
    # StorageSystemCasGc.cpp (the Enum8 values are left out).
    INTERMEDIATE_BUILDS = {
        "2d5e75b8db1e": {"table:cas_disks", "column:cas_gc.phases_in_round"},
        "18f0ce4f300c": {
            "table:cas_disks",
            "column:cas_gc.phases_in_round",
            "column:cas_gc.last_round_status:Nullable(Enum8(...))",
        },
        "3eefba8b32b8": {
            "table:cas_disks",
            "column:cas_gc.phases_in_round",
            "column:cas_gc.last_round_status:LowCardinality(Nullable(String))",
            "column:cas_gc.too_few_changes_rounds",
        },
        "77f3fda44ee6": {
            "table:cas_disks",
            "column:cas_gc.phases_in_round",
            "event:CASFsckRunsFailed",
        },
    }

    def test_intermediate_builds_fail_naming_their_markers(self):
        for build, markers in self.INTERMEDIATE_BUILDS.items():
            with self.assertRaisesRegex(AssertionError, "found .*cas_gc.phases_in_round", msg=build):
                compat.shape_from_markers(markers)

    def test_extra_marker_fails(self):
        markers = set(compat.SHAPE_MARKERS[NEW]) | {"table:cas_mounts"}
        with self.assertRaises(AssertionError):
            compat.shape_from_markers(markers)

    def test_server_is_probed_once(self):
        node = ProbedServer("n1", NEW_PROBE_ANSWER)
        self.assertEqual(compat.server_shape(node), NEW)
        self.assertEqual(compat.server_shape(node), NEW)
        self.assertEqual(len(node.calls), 1)
        sql, settings = node.calls[0]
        self.assertEqual(sql, compat.SHAPE_PROBE)
        # Without it a counter that never moved is not listed.
        self.assertIn(("system_events_show_zero_values", 1), settings)

    def test_first_shape_skips_a_node_that_is_down(self):
        def shape_of(node):
            if node == "down":
                raise ConnectionRefusedError("connection refused")
            if node == "unknown":
                raise AssertionError("the server matches no CAS name shape")
            return NEW

        self.assertEqual(compat.first_shape(["down", "up"], shape_of), NEW)
        with self.assertRaises(ConnectionRefusedError):
            compat.first_shape(["down", "down"], shape_of)
        with self.assertRaises(AssertionError):
            compat.first_shape(["unknown", "up"], shape_of)

    def test_forget_probes_again(self):
        node = ProbedServer("n2", "event:CASBlobPut\ntable:cas_mounts\n")
        self.assertEqual(compat.server_shape(node), OLD)
        compat.forget_server_shape(node)
        node.output = NEW_PROBE_ANSWER
        self.assertEqual(compat.server_shape(node), NEW)

    def test_probe_names_every_marker(self):
        for markers in compat.SHAPE_MARKERS.values():
            for marker in markers:
                name = marker.split(":")[1].split(".")[-1]
                self.assertIn(f"'{name}'", compat.SHAPE_PROBE)


def probe_answer(server_items):
    """The rows ``SHAPE_PROBE`` returns from a server that has ``server_items``."""
    answer = []
    for part in compat.SHAPE_PROBE.split("UNION ALL"):
        kind = "table" if "system.tables" in part else "event" if "system.events" in part else "column"
        asked = re.findall(r"'([^']+)'", re.search(r" IN \(([^)]*)\)", part).group(1))
        for item in server_items:
            item_kind, rest = item.split(":", 1)
            name = rest.split(":")[0].split(".")[-1]
            if item_kind == kind and name in asked:
                answer.append(item)
    return answer


class ShapeOfServerRevisions(unittest.TestCase):
    """The probe against the tables, events and ``system.cas_gc`` columns of
    server revisions before, inside and after the rename series."""

    with open(os.path.join(FIXTURES, "shape_probe_items.json")) as f:
        fixture = json.load(f)

    def test_probe_asks_only_for_items_the_fixture_checked(self):
        candidates = {c.split(":")[1].split(".")[-1] for c in self.fixture["candidates"]}
        for part in compat.SHAPE_PROBE.split("UNION ALL"):
            asked = re.findall(r"'([^']+)'", re.search(r" IN \(([^)]*)\)", part).group(1))
            self.assertTrue(asked)
            self.assertLessEqual(set(asked), candidates)

    def test_each_revision_gets_its_shape(self):
        for revision in self.fixture["revisions"]:
            markers = probe_answer(revision["items"])
            with self.subTest(revision=revision["revision"], what=revision["what"], markers=markers):
                if revision["shape"] is None:
                    with self.assertRaisesRegex(AssertionError, "matches no CAS name shape"):
                        compat.shape_from_markers(markers)
                else:
                    self.assertEqual(compat.shape_from_markers(markers), revision["shape"])


class EventRegistry(unittest.TestCase):
    """The CAS events a server lists against ``PROFILE_EVENTS`` of its shape."""

    def test_same_list(self):
        for shape in compat.SHAPES:
            self.assertEqual(
                compat.event_registry_difference(shape, compat.PROFILE_EVENTS[shape]), ([], [], {})
            )

    def test_old_server_without_the_context_expired_event(self):
        # 20a939d7b91f removed it; the other old names stay.
        events = set(compat.PROFILE_EVENTS[OLD]) - {"CASEventDroppedContextExpired"}
        extra, missing, not_read = compat.event_registry_difference(OLD, events)
        self.assertEqual((extra, missing), ([], []))
        self.assertEqual(list(not_read), ["CASEventDroppedContextExpired"])
        self.assertIn("CASEventDroppedContextExpired", not_read["CASEventDroppedContextExpired"])

    def test_old_server_with_the_early_limit_events(self):
        # 1d56c05169a0 and 0df47ff93bae: before the renames, with the early queue events.
        events = (set(compat.PROFILE_EVENTS[OLD]) - {"CASEventDroppedContextExpired"}) | {
            "CASLogEarlyLimitReached",
            "CASGCLogEarlyLimitReached",
        }
        extra, missing, _ = compat.event_registry_difference(OLD, events)
        self.assertEqual((extra, missing), ([], []))

    def test_other_differences_are_reported(self):
        events = (set(compat.PROFILE_EVENTS[OLD]) - {"CASBlobPut"}) | {"CASSomethingNew"}
        extra, missing, _ = compat.event_registry_difference(OLD, events)
        self.assertEqual((extra, missing), (["CASSomethingNew"], ["CASBlobPut"]))

    def test_new_server_has_no_optional_events(self):
        events = set(compat.PROFILE_EVENTS[NEW]) | {"CASLogEarlyLimitReached"}
        events.discard("CASBlobsWritten")
        self.assertEqual(
            compat.event_registry_difference(NEW, events),
            (["CASLogEarlyLimitReached"], ["CASBlobsWritten"], {}),
        )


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
        self.assertEqual(
            compat.server_name(OLD, EVENT, "CASRefSnapshotPublishBackoff"),
            "CASRefSnapshotPublishBackoff",
        )
        self.assertEqual(
            compat.server_name(NEW, EVENT, "CASRefSnapshotPublishBackoff"),
            "CASRefSnapshotPublishBackoffs",
        )

    def test_body_puts_avoided_are_not_read_on_new_servers(self):
        # CASBlobsReused also grows when a replica adopts blobs by trust in a
        # manifest, so it cannot stand for avoided body uploads.
        self.assertIsNone(compat.lookup(NEW, EVENT, "CASBlobBodyPutAvoided"))
        self.assertIn("CASBlobsReused", compat.absence_reason(NEW, EVENT, "CASBlobBodyPutAvoided"))
        self.assertEqual(compat.lookup(OLD, EVENT, "CASBlobBodyPutAvoided"), "CASBlobBodyPutAvoided")

    def test_renamed_signal_counters(self):
        self.assertEqual(
            compat.server_name(NEW, EVENT, "CASGCClampSuppressedPasses"), "CASGCFoldsSuppressed"
        )
        self.assertEqual(
            compat.server_name(NEW, EVENT, "CASRefSnapshotPublishBackoff"),
            "CASRefSnapshotPublishBackoffs",
        )

    def test_removed_signal_counters(self):
        for name in (
            "CASRefAppendPreAttemptRefused",
            "CASRefAppendSealRejected",
            "CASRefRecoveryStragglerAdopted",
        ):
            self.assertEqual(compat.server_name(OLD, EVENT, name), name)
            self.assertIn(name, compat.absence_reason(NEW, EVENT, name))
        for shape in compat.SHAPES:
            self.assertIn(
                "marker",
                compat.absence_reason(shape, EVENT, "CASGCCondemnMarkerUnconfirmedCarry"),
            )

    def test_request_event_is_a_cell_on_new_servers(self):
        self.assertEqual(compat.server_name(OLD, EVENT, "CASBlobPut"), "CASBlobPut")
        self.assertEqual(
            compat.lookup(NEW, EVENT, "CASBlobPut"),
            compat.RequestCells(("blob",), ("put",), ("ok",)),
        )

    def test_request_cells_of_old_classes(self):
        cells = lambda name: compat.lookup(NEW, EVENT, name)
        self.assertEqual(cells("CASRootGet").objects, ("ref",))
        self.assertEqual(cells("CASRootList").objects, ("ref",))
        self.assertEqual(cells("CASOtherHead").objects, ("other", "intent"))
        self.assertEqual(cells("CASOtherPutDeduplicated").objects, ("other",))
        self.assertEqual(cells("CASBlobIntentPut").outcomes, ("ok", "exists"))
        self.assertEqual(compat.NAMES_BY_KEY[(EVENT, "CASRootGet")].reason, "")

    def test_requests_new_servers_count_differently_are_not_read(self):
        # The gc get cells also count the streamed source-edge runs, the other get
        # cells the streamed staging reads, and a batch delete is one request, in
        # the other cells when its keys are mixed.
        names = ["CASGCGet", "CASOtherGet", "CASBlobIntentDelete"] + [
            f"CAS{kind}Delete" for kind in ("Blob", "Manifest", "Root", "GC", "Other")
        ]
        for name in names:
            self.assertIsNone(compat.lookup(NEW, EVENT, name), name)
            self.assertIn(name, compat.absence_reason(NEW, EVENT, name))
            self.assertEqual(compat.lookup(OLD, EVENT, name), name)

    def test_every_request_row_is_an_old_event(self):
        for item in compat.NAMES:
            if isinstance(item.new, compat.RequestCells):
                self.assertIn(item.suite_name, compat.PROFILE_EVENTS[OLD], item)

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


class RequestCells(unittest.TestCase):
    CELLS = (
        "blob\tput\tok\t4\n"
        "blob\tput\texists\t1\n"
        "ref\tget\tok\t2\n"
        "ref\tget\tmiss\t3\n"
        "gc_state\tget\tok\t5\n"
        "server_root\tget\tok\t6\n"
    )

    def test_cells_are_parsed_and_summed(self):
        cells = compat.parse_request_cells(self.CELLS)
        self.assertEqual(cells[("ref", "get", "miss")], 3)
        get = compat.RequestCells(None, ("get",), ("ok", "miss"))
        self.assertEqual(compat.request_cells_sum(cells, get), 16)
        root_get = compat.lookup(NEW, EVENT, "CASRootGet")
        self.assertEqual(compat.request_cells_sum(cells, root_get), 5)

    def test_a_line_the_parser_does_not_know_fails(self):
        for text in (
            "blob\tput\tok\n",
            "blob\tput\tok\tmany\n",
            "blobs\tput\tok\t1\n",
            "blob\tupload\tok\t1\n",
            "blob\tput\tgone\t1\n",
        ):
            with self.assertRaises(ValueError, msg=text):
                compat.parse_request_cells(text)

    def test_unmeasured_counters_cannot_be_read(self):
        gap = compat.UnmeasuredCounters("ch2: connection refused")
        for read in (
            lambda: gap["CASBlobPut"],
            lambda: gap.get("CASBlobPut", 0),
            lambda: "CASBlobPut" in gap,
            lambda: list(gap.items()),
            lambda: bool(gap),
        ):
            with self.assertRaisesRegex(compat.CountersUnavailable, "ch2: connection refused"):
                read()

    def test_a_report_of_unmeasured_counters_shows_the_reason(self):
        import dataclasses
        import json

        @dataclasses.dataclass
        class Report:
            observations: dict

        gap = compat.UnmeasuredCounters("ch2: connection refused")
        stored = dataclasses.asdict(Report({"counters_total": gap}))
        text = json.dumps(stored, default=str)
        self.assertIn("not read: ch2: connection refused", text)

    def test_missing_cell_is_zero(self):
        cells = compat.parse_request_cells(self.CELLS)
        self.assertEqual(
            compat.request_cells_sum(cells, compat.lookup(NEW, EVENT, "CASManifestPut")), 0
        )

    def test_suite_values_of_a_new_server(self):
        cells = compat.parse_request_cells(self.CELLS)
        values = compat.suite_event_values(NEW, {"CASGCFoldsSuppressed": 7}, cells)
        self.assertEqual(values["CASBlobPut"], 4)
        self.assertEqual(values["CASBlobPutDeduplicated"], 1)
        self.assertEqual(values["CASRootGet"], 5)
        self.assertEqual(values["CASGCClampSuppressedPasses"], 7)
        self.assertNotIn("CASBlobBodyPutAvoided", values)
        self.assertNotIn("CASBlobGet", values)
        self.assertNotIn("CASBlobUploadFanoutTasks", values)

    def test_suite_values_of_an_old_server_are_its_events(self):
        self.assertEqual(compat.suite_event_values(OLD, {"CASBlobPut": 1}, {}), {})

    def test_gc_deletes_are_bounded_by_the_gc_and_mixed_delete_cells(self):
        # A batch of keys of more than one object is counted under other.
        cells = {
            ("gc_state", "delete", "ok"): 1,
            ("server_root", "delete_batch", "ok"): 2,
            ("other", "delete_batch", "error"): 4,
            ("blob", "delete_batch", "ok"): 100,
            ("gc_state", "get", "ok"): 100,
        }
        values = compat.suite_event_values(NEW, {}, cells)
        self.assertEqual(values[compat.GC_DELETES_AT_MOST], 7)

    def test_avoided_body_puts_are_bounded_by_reused_blobs(self):
        values = compat.suite_event_values(NEW, {"CASBlobsReused": 3}, {})
        self.assertEqual(values[compat.BODY_PUTS_AVOIDED_AT_MOST], 3)
        self.assertEqual(compat.suite_event_values(NEW, {}, {})[compat.BODY_PUTS_AVOIDED_AT_MOST], 0)
        self.assertEqual(
            compat.UPPER_BOUNDS,
            {
                "CASGCDelete": compat.GC_DELETES_AT_MOST,
                "CASBlobBodyPutAvoided": compat.BODY_PUTS_AVOIDED_AT_MOST,
            },
        )

    def test_a_window_with_a_node_down_keeps_what_the_others_measured(self):
        before = {"ch1": {"CASBlobList": 2}, "ch2": {"CASBlobList": 5}}
        after = {
            "ch1": {"CASBlobList": 19},
            "ch2": compat.UnmeasuredCounters("ch2: connection refused"),
        }
        total = compat.cluster_counters_delta(before, after)["_total"]
        self.assertIsInstance(total, compat.UnmeasuredCounters)
        self.assertIn("ch2: connection refused", str(total))
        self.assertEqual(compat.lower_bound(total, "CASBlobList"), 17)
        self.assertEqual(compat.lower_bound(total, "CASBlobGet"), 0)
        self.assertEqual(compat.lower_bound({"CASBlobList": 4}, "CASBlobList"), 4)

    def test_unread_request_cells_keep_the_events_that_were_read(self):
        events = {"CASRefRecoveryStreamHole": 1, "CASRootGet": 4}
        snap = compat.request_cells_unread("ch1: timeout", events)
        self.assertEqual(compat.read_value(snap, "CASRefRecoveryStreamHole"), 1)
        self.assertEqual(compat.read_value(snap, "CASRefRecoveryEpochSealed"), 0)
        self.assertIsNone(compat.read_value(snap, "CASRootGet"))
        self.assertIsNone(compat.read_value(snap, compat.GC_DELETES_AT_MOST))
        self.assertIsNone(compat.read_value(compat.UnmeasuredCounters("ch1: x"), "CASRefRecoveryStreamHole"))
        self.assertEqual(compat.read_value({"CASRootGet": 2}, "CASRootGet"), 2)

        before = {"ch1": {"CASRefRecoveryStreamHole": 0, "CASRootGet": 1}, "ch2": {"CASRootGet": 2}}
        after = {"ch1": snap, "ch2": {"CASRootGet": 7, "CASRefRecoveryStreamHole": 2}}
        delta = compat.cluster_counters_delta(before, after)
        self.assertEqual(compat.read_value(delta["ch1"], "CASRefRecoveryStreamHole"), 1)
        self.assertIsNone(compat.read_value(delta["ch1"], "CASRootGet"))
        total = delta["_total"]
        self.assertEqual(compat.read_value(total, "CASRefRecoveryStreamHole"), 3)
        self.assertIsNone(compat.read_value(total, "CASRootGet"))
        self.assertEqual(compat.lower_bound(total, "CASRootGet"), 5)

        # A cell counter read only after the window is not a lower bound of the window.
        reverse = compat.counters_delta(snap, {"CASRootGet": 9, "CASRefRecoveryStreamHole": 1})
        self.assertEqual(compat.lower_bound(reverse, "CASRootGet"), 0)
        self.assertEqual(compat.read_value(reverse, "CASRefRecoveryStreamHole"), 0)

        down = dict(after, ch2=compat.UnmeasuredCounters("ch2: connection refused"))
        total = compat.cluster_counters_delta(before, down)["_total"]
        self.assertIsNone(compat.read_value(total, "CASRefRecoveryStreamHole"))
        self.assertEqual(compat.lower_bound(total, "CASRefRecoveryStreamHole"), 1)

    def test_a_restart_window_reads_a_node_not_read_before_from_its_start(self):
        before = {"ch1": {"CASBlobList": 2}, "ch2": compat.UnmeasuredCounters("ch2: connection refused")}
        after = {"ch1": {"CASBlobList": 3}, "ch2": {"CASBlobList": 17}}
        self.assertEqual(compat.cluster_counters_delta(before, after, restarted=True)["_total"], {"CASBlobList": 18})
        total = compat.cluster_counters_delta(before, after)["_total"]
        self.assertIsNone(compat.read_value(total, "CASBlobList"))
        down = dict(after, ch2=compat.UnmeasuredCounters("ch2: connection refused"))
        total = compat.cluster_counters_delta(before, down, restarted=True)["_total"]
        self.assertIsNone(compat.read_value(total, "CASBlobList"))

    def test_a_lower_bound_decides_only_what_it_proves(self):
        gap = "not read: ch2: connection refused"
        self.assertIs(compat.within_limit(17, 17, 16), False)
        self.assertIs(compat.within_limit(3, 3, 16), True)
        self.assertIs(compat.within_limit(gap, 17, 16), False)
        self.assertIsNone(compat.within_limit(gap, 16, 16))
        self.assertIsNone(compat.within_limit("not counted: removed", 0, 16))
        self.assertIs(compat.reaches(0, 0, 1), False)
        self.assertIs(compat.reaches(gap, 1, 1), True)
        self.assertIsNone(compat.reaches(gap, 0, 1))
        self.assertIsNone(compat.reaches("not counted: removed", 0, 1))

    def test_floor_of_observed_values(self):
        self.assertEqual(compat.floor_of({"CASRootGet": 4}, "CASRootGet"), 4)
        values = {"CASRootGet": "not read: ch2", compat.at_least_key("CASRootGet"): 3}
        self.assertEqual(compat.floor_of(values, "CASRootGet"), 3)
        self.assertEqual(compat.floor_of({"CASRootGet": "not counted: x"}, "CASRootGet"), 0)

    def test_growth_is_decided_by_what_was_read(self):
        def grew(a, b):
            return b > a

        self.assertIs(compat.grew_from(0, 1, 1, grew), True)
        self.assertIs(compat.grew_from(1, 1, 1, grew), False)
        self.assertIs(compat.grew_from(0, "not read: ch2", 1, grew), True)
        self.assertIsNone(compat.grew_from(1, "not read: ch2", 1, grew))
        self.assertIsNone(compat.grew_from("not read: ch2", 5, 5, grew))
        self.assertIsNone(compat.grew_from("not read: ch2", 6, 6, grew, first_floor=5))
        self.assertIs(compat.grew_from("not read: ch2", 5, 5, grew, first_floor=5), False)

    def test_all_of_checks_fails_on_one_failure_and_waits_for_a_gap(self):
        self.assertIs(compat.all_of(True, None, False), False)
        self.assertIsNone(compat.all_of(True, None))
        self.assertIs(compat.all_of(True, True), True)


class GcLog(unittest.TestCase):
    def test_old_columns_are_selected_unchanged(self):
        self.assertEqual(compat.gc_log_columns(OLD, ("round", "error")), "round, error")

    def test_new_columns_carry_the_old_names(self):
        sql = compat.gc_log_columns(NEW, ("event_time", "round", "objects_deleted"))
        self.assertEqual(
            sql,
            "event_time, multiIf(event_type != 'RoundFinish', 0, status = 'Ok', gc_ro"
            "und_number, status = 'TooFewChanges', gc_round_number - 1, status IN ('Failed', "
            "'Cancelled') AND gc_generation IS NOT NULL, gc_round_number, 0) AS round, "
            "blobs_deleted - blobs_already_absent AS objects_deleted",
        )

    def test_round_and_outcome_of_rows_that_are_not_round_finish(self):
        # Old servers wrote round 0 and outcome Unknown on Start and Phase rows,
        # and the last committed round on a deferred one; new servers write the
        # round the attempt would have committed.
        self.assertIn("status = 'TooFewChanges', gc_round_number - 1", compat.GC_LOG_COLUMNS["round"])
        self.assertTrue(
            compat.GC_LOG_COLUMNS["outcome"].startswith(
                "multiIf(event_type != 'RoundFinish', 'Unknown', "
            )
        )

    def test_round_of_finish_rows_by_status(self):
        # Old servers wrote the committed round on a finish row, so a round that
        # failed after its commit kept it, and a round without a commit (failed
        # before it, or not the leader) wrote 0. New servers keep the generation
        # of a commit in gc_generation, NULL without one.
        round_sql = compat.GC_LOG_COLUMNS["round"]
        self.assertNotIn("NULL)", round_sql)
        self.assertIn(
            "status IN ('Failed', 'Cancelled') AND gc_generation IS NOT NULL, gc_round_number, 0)",
            round_sql,
        )

    def test_pipeline_columns_carry_the_old_names(self):
        sql = compat.gc_log_columns(
            NEW,
            ("candidates_marked", "entries_condemned", "entries_graduated", "entries_redeleted", "fence_outs"),
        )
        self.assertEqual(
            sql,
            "blobs_newly_condemned AS candidates_marked, blobs_newly_condemned AS entries_condemned, "
            "blobs_scheduled_for_deletion AS entries_graduated, "
            "blob_deletes_answered AS entries_redeleted, mounts_fenced AS fence_outs",
        )

    def test_failed_round_with_a_transient_code_is_aborted(self):
        outcome = compat.GC_LOG_COLUMNS["outcome"]
        aborted = outcome.index("'Aborted'")
        error = outcome.index("'Error'")
        self.assertLess(aborted, error)
        self.assertIn("error_code IN (499, 210, 236, 159, 209, 241)", outcome)


class GcPhases(unittest.TestCase):
    def test_new_phase_names_map_back_to_old_ones(self):
        for old, new in compat.GC_PHASES.items():
            self.assertEqual(compat.old_gc_phase(new), old)
            self.assertEqual(compat.old_gc_phase(old), old)
        self.assertEqual(compat.old_gc_phase("WritePoolStatistics"), "WritePoolStatistics")
        self.assertEqual(len(set(compat.GC_PHASES.values())), len(compat.GC_PHASES))

    def test_phase_metric_keys(self):
        self.assertEqual(
            compat.gc_phase_metric_key(OLD, "fold_ref_intake", "logs_applied"), "logs_applied"
        )
        self.assertEqual(
            compat.gc_phase_metric_key(NEW, "fold_ref_intake", "logs_applied"), "ref_logs_applied"
        )
        for phase, key in (
            ("fold_ref_intake", "logs_accounted"),
            ("fold_ref_group", "ref_folding_aborted"),
            ("fold_reduce", "transactions_unapplied"),
        ):
            self.assertIsNone(compat.gc_phase_metric_key(NEW, phase, key))
        self.assertEqual(compat.gc_phase_metric_key(NEW, "fold_reduce", "other_key"), "other_key")
        self.assertEqual(
            compat.gc_phase_metric_key(NEW, "namespace_cleanup", "janitor_keys"),
            "removed_namespace_objects_listed",
        )

    def test_removed_phase_metrics_have_a_reason_naming_them(self):
        for (phase, key), new in compat.GC_PHASE_METRICS.items():
            if new is None:
                self.assertIn(f"{phase}.{key}", compat.GC_PHASE_METRIC_REASONS[(phase, key)])

    def test_phase_rows(self):
        self.assertEqual(compat.GC_LOG_PHASE_FINISH, {OLD: "Phase", NEW: "PhaseFinish"})
        self.assertEqual(compat.GC_LOG_PHASE_COLUMNS["round_id"], "gc_round_attempt_id")


class CasLog(unittest.TestCase):
    def test_old_condition_names_the_old_type(self):
        self.assertEqual(
            compat.cas_log_condition(OLD, "watermark_renew", "recovered"),
            "event_type = 'watermark_renew' AND outcome = 'recovered'",
        )

    def test_new_condition_names_the_successor_rows(self):
        self.assertEqual(
            compat.cas_log_condition(NEW, "precommit_reclaim"),
            "((event_type = 'PrecommitRemove' AND status = 'Ok' AND reason = 'WriterSuperseded'))",
        )

    def test_type_without_a_successor_fails_naming_it(self):
        with self.assertRaisesRegex(AssertionError, "gc_recheck_verdict is split"):
            compat.cas_log_condition(NEW, "gc_recheck_verdict")

    def test_corrupt_decode_rows_of_a_new_server(self):
        # Old servers wrote corrupt_decode for an undecodable blob header and for
        # a manifest whose id or namespace did not match its ref.
        self.assertEqual(
            compat.cas_log_condition(NEW, "corrupt_decode"),
            "((event_type = 'BlobHeaderValidate' AND status = 'Failed')"
            " OR (event_type = 'ManifestRead' AND status = 'Failed' AND reason = 'ManifestIdMismatch')"
            " OR (event_type = 'ManifestRead' AND status = 'Failed'"
            " AND reason = 'ManifestNamespaceMismatch'))",
        )

    def test_counts_of_a_new_server_use_old_types(self):
        text = (
            "BlobWrite\tOk\tIntentPresent\t3\n"
            "BlobWrite\tOk\t\t2\n"
            "PrecommitRemove\tOk\tWriterSuperseded\t4\n"
            "PrecommitRemove\tOk\t\t1\n"
            "PrecommitRemove\tSkipped\tObjectAbsent\t1\n"
            "BlobDelete\tSkipped\tObjectAbsent\t8\n"
            "ManifestRead\tFailed\tManifestInvalid\t9\n"
        )
        self.assertEqual(
            compat.cas_log_counts(NEW, text),
            {"blob_put": 5, "precommit_reclaim": 4, "precommit_removed": 2},
        )

    def test_counts_of_an_old_server(self):
        self.assertEqual(
            compat.cas_log_counts(OLD, "blob_put\t3\nread_missing\t1\n"),
            {"blob_put": 3, "read_missing": 1},
        )


class CasLogLifetime(unittest.TestCase):
    def test_blob_condition_of_each_shape(self):
        # Old servers also wrote the blob hash as `<algorithm>:<hex>` (`blobIdOf`).
        self.assertEqual(
            compat.cas_log_blob_condition(OLD, "ab12"), "endsWith(object_hash, ':ab12')"
        )
        self.assertEqual(
            compat.cas_log_blob_condition(NEW, "ab12"), "endsWith(blob_hash, ':ab12')"
        )

    def test_quote_in_a_hash_fails(self):
        with self.assertRaisesRegex(AssertionError, "not a plain value"):
            compat.cas_log_blob_condition(NEW, "ab'12")

    def test_lifetime_columns_name_the_blob_of_each_shape(self):
        self.assertIn("object_hash", compat.CAS_LOG_LIFETIME_COLUMNS[OLD])
        self.assertIn("blob_hash", compat.CAS_LOG_LIFETIME_COLUMNS[NEW])
        self.assertNotIn("object_hash", compat.CAS_LOG_LIFETIME_COLUMNS[NEW])


class FsckSummary(unittest.TestCase):
    NEW_LINE = (
        "status=Ok first_failure_reason= is_partial=0 blobs_missing=0 "
        "manifests_missing_or_mismatched=1 blobs_reachable=10 blobs_unreferenced=3 "
        "manifests_unreferenced=2 blobs_listed_stored_bytes=100 intents_stored_bytes=5 "
        "keys_unparsable=0"
    )

    def test_values_keep_their_type(self):
        summary = compat.parse_key_values(self.NEW_LINE)
        self.assertEqual(summary["status"], "Ok")
        self.assertEqual(summary["first_failure_reason"], "")
        self.assertEqual(summary["blobs_reachable"], 10)

    def test_old_keys_are_sums_of_new_keys(self):
        summary = compat.fsck_summary_as_old(compat.parse_key_values(self.NEW_LINE))
        self.assertEqual(summary["dangling"], 1)
        self.assertEqual(summary["unreachable"], 5)
        self.assertEqual(summary["physical_bytes"], 105)
        self.assertEqual(summary["partial"], 0)

    def test_unparsable_keys_leave_the_counts_they_change_missing(self):
        # Old servers counted a key they could not parse as unreachable and
        # unaccounted, and its bytes; new servers count it in keys_unparsable.
        changed = ("unreachable", "unaccounted", "lifeless_keys", "physical_bytes")
        for tail in (" keys_unparsable=2", ""):
            line = self.NEW_LINE.replace(" keys_unparsable=0", tail) + " blobs_unaccounted=0"
            summary = compat.fsck_summary_as_old(compat.parse_key_values(line))
            for key in changed:
                self.assertNotIn(key, summary, (tail, key))
            self.assertEqual(summary["dangling"], 1)
        summary = compat.fsck_summary_as_old(
            compat.parse_key_values(self.NEW_LINE + " blobs_unaccounted=0")
        )
        self.assertEqual(
            [summary[k] for k in changed], [5, 0, 0, 105]
        )

    def test_unmeasured_count_stays_missing(self):
        summary = compat.fsck_summary_as_old(compat.parse_key_values(self.NEW_LINE))
        self.assertNotIn("stale_edge", summary)
        self.assertNotIn("pending_gc", summary)

    def test_a_printed_finding_fails_a_zero_check_with_an_unmeasured_sum(self):
        # New servers print a finding whenever they found one, measured in full or not.
        found = compat.fsck_summary_as_old({"blobs_missing": 1})
        self.assertNotIn("dangling", found)
        self.assertIs(compat.fsck_zero_check(found, ("dangling", "unaccounted")), False)
        unmeasured = compat.fsck_summary_as_old({"blobs_missing": 0})
        self.assertIsNone(compat.fsck_zero_check(unmeasured, ("dangling", "unaccounted")))
        clean = {"dangling": 0, "unaccounted": 0}
        self.assertIs(compat.fsck_zero_check(clean, ("dangling", "unaccounted")), True)
        self.assertIs(compat.fsck_zero_check({"dangling": "2"}, ("dangling", "unaccounted")), False)



class ShapeCommand(unittest.TestCase):
    def run_main(self, argv, stdin=""):
        import contextlib
        import io
        from unittest import mock

        out, err = io.StringIO(), io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(stdin)), contextlib.redirect_stdout(
            out
        ), contextlib.redirect_stderr(err):
            code = compat.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_probe_carries_the_setting_that_lists_zero_events(self):
        code, out, _ = self.run_main(["probe"])
        self.assertEqual(code, 0)
        self.assertEqual(out, compat.SHAPE_PROBE + " SETTINGS system_events_show_zero_values = 1\n")

    def test_shape_of_the_probe_answer(self):
        for shape in compat.SHAPES:
            answer = "\n".join(sorted(compat.SHAPE_MARKERS[shape])) + "\n"
            self.assertEqual(self.run_main(["shape"], answer)[:2], (0, shape + "\n"))
        code, out, err = self.run_main(["shape"], "table:cas_disks\n")
        self.assertEqual((code, out), (1, ""))
        self.assertIn("matches no CAS name shape", err)

    def test_new_markers_include_the_last_renamed_column(self):
        self.assertIn("column:cas_gc.too_few_changes_rounds", compat.SHAPE_MARKERS[NEW])
        for markers in compat.SHAPE_MARKERS.values():
            for marker in markers:
                self.assertIn(marker.split(":")[1].split(".")[-1], compat.SHAPE_PROBE, marker)

if __name__ == "__main__":
    unittest.main()
