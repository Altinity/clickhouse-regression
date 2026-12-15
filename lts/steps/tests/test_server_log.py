"""Unit tests for lts.steps.server_log.

Run from the repository root:

    python3 -m unittest discover -s lts/steps/tests -t .
"""

import os
import tempfile
import unittest

from lts.steps.server_log import server_log_problems

ERR_LOG = """\
2026.11.30 11:41:05.000001 [ 1 ] {} <Error> Application: Code: 60. DB::Exception: Unknown table expression identifier 'x'. (UNKNOWN_TABLE)
2026.11.30 11:41:06.000002 [ 2 ] {q1} <Error> executeQuery: Code: 49. DB::Exception: Bad cast from type A to B. (LOGICAL_ERROR) (version 26.8.39.20001)
2026.11.30 11:41:07.000003 [ 3 ] {} <Fatal> BaseDaemon: ########## Short fault info ############
2026.11.30 11:41:08.000004 [ 4 ] {} <Error> Application: mentions NOT_A_LOGICAL_ERROR_CODE only
"""


class ServerLogProblemsTestCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.dir.cleanup()

    def write(self, content):
        path = os.path.join(self.dir.name, "clickhouse-server.err.log")
        with open(path, "w") as f:
            f.write(content)
        return path

    def test_crash_and_logical_error(self):
        problems, count = server_log_problems(self.write(ERR_LOG))
        self.assertEqual(count, 2)
        self.assertIn("(LOGICAL_ERROR)", problems[0])
        self.assertIn("<Fatal>", problems[1])

    def test_ordinary_errors_are_not_problems(self):
        problems, count = server_log_problems(self.write(ERR_LOG.splitlines()[0]))
        self.assertEqual((problems, count), ([], 0))

    def test_limit(self):
        line = "<Fatal> BaseDaemon: frame\n"
        problems, count = server_log_problems(self.write(line * 30), limit=5)
        self.assertEqual((len(problems), count), (5, 30))


if __name__ == "__main__":
    unittest.main()
