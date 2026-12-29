"""Schema errors raised while ``EXPORT PARTITION`` dispatches a part.

``EXPORT PARTITION`` validates the source schema against the destination twice:
when the statement is accepted, and again in the background when each part is
dispatched. The source schema can change in between. Two behaviours matter:

* A deterministic schema error at dispatch time fails the task right away
  (``FAILED`` plus a recorded exception) instead of leaving it ``PENDING``
  until the task timeout.
* A replica that has not applied the source ``ALTER`` the export was accepted
  with yet validates against an older schema. Its error is not deterministic,
  so it only retries; the task stays ``PENDING`` and completes once the
  replica catches up.

The Iceberg destination schema is pinned in the manifest when the export is
accepted, so only source-side changes can make dispatch-time validation fail.
"""

import time

from testflows.core import *
from testflows.asserts import error

from iceberg.requirements.export_partition import (
    RQ_Iceberg_ExportPartition_DispatchTimeSchema_FailFast,
    RQ_Iceberg_ExportPartition_DispatchTimeSchema_LaggingReplicaRetry,
)

from helpers.common import getuid

from iceberg.tests.export_partition.steps.common import (
    create_replicated_mergetree,
    insert_data,
    sync_replica,
    require_replicated_source,
)
from iceberg.tests.export_partition.steps.export_operations import (
    export_partition,
)
from iceberg.tests.export_partition.steps.export_status import (
    get_export_row,
    wait_for_export_status,
    wait_for_export_to_start,
)
from iceberg.tests.export_partition.steps.iceberg_destination import (
    create_iceberg_destination,
)
from iceberg.tests.export_partition.steps.verification import (
    assert_destination_row_count,
)

REPLICATED_CLUSTER = "replicated_cluster"
CATALOG_MODES_FOR_REPLICAS = ("ice", "glue")

SIMPLE_COLUMNS = "id Int64, year Int32"
SIMPLE_PARTITION_BY = "year"

SERVER_LOG = "/var/log/clickhouse-server/clickhouse-server.log"
SCHEMA_ERROR = "NUMBER_OF_COLUMNS_DOESNT_MATCH"


@TestScenario
@Requirements(RQ_Iceberg_ExportPartition_DispatchTimeSchema_FailFast("1.0"))
@Name("source ALTER after acceptance fails the export immediately")
def source_alter_after_acceptance_fails_fast(
    self, minio_root_user, minio_root_password
):
    """The export is accepted and parked with ``SYSTEM STOP MOVES``. A column
    the destination does not have is then added to the source. Once moves
    resume, dispatch-time validation fails deterministically, so the task
    must reach ``FAILED`` within seconds (the default task timeout is far
    longer than the wait below), record the exception and commit nothing.
    """
    node = self.context.node
    source_table = f"mt_{getuid()}"
    partition_id = "2020"

    with Given("create the replicated source and insert one partition"):
        create_replicated_mergetree(
            table_name=source_table,
            columns=SIMPLE_COLUMNS,
            partition_by=SIMPLE_PARTITION_BY,
        )
        insert_data(table_name=source_table, values="(1, 2020), (2, 2020), (3, 2020)")

    with And("create the Iceberg destination with the same schema"):
        destination = create_iceberg_destination(
            columns=SIMPLE_COLUMNS,
            partition_by=SIMPLE_PARTITION_BY,
            minio_root_user=minio_root_user,
            minio_root_password=minio_root_password,
        )

    try:
        with When("park the scheduler and accept the export"):
            node.query(f"SYSTEM STOP MOVES {source_table}")
            export_partition(
                source_table=source_table,
                destination=destination,
                partition_id=partition_id,
                wait_for_completion=False,
            )
            wait_for_export_to_start(
                source_table=source_table,
                destination=destination,
                partition_id=partition_id,
            )

        with And("add a column to the source only, then resume the scheduler"):
            node.query(f"ALTER TABLE {source_table} ADD COLUMN score Nullable(Int32)")
            node.query(f"SYSTEM START MOVES {source_table}")

        with Then("the task reaches FAILED without waiting for the task timeout"):
            wait_for_export_status(
                source_table=source_table,
                destination=destination,
                partition_id=partition_id,
                expected_status="FAILED",
                timeout=60,
            )

        with And("the schema exception is recorded"):
            exceptions = get_export_row(
                source_table=source_table,
                partition_id=partition_id,
                destination=destination,
                columns="last_exception_per_replica",
            )
            assert exceptions not in (None, "", "[]"), error(
                "expected a recorded exception for the dispatch-time schema "
                f"mismatch, got {exceptions!r}"
            )

        with And("nothing was committed to the destination"):
            assert_destination_row_count(
                destination=destination,
                expected=0,
                minio_root_user=minio_root_user,
                minio_root_password=minio_root_password,
            )
    finally:
        with Finally("restore the scheduler"):
            node.query(f"SYSTEM START MOVES {source_table}")


