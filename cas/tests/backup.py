"""BACKUP and RESTORE of tables on a CAS pool.

A part file on a CAS disk is not an object of its own. It is a range inside a
blob envelope, so the S3 server-side copy that `BACKUP` normally uses for a file
on an S3 disk would copy the whole envelope, or fail. These scenarios back a
table up to an S3 destination on the same endpoint as the pool, which is the
case where that copy applies, and restore it into a second table.

A blob payload of 5 MiB or smaller cannot use a ranged part copy, since S3
requires 5 MiB per part, so it takes the buffered read and write path. One
scenario covers each side of that limit.
"""

from testflows.core import *
from testflows.asserts import error

from helpers.common import getuid
from cas.requirements.requirements import (
    RQ_SRS_048_CAS_Backup,
    RQ_SRS_048_CAS_Backup_SameEndpointCopy,
    RQ_SRS_048_CAS_Restore,
)
from cas.tests.steps import (
    collect_garbage,
    create_cas_merge_tree_table,
    insert_cas_payload_rows,
)

COLUMNS = "p UInt8, i UInt64, payload String"
PAYLOAD_BYTES = 16384
# Together about 1 MiB of payload, so every blob is under the 5 MiB limit.
SMALL_ROWS = 64
# Together about 10 MiB of incompressible payload, so the data file of the part
# is a blob above the 5 MiB limit.
LARGE_ROWS = 640


def backup_destination(self, name):
    """Return an `S3(...)` destination on the same endpoint as the CAS pools."""
    host = self.context.cas_endpoint_host.rstrip("/")
    bucket = self.context.cas_bucket
    root = self.context.cas_root_prefix.strip("/")
    prefix = f"{root}/" if root else ""
    return (
        f"S3('{host}/{bucket}/{prefix}backups/{name}/', "
        f"'{self.context.cas_access_key}', '{self.context.cas_secret_key}')"
    )


def table_digest(node, table):
    """Return `count, sum(hash)` over every column of `table`."""
    return node.query(
        f"SELECT count(), sum(cityHash64(p, i, payload)) FROM {table}"
    ).output.strip()


@TestStep(When)
def backup_table(self, table, destination, node=None):
    """Run `BACKUP TABLE` and check that it reports `BACKUP_CREATED`."""
    if node is None:
        node = self.context.node

    result = node.query(f"BACKUP TABLE {table} TO {destination}")
    assert "BACKUP_CREATED" in result.output, error(result.output)


@TestStep(When)
def restore_table(self, table, restored, destination, node=None):
    """Run `RESTORE TABLE ... AS ...` and check that it reports `RESTORED`."""
    if node is None:
        node = self.context.node

    result = node.query(f"RESTORE TABLE {table} AS {restored} FROM {destination}")
    assert "RESTORED" in result.output, error(result.output)


def backup_and_restore(self, rows):
    """Back up a table of `rows` payload rows to the pool's endpoint and restore it."""
    node = self.context.node
    uid = getuid()
    table = f"cas_backup_{uid}"
    restored = f"cas_backup_restored_{uid}"
    destination = backup_destination(self, f"backup_{uid}")

    try:
        with Given("a table on the CAS policy holding incompressible rows"):
            create_cas_merge_tree_table(table_name=table, columns=COLUMNS)
            insert_cas_payload_rows(
                table_name=table, rows=rows, payload_bytes=PAYLOAD_BYTES
            )
            expected = table_digest(node, table)
            note(f"source digest: {expected}")

        with When("back the table up to an S3 destination on the pool's endpoint"):
            backup_table(table=table, destination=destination)

        with And("restore the backup into a second table"):
            restore_table(table=table, restored=restored, destination=destination)

        with Then("the restored table holds the same rows"):
            actual = table_digest(node, restored)
            assert actual == expected, error(f"expected {expected}, got {actual}")

        with And("the restored table is a table on the CAS policy"):
            disk = node.query(
                "SELECT any(disk_name) FROM system.parts "
                f"WHERE database = currentDatabase() AND table = '{restored}' "
                "AND active"
            ).output.strip()
            assert disk == self.context.cas_disk_name, error(disk)
    finally:
        with Finally("drop the tables"):
            node.query(f"DROP TABLE IF EXISTS {restored} SYNC")
            node.query(f"DROP TABLE IF EXISTS {table} SYNC")


@TestScenario
@Name("backup and restore of blobs under 5 MiB")
@Requirements(
    RQ_SRS_048_CAS_Backup("1.0"),
    RQ_SRS_048_CAS_Restore("1.0"),
    RQ_SRS_048_CAS_Backup_SameEndpointCopy("1.0"),
)
def small_blobs(self):
    """Check backup to the pool's own endpoint when every blob is 5 MiB or smaller.

    Such a payload takes the buffered read and write copy.
    """
    backup_and_restore(self, rows=SMALL_ROWS)


@TestScenario
@Name("backup and restore of a blob over 5 MiB")
@Requirements(
    RQ_SRS_048_CAS_Backup("1.0"),
    RQ_SRS_048_CAS_Restore("1.0"),
    RQ_SRS_048_CAS_Backup_SameEndpointCopy("1.0"),
)
def large_blob(self):
    """Check backup to the pool's own endpoint when a blob is larger than 5 MiB.

    Such a payload is copied with a ranged server-side copy. Copying the whole
    envelope instead would restore other tables' bytes or fail outright.
    """
    backup_and_restore(self, rows=LARGE_ROWS)


@TestScenario
@Name("restore after the source table and its blobs are gone")
@Requirements(
    RQ_SRS_048_CAS_Backup("1.0"),
    RQ_SRS_048_CAS_Restore("1.0"),
)
def restore_after_garbage_collection(self):
    """Check that a backup does not depend on the blobs of the table it came from.

    The source table lives on a pool of its own. After the backup, the table is
    dropped and garbage collection runs until the pool has been reclaimed, so
    only a backup that copied the bytes can still be restored.
    """
    node = self.context.node
    uid = getuid()
    table = f"cas_backup_gc_{uid}"
    restored = f"cas_backup_gc_restored_{uid}"
    pool_prefix = f"data/{table}"
    disk = f"cas_{table}"
    destination = backup_destination(self, f"backup_{uid}")

    try:
        with Given("a table on a pool of its own holding incompressible rows"):
            create_cas_merge_tree_table(
                table_name=table,
                columns=COLUMNS,
                pool_prefix=pool_prefix,
                disk_name=disk,
            )
            insert_cas_payload_rows(
                table_name=table, rows=SMALL_ROWS, payload_bytes=PAYLOAD_BYTES
            )
            expected = table_digest(node, table)

        with And("a backup of the table"):
            backup_table(table=table, destination=destination)

        with When("the table is dropped and its pool is garbage collected"):
            node.query(f"DROP TABLE {table} SYNC")
            collect_garbage(disk=disk, nodes=[node], rounds=3)

        with And("the backup is restored"):
            restore_table(table=table, restored=restored, destination=destination)

        with Then("the restored table holds the same rows"):
            actual = table_digest(node, restored)
            assert actual == expected, error(f"expected {expected}, got {actual}")
    finally:
        with Finally("drop the tables"):
            node.query(f"DROP TABLE IF EXISTS {restored} SYNC")
            node.query(f"DROP TABLE IF EXISTS {table} SYNC")


@TestFeature
@Name("backup")
def feature(self):
    """BACKUP and RESTORE of CAS tables to the pool's own S3 endpoint."""
    Scenario(run=small_blobs)
    Scenario(run=large_blob)
    Scenario(run=restore_after_garbage_collection)
