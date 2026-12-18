"""Retiring a member of a CAS pool, and what a member's id may contain.

Servers that mount one pool each own what they publish under their own
`cas_server_root_id`. `SYSTEM CAS DROP POOL MEMBER` retires one such id: it
drops the member's namespaces but keeps the member's `owner`, `epoch` and
`mount` objects, so that epochs stay strictly increasing across the lives of
an id. A retired id that comes back on the next server start rejoins as an
empty member.

Decommission, staging and the GC floor select a member's objects by path
prefix. An id that contains `/` would make retiring `a` also remove the objects
of a member `a/b`, so such an id is refused.
"""

import time

from testflows.core import *
from testflows.asserts import error

from helpers.common import getuid
from cas.requirements.requirements import (
    RQ_SRS_048_CAS_Disk_ServerRootId_Rejoin,
    RQ_SRS_048_CAS_Disk_ServerRootId_Validation,
    RQ_SRS_048_CAS_DropPoolMember,
)
from cas.tests.steps import (
    collect_garbage,
    create_cas_merge_tree_table,
    insert_cas_partitions,
)

ROWS = 20
BAD_ARGUMENTS = 36

# Columns of the report that `SYSTEM CAS DROP POOL MEMBER` returns, in order.
REPORT_COLUMNS = (
    "server_root_id",
    "namespaces_removed",
    "namespaces_already_removed",
    "committed_refs_removed",
    "precommits_removed",
    "manifest_debris_removed",
    "staging_objects_removed",
    "mountpoint_objects_removed",
    "member_retired",
    "warnings",
    "namespaces_pending_gc",
)


def mount_slot(node, disk, server_root_id):
    """Return `(state, writer_epoch, retirement_verified)` of a member's mount slot."""
    row = node.query(
        "SELECT state, writer_epoch, retirement_verified FROM system.cas_mounts "
        f"WHERE disk = '{disk}' AND server_root_id = '{server_root_id}' "
        "ORDER BY writer_epoch DESC LIMIT 1"
    ).output.strip()
    if not row:
        return None, None, None
    state, epoch, verified = row.split("\t")
    return state, int(epoch), verified == "1"


@TestStep(When)
def wait_for_terminal_slot(self, node, disk, server_root_id, timeout=240):
    """Wait until the member's slot is `terminated` or `fenced`, as seen from `node`.

    A cleanly stopped server leaves `terminated`. One that did not say farewell
    shows `expired` until the disk's GC leader fences it, so each wait runs a
    GC round. Returns the terminal state.
    """
    deadline = time.monotonic() + timeout
    seen = []
    while time.monotonic() < deadline:
        state, _, _ = mount_slot(node, disk, server_root_id)
        if not seen or seen[-1] != state:
            seen.append(state)
        if state in ("terminated", "fenced"):
            note(f"mount slot states seen after the stop: {seen}")
            return state
        collect_garbage(disk=disk, nodes=[node], rounds=1)
        time.sleep(5)
    fail(f"slot of {server_root_id} never became terminal, states seen: {seen}")


@TestScenario
@Name("server root id with a slash is refused")
@Requirements(RQ_SRS_048_CAS_Disk_ServerRootId_Validation("2.0"))
def server_root_id_with_slash(self):
    """Check that a `cas_server_root_id` containing `/` is refused with `BAD_ARGUMENTS`."""
    node = self.context.node
    table = f"cas_nested_root_{getuid()}"
    pool_prefix = f"data/{table}"

    try:
        with When("a table is created on a disk whose server root id contains a slash"):
            result = node.query(
                f"CREATE TABLE {table} (p UInt8, i UInt64) ENGINE = MergeTree "
                "PARTITION BY p ORDER BY i "
                "SETTINGS disk = disk("
                "type = object_storage, object_storage_type = s3, "
                "metadata_type = cas, server_root_id = 'outer/inner', "
                f"endpoint = '{self.context.cas_endpoint_host}/"
                f"{self.context.cas_bucket}/{self.context.cas_root_prefix}/"
                f"{pool_prefix}/', "
                f"access_key_id = '{self.context.cas_access_key}', "
                f"secret_access_key = '{self.context.cas_secret_key}')",
                no_checks=True,
            )

        with Then("it is refused with BAD_ARGUMENTS"):
            assert result.exitcode == BAD_ARGUMENTS, error(
                f"exitcode={result.exitcode} output={result.output}"
            )
    finally:
        with Finally("drop the table"):
            node.query(f"DROP TABLE IF EXISTS {table} SYNC")


