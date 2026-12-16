"""The diagnostic scripts read old and new GC logs under the old names."""

import importlib.util
import json
import pathlib

from soak import compat

_SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, _SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Node:
    def __init__(self, shape, rows):
        self.shape = shape
        self.rows = rows
        self.queries = []

    def query(self, sql, timeout=None, settings=None):
        self.queries.append(sql)
        if sql == compat.SHAPE_PROBE:
            return "\n".join(sorted(compat.SHAPE_MARKERS[self.shape]))
        return "\n".join(json.dumps(r) for r in self.rows)

    def __repr__(self):
        return f"Node({self.shape})"


def test_s45_drain_summary_of_a_new_server():
    script = _load("t8_s45_drain_observation")
    node = Node(compat.NEW, [{"event_type": "PhaseFinish", "phase": "DeleteRemovedNamespaceObjects"}])
    rows = script.gc_log_summary(node)
    sql = node.queries[-1]
    assert "sum(blobs_newly_condemned) marked" in sql
    assert "sum(blobs_deleted - blobs_already_absent) deleted" in sql
    assert "phase_metrics['removed_namespace_objects_listed']) janitor_keys" in sql
    assert "candidates_marked" not in sql and "janitor_pages']" not in sql
    assert rows[0]["phase"] == "namespace_cleanup"


def test_s45_drain_summary_of_an_old_server_is_unchanged():
    script = _load("t8_s45_drain_observation")
    node = Node(compat.OLD, [{"event_type": "Phase", "phase": "namespace_cleanup"}])
    rows = script.gc_log_summary(node)
    sql = node.queries[-1]
    assert "sum(candidates_marked) marked" in sql
    assert "phase_metrics['janitor_pages']) janitor_pages" in sql
    assert rows[0]["phase"] == "namespace_cleanup"


def test_s44_window_rows_of_a_new_server():
    script = _load("t8_s44_stuck_removing_discrimination")
    node = Node(compat.NEW, [{"event_type": "PhaseFinish", "phase": "ReadRefChanges"}])
    rows = script.gc_log_rows_for_window(node)
    sql = node.queries[-1]
    assert "status = 'TooFewChanges', gc_round_number - 1, NULL) AS round" in sql
    assert "AS outcome" in sql and "status = 'Ok'" in sql
    assert rows[0]["phase"] == "fold_ref_intake"
