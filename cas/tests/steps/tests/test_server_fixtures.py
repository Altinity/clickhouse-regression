"""Check the compat tables against names taken from the server source.

The files in ``server_fixtures`` are generated from the ClickHouse source of the
build before the CAS introspection renames and of the build after them; each file
names its source files and revisions in ``source``.
"""

import json
import os
import re
import subprocess
import unittest

from cas.tests.steps import compat

FIXTURES = os.path.join(os.path.dirname(__file__), "server_fixtures")


def fixture(name):
    with open(os.path.join(FIXTURES, f"{name}.json")) as f:
        return json.load(f)


class GcPhaseFixtures(unittest.TestCase):
    phases = fixture("gc_phases")

    def test_phase_names_exist_on_their_build(self):
        published = self.phases["new_published_phase_keys"]
        for old, new in compat.GC_PHASES.items():
            self.assertIn(old, self.phases["old_phases"])
            self.assertIn(new, published)

    def test_every_old_phase_has_a_new_name(self):
        self.assertEqual(sorted(compat.GC_PHASES), sorted(self.phases["old_phases"]))

    def test_new_phase_metric_keys_are_published(self):
        published = self.phases["new_published_phase_keys"]
        for (phase, key), new_key in compat.GC_PHASE_METRICS.items():
            self.assertIn(key, self.phases["old_phase_metric_keys"], (phase, key))
            if new_key is not None:
                self.assertIn(new_key, published[compat.GC_PHASES[phase]], (phase, key))


def sql_columns(sql):
    """The identifiers of ``sql`` that are not functions, keywords or literals."""
    sql = re.sub(r"'[^']*'", "", sql)
    words = set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]*\b(?!\s*\()", sql))
    return words - {"AND", "OR", "IN", "NOT", "IS", "NULL", "AS"}


class GcLogFixtures(unittest.TestCase):
    log = fixture("gc_log_columns")
    run_columns = fixture("gc_run_columns")

    def test_gc_log_columns_exist_on_their_build(self):
        for old, sql in {**compat.GC_LOG_COLUMNS, **compat.GC_LOG_PHASE_COLUMNS}.items():
            self.assertIn(old, self.log["old"] + self.log["old_aliases"])
            for column in sql_columns(sql):
                self.assertIn(column, self.log["new"], old)

    def test_gc_run_columns_exist_on_their_build(self):
        rows = [n for n in compat.NAMES if n.kind == compat.GC_RUN_COLUMN]
        self.assertTrue(rows)
        for row in rows:
            self.assertIn(row.old, self.run_columns["old"])
            self.assertIn(row.new, self.run_columns["new"])


class ReasonFixtures(unittest.TestCase):
    phases = fixture("gc_phases")

    def test_reasons_name_only_published_phase_keys(self):
        # A reason that sends the reader to a phase_metrics key must name one the
        # server publishes.
        published = {k for keys in self.phases["new_published_phase_keys"].values() for k in keys}
        for item in compat.NAMES:
            for token in re.findall(r"\b([a-z]+(?:_[a-z]+)+)\b", item.reason):
                if token.startswith(("ref_log_", "checkpoint_", "manifest_reads")):
                    self.assertIn(token, published, item.suite_name)

    def test_folds_suppressed_counts_the_same_folds(self):
        # Both builds increment it under suppress_destructive, which includes an
        # unconfirmed parent as well as intake suppression.
        self.assertEqual(compat.NAMES_BY_KEY[(compat.EVENT, "CASGCClampSuppressedPasses")].reason, "")


class ProfileEventFixtures(unittest.TestCase):
    events = fixture("profile_events")
    metrics = fixture("current_metrics")

    def test_registry_is_the_server_list(self):
        for shape, key in ((compat.OLD, "old"), (compat.NEW, "new")):
            self.assertEqual(sorted(compat.PROFILE_EVENTS[shape]), self.events[key], shape)

    UNIT_TEST_DIRS = (
        "cas/tests/steps/tests/",
        "cas/soak/tests/",
        "cas/soak/scenarios/tests/",
        "cas/soak_tests/tests/",
    )

    def test_counters_the_suites_read_exist_or_have_a_row(self):
        # A CAS counter that one build lacks and no row covers is read as zero there.
        root = os.path.abspath(os.path.join(FIXTURES, "..", "..", "..", "..", ".."))
        files = subprocess.run(
            ["git", "-C", root, "ls-files", "--full-name", "cas/soak_tests", "cas/soak/scenarios",
             "cas/soak/soak", "cas/soak/scripts", "cas/tests"],
            check=True, capture_output=True, text=True,
        ).stdout.split()
        self.assertIn("cas/tests/steps/metrics.py", files)
        rows = {n.suite_name for n in compat.NAMES if n.kind == compat.EVENT}
        on_both = {
            name
            for registry in (self.events, self.metrics)
            for name in registry["old"]
            if name in registry["new"]
        }
        unknown = {}
        for path in files:
            if not path.endswith(".py") or path.startswith(self.UNIT_TEST_DIRS):
                continue
            if path.endswith("compat.py"):
                continue
            with open(os.path.join(root, path)) as f:
                for name in re.findall(r"[\"'](CAS[A-Z][A-Za-z0-9]+)[\"']", f.read()):
                    if name not in rows and name not in on_both:
                        unknown.setdefault(name, set()).add(path)
        self.assertEqual(unknown, {})


class CasLogFixtures(unittest.TestCase):
    log = fixture("cas_log")

    def test_successor_rows_use_new_values(self):
        for (old_type, _), rows in compat.CAS_LOG_TYPES.items():
            self.assertIn(old_type, self.log["old_event_types"])
            for row in rows:
                self.assertIn(row.event_type, self.log["new_event_types"], row)
                if row.status is not None:
                    self.assertIn(row.status, self.log["new_statuses"], row)
                if row.reason is not None:
                    self.assertIn(row.reason, self.log["new_reasons"], row)

    def test_unmapped_types_are_old_types(self):
        for old_type in compat.CAS_LOG_UNMAPPED:
            self.assertIn(old_type, self.log["old_event_types"])


class FsckFixtures(unittest.TestCase):
    keys = fixture("fsck_summary_keys")

    def test_summary_keys_exist_on_their_build(self):
        for old_key, new_keys in compat.FSCK_SUMMARY_KEYS.items():
            self.assertIn(old_key, self.keys["old"])
            for key in new_keys:
                self.assertIn(key, self.keys["new"], old_key)

    def test_pending_cleanup_counts_have_old_names(self):
        self.assertEqual(
            compat.FSCK_SUMMARY_KEYS["janitor_pending"], ("namespace_objects_pending_cleanup",)
        )
        self.assertEqual(
            compat.FSCK_SUMMARY_KEYS["janitor_pending_bytes"],
            ("namespace_objects_pending_cleanup_stored_bytes",),
        )
        self.assertEqual(
            compat.FSCK_SUMMARY_KEYS["janitor_pending_lives"], ("namespace_lives_pending_cleanup",)
        )


if __name__ == "__main__":
    unittest.main()