@TestScenario
@Name("a retired member rejoins empty")
@Requirements(
    RQ_SRS_048_CAS_DropPoolMember("2.0"),
    RQ_SRS_048_CAS_Disk_ServerRootId_Rejoin("1.0"),
)
def retire_and_rejoin(self):
    """Retire a stopped member from a surviving one, then start it again.

    Two servers mount one pool, each under its own server root id and each
    holding a table of its own. The second server is stopped cleanly, which
    leaves its mount slot terminal. The first server retires it. On its next
    start the second server must rejoin as an empty member, while the first
    server's rows are untouched.
    """
    survivor, victim = self.context.node, self.context.node2
    uid = getuid()
    survivor_table = f"cas_member_survivor_{uid}"
    victim_table = f"cas_member_victim_{uid}"
    pool_prefix = f"data/cas_member_{uid}"
    disk = f"cas_member_{uid}"
    victim_root = f"cas-{victim.name}"

    try:
        with Given("two servers mount one pool under their own server root ids"):
            for node, table in ((survivor, survivor_table), (victim, victim_table)):
                create_cas_merge_tree_table(
                    table_name=table,
                    node=node,
                    pool_prefix=pool_prefix,
                    disk_name=disk,
                )
                insert_cas_partitions(
                    table_name=table,
                    node=node,
                    partitions=(1,),
                    rows_per_partition=ROWS,
                )

        with When("the second server is stopped cleanly"):
            victim.stop_clickhouse()

        with And("its mount slot is terminal in system.cas_mounts"):
            wait_for_terminal_slot(
                node=survivor, disk=disk, server_root_id=victim_root
            )
            _, epoch_before, _ = mount_slot(survivor, disk, victim_root)

        with And("the first server retires it"):
            result = survivor.query(
                f"SYSTEM CAS DROP POOL MEMBER '{victim_root}' FROM DISK '{disk}'"
            )
            report = dict(
                zip(REPORT_COLUMNS, result.output.strip().splitlines()[-1].split("\t"))
            )
            note(f"drop pool member: {report}")

        with Then("the report names the member and marks it retired"):
            assert report["server_root_id"] == victim_root, error(report)
            assert report["member_retired"] in ("1", "true"), error(report)
            assert report["warnings"] in ("", "[]"), error(report)

        with Then("the slot reads retired and verified"):
            state, _, verified = mount_slot(survivor, disk, victim_root)
            assert state == "retired", error(state)
            assert verified, error(verified)

        with And("garbage collection clears the retired member's catalog rows"):
            collect_garbage(disk=disk, nodes=[survivor], rounds=3)

        with When("the second server starts again"):
            victim.start_clickhouse()

        with Then("it rejoins as an empty member"):
            rows = victim.query(f"SELECT count() FROM {victim_table}").output.strip()
            assert rows == "0", error(rows)

        with And("its epoch is higher than in its previous life"):
            _, epoch_after, _ = mount_slot(survivor, disk, victim_root)
            assert epoch_after > epoch_before, error(
                f"before={epoch_before} after={epoch_after}"
            )

        with And("it accepts writes again"):
            insert_cas_partitions(
                table_name=victim_table,
                node=victim,
                partitions=(1,),
                rows_per_partition=ROWS,
            )
            rows = victim.query(f"SELECT count() FROM {victim_table}").output.strip()
            assert rows == str(ROWS), error(rows)

        with And("the first server kept its rows"):
            rows = survivor.query(
                f"SELECT count() FROM {survivor_table}"
            ).output.strip()
            assert rows == str(ROWS), error(rows)
    finally:
        with Finally("start the second server and drop the tables"):
            if victim.clickhouse_pid() is None:
                victim.start_clickhouse()
            for node, table in ((survivor, survivor_table), (victim, victim_table)):
                node.query(f"DROP TABLE IF EXISTS {table} SYNC", no_checks=True)
            collect_garbage(disk=disk, nodes=[survivor], rounds=1)


@TestFeature
@Name("decommission")
def feature(self):
    """Retiring pool members and validating server root ids."""
    Scenario(run=server_root_id_with_slash)
    Scenario(run=retire_and_rejoin)
