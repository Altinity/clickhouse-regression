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
    assert "status = 'TooFewChanges', gc_round_number - 1, status IN ('Failed', 'Cancelled') AND gc_generation IS NOT NULL, gc_round_number, 0) AS round" in sql
    assert "AS outcome" in sql and "status = 'Ok'" in sql
    assert rows[0]["phase"] == "fold_ref_intake"


def _shape_of(answer, status=0, sent=None):
    """Run `cas_server_shape` of `scripts/cas_server_shape.sh` against a query function that
    prints `answer` and exits with `status`; the query it got goes to the file `sent`."""
    import shlex
    import subprocess

    record = f"printf '%s' \"$1\" > {shlex.quote(str(sent))}; " if sent else ""
    script = (
        f"source {_SCRIPTS / 'cas_server_shape.sh'}\n"
        f"Q() {{ {record}printf '%s' {shlex.quote(answer)}; return {status}; }}\n"
        "cas_server_shape Q\n"
    )
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True)


def _markers(shape, *extra):
    return "\n".join(sorted(compat.SHAPE_MARKERS[shape]) + list(extra)) + "\n"


def test_shell_shape_probe_names_one_shape(tmp_path):
    sent = tmp_path / "sent"
    assert _shape_of(_markers(compat.NEW), sent=sent).stdout == "new\n"
    assert sent.read_text() == compat.SHAPE_PROBE + " SETTINGS system_events_show_zero_values = 1"
    assert _shape_of(_markers(compat.OLD)).stdout == "old\n"


def test_shell_shape_probe_refuses_what_it_cannot_tell():
    inside_the_series = _markers(compat.OLD, "event:CASLogRowsDroppedLogNotReady")
    for answer, status in (("", 0), ("table:cas_disks\n", 0), (inside_the_series, 0),
                           (_markers(compat.NEW), 7)):
        p = _shape_of(answer, status)
        assert p.returncode != 0 and p.stdout == "", (answer, status, p.stdout)
    assert "CASLogRowsDroppedLogNotReady" in _shape_of(inside_the_series).stderr


def test_relink_smoke_reads_blob_puts_without_defaults():
    # The counts are printed, not compared, as on old servers before.
    text = (_SCRIPTS / "smoke_relink_validate.sh").read_text()
    assert '|| echo "0"' not in text
    assert 'blob_put_after" != "$blob_put_before"' not in text


def test_readme_counter_table_follows_the_name_table():
    import re

    readme = (_SCRIPTS.parent / "scenarios" / "README.md").read_text()
    rows = re.findall(r"^\| `(CAS\w+)` \| (.*) \|$", readme, re.M)
    assert rows
    for name, text in rows:
        found = compat.lookup(compat.NEW, compat.EVENT, name)
        if found is None:
            reason = compat.absence_reason(compat.NEW, compat.EVENT, name)
            assert text == "not counted: " + reason.split(" is removed: ", 1)[1], name
        else:
            assert not text.startswith("not counted"), name
