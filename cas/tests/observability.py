"""What an operator can read from CAS system tables.

* `system.cas_log` is the audit log of CAS decisions. A normal insert, read and
  drop must leave a readable record of the part lifecycle and no error event.
* `system.cas_mounts` shows the mount lease of every pool member. A running
  server must keep its own lease live and keep renewing it.
"""

import time

from testflows.core import *
from testflows.asserts import error

from helpers.common import getuid
from cas.requirements.requirements import RQ_SRS_048_CAS_MergeTree_InsertSelect
from cas.cas_mode import CAS_DISK
from cas.tests.steps import create_cas_merge_tree_table

COLUMNS = "p UInt8, i UInt64, payload String"

# Events that mean something went wrong. None may appear in a normal workload.
ERROR_EVENTS = (
    "dangling_access",
    "corrupt_dangle",
    "corrupt_decode",
    "snap_journal_incoherent",
    "foreign_interference",
    "exception",
)


def flush_logs(node):
    node.query("SYSTEM FLUSH LOGS")


def log_event_counts(node, disk):
    """Return `{event_type: count}` of all `cas_log` rows of `disk`.

    Callers subtract two snapshots instead of filtering on time, because the
    server and session time zones can differ between configurations.
    """
    rows = node.query(
        f"SELECT event_type, count() FROM system.cas_log WHERE disk_name = '{disk}' "
        "GROUP BY event_type ORDER BY event_type FORMAT TSV"
    ).output.strip()
    counts = {}
    for line in rows.splitlines():
        name, count = line.split("\t")
        counts[name] = int(count)
    return counts


def new_events(before, after):
    return {n: after[n] - before.get(n, 0) for n in after if after[n] > before.get(n, 0)}


@TestScenario
@Name("cas_log records the part lifecycle")
@Requirements(RQ_SRS_048_CAS_MergeTree_InsertSelect("1.0"))
def cas_log_part_lifecycle(self):
    """Check that `system.cas_log` records an insert and a drop, and no error."""
    node = self.context.node
    disk = CAS_DISK  # the pool disk; with --cas-s3-cache the table disk is a cache in front of it
    table = f"cas_log_{getuid()}"

    with Given("the events logged so far"):
        flush_logs(node)
        before = log_event_counts(node, disk)

    with And("a table on the CAS policy"):
        create_cas_merge_tree_table(table_name=table, columns=COLUMNS)

    with When("rows are inserted and read back"):
        node.query(
            f"INSERT INTO {table} SELECT 1, number, randomString(2048) "
            "FROM numbers(200)"
        )
        count = node.query(f"SELECT count() FROM {table}").output.strip()
        assert count == "200", error(count)

    with And("the table is dropped"):
        node.query(f"DROP TABLE {table} SYNC")

    with And("the logs are flushed"):
        flush_logs(node)
        counts = new_events(before, log_event_counts(node, disk))
        note(f"new cas_log events: {counts}")

    with Then("the insert wrote content"):
        written = counts.get("blob_put", 0) + sum(
            n for name, n in counts.items() if name.startswith("blob_reuse")
        )
        assert written > 0, error(counts)

    with And("the part build was started, published and its manifest stored"):
        for name in ("build_start", "build_publish", "manifest_put"):
            assert counts.get(name, 0) > 0, error((name, counts))

    with And("dropping the table dropped the ref"):
        assert counts.get("ref_drop", 0) > 0, error(counts)

    with And("no error event was logged"):
        errors = {name: counts[name] for name in ERROR_EVENTS if name in counts}
        assert not errors, error(errors)

    with And("every row has a decision and a time"):
        bad = node.query(
            "SELECT count() FROM system.cas_log "
            f"WHERE disk_name = '{disk}' "
            "AND (event_type = '' OR event_time_microseconds = toDateTime64(0, 6))"
        ).output.strip()
        assert bad == "0", error(bad)


@TestScenario
@Name("own mount lease is live and renewed")
@Requirements(RQ_SRS_048_CAS_MergeTree_InsertSelect("1.0"))
def own_mount_renewal(self):
    """Check that this server's row in `system.cas_mounts` is live and keeps renewing.

    The row of the local server is the only one with the renewal columns
    filled in. `renewal_sequence` must grow while the server runs, and the
    lease must not be about to expire.
    """
    node = self.context.node
    disk = CAS_DISK  # the pool disk; with --cas-s3-cache the table disk is a cache in front of it

    def own_row():
        row = node.query(
            "SELECT state, lifecycle, renewal_sequence, "
            "dateDiff('second', now(), expires_at), is_leader IS NULL, "
            "renewal_attempts IS NULL "
            f"FROM system.cas_mounts WHERE disk = '{disk}' "
            "AND renewal_in_progress IS NOT NULL FORMAT TSV"
        ).output.strip()
        assert row, error(f"no own row for disk {disk}")
        state, lifecycle, sequence, remaining, no_leader, no_attempts = row.split("\t")
        return state, lifecycle, int(sequence), int(remaining)

    with Given("this server's mount row"):
        state, lifecycle, first, remaining = own_row()
        note(f"state={state} lifecycle={lifecycle} sequence={first} remaining={remaining}s")

    with Then("the lease is live"):
        assert (state, lifecycle) == ("live", "live"), error((state, lifecycle))
        assert remaining > 0, error(remaining)

    with And("the renewal sequence grows"):
        latest = first
        for _ in range(60):
            time.sleep(2)
            state, _, latest, remaining = own_row()
            if latest > first:
                break
        note(f"sequence {first} -> {latest}, state={state}, remaining={remaining}s")
        assert latest > first, error((first, latest))
        assert state == "live" and remaining > 0, error((state, remaining))


@TestFeature
@Name("observability")
def feature(self):
    """CAS audit log and mount lease visibility."""
    Scenario(run=cas_log_part_lifecycle)
    Scenario(run=own_mount_renewal)
