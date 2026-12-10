"""Cancelling a CAS part upload, and limiting its bandwidth.

A part written to a CAS disk is uploaded as blobs before its manifest is
published. That upload used to ignore the remote write bandwidth limits and to
run to the end after the query that started it had been cancelled. These
scenarios throttle the upload so that it is slow enough to stop, then stop it
in each of the ways a user can:

* `max_execution_time` on the `INSERT`,
* `KILL QUERY` on the `INSERT`.

After a stop the table must hold no rows and no part, and it must accept a
new `INSERT`.
"""

import time

from testflows.core import *
from testflows.asserts import error

from helpers.common import getuid
from cas.requirements.requirements import RQ_SRS_048_CAS_MergeTree_InsertSelect
from cas.tests.steps import create_cas_merge_tree_table

COLUMNS = "p UInt8, i UInt64, payload String"
PAYLOAD_BYTES = 16384
ONE_MIB = 1024 * 1024

TIMEOUT_EXCEEDED = 159

# Seconds a stopped upload may take to end. At the bandwidth limit used here
# the whole upload would take several times longer, so finishing inside this
# window shows that the upload was stopped and did not run to the end.
STOP_WINDOW = 20


def payload_insert(table, rows):
    """Return an `INSERT ... SELECT` of `rows` incompressible payload rows."""
    return (
        f"INSERT INTO {table} SELECT 1, number, randomString({PAYLOAD_BYTES}) "
        f"FROM numbers({rows})"
    )


def rows_of_mib(mib):
    return mib * ONE_MIB // PAYLOAD_BYTES


def part_and_row_count(node, table):
    """Return `(active parts, rows)` of `table`."""
    parts = node.query(
        "SELECT count() FROM system.parts "
        f"WHERE database = currentDatabase() AND table = '{table}' AND active"
    ).output.strip()
    rows = node.query(f"SELECT count() FROM {table}").output.strip()
    return int(parts), int(rows)


@TestStep(Then)
def table_is_empty_and_usable(self, table, node=None):
    """Check that a stopped `INSERT` left nothing behind and the table still works."""
    if node is None:
        node = self.context.node

    parts, rows = part_and_row_count(node, table)
    assert (parts, rows) == (0, 0), error(f"parts={parts} rows={rows}")

    node.query(f"INSERT INTO {table} SELECT 1, number, 'x' FROM numbers(10)")
    parts, rows = part_and_row_count(node, table)
    assert (parts, rows) == (1, 10), error(f"parts={parts} rows={rows}")


@TestScenario
@Name("remote write bandwidth limit applies to a part upload")
@Requirements(RQ_SRS_048_CAS_MergeTree_InsertSelect("1.0"))
def bandwidth_limit(self):
    """Check that `max_remote_write_network_bandwidth` slows a CAS part upload down.

    The same insert runs without and with the limit. At 1 MiB/s, 8 MiB of
    incompressible payload cannot take less than several seconds.
    """
    node = self.context.node
    table = f"cas_bandwidth_{getuid()}"
    mib = 8

    with Given("a table on the CAS policy"):
        create_cas_merge_tree_table(table_name=table, columns=COLUMNS)

    with When("8 MiB is inserted without a limit"):
        start = time.monotonic()
        node.query(payload_insert(table, rows_of_mib(mib)))
        unlimited = time.monotonic() - start
        note(f"unlimited insert: {unlimited:.1f}s")

    with And("8 MiB is inserted at 1 MiB/s"):
        start = time.monotonic()
        node.query(
            payload_insert(table, rows_of_mib(mib)),
            settings=[("max_remote_write_network_bandwidth", ONE_MIB)],
        )
        limited = time.monotonic() - start
        note(f"limited insert: {limited:.1f}s")

    with Then("the limited insert took several seconds longer"):
        assert limited >= 5, error(f"limited={limited:.1f}s unlimited={unlimited:.1f}s")
        assert limited > unlimited + 3, error(
            f"limited={limited:.1f}s unlimited={unlimited:.1f}s"
        )

    with And("both inserts are in the table"):
        _, rows = part_and_row_count(node, table)
        assert rows == 2 * rows_of_mib(mib), error(rows)


