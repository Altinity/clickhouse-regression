"""Unit tests for the ``SYSTEM CAS GC RUN`` row parser in cas.tests.steps.gc.

Run from the repository root:

    python3 -m unittest discover -s cas/tests/steps/tests -t .

Each file in ``gc_run_rows`` holds the rows one server build returned for the
same sequence, on the disk ``cas``: a round before a DROP TABLE, four rounds
after it, two rounds on a second server sharing the pool, and one more round
with nothing changed.
"""

import json
import os
import unittest

from cas.tests.steps.gc import parse_gc_run_report

ROWS = os.path.join(os.path.dirname(__file__), "gc_run_rows")

EXPECTED = [
    ("Ok", 0, 0),
    ("Ok", 0, 1),
    ("Ok", 1, 0),
    ("Ok", 0, 0),
    ("TooFewChanges", 0, 0),
    ("NotLeader", 0, 0),
    ("NotLeader", 0, 0),
    ("TooFewChanges", 0, 0),
]


def captured_lines(shape):
    with open(os.path.join(ROWS, f"{shape}.jsonl")) as file:
        return file.read().splitlines()


class ParseGcRunReport(unittest.TestCase):
    def check_rows(self, file, shape):
        reports = [parse_gc_run_report(line, "cas") for line in captured_lines(file)]
        self.assertEqual(
            [
                (r["status"], r["blobs_deleted"], r["manifests_deleted"])
                for r in reports
            ],
            EXPECTED,
        )
        for report in reports:
            self.assertEqual(report["disk"], "cas")
            self.assertEqual(report["shape"], shape)

    def test_legacy(self):
        self.check_rows("legacy", "legacy")

    def test_typed(self):
        self.check_rows("typed", "typed")

    def test_typed_without_blobs_in_pipeline(self):
        self.check_rows("typed_without_blobs_in_pipeline", "typed")

    def test_missing_column_fails(self):
        row = json.loads(captured_lines("typed")[2])
        del row["blobs_deleted"]
        with self.assertRaisesRegex(AssertionError, "missing \\['blobs_deleted'\\]"):
            parse_gc_run_report(json.dumps(row), "cas")

    def test_missing_column_of_every_shape_fails(self):
        row = json.loads(captured_lines("legacy")[2])
        del row["deferred"]
        with self.assertRaisesRegex(AssertionError, "legacy: missing \\['deferred'\\]"):
            parse_gc_run_report(json.dumps(row), "cas")

    def test_column_the_suite_does_not_read_is_accepted(self):
        row = json.loads(captured_lines("typed")[2])
        row["blobs_in_a_new_gauge"] = 0
        del row["blobs_pending_delete"]
        report = parse_gc_run_report(json.dumps(row), "cas")
        self.assertEqual((report["shape"], report["blobs_deleted"]), ("typed", 1))

    def test_null_count_fails(self):
        row = json.loads(captured_lines("typed")[2])
        row["blobs_deleted"] = None
        with self.assertRaisesRegex(AssertionError, "NULL in \\['blobs_deleted'\\]"):
            parse_gc_run_report(json.dumps(row), "cas")

    def test_unknown_status_fails(self):
        row = json.loads(captured_lines("typed")[0])
        row["status"] = "Failed"
        with self.assertRaisesRegex(AssertionError, "'status': 'Failed'"):
            parse_gc_run_report(json.dumps(row), "cas")

    def test_other_disk_fails(self):
        with self.assertRaises(AssertionError):
            parse_gc_run_report(captured_lines("typed")[0], "other")

    def test_two_rows_fail(self):
        with self.assertRaises(AssertionError):
            parse_gc_run_report("\n".join(captured_lines("typed")[:2]), "cas")


if __name__ == "__main__":
    unittest.main()
