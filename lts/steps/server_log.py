"""Collect the ClickHouse server log of a suite and check it for server bugs.

The runners and Compose stacks start ClickHouse with the image's entrypoint,
whose stdout holds only a few startup lines. The server's own logs are in
``/var/log/clickhouse-server/`` inside the container and are lost with it, so
they are copied to the suite's ``logs/`` directory, where CI collects them.
"""

import os
import re
import subprocess

from testflows.core import *

SERVER_LOG_DIR = "/var/log/clickhouse-server"
SERVER_LOGS = ("clickhouse-server.log", "clickhouse-server.err.log")
ERROR_LOG = "clickhouse-server.err.log"

# A <Fatal> entry means the server crashed; LOGICAL_ERROR is an internal
# assertion and always a server bug, whatever query caused it.
PROBLEM = re.compile(r"<Fatal>|\bLOGICAL_ERROR\b")


def server_log_problems(path, limit=20):
    """Return the lines of the log at ``path`` that show a crash or a
    ``LOGICAL_ERROR``, at most ``limit`` of them, and their total count."""
    problems = []
    count = 0
    with open(path, errors="replace") as log:
        for line in log:
            if PROBLEM.search(line):
                count += 1
                if len(problems) < limit:
                    problems.append(line.rstrip("\n")[:500])
    return problems, count


def copy_server_logs(container, logs_dir):
    """Copy the server logs out of ``container`` into ``logs_dir``. Never fails,
    so it can be used in teardown; a missing log is caught by
    ``check_server_log``."""
    os.makedirs(logs_dir, exist_ok=True)
    for name in SERVER_LOGS:
        result = subprocess.run(
            ["docker", "cp", f"{container}:{SERVER_LOG_DIR}/{name}", logs_dir],
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            note(f"could not copy {name} from {container}: {result.stderr.strip()}")


@TestScenario
@Name("clickhouse server log")
def check_server_log(self, logs_dir):
    """Check the collected server error log for crashes and ``LOGICAL_ERROR``."""
    path = os.path.join(logs_dir, ERROR_LOG)
    if not os.path.exists(path):
        fail(f"the server error log was not collected: {path} does not exist")
    note(f"{path}: {os.path.getsize(path)} bytes")
    problems, count = server_log_problems(path)
    if count:
        fail(
            f"{count} crash or LOGICAL_ERROR entries in {path}:\n"
            + "\n".join(problems)
        )