@TestScenario
@Name("max_execution_time stops a part upload")
@Requirements(RQ_SRS_048_CAS_MergeTree_InsertSelect("1.0"))
def max_execution_time(self):
    """Check that `max_execution_time` ends an `INSERT` while it uploads a part.

    The upload is throttled to 1 MiB/s and would take about 32 s, but the
    query has 3 s.
    """
    node = self.context.node
    table = f"cas_max_execution_time_{getuid()}"

    with Given("a table on the CAS policy"):
        create_cas_merge_tree_table(table_name=table, columns=COLUMNS)

    with When("a throttled INSERT runs past max_execution_time"):
        start = time.monotonic()
        result = node.query(
            payload_insert(table, rows_of_mib(32)),
            settings=[
                ("max_remote_write_network_bandwidth", ONE_MIB),
                ("max_execution_time", 3),
            ],
            no_checks=True,
            retry_count=0,
        )
        elapsed = time.monotonic() - start
        note(f"insert ended after {elapsed:.1f}s with exitcode {result.exitcode}")

    with Then("it fails with TIMEOUT_EXCEEDED"):
        assert result.exitcode == TIMEOUT_EXCEEDED, error(
            f"exitcode={result.exitcode} output={result.output}"
        )

    with And("it ended long before the upload could have finished"):
        assert elapsed < STOP_WINDOW, error(f"elapsed={elapsed:.1f}s")

    with And("no rows or parts are left, and the table accepts an INSERT"):
        table_is_empty_and_usable(table=table)


@TestScenario
@Name("KILL QUERY stops a part upload")
@Requirements(RQ_SRS_048_CAS_MergeTree_InsertSelect("1.0"))
def kill_query(self):
    """Check that `KILL QUERY` ends an `INSERT` while it uploads a part."""
    node = self.context.node
    table = f"cas_kill_query_{getuid()}"
    query_id = f"cas_kill_{getuid()}"
    outcome = {}

    def run_insert():
        start = time.monotonic()
        result = node.query(
            payload_insert(table, rows_of_mib(32)),
            settings=[
                ("max_remote_write_network_bandwidth", ONE_MIB),
            ],
            query_id=query_id,
            no_checks=True,
            retry_count=0,
        )
        outcome["exitcode"] = result.exitcode
        outcome["output"] = result.output
        outcome["elapsed"] = time.monotonic() - start

    with Given("a table on the CAS policy"):
        create_cas_merge_tree_table(table_name=table, columns=COLUMNS)

    with When("a throttled INSERT is running"):
        with Pool(1) as executor:
            Step(name="insert", test=run_insert, parallel=True, executor=executor)()

            with By("killing it once it is uploading"):
                for _ in range(30):
                    running = node.query(
                        "SELECT count() FROM system.processes "
                        f"WHERE query_id = '{query_id}'"
                    ).output.strip()
                    if running == "1":
                        break
                    time.sleep(1)
                time.sleep(3)
                node.query(f"KILL QUERY WHERE query_id = '{query_id}' SYNC")

            join()

    with Then("the INSERT fails with QUERY_WAS_CANCELLED"):
        assert "QUERY_WAS_CANCELLED" in outcome["output"], error(outcome)

    with And("it ended long before the upload could have finished"):
        assert outcome["elapsed"] < STOP_WINDOW + 5, error(outcome)

    with And("no rows or parts are left, and the table accepts an INSERT"):
        table_is_empty_and_usable(table=table)


@TestFeature
@Name("cancellation")
def feature(self):
    """Bandwidth limits and cancellation of CAS part uploads."""
    Scenario(run=bandwidth_limit)
    Scenario(run=max_execution_time)
    Scenario(run=kill_query)