@TestScenario
@Requirements(RQ_Iceberg_ExportPartition_DispatchTimeSchema_LaggingReplicaRetry("1.0"))
@Name("replica behind on a source ALTER retries instead of failing the export")
def lagging_replica_retries(self, minio_root_user, minio_root_password):
    """The Iceberg destination already has a ``score`` column the source is
    about to get. ``replica2`` stops applying its replication queue, so it
    misses the ``ADD COLUMN``; ``replica1`` accepts the export but has
    ``SYSTEM STOP MOVES``, so only ``replica2`` dispatches. ``replica2``
    validates against its old two-column source schema and fails, which is
    not deterministic: the task must stay ``PENDING``, and must reach
    ``COMPLETED`` once ``replica2`` applies the ``ALTER``.
    """
    replica1, replica2 = self.context.nodes[0], self.context.nodes[1]
    source_table = f"mt_{getuid()}"
    partition_id = "2020"
    destination_columns = f"{SIMPLE_COLUMNS}, score Nullable(Int32)"

    with Given("create the replicated source on both replicas"):
        for i, node in enumerate((replica1, replica2), start=1):
            create_replicated_mergetree(
                table_name=source_table,
                columns=SIMPLE_COLUMNS,
                partition_by=SIMPLE_PARTITION_BY,
                zk_path=f"/clickhouse/tables/{source_table}",
                replica_name=f"r{i}",
                node=node,
            )

    with And("insert one partition and wait for replica2 to fetch it"):
        insert_data(
            table_name=source_table,
            values="(1, 2020), (2, 2020), (3, 2020)",
            node=replica1,
        )
        sync_replica(table_name=source_table, node=replica2)

    with And("create the Iceberg destination, already holding the future column"):
        destination = create_iceberg_destination(
            columns=destination_columns,
            partition_by=SIMPLE_PARTITION_BY,
            minio_root_user=minio_root_user,
            minio_root_password=minio_root_password,
            node=replica1,
            cluster_name=REPLICATED_CLUSTER,
        )

    try:
        with When("replica2 stops applying the replication queue"):
            replica2.query(f"SYSTEM STOP REPLICATION QUEUES {source_table}")

        with And(
            "replica1 adds the column (alter_sync = 1 does not wait for replica2)"
        ):
            replica1.query(
                f"ALTER TABLE {source_table} ADD COLUMN score Nullable(Int32)"
            )
            shown = replica2.query(f"SHOW CREATE TABLE {source_table}").output
            assert "score" not in shown, error(
                "replica2 applied the ALTER although its queue is stopped"
            )

        with And("replica1 accepts the export but cannot dispatch it"):
            replica1.query(f"SYSTEM STOP MOVES {source_table}")
            log_start = int(replica2.command(f"wc -l < {SERVER_LOG}").output.strip())
            export_partition(
                source_table=source_table,
                destination=destination,
                partition_id=partition_id,
                node=replica1,
                wait_for_completion=False,
            )
            wait_for_export_to_start(
                source_table=source_table,
                destination=destination,
                partition_id=partition_id,
                node=replica1,
            )

        with Then("replica2 dispatches and fails the schema validation"):
            for attempt in retries(timeout=90, delay=3):
                with attempt:
                    count = int(
                        replica2.command(
                            f"tail -n +{log_start + 1} {SERVER_LOG} "
                            f"| grep -c {SCHEMA_ERROR} || true"
                        ).output.strip()
                    )
                    assert count > 0, error(
                        f"replica2 did not hit {SCHEMA_ERROR} while it is "
                        f"behind on the ALTER"
                    )

        with And("the task is still PENDING: a lagging replica only retries"):
            for _ in range(5):
                time.sleep(2)
                status = get_export_row(
                    source_table=source_table,
                    partition_id=partition_id,
                    destination=destination,
                    columns="status",
                    node=replica1,
                )
                assert status == "PENDING", error(
                    f"a replica behind on the ALTER must not fail the export, "
                    f"got {status!r}"
                )
    finally:
        with Finally("let replica2 catch up and resume the scheduler"):
            replica2.query(f"SYSTEM START REPLICATION QUEUES {source_table}")
            replica1.query(f"SYSTEM START MOVES {source_table}")

    with Then("the export completes once replica2 has applied the ALTER"):
        wait_for_export_status(
            source_table=source_table,
            destination=destination,
            partition_id=partition_id,
            expected_status="COMPLETED",
            node=replica1,
            timeout=180,
        )

    with And("the destination holds every source row"):
        assert_destination_row_count(
            destination=destination,
            expected=3,
            minio_root_user=minio_root_user,
            minio_root_password=minio_root_password,
            node=replica1,
        )


@TestFeature
@Name("dispatch time schema")
def feature(self, minio_root_user, minio_root_password):
    """Schema errors raised while a part is dispatched."""
    require_replicated_source(
        "dispatch-time failure handling applies to ReplicatedMergeTree exports"
    )

    Scenario(test=source_alter_after_acceptance_fails_fast, flags=TE)(
        minio_root_user=minio_root_user,
        minio_root_password=minio_root_password,
    )

    if not hasattr(self.context, "nodes") or len(self.context.nodes) < 2:
        skip("need at least two ClickHouse replicas")
    if self.context.catalog not in CATALOG_MODES_FOR_REPLICAS:
        skip(
            "the lagging-replica scenario needs a catalog-registered destination "
            "shared across nodes; no_catalog mode has each replica managing its "
            "own IcebergS3 table"
        )

    Scenario(test=lagging_replica_retries, flags=TE)(
        minio_root_user=minio_root_user,
        minio_root_password=minio_root_password,
    )
