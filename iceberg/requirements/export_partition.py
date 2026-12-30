# These requirements were auto generated
# from software requirements specification (SRS)
# document by TestFlows v2.0.261022.1191630.
# Do not edit by hand but re-generate instead
# using 'tfs requirements generate' command.
from testflows.core import Specification
from testflows.core import Requirement

Heading = Specification.Heading

RQ_Iceberg_ExportPartition_Sanity = Requirement(
    name="RQ.Iceberg.ExportPartition.Sanity",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL support the happy path of `ALTER TABLE … EXPORT PARTITION … TO TABLE …` from a `ReplicatedMergeTree` source into a compatible Iceberg destination such that:\n"
        "\n"
        "* `EXPORT PARTITION ID '<id>'` exports exactly the rows that belong to that partition.\n"
        "* `EXPORT PARTITION ALL` exports every active partition without skipping or duplicating rows.\n"
        "* Multiple `EXPORT PARTITION` clauses chained in a single `ALTER` are accepted and produce one snapshot per partition.\n"
        "* Row counts and representative column values read back from the Iceberg destination match the exported slice of the source under each catalog mode the product claims to support.\n"
        "* `system.replicated_partition_exports` reflects `COMPLETED` for every successful export.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.sanity` (`sanity.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="2.1",
)

RQ_Iceberg_ExportPartition_Sanity_EmptyPartition = Requirement(
    name="RQ.Iceberg.ExportPartition.Sanity.EmptyPartition",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL accept `EXPORT PARTITION` against an empty partition without error:\n"
        "\n"
        "* The export reaches `COMPLETED` even though no rows are written.\n"
        "* The destination remains readable and reflects the empty contribution (no spurious data files appear).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="2.2",
)

RQ_Iceberg_ExportPartition_Sanity_CrossReplicaInitiator = Requirement(
    name="RQ.Iceberg.ExportPartition.Sanity.CrossReplicaInitiator",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL allow any replica of a `ReplicatedMergeTree` source to issue `EXPORT PARTITION`:\n"
        "\n"
        "* The chosen initiator may differ from the replica that originally inserted the data.\n"
        "* The destination ends with the same row count regardless of which replica issued the `ALTER`.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="2.3",
)

RQ_Iceberg_ExportPartition_PartitionCompatibility_AcceptedTransforms = Requirement(
    name="RQ.Iceberg.ExportPartition.PartitionCompatibility.AcceptedTransforms",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL successfully export when the source `PARTITION BY` expression matches the Iceberg partition spec across the documented transforms:\n"
        "\n"
        "* Identity partitioning, including compound identity over multiple columns.\n"
        "* `year` / `month` / `day` / `hour` time-bucket transforms.\n"
        "* `truncate[N]` on string columns.\n"
        "* `bucket[N]` on integer columns.\n"
        "* Compound specs that mix identity and a parametrised transform.\n"
        "\n"
        "In every accepted case the destination's partition spec stays stable across exports and partition values written by ClickHouse match what an external Iceberg reader expects.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.partition_compatibility` (`partition_compatibility.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="3.1",
)

RQ_Iceberg_ExportPartition_PartitionCompatibility_MismatchRejection = Requirement(
    name="RQ.Iceberg.ExportPartition.PartitionCompatibility.MismatchRejection",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL reject `EXPORT PARTITION` synchronously with `BAD_ARGUMENTS` when the source and destination partition specs disagree, including:\n"
        "\n"
        "* Different partition columns entirely.\n"
        "* Different `icebergBucket` widths (for example `bucket[8]` vs `bucket[16]`).\n"
        "* Before Altinity/ClickHouse#2074 (26.3.17+) / #2253 (26.6.2+): compound fields specified in different orders; a transform on one side and identity on the other for the same column; different `icebergTruncate` widths; different field counts (compound vs single-column); source `PARTITION BY` expressions that have no Iceberg analogue (for example `intDiv`); partitioned source paired with an unpartitioned Iceberg destination. After those merges the subset/monotonic checker currently completes those cases instead of rejecting.\n"
        "\n"
        "In every rejected case no Iceberg snapshot is created and the destination remains in its prior state.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="3.2",
)

RQ_Iceberg_ExportPartition_DataTypes_Primitives = Requirement(
    name="RQ.Iceberg.ExportPartition.DataTypes.Primitives",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL export the following primitive types into their Iceberg equivalents and read them back unchanged through both ClickHouse and an external Iceberg reader:\n"
        "\n"
        "* Integer types `Int16`, `Int32`, `Int64`, `UInt16`, `UInt32`, `UInt64`.\n"
        "* From 26.6 (Altinity/ClickHouse#2157): also `Int8`, `UInt8` (Iceberg `int`), and `Bool` (Iceberg `boolean`).\n"
        "* Floating-point types `Float32` and `Float64`.\n"
        "* Date / time types `Date`, `Date32`, `DateTime`, `DateTime64(3)`.\n"
        "* `String` and `UUID`.\n"
        "* From 26.6 (Altinity/ClickHouse#2157): `Decimal(p, s)` with precision `p <= 38` (Iceberg `decimal(p, s)`).\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.datatypes` (`datatypes.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="3.3",
)

RQ_Iceberg_ExportPartition_DataTypes_Nullable = Requirement(
    name="RQ.Iceberg.ExportPartition.DataTypes.Nullable",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL preserve `Nullable(T)` semantics for any supported `T`:\n"
        "\n"
        "* Explicit `NULL` values are exported as Iceberg nulls.\n"
        "* Round-trip reads return `NULL` (not a default sentinel) for the same rows.\n"
        "* Numeric (`Nullable(Int64)`, `Nullable(UInt64)`) and string-backed (`Nullable(String)`) cases are exercised.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="3.4",
)

RQ_Iceberg_ExportPartition_DataTypes_Composite = Requirement(
    name="RQ.Iceberg.ExportPartition.DataTypes.Composite",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL export the documented composite types into their Iceberg analogues:\n"
        "\n"
        "* `Array(T)` for numeric (`Int32`, `UInt32`, `UInt64`) and string element types.\n"
        "* `Map(K, V)` (verified for `Map(String, Int64)`).\n"
        "* `Tuple(T1, T2, …)` mapped to an Iceberg struct, verified for a `(Int32, String)` tuple.\n"
        "\n"
        "Element ordering and key/value pairings SHALL match the source after a round-trip.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="3.5",
)

RQ_Iceberg_ExportPartition_DataTypes_UnsupportedRejection = Requirement(
    name="RQ.Iceberg.ExportPartition.DataTypes.UnsupportedRejection",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL fail explicitly — and SHALL NOT silently coerce, downcast, or drop data — when an exported column has no supported Iceberg mapping in this release:\n"
        "\n"
        "* Before 26.6: narrow integers `Int8` and `UInt8`, `Bool`, and `Decimal(p, s)`.\n"
        "* `FixedString(N)`.\n"
        "* From 26.6: `Decimal(p, s)` with precision `p > 38` (Iceberg decimal is limited to 38).\n"
        "* `Enum8` (and its variants).\n"
        "* `LowCardinality(T)` (including `Array(LowCardinality(String))`).\n"
        "\n"
        "The rejection SHALL fire either when the destination is created or when the export is issued, before any data files are written.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="3.6",
)

RQ_Iceberg_ExportPartition_DataTypes_ExportSurfaces = Requirement(
    name="RQ.Iceberg.ExportPartition.DataTypes.ExportSurfaces",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL preserve the same Iceberg type mapping and round-trip row equality when the export is issued as either `EXPORT PARTITION ID '<id>'` or `EXPORT PART '<part_name>'` against a `no_catalog` IcebergS3 destination (direct writes, no REST/Glue catalog on read-back).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="3.7",
)

RQ_Iceberg_ExportPartition_Casting_SafeCasts = Requirement(
    name="RQ.Iceberg.ExportPartition.Casting.SafeCasts",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL apply the same safe positional column casts during `EXPORT PARTITION` that `INSERT INTO <iceberg_destination> SELECT * FROM <source>` applies when the MergeTree source and Iceberg destination schemas differ only by `canBeSafelyCast`-permitted type pairs. The exported rows and committed snapshot metadata SHALL match an INSERT SELECT benchmark on a twin destination.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.casting` (`casting.py`, `safe`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="3.8",
)

RQ_Iceberg_ExportPartition_Casting_LossyCasts = Requirement(
    name="RQ.Iceberg.ExportPartition.Casting.LossyCasts",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "Before 26.8, [ClickHouse] SHALL reject `EXPORT PARTITION` that would require a lossy cast when `export_merge_tree_part_allow_lossy_cast = 0`, and SHALL accept the export (with truncated values matching INSERT SELECT) when the setting is enabled. From 26.8 (Altinity/ClickHouse#2878) the setting is obsolete and [ClickHouse] SHALL always accept the export, with truncated values matching INSERT SELECT.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.casting` (`casting.py`, `lossy`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="3.9",
)

RQ_Iceberg_ExportPartition_SchemaCompatibility_PartitionKeyNameAndPosition = Requirement(
    name="RQ.Iceberg.ExportPartition.SchemaCompatibility.PartitionKeyNameAndPosition",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL verify, by name and position, that every top-level column owning a source `PARTITION BY` column or subcolumn occupies the same position in the destination schema (Altinity/ClickHouse#2134, closing #2123). Columns are otherwise matched positionally, like `INSERT INTO dest SELECT * FROM src`, so a partition-key column that has moved or been renamed WOULD otherwise receive the wrong values and change which Iceberg partitions the rows land in.\n"
        "\n"
        "* If the destination column at that position has a different name, `EXPORT PARTITION` / `EXPORT PART` SHALL be rejected synchronously with `BAD_ARGUMENTS` whose message identifies the partition-key column.\n"
        "* If that owning column contains a named `Tuple`, its element names SHALL be declared in the same order on both sides, recursively through nested tuples and through `Array` / `Map` containers. A layout mismatch SHALL be rejected with `BAD_ARGUMENTS`.\n"
        "* This check does not itself verify type compatibility (for example `DateTime` timezone drift). Type mismatches remain subject to the existing positional cast gate (`canBeSafelyCast`, or `export_merge_tree_part_allow_lossy_cast = 1`).\n"
        "* The check applies even when both tables' `PARTITION BY` expressions are textually identical.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.schema_compatibility` (`schema_compatibility.py`); also `partition_compatibility.py` (`reversed destination column order maps values by name`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="3.10",
)

RQ_Iceberg_ExportPartition_SchemaCompatibility_CreateTimeSchemas = Requirement(
    name="RQ.Iceberg.ExportPartition.SchemaCompatibility.CreateTimeSchemas",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL apply a consistent accept/reject oracle when the source MergeTree and Iceberg destination are created with schemas that already differ, without any subsequent `ALTER` (distinct from schema-evolution-between-exports):\n"
        "\n"
        "* **Presence.** A column present on only one side SHALL cause a column-count mismatch. Under the default `export_merge_tree_part_schema_match_mode = 'POSITION'` with `export_merge_tree_part_ignore_extra_source_columns = 0`, mismatch in either direction SHALL be rejected with `NUMBER_OF_COLUMNS_DOESNT_MATCH` and SHALL NOT schedule an export.\n"
        "* **Name.** Non-partition-key columns MAY differ in name; matching is positional. Partition-key owning columns MUST have the same name at the same position (see `SchemaCompatibility.PartitionKeyNameAndPosition`).\n"
        "* **Type.** Differing types on a kept positional pair SHALL follow the casting rules (`SafeCasts` / `LossyCasts`); before 26.8, a lossy pair SHALL be rejected unless `export_merge_tree_part_allow_lossy_cast = 1`.\n"
        "* **Position.** Swapping a partition-key owning column with a neighbour SHALL be rejected. Swapping equal-typed non-partition-key columns SHALL be accepted under positional matching.\n"
        "* **Default.** Differing `DEFAULT` expressions on an otherwise compatible present column SHALL NOT by themselves reject the export of explicitly inserted values.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.schema_compatibility` (`schema_compatibility.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="3.11",
)

RQ_Iceberg_ExportPartition_ManifestIntegrity_SnapshotChain = Requirement(
    name="RQ.Iceberg.ExportPartition.ManifestIntegrity.SnapshotChain",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL extend the destination's snapshot list by exactly one append snapshot per successful export, and the resulting Iceberg metadata SHALL be internally consistent with the rows and files written:\n"
        "\n"
        "* The new snapshot's `parent_snapshot_id` SHALL point at the previously current snapshot.\n"
        "* The snapshot summary's `total-records` SHALL match the row count contributed by the export.\n"
        "* Repeated exports SHALL form a single linear chain, never a branch.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.manifest_integrity` (`manifest_integrity.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="4.1",
)

RQ_Iceberg_ExportPartition_ManifestIntegrity_PartitionSpec = Requirement(
    name="RQ.Iceberg.ExportPartition.ManifestIntegrity.PartitionSpec",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL emit manifests whose partition-spec field references the same source columns the MergeTree `PARTITION BY` was defined on, so external pruning by partition value works without manual remapping.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="4.2",
)

RQ_Iceberg_ExportPartition_ManifestIntegrity_ColumnStats = Requirement(
    name="RQ.Iceberg.ExportPartition.ManifestIntegrity.ColumnStats",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL populate per–data-file column statistics in committed manifests sufficient for selective reads:\n"
        "\n"
        "* `value_counts`, `null_value_counts`, `lower_bounds`, and `upper_bounds` are present for every required column on every data file.\n"
        "* `value_counts` summed across all data files SHALL equal the total row count contributed by the export.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="4.3",
)

RQ_Iceberg_ExportPartition_ManifestIntegrity_PathLayout = Requirement(
    name="RQ.Iceberg.ExportPartition.ManifestIntegrity.PathLayout",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL write every data file under the destination Iceberg table's configured S3 prefix; no file SHALL escape that prefix or land in another table's directory.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="4.4",
)

RQ_Iceberg_ExportPartition_ManifestIntegrity_ExternalReader = Requirement(
    name="RQ.Iceberg.ExportPartition.ManifestIntegrity.ExternalReader",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse]'s exported metadata SHALL be interoperable, not just self-consistent. An independent Iceberg reader (PyIceberg, in the regression suite) SHALL list the snapshots, read the data files, and return row counts and column values that match the source slice.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="4.5",
)

RQ_Iceberg_ExportPartition_CatalogIntegration_NoCatalog = Requirement(
    name="RQ.Iceberg.ExportPartition.CatalogIntegration.NoCatalog",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL produce a `no_catalog` (`IcebergS3`) destination — where the warehouse `metadata.json` pointer is managed directly, with no external catalog — whose committed data is independently readable:\n"
        "\n"
        "* The committed slice can be read through the `icebergS3` table function pointed at the same warehouse prefix.\n"
        "* Dropping the destination table from ClickHouse SHALL NOT delete the committed data; the same files remain readable through `icebergS3`.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.catalogs` (`catalogs.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="4.6",
)

RQ_Iceberg_ExportPartition_CatalogIntegration_RestGlue = Requirement(
    name="RQ.Iceberg.ExportPartition.CatalogIntegration.RestGlue",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL commit exports through the same catalog-aware metadata paths used in production for **REST** and **Glue** (Hive-metastore-compatible) catalogs, registering the export with the configured catalog:\n"
        "\n"
        "* After commit the new snapshot SHALL be visible through the same catalog object operators use for production (REST or Glue).\n"
        "* An external Iceberg reader connected to the same catalog SHALL list the snapshot and read the data files written by ClickHouse.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="4.7",
)

RQ_Iceberg_ExportPartition_Transactions_SnapshotChain = Requirement(
    name="RQ.Iceberg.ExportPartition.Transactions.SnapshotChain",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL treat each successful Iceberg commit from `EXPORT PARTITION` as an **append** snapshot with monotonic snapshot / sequence semantics relative to the prior table state, and SHALL append exactly one snapshot per successful `EXPORT PARTITION` with no gaps or branches:\n"
        "\n"
        "* Sequential exports of distinct partitions produce one append snapshot each, in order.\n"
        "* Each new snapshot points at the previous one as its parent.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.transactions` (`transactions.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="5.1",
)

RQ_Iceberg_ExportPartition_Transactions_Idempotency = Requirement(
    name="RQ.Iceberg.ExportPartition.Transactions.Idempotency",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL guard against accidental duplicate commits via a ZooKeeper-backed live manifest keyed on `(source_table, destination_table, partition_id)`:\n"
        "\n"
        "* A second `EXPORT PARTITION` for the same key submitted within `export_merge_tree_partition_manifest_ttl` SHALL be rejected (`EXPORT_PARTITION_ALREADY_EXPORTED`, historically `BAD_ARGUMENTS`).\n"
        "* Setting `export_merge_tree_partition_force_export = 1` SHALL bypass the gate, at the operator's documented risk.\n"
        "* Once `export_merge_tree_partition_manifest_ttl` has elapsed (or the prior export has been removed), the same key SHALL be exportable again.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="5.2",
)

RQ_Iceberg_ExportPartition_Transactions_CrashRecovery = Requirement(
    name="RQ.Iceberg.ExportPartition.Transactions.CrashRecovery",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL keep the destination consistent across each documented commit-path failpoint:\n"
        "\n"
        "* `iceberg_writes_non_retry_cleanup` — pre-publish failure leaves no half-published snapshot; the retry succeeds and produces exactly one append.\n"
        "* `iceberg_export_after_commit_before_zk_completed` — a crash window between a successful Iceberg commit and the `COMPLETED` status update SHALL be detected on retry via the `clickhouse.export-partition-transaction-id` marker, so the recovery does not double-commit.\n"
        "* `export_partition_status_change_throw` — a manifest status transition failure SHALL be retried internally without producing a duplicate commit.\n"
        "* `iceberg_writes_post_publish_throw` — an exception thrown after a successful publish SHALL not invalidate the committed snapshot; the next read still sees the data.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="5.3",
)

RQ_Iceberg_ExportPartition_ConcurrentWrites_MultiStatement = Requirement(
    name="RQ.Iceberg.ExportPartition.ConcurrentWrites.MultiStatement",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL serialize concurrent export work — including multiple `EXPORT PARTITION` clauses chained in one client batch — so that the destination's snapshot history stays **linear append-only** without corrupting metadata:\n"
        "\n"
        "* Each distinct partition produces its own append snapshot; the snapshot chain remains linear.\n"
        "* A duplicate export of the same partition inside a single `ALTER` SHALL commit at most once — repeats are absorbed by the same idempotency key as the cross-statement guard in `Transactions.Idempotency`.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.concurrent_writes` (`concurrent_writes.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="5.4",
)

RQ_Iceberg_ExportPartition_ConcurrentWrites_Interleaving = Requirement(
    name="RQ.Iceberg.ExportPartition.ConcurrentWrites.Interleaving",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL keep direct `INSERT INTO <iceberg_table>` writes that happen after a scheduled but not-yet-committed `EXPORT PARTITION` from leaking into the export's snapshot:\n"
        "\n"
        "* The export's snapshot summary reflects only the rows the export was scheduled to write.\n"
        "* The direct insert lands in its own subsequent snapshot.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="5.5",
)

RQ_Iceberg_ExportPartition_SchemaEvolution_AcceptedAlterations = Requirement(
    name="RQ.Iceberg.ExportPartition.SchemaEvolution.AcceptedAlterations",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL permit the following destination schema changes between exports and SHALL preserve compatibility on the next `EXPORT PARTITION`:\n"
        "\n"
        "* Adding a column on both sides; the new column receives null / default values for previously exported rows.\n"
        "* Dropping a column on both sides; subsequent exports omit the dropped column.\n"
        "* Renaming a column on both sides; previously exported rows remain readable under the new name.\n"
        "* Widening a numeric column (verified for `Int32 → Int64`); already-exported rows remain readable, new exports use the wider type.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.schema_evolution` (`schema_evolution.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="6.1",
)

RQ_Iceberg_ExportPartition_SchemaEvolution_RejectedAlterations = Requirement(
    name="RQ.Iceberg.ExportPartition.SchemaEvolution.RejectedAlterations",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL reject schema changes that would corrupt destination metadata or break round-trip reads:\n"
        "\n"
        "* Schema drift on the source alone (without the matching destination change) SHALL fail the export rather than commit a mismatched snapshot.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="6.2",
)

RQ_Iceberg_ExportPartition_SchemaEvolution_SchemaHistory = Requirement(
    name="RQ.Iceberg.ExportPartition.SchemaEvolution.SchemaHistory",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL surface destination schema changes as new entries in the Iceberg schema history. After an `ADD COLUMN` and re-export, the destination table SHALL expose at least one additional schema id reflecting the new column.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="6.3",
)

RQ_Iceberg_ExportPartition_PartitionSpecEvolution = Requirement(
    name="RQ.Iceberg.ExportPartition.PartitionSpecEvolution",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL maintain stable, correct partition metadata across sequential exports when the MergeTree and Iceberg tables share a fixed partition expression:\n"
        "\n"
        "* A single Iceberg partition spec is reused across multiple exports rather than evolved with each commit.\n"
        "* Partition tuples written into manifests match the originating MergeTree partition id.\n"
        "* Multi-column partition specs preserve both columns across every export.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.partition_spec_evolution` (`partition_spec_evolution.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="6.4",
)

RQ_Iceberg_ExportPartition_StoragePaths_PathFormat = Requirement(
    name="RQ.Iceberg.ExportPartition.StoragePaths.PathFormat",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL honour `write_full_path_in_iceberg_metadata` and respect both path-format modes for `metadata.json` location strings:\n"
        "\n"
        "* With `write_full_path_in_iceberg_metadata = 1` the `metadata.json` location SHALL be a fully-qualified `s3://…` URI.\n"
        "* With the default (`= 0`) the `metadata.json` location SHALL be bucket-relative (no scheme prefix).\n"
        "\n"
        "In both modes the destination remains readable through ClickHouse and through an external reader.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.storage_paths` (`storage_paths.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="6.5",
)

RQ_Iceberg_ExportPartition_StoragePaths_DeepPrefix = Requirement(
    name="RQ.Iceberg.ExportPartition.StoragePaths.DeepPrefix",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL accept Iceberg destinations whose warehouse prefix is many segments deep, and SHALL round-trip reads cleanly without truncating or rewriting the prefix.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="6.6",
)

RQ_Iceberg_ExportPartition_StoragePaths_Isolation = Requirement(
    name="RQ.Iceberg.ExportPartition.StoragePaths.Isolation",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL keep multiple Iceberg destinations under the same bucket strictly isolated:\n"
        "\n"
        "* No data file or metadata file written for one destination appears under another's prefix.\n"
        "* An export to one destination SHALL NOT modify another destination's snapshot list.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="6.7",
)

RQ_Iceberg_ExportPartition_DisasterRecovery_MovesControl = Requirement(
    name="RQ.Iceberg.ExportPartition.DisasterRecovery.MovesControl",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL surface export lifecycle states through `system.replicated_partition_exports` and SHALL hold an in-flight export at `PENDING` while `SYSTEM STOP MOVES` is in effect, resuming it to `COMPLETED` after `SYSTEM START MOVES`, with no rows lost or duplicated and no partial Iceberg snapshot left behind.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.disaster_recovery` (`disaster_recovery.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="7.1",
)

RQ_Iceberg_ExportPartition_DisasterRecovery_KillExport = Requirement(
    name="RQ.Iceberg.ExportPartition.DisasterRecovery.KillExport",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL respect `KILL EXPORT PARTITION` from any documented in-flight phase:\n"
        "\n"
        "* While moves are stopped (task held at `PENDING`), `KILL` transitions the row to `KILLED`.\n"
        "* While the commit is being attempted, `KILL` still terminates the task and the row reaches `KILLED`.\n"
        "\n"
        "In both cases no second snapshot ever appears, regardless of whether the kill arrived before or during the publish step.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="7.2",
)

RQ_Iceberg_ExportPartition_DisasterRecovery_InvalidInputs = Requirement(
    name="RQ.Iceberg.ExportPartition.DisasterRecovery.InvalidInputs",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL reject malformed export inputs without leaving residue:\n"
        "\n"
        "* `EXPORT PARTITION` to a destination table that does not exist SHALL fail synchronously with a clear error.\n"
        "* `EXPORT PARTITION ID '<missing>'` for a partition that has no parts SHALL be a safe no-op — no failed task row, no partial snapshot, no orphaned files.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="7.3",
)

RQ_Iceberg_ExportPartition_MultiReplicaRecovery_CrossReplicaConcurrency = Requirement(
    name="RQ.Iceberg.ExportPartition.MultiReplicaRecovery.CrossReplicaConcurrency",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL coordinate concurrent exports issued by different replicas of the same `ReplicatedMergeTree` table, preserving idempotency and snapshot linearity and converging to at most one successful commit per guarded export key:\n"
        "\n"
        "* Two replicas exporting **different** partitions to the same destination SHALL produce two append snapshots in a linear chain with no row loss.\n"
        "* Two replicas issuing the **same** export key SHALL produce exactly one snapshot — the duplicate is rejected by the cross-replica idempotency guard.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.multi_replica_recovery` (`multi_replica_recovery.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="7.4",
)

RQ_Iceberg_ExportPartition_MultiReplicaRecovery_InitiatorFailover = Requirement(
    name="RQ.Iceberg.ExportPartition.MultiReplicaRecovery.InitiatorFailover",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL allow a peer replica to finish an in-flight export when the initiator dies mid-commit:\n"
        "\n"
        "* The surviving replica picks the work up from the Keeper-stashed manifest.\n"
        "* The `clickhouse.export-partition-transaction-id` marker prevents a double-commit if the dead initiator had already published.\n"
        "* The destination ends with exactly one append snapshot for the partition.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="7.5",
)

RQ_Iceberg_ExportPartition_MultiReplicaRecovery_ZooKeeperBounce = Requirement(
    name="RQ.Iceberg.ExportPartition.MultiReplicaRecovery.ZooKeeperBounce",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL recover an in-flight export from a mid-commit ZooKeeper disturbance:\n"
        "\n"
        "* Both a graceful `zkServer.sh restart` and a SIGKILL + `docker start` (single-replica and cross-replica variants) SHALL leave the export converging to `COMPLETED`.\n"
        "* No replica observes a duplicate snapshot during or after the bounce.\n"
        "* When two replicas were exporting different partitions, both still produce their own append snapshots in a linear chain.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="7.6",
)

RQ_Iceberg_ExportPartition_MultiReplicaRecovery_RandomisedChaos = Requirement(
    name="RQ.Iceberg.ExportPartition.MultiReplicaRecovery.RandomisedChaos",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL keep the snapshot chain linear and consistent under randomised replica disruption (stress-only, gated by `--stress`):\n"
        "\n"
        "* Killing a replica at randomly-chosen export-lifecycle phases (before commit, during commit, after `COMPLETED`) with random kill modes and restart policies SHALL converge to a terminal status with at most one snapshot per partition; for kills after `COMPLETED` the destination state SHALL remain unchanged.\n"
        "* Repeatedly bouncing the initiating replica during a single export SHALL still produce at most one append snapshot.\n"
        "* Exporting many partitions concurrently while a chaos thread randomly bounces a replica SHALL produce a linear, txn-id-tagged snapshot chain with no double-commits.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="7.7",
)

RQ_Iceberg_ExportPartition_MultiReplicaRecovery_SettingDisabledFailover = Requirement(
    name="RQ.Iceberg.ExportPartition.MultiReplicaRecovery.SettingDisabledFailover",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL allow a peer replica to finish an in-flight export when the initiating client authenticates as a ClickHouse user whose profile fixes `allow_experimental_insert_into_iceberg = 0`, while `default` keeps the gate enabled on every replica:\n"
        "\n"
        "* The initiating session SHALL parse and schedule `ALTER TABLE … EXPORT PARTITION` because the per-query setting overrides the restrictive profile default.\n"
        "* The export SHALL reach `COMPLETED` and the destination SHALL hold every source row once the peer applies the gate-enabled profile for its background work.\n"
        "* The `source_replica` recorded in `system.replicated_partition_exports` SHALL name the **initiating** replica encoded in the Keeper manifest when `ALTER TABLE … EXPORT PARTITION` runs (ClickHouse documents this column as “Name of the source replica.”); it SHALL NOT be rewritten when a peer replica performs the Iceberg commit work.\n"
        "\n"
        "Iceberg regression containers bind one host `users.d` directory into every replica service; overriding `profiles/default` on “just clickhouse1” is not replica-local, so the regression adds a dedicated restrictive profile and a matching **SQL** ``CREATE USER`` identity (``GRANT`` cannot extend ``users_xml``-only users).\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.replicas` (`replicas.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="7.8",
)

RQ_Iceberg_ExportPartition_DispatchTimeSchema_FailFast = Requirement(
    name="RQ.Iceberg.ExportPartition.DispatchTimeSchema.FailFast",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL fail a replicated `EXPORT PARTITION` task immediately when a deterministic schema error is raised while a part is dispatched, instead of leaving the task `PENDING` until the task timeout. The error is raised when the source schema changes between the moment the export is accepted and the moment a part is dispatched:\n"
        "\n"
        "* The task status SHALL become `FAILED` within seconds of the dispatch attempt.\n"
        "* The exception SHALL be recorded in `last_exception_per_replica` of `system.replicated_partition_exports`.\n"
        "* Nothing SHALL be committed to the Iceberg destination.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.dispatch_time_schema` (`dispatch_time_schema.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="7.9",
)

RQ_Iceberg_ExportPartition_DispatchTimeSchema_LaggingReplicaRetry = Requirement(
    name="RQ.Iceberg.ExportPartition.DispatchTimeSchema.LaggingReplicaRetry",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL NOT fail a replicated `EXPORT PARTITION` task because of a schema error raised on a replica that has not yet applied the source `ALTER` the export was accepted with. Such an error is not deterministic:\n"
        "\n"
        "* The task SHALL stay `PENDING` while the replica is behind.\n"
        "* The task SHALL reach `COMPLETED` with every source row in the destination once the replica applies the `ALTER`.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.dispatch_time_schema` (`dispatch_time_schema.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="7.10",
)

RQ_Iceberg_ExportPartition_SystemMonitoring_ReplicatedPartitionExports = Requirement(
    name="RQ.Iceberg.ExportPartition.SystemMonitoring.ReplicatedPartitionExports",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL fill every documented column of `system.partition_exports` (and its `system.replicated_partition_exports` alias) for a successful export, so the row is sufficient on its own to identify the source, the destination, the partition, the initiating replica (when the source is `Replicated*MergeTree`), and the resulting status without consulting other system tables.\n"
        "\n"
        "For an Iceberg destination the commit-info columns SHALL name the files just written on both `Replicated*MergeTree` (persisted in ZooKeeper) and plain `MergeTree` (persisted in the on-disk task descriptor):\n"
        "\n"
        "* `committed_metadata_file` SHALL be a real metadata path (`v<V>.metadata.json` / `v<V>-<uuid>.metadata.json`, or `<V>-<uuid>.metadata.json`), not the already-committed sentinel.\n"
        "* `committed_manifest_list` SHALL name the `snap-*.avro` manifest list of the new snapshot.\n"
        "* `committed_manifest_file` SHALL name the manifest file referenced by that list.\n"
        "* `committed_marker_file` SHALL stay empty (that column is for plain object-storage destinations).\n"
        "\n"
        "All four commit-info columns SHALL stay empty while the export is `PENDING` and after it is `KILLED` before a successful commit.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.system_monitoring` (`system_monitoring.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="8.1",
)

RQ_Iceberg_ExportPartition_SystemMonitoring_PartLog = Requirement(
    name="RQ.Iceberg.ExportPartition.SystemMonitoring.PartLog",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL append one `system.part_log` row with `event_type = 'ExportPart'` for each part that is successfully exported as part of an `EXPORT PARTITION` task.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="8.2",
)

RQ_Iceberg_ExportPartition_SystemMonitoring_ProfileEvents = Requirement(
    name="RQ.Iceberg.ExportPartition.SystemMonitoring.ProfileEvents",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL increment the documented `ProfileEvents` counters for a successful export, including `PartsExports` and the `ExportPartitionZooKeeper*` family that tracks Keeper round-trips made by the commit path.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="8.3",
)

RQ_Iceberg_ExportPartition_SystemMonitoring_KilledProvenance = Requirement(
    name="RQ.Iceberg.ExportPartition.SystemMonitoring.KilledProvenance",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL preserve provenance and diagnostic fields on a killed export so the row remains attributable after the fact:\n"
        "\n"
        "* `source_replica`, `create_time`, and identifying columns SHALL still match the original initiator and timing once the row has transitioned to `KILLED`.\n"
        "* When the kill lands during the commit window, the same provenance fields and any diagnostic counters that were already populated SHALL remain readable for post-mortem analysis.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="8.4",
)

RQ_Iceberg_ExportPartition_Settings_ParquetCompression = Requirement(
    name="RQ.Iceberg.ExportPartition.Settings.ParquetCompression",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL forward `output_format_parquet_compression_method` to the Parquet writer used by `EXPORT PARTITION`, so the compression codec recorded inside committed data files reflects the requested setting.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="8.5",
)

RQ_Iceberg_ExportPartition_Settings_SchemaMatchMode = Requirement(
    name="RQ.Iceberg.ExportPartition.Settings.SchemaMatchMode",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL honour `export_merge_tree_part_schema_match_mode` on `EXPORT PART` / `EXPORT PARTITION` (Altinity/ClickHouse#2220, replacing #2111's `export_merge_tree_part_schema_mismatch_mode`). Possible values:\n"
        "\n"
        "* `POSITION` (default). Columns are matched positionally, like `INSERT INTO dest SELECT * FROM src`. Column names are not otherwise considered.\n"
        "* `NAME`. Every destination column is matched to a source column with the same exact, case-sensitive name, so destination columns MAY be declared in a different order — including partition-key owning columns. A destination column whose name is absent from the source SHALL throw `THERE_IS_NO_COLUMN`, with no positional fallback.\n"
        "\n"
        "Together with `export_merge_tree_part_ignore_extra_source_columns` (default `0`):\n"
        "\n"
        "* When `0`, every source column MUST have a corresponding destination column. A column-count mismatch in either direction SHALL be rejected synchronously with `NUMBER_OF_COLUMNS_DOESNT_MATCH`; no row SHALL appear in the export-status system table and the destination SHALL remain empty. In `NAME` mode, equal counts with a destination name missing from the source SHALL throw `THERE_IS_NO_COLUMN` instead.\n"
        "* When `1`, a source column without a corresponding destination column SHALL be dropped and not exported. In `POSITION` mode this allows extra trailing source columns; in `NAME` mode, source columns whose name has no destination counterpart, including extras that are not trailing. A destination with more columns than the source SHALL still be rejected with `NUMBER_OF_COLUMNS_DOESNT_MATCH`.\n"
        "* Dropping extras SHALL NOT bypass cast validation on kept columns: a lossy type pair on a kept column SHALL still be rejected under the lossy-cast gate.\n"
        "\n"
        "The settings are recorded on the partition-export manifest so a non-initiating replica SHALL apply the same policy that scheduled the task.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.settings` (`settings.py`, `schema match mode`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="8.6",
)

RQ_Iceberg_ExportPartition_DirectWrites = Requirement(
    name="RQ.Iceberg.ExportPartition.DirectWrites",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL allow `INSERT INTO <iceberg_table>` against an Iceberg destination previously populated by `EXPORT PARTITION` (when `allow_experimental_insert_into_iceberg` is on), and SHALL keep the snapshot chain consistent when exports and direct inserts alternate:\n"
        "\n"
        "* An `INSERT` after an export adds its own append snapshot without rewriting the export's snapshot.\n"
        "* Alternating `EXPORT` and `INSERT` operations produce one snapshot per operation, in order, all readable through ClickHouse and external readers.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.direct_writes` (`direct_writes.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="9.1",
)

RQ_Iceberg_ExportPartition_Truncate = Requirement(
    name="RQ.Iceberg.ExportPartition.Truncate",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL support `TRUNCATE TABLE` against an Iceberg destination previously populated by `EXPORT PARTITION` (when truncate is enabled), clearing readable rows while leaving the table itself usable for subsequent writes.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.truncate` (`truncate.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="9.2",
)

RQ_Iceberg_ExportPartition_Truncate_RepopulateAfterTruncate = Requirement(
    name="RQ.Iceberg.ExportPartition.Truncate.RepopulateAfterTruncate",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL allow a fresh `EXPORT PARTITION` to repopulate a truncated destination:\n"
        "\n"
        "* The first export after a `TRUNCATE` produces a new append snapshot.\n"
        "* Subsequent reads return the freshly-exported rows; no rows from before the truncate leak through.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="9.3",
)

RQ_Iceberg_ExportPartition_Truncate_AfterDirectInsert = Requirement(
    name="RQ.Iceberg.ExportPartition.Truncate.AfterDirectInsert",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL behave correctly when `TRUNCATE TABLE` runs after a direct `INSERT INTO <iceberg_table>` (with no preceding export), clearing the inserted rows and leaving the destination empty and reusable.\n"
        "\n"
    ),
    link=None,
    level=2,
    num="9.4",
)

RQ_Iceberg_ExportPartition_MinMaxPruning = Requirement(
    name="RQ.Iceberg.ExportPartition.MinMaxPruning",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL write Iceberg manifest column statistics (`lower_bounds` / `upper_bounds`) during export such that reads of the destination with selective predicates exhibit min/max pruning — fewer files touched and reduced `read_rows` than a full scan — when data layout makes pruning possible. This SHALL hold both for equality predicates and for range predicates.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.minmax_pruning` (`minmax_pruning.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="9.5",
)

RQ_Iceberg_ExportPartition_ZooKeeperCompat = Requirement(
    name="RQ.Iceberg.ExportPartition.ZooKeeperCompat",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL recreate the **`/exports`** coordination subtree under a `ReplicatedMergeTree` table's ZooKeeper path during normal replica attach / restart flows, so tables whose ZooKeeper state predates the export feature — or has had `/exports` deleted by an operator — become eligible for `EXPORT PARTITION` after a documented recovery step (`SYSTEM RESTART REPLICA` or full server restart) without manual ZooKeeper surgery.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.zk_compat` (`zk_compat.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="10.1",
)

RQ_Iceberg_ExportPartition_SortOrderCompatibility_AcceptedSortOrders = Requirement(
    name="RQ.Iceberg.ExportPartition.SortOrderCompatibility.AcceptedSortOrders",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL accept `EXPORT PARTITION` into an Iceberg destination whose default sort order is guaranteed by the source `ORDER BY`, because an export writes the rows of each part in the order the source stores them, without sorting. The sort order of the destination is guaranteed when it is a prefix of the source sorting key, every element being the source element at the same position or a monotonic function of it, in the same direction. In particular:\n"
        "\n"
        "* A destination without a sort order SHALL always be accepted.\n"
        "* A destination sort order identical to, or a strict prefix of, the source sorting key SHALL be accepted.\n"
        "* A monotonic but not strictly monotonic function of a source element (for example `day`) SHALL be accepted as the last element of the destination sort order.\n"
        "* A `DESC` element SHALL be accepted over a `DESC` source element, including a `Nullable` one whose NULLs are stored first.\n"
        "* With `export_merge_tree_part_schema_match_mode = 'NAME'` the columns of the sort order SHALL be matched by name, not by position.\n"
        "\n"
        "In every accepted case each exported data file SHALL be sorted by the destination sort order.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.sort_order_compatibility` (`sort_order_compatibility.py`).\n"
        "\n"
    ),
    link=None,
    level=2,
    num="11.1",
)

RQ_Iceberg_ExportPartition_SortOrderCompatibility_MismatchRejection = Requirement(
    name="RQ.Iceberg.ExportPartition.SortOrderCompatibility.MismatchRejection",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "[ClickHouse] SHALL reject `EXPORT PARTITION` synchronously with `BAD_ARGUMENTS` when the source `ORDER BY` does not guarantee the sort order of the Iceberg destination, including:\n"
        "\n"
        "* A destination sort order longer than the source sorting key, or a source without a sorting key.\n"
        "* A destination element that is not the source element at the same position (the first element skipped, or the elements in another order).\n"
        "* A direction that differs from the source one.\n"
        "* A non-strictly monotonic function (for example `day`) that is not the last element, or a cast that loses precision (`DateTime64(9)` to `DateTime64(6)`).\n"
        "* A function that is not monotonic (for example `icebergBucket`).\n"
        "* A `Nullable` source element whose NULL placement differs from the `null-order` of the destination field.\n"
        "* With `export_merge_tree_part_schema_match_mode = 'POSITION'` (the default), a sort order column that is not at the same position, with the same name, in both tables.\n"
        "\n"
        "In every rejected case nothing is scheduled and the destination stays empty.\n"
        "\n"
        "**Regression module:** `iceberg.tests.export_partition.sort_order_compatibility` (`sort_order_compatibility.py`).\n"
    ),
    link=None,
    level=2,
    num="11.2",
)

SRS_047_ClickHouse_EXPORT_PARTITION_to_Apache_Iceberg = Specification(
    name="SRS-047 ClickHouse EXPORT PARTITION to Apache Iceberg",
    description=None,
    author=None,
    date=None,
    status=None,
    approved_by=None,
    approved_date=None,
    approved_version=None,
    version=None,
    group=None,
    type=None,
    link=None,
    uid=None,
    parent=None,
    children=None,
    headings=(
        Heading(name="Introduction", level=1, num="1"),
        Heading(name="Core export path", level=1, num="2"),
        Heading(name="RQ.Iceberg.ExportPartition.Sanity", level=2, num="2.1"),
        Heading(
            name="RQ.Iceberg.ExportPartition.Sanity.EmptyPartition", level=2, num="2.2"
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.Sanity.CrossReplicaInitiator",
            level=2,
            num="2.3",
        ),
        Heading(name="Partition and schema compatibility", level=1, num="3"),
        Heading(
            name="RQ.Iceberg.ExportPartition.PartitionCompatibility.AcceptedTransforms",
            level=2,
            num="3.1",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.PartitionCompatibility.MismatchRejection",
            level=2,
            num="3.2",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.DataTypes.Primitives", level=2, num="3.3"
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.DataTypes.Nullable", level=2, num="3.4"
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.DataTypes.Composite", level=2, num="3.5"
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.DataTypes.UnsupportedRejection",
            level=2,
            num="3.6",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.DataTypes.ExportSurfaces",
            level=2,
            num="3.7",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.Casting.SafeCasts", level=2, num="3.8"
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.Casting.LossyCasts", level=2, num="3.9"
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.SchemaCompatibility.PartitionKeyNameAndPosition",
            level=2,
            num="3.10",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.SchemaCompatibility.CreateTimeSchemas",
            level=2,
            num="3.11",
        ),
        Heading(name="Committed Iceberg metadata", level=1, num="4"),
        Heading(
            name="RQ.Iceberg.ExportPartition.ManifestIntegrity.SnapshotChain",
            level=2,
            num="4.1",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.ManifestIntegrity.PartitionSpec",
            level=2,
            num="4.2",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.ManifestIntegrity.ColumnStats",
            level=2,
            num="4.3",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.ManifestIntegrity.PathLayout",
            level=2,
            num="4.4",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.ManifestIntegrity.ExternalReader",
            level=2,
            num="4.5",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.CatalogIntegration.NoCatalog",
            level=2,
            num="4.6",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.CatalogIntegration.RestGlue",
            level=2,
            num="4.7",
        ),
        Heading(name="Transactions, idempotency, and concurrency", level=1, num="5"),
        Heading(
            name="RQ.Iceberg.ExportPartition.Transactions.SnapshotChain",
            level=2,
            num="5.1",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.Transactions.Idempotency",
            level=2,
            num="5.2",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.Transactions.CrashRecovery",
            level=2,
            num="5.3",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.ConcurrentWrites.MultiStatement",
            level=2,
            num="5.4",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.ConcurrentWrites.Interleaving",
            level=2,
            num="5.5",
        ),
        Heading(name="Evolution and physical layout", level=1, num="6"),
        Heading(
            name="RQ.Iceberg.ExportPartition.SchemaEvolution.AcceptedAlterations",
            level=2,
            num="6.1",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.SchemaEvolution.RejectedAlterations",
            level=2,
            num="6.2",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.SchemaEvolution.SchemaHistory",
            level=2,
            num="6.3",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.PartitionSpecEvolution", level=2, num="6.4"
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.StoragePaths.PathFormat",
            level=2,
            num="6.5",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.StoragePaths.DeepPrefix",
            level=2,
            num="6.6",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.StoragePaths.Isolation", level=2, num="6.7"
        ),
        Heading(name="Failure handling and multi-replica behaviour", level=1, num="7"),
        Heading(
            name="RQ.Iceberg.ExportPartition.DisasterRecovery.MovesControl",
            level=2,
            num="7.1",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.DisasterRecovery.KillExport",
            level=2,
            num="7.2",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.DisasterRecovery.InvalidInputs",
            level=2,
            num="7.3",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.MultiReplicaRecovery.CrossReplicaConcurrency",
            level=2,
            num="7.4",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.MultiReplicaRecovery.InitiatorFailover",
            level=2,
            num="7.5",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.MultiReplicaRecovery.ZooKeeperBounce",
            level=2,
            num="7.6",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.MultiReplicaRecovery.RandomisedChaos",
            level=2,
            num="7.7",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.MultiReplicaRecovery.SettingDisabledFailover",
            level=2,
            num="7.8",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.DispatchTimeSchema.FailFast",
            level=2,
            num="7.9",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.DispatchTimeSchema.LaggingReplicaRetry",
            level=2,
            num="7.10",
        ),
        Heading(name="Observability and export settings", level=1, num="8"),
        Heading(
            name="RQ.Iceberg.ExportPartition.SystemMonitoring.ReplicatedPartitionExports",
            level=2,
            num="8.1",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.SystemMonitoring.PartLog",
            level=2,
            num="8.2",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.SystemMonitoring.ProfileEvents",
            level=2,
            num="8.3",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.SystemMonitoring.KilledProvenance",
            level=2,
            num="8.4",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.Settings.ParquetCompression",
            level=2,
            num="8.5",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.Settings.SchemaMatchMode",
            level=2,
            num="8.6",
        ),
        Heading(name="Post-export destination operations", level=1, num="9"),
        Heading(name="RQ.Iceberg.ExportPartition.DirectWrites", level=2, num="9.1"),
        Heading(name="RQ.Iceberg.ExportPartition.Truncate", level=2, num="9.2"),
        Heading(
            name="RQ.Iceberg.ExportPartition.Truncate.RepopulateAfterTruncate",
            level=2,
            num="9.3",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.Truncate.AfterDirectInsert",
            level=2,
            num="9.4",
        ),
        Heading(name="RQ.Iceberg.ExportPartition.MinMaxPruning", level=2, num="9.5"),
        Heading(name="Source replica and ZooKeeper compatibility", level=1, num="10"),
        Heading(name="RQ.Iceberg.ExportPartition.ZooKeeperCompat", level=2, num="10.1"),
        Heading(name="Destination sort order compatibility", level=1, num="11"),
        Heading(
            name="RQ.Iceberg.ExportPartition.SortOrderCompatibility.AcceptedSortOrders",
            level=2,
            num="11.1",
        ),
        Heading(
            name="RQ.Iceberg.ExportPartition.SortOrderCompatibility.MismatchRejection",
            level=2,
            num="11.2",
        ),
    ),
    requirements=(
        RQ_Iceberg_ExportPartition_Sanity,
        RQ_Iceberg_ExportPartition_Sanity_EmptyPartition,
        RQ_Iceberg_ExportPartition_Sanity_CrossReplicaInitiator,
        RQ_Iceberg_ExportPartition_PartitionCompatibility_AcceptedTransforms,
        RQ_Iceberg_ExportPartition_PartitionCompatibility_MismatchRejection,
        RQ_Iceberg_ExportPartition_DataTypes_Primitives,
        RQ_Iceberg_ExportPartition_DataTypes_Nullable,
        RQ_Iceberg_ExportPartition_DataTypes_Composite,
        RQ_Iceberg_ExportPartition_DataTypes_UnsupportedRejection,
        RQ_Iceberg_ExportPartition_DataTypes_ExportSurfaces,
        RQ_Iceberg_ExportPartition_Casting_SafeCasts,
        RQ_Iceberg_ExportPartition_Casting_LossyCasts,
        RQ_Iceberg_ExportPartition_SchemaCompatibility_PartitionKeyNameAndPosition,
        RQ_Iceberg_ExportPartition_SchemaCompatibility_CreateTimeSchemas,
        RQ_Iceberg_ExportPartition_ManifestIntegrity_SnapshotChain,
        RQ_Iceberg_ExportPartition_ManifestIntegrity_PartitionSpec,
        RQ_Iceberg_ExportPartition_ManifestIntegrity_ColumnStats,
        RQ_Iceberg_ExportPartition_ManifestIntegrity_PathLayout,
        RQ_Iceberg_ExportPartition_ManifestIntegrity_ExternalReader,
        RQ_Iceberg_ExportPartition_CatalogIntegration_NoCatalog,
        RQ_Iceberg_ExportPartition_CatalogIntegration_RestGlue,
        RQ_Iceberg_ExportPartition_Transactions_SnapshotChain,
        RQ_Iceberg_ExportPartition_Transactions_Idempotency,
        RQ_Iceberg_ExportPartition_Transactions_CrashRecovery,
        RQ_Iceberg_ExportPartition_ConcurrentWrites_MultiStatement,
        RQ_Iceberg_ExportPartition_ConcurrentWrites_Interleaving,
        RQ_Iceberg_ExportPartition_SchemaEvolution_AcceptedAlterations,
        RQ_Iceberg_ExportPartition_SchemaEvolution_RejectedAlterations,
        RQ_Iceberg_ExportPartition_SchemaEvolution_SchemaHistory,
        RQ_Iceberg_ExportPartition_PartitionSpecEvolution,
        RQ_Iceberg_ExportPartition_StoragePaths_PathFormat,
        RQ_Iceberg_ExportPartition_StoragePaths_DeepPrefix,
        RQ_Iceberg_ExportPartition_StoragePaths_Isolation,
        RQ_Iceberg_ExportPartition_DisasterRecovery_MovesControl,
        RQ_Iceberg_ExportPartition_DisasterRecovery_KillExport,
        RQ_Iceberg_ExportPartition_DisasterRecovery_InvalidInputs,
        RQ_Iceberg_ExportPartition_MultiReplicaRecovery_CrossReplicaConcurrency,
        RQ_Iceberg_ExportPartition_MultiReplicaRecovery_InitiatorFailover,
        RQ_Iceberg_ExportPartition_MultiReplicaRecovery_ZooKeeperBounce,
        RQ_Iceberg_ExportPartition_MultiReplicaRecovery_RandomisedChaos,
        RQ_Iceberg_ExportPartition_MultiReplicaRecovery_SettingDisabledFailover,
        RQ_Iceberg_ExportPartition_DispatchTimeSchema_FailFast,
        RQ_Iceberg_ExportPartition_DispatchTimeSchema_LaggingReplicaRetry,
        RQ_Iceberg_ExportPartition_SystemMonitoring_ReplicatedPartitionExports,
        RQ_Iceberg_ExportPartition_SystemMonitoring_PartLog,
        RQ_Iceberg_ExportPartition_SystemMonitoring_ProfileEvents,
        RQ_Iceberg_ExportPartition_SystemMonitoring_KilledProvenance,
        RQ_Iceberg_ExportPartition_Settings_ParquetCompression,
        RQ_Iceberg_ExportPartition_Settings_SchemaMatchMode,
        RQ_Iceberg_ExportPartition_DirectWrites,
        RQ_Iceberg_ExportPartition_Truncate,
        RQ_Iceberg_ExportPartition_Truncate_RepopulateAfterTruncate,
        RQ_Iceberg_ExportPartition_Truncate_AfterDirectInsert,
        RQ_Iceberg_ExportPartition_MinMaxPruning,
        RQ_Iceberg_ExportPartition_ZooKeeperCompat,
        RQ_Iceberg_ExportPartition_SortOrderCompatibility_AcceptedSortOrders,
        RQ_Iceberg_ExportPartition_SortOrderCompatibility_MismatchRejection,
    ),
    content=r"""
# SRS-047 ClickHouse EXPORT PARTITION to Apache Iceberg
# Software Requirements Specification

## Table of Contents

* 1 [Introduction](#introduction)
* 2 [Core export path](#core-export-path)
    * 2.1 [RQ.Iceberg.ExportPartition.Sanity](#rqicebergexportpartitionsanity)
    * 2.2 [RQ.Iceberg.ExportPartition.Sanity.EmptyPartition](#rqicebergexportpartitionsanityemptypartition)
    * 2.3 [RQ.Iceberg.ExportPartition.Sanity.CrossReplicaInitiator](#rqicebergexportpartitionsanitycrossreplicainitiator)
* 3 [Partition and schema compatibility](#partition-and-schema-compatibility)
    * 3.1 [RQ.Iceberg.ExportPartition.PartitionCompatibility.AcceptedTransforms](#rqicebergexportpartitionpartitioncompatibilityacceptedtransforms)
    * 3.2 [RQ.Iceberg.ExportPartition.PartitionCompatibility.MismatchRejection](#rqicebergexportpartitionpartitioncompatibilitymismatchrejection)
    * 3.3 [RQ.Iceberg.ExportPartition.DataTypes.Primitives](#rqicebergexportpartitiondatatypesprimitives)
    * 3.4 [RQ.Iceberg.ExportPartition.DataTypes.Nullable](#rqicebergexportpartitiondatatypesnullable)
    * 3.5 [RQ.Iceberg.ExportPartition.DataTypes.Composite](#rqicebergexportpartitiondatatypescomposite)
    * 3.6 [RQ.Iceberg.ExportPartition.DataTypes.UnsupportedRejection](#rqicebergexportpartitiondatatypesunsupportedrejection)
    * 3.7 [RQ.Iceberg.ExportPartition.DataTypes.ExportSurfaces](#rqicebergexportpartitiondatatypesexportsurfaces)
    * 3.8 [RQ.Iceberg.ExportPartition.Casting.SafeCasts](#rqicebergexportpartitioncastingsafecasts)
    * 3.9 [RQ.Iceberg.ExportPartition.Casting.LossyCasts](#rqicebergexportpartitioncastinglossycasts)
    * 3.10 [RQ.Iceberg.ExportPartition.SchemaCompatibility.PartitionKeyNameAndPosition](#rqicebergexportpartitionschemacompatibilitypartitionkeynameandposition)
    * 3.11 [RQ.Iceberg.ExportPartition.SchemaCompatibility.CreateTimeSchemas](#rqicebergexportpartitionschemacompatibilitycreatetimeschemas)
* 4 [Committed Iceberg metadata](#committed-iceberg-metadata)
    * 4.1 [RQ.Iceberg.ExportPartition.ManifestIntegrity.SnapshotChain](#rqicebergexportpartitionmanifestintegritysnapshotchain)
    * 4.2 [RQ.Iceberg.ExportPartition.ManifestIntegrity.PartitionSpec](#rqicebergexportpartitionmanifestintegritypartitionspec)
    * 4.3 [RQ.Iceberg.ExportPartition.ManifestIntegrity.ColumnStats](#rqicebergexportpartitionmanifestintegritycolumnstats)
    * 4.4 [RQ.Iceberg.ExportPartition.ManifestIntegrity.PathLayout](#rqicebergexportpartitionmanifestintegritypathlayout)
    * 4.5 [RQ.Iceberg.ExportPartition.ManifestIntegrity.ExternalReader](#rqicebergexportpartitionmanifestintegrityexternalreader)
    * 4.6 [RQ.Iceberg.ExportPartition.CatalogIntegration.NoCatalog](#rqicebergexportpartitioncatalogintegrationnocatalog)
    * 4.7 [RQ.Iceberg.ExportPartition.CatalogIntegration.RestGlue](#rqicebergexportpartitioncatalogintegrationrestglue)
* 5 [Transactions, idempotency, and concurrency](#transactions-idempotency-and-concurrency)
    * 5.1 [RQ.Iceberg.ExportPartition.Transactions.SnapshotChain](#rqicebergexportpartitiontransactionssnapshotchain)
    * 5.2 [RQ.Iceberg.ExportPartition.Transactions.Idempotency](#rqicebergexportpartitiontransactionsidempotency)
    * 5.3 [RQ.Iceberg.ExportPartition.Transactions.CrashRecovery](#rqicebergexportpartitiontransactionscrashrecovery)
    * 5.4 [RQ.Iceberg.ExportPartition.ConcurrentWrites.MultiStatement](#rqicebergexportpartitionconcurrentwritesmultistatement)
    * 5.5 [RQ.Iceberg.ExportPartition.ConcurrentWrites.Interleaving](#rqicebergexportpartitionconcurrentwritesinterleaving)
* 6 [Evolution and physical layout](#evolution-and-physical-layout)
    * 6.1 [RQ.Iceberg.ExportPartition.SchemaEvolution.AcceptedAlterations](#rqicebergexportpartitionschemaevolutionacceptedalterations)
    * 6.2 [RQ.Iceberg.ExportPartition.SchemaEvolution.RejectedAlterations](#rqicebergexportpartitionschemaevolutionrejectedalterations)
    * 6.3 [RQ.Iceberg.ExportPartition.SchemaEvolution.SchemaHistory](#rqicebergexportpartitionschemaevolutionschemahistory)
    * 6.4 [RQ.Iceberg.ExportPartition.PartitionSpecEvolution](#rqicebergexportpartitionpartitionspecevolution)
    * 6.5 [RQ.Iceberg.ExportPartition.StoragePaths.PathFormat](#rqicebergexportpartitionstoragepathspathformat)
    * 6.6 [RQ.Iceberg.ExportPartition.StoragePaths.DeepPrefix](#rqicebergexportpartitionstoragepathsdeepprefix)
    * 6.7 [RQ.Iceberg.ExportPartition.StoragePaths.Isolation](#rqicebergexportpartitionstoragepathsisolation)
* 7 [Failure handling and multi-replica behaviour](#failure-handling-and-multi-replica-behaviour)
    * 7.1 [RQ.Iceberg.ExportPartition.DisasterRecovery.MovesControl](#rqicebergexportpartitiondisasterrecoverymovescontrol)
    * 7.2 [RQ.Iceberg.ExportPartition.DisasterRecovery.KillExport](#rqicebergexportpartitiondisasterrecoverykillexport)
    * 7.3 [RQ.Iceberg.ExportPartition.DisasterRecovery.InvalidInputs](#rqicebergexportpartitiondisasterrecoveryinvalidinputs)
    * 7.4 [RQ.Iceberg.ExportPartition.MultiReplicaRecovery.CrossReplicaConcurrency](#rqicebergexportpartitionmultireplicarecoverycrossreplicaconcurrency)
    * 7.5 [RQ.Iceberg.ExportPartition.MultiReplicaRecovery.InitiatorFailover](#rqicebergexportpartitionmultireplicarecoveryinitiatorfailover)
    * 7.6 [RQ.Iceberg.ExportPartition.MultiReplicaRecovery.ZooKeeperBounce](#rqicebergexportpartitionmultireplicarecoveryzookeeperbounce)
    * 7.7 [RQ.Iceberg.ExportPartition.MultiReplicaRecovery.RandomisedChaos](#rqicebergexportpartitionmultireplicarecoveryrandomisedchaos)
    * 7.8 [RQ.Iceberg.ExportPartition.MultiReplicaRecovery.SettingDisabledFailover](#rqicebergexportpartitionmultireplicarecoverysettingdisabledfailover)
    * 7.9 [RQ.Iceberg.ExportPartition.DispatchTimeSchema.FailFast](#rqicebergexportpartitiondispatchtimeschemafailfast)
    * 7.10 [RQ.Iceberg.ExportPartition.DispatchTimeSchema.LaggingReplicaRetry](#rqicebergexportpartitiondispatchtimeschemalaggingreplicaretry)
* 8 [Observability and export settings](#observability-and-export-settings)
    * 8.1 [RQ.Iceberg.ExportPartition.SystemMonitoring.ReplicatedPartitionExports](#rqicebergexportpartitionsystemmonitoringreplicatedpartitionexports)
    * 8.2 [RQ.Iceberg.ExportPartition.SystemMonitoring.PartLog](#rqicebergexportpartitionsystemmonitoringpartlog)
    * 8.3 [RQ.Iceberg.ExportPartition.SystemMonitoring.ProfileEvents](#rqicebergexportpartitionsystemmonitoringprofileevents)
    * 8.4 [RQ.Iceberg.ExportPartition.SystemMonitoring.KilledProvenance](#rqicebergexportpartitionsystemmonitoringkilledprovenance)
    * 8.5 [RQ.Iceberg.ExportPartition.Settings.ParquetCompression](#rqicebergexportpartitionsettingsparquetcompression)
    * 8.6 [RQ.Iceberg.ExportPartition.Settings.SchemaMatchMode](#rqicebergexportpartitionsettingsschemamatchmode)
* 9 [Post-export destination operations](#post-export-destination-operations)
    * 9.1 [RQ.Iceberg.ExportPartition.DirectWrites](#rqicebergexportpartitiondirectwrites)
    * 9.2 [RQ.Iceberg.ExportPartition.Truncate](#rqicebergexportpartitiontruncate)
    * 9.3 [RQ.Iceberg.ExportPartition.Truncate.RepopulateAfterTruncate](#rqicebergexportpartitiontruncaterepopulateaftertruncate)
    * 9.4 [RQ.Iceberg.ExportPartition.Truncate.AfterDirectInsert](#rqicebergexportpartitiontruncateafterdirectinsert)
    * 9.5 [RQ.Iceberg.ExportPartition.MinMaxPruning](#rqicebergexportpartitionminmaxpruning)
* 10 [Source replica and ZooKeeper compatibility](#source-replica-and-zookeeper-compatibility)
    * 10.1 [RQ.Iceberg.ExportPartition.ZooKeeperCompat](#rqicebergexportpartitionzookeepercompat)
* 11 [Destination sort order compatibility](#destination-sort-order-compatibility)
    * 11.1 [RQ.Iceberg.ExportPartition.SortOrderCompatibility.AcceptedSortOrders](#rqicebergexportpartitionsortordercompatibilityacceptedsortorders)
    * 11.2 [RQ.Iceberg.ExportPartition.SortOrderCompatibility.MismatchRejection](#rqicebergexportpartitionsortordercompatibilitymismatchrejection)

## Introduction

This specification defines requirements for **exporting partitions from `ReplicatedMergeTree` source tables into Apache Iceberg destinations** using ClickHouse's experimental `ALTER TABLE … EXPORT PARTITION … TO TABLE …` surface, when the destination is Iceberg on S3 (with or without an external REST / Glue catalog).

The experimental feature SHALL be gated by the server-level setting `allow_experimental_export_merge_tree_partition_feature` (default `0`). Subsequent direct writes against an Iceberg destination further require `allow_experimental_insert_into_iceberg`. When either gate is disabled, the corresponding statements SHALL fail with the standard "experimental feature disabled" error.

Regression tests live under the TestFlows package `iceberg.tests.export_partition`. The outer feature in `iceberg.tests.export_partition.feature` loads one sub-feature per Python module listed in its `MODULES` tuple and runs the same scenarios under multiple **catalog modes** (`no_catalog` / `rest` / `glue`) unless a module documents a narrower scope. Each requirement is attached directly to one or more scenarios that exercise it; the regression module that owns those scenarios is named in the requirement body for traceability.

[ClickHouse]: https://clickhouse.com

## Core export path

### RQ.Iceberg.ExportPartition.Sanity
version: 1.0

[ClickHouse] SHALL support the happy path of `ALTER TABLE … EXPORT PARTITION … TO TABLE …` from a `ReplicatedMergeTree` source into a compatible Iceberg destination such that:

* `EXPORT PARTITION ID '<id>'` exports exactly the rows that belong to that partition.
* `EXPORT PARTITION ALL` exports every active partition without skipping or duplicating rows.
* Multiple `EXPORT PARTITION` clauses chained in a single `ALTER` are accepted and produce one snapshot per partition.
* Row counts and representative column values read back from the Iceberg destination match the exported slice of the source under each catalog mode the product claims to support.
* `system.replicated_partition_exports` reflects `COMPLETED` for every successful export.

**Regression module:** `iceberg.tests.export_partition.sanity` (`sanity.py`).

### RQ.Iceberg.ExportPartition.Sanity.EmptyPartition
version: 1.0

[ClickHouse] SHALL accept `EXPORT PARTITION` against an empty partition without error:

* The export reaches `COMPLETED` even though no rows are written.
* The destination remains readable and reflects the empty contribution (no spurious data files appear).

### RQ.Iceberg.ExportPartition.Sanity.CrossReplicaInitiator
version: 1.0

[ClickHouse] SHALL allow any replica of a `ReplicatedMergeTree` source to issue `EXPORT PARTITION`:

* The chosen initiator may differ from the replica that originally inserted the data.
* The destination ends with the same row count regardless of which replica issued the `ALTER`.

## Partition and schema compatibility

### RQ.Iceberg.ExportPartition.PartitionCompatibility.AcceptedTransforms
version: 1.0

[ClickHouse] SHALL successfully export when the source `PARTITION BY` expression matches the Iceberg partition spec across the documented transforms:

* Identity partitioning, including compound identity over multiple columns.
* `year` / `month` / `day` / `hour` time-bucket transforms.
* `truncate[N]` on string columns.
* `bucket[N]` on integer columns.
* Compound specs that mix identity and a parametrised transform.

In every accepted case the destination's partition spec stays stable across exports and partition values written by ClickHouse match what an external Iceberg reader expects.

**Regression module:** `iceberg.tests.export_partition.partition_compatibility` (`partition_compatibility.py`).

### RQ.Iceberg.ExportPartition.PartitionCompatibility.MismatchRejection
version: 1.0

[ClickHouse] SHALL reject `EXPORT PARTITION` synchronously with `BAD_ARGUMENTS` when the source and destination partition specs disagree, including:

* Different partition columns entirely.
* Different `icebergBucket` widths (for example `bucket[8]` vs `bucket[16]`).
* Before Altinity/ClickHouse#2074 (26.3.17+) / #2253 (26.6.2+): compound fields specified in different orders; a transform on one side and identity on the other for the same column; different `icebergTruncate` widths; different field counts (compound vs single-column); source `PARTITION BY` expressions that have no Iceberg analogue (for example `intDiv`); partitioned source paired with an unpartitioned Iceberg destination. After those merges the subset/monotonic checker currently completes those cases instead of rejecting.

In every rejected case no Iceberg snapshot is created and the destination remains in its prior state.

### RQ.Iceberg.ExportPartition.DataTypes.Primitives
version: 1.0

[ClickHouse] SHALL export the following primitive types into their Iceberg equivalents and read them back unchanged through both ClickHouse and an external Iceberg reader:

* Integer types `Int16`, `Int32`, `Int64`, `UInt16`, `UInt32`, `UInt64`.
* From 26.6 (Altinity/ClickHouse#2157): also `Int8`, `UInt8` (Iceberg `int`), and `Bool` (Iceberg `boolean`).
* Floating-point types `Float32` and `Float64`.
* Date / time types `Date`, `Date32`, `DateTime`, `DateTime64(3)`.
* `String` and `UUID`.
* From 26.6 (Altinity/ClickHouse#2157): `Decimal(p, s)` with precision `p <= 38` (Iceberg `decimal(p, s)`).

**Regression module:** `iceberg.tests.export_partition.datatypes` (`datatypes.py`).

### RQ.Iceberg.ExportPartition.DataTypes.Nullable
version: 1.0

[ClickHouse] SHALL preserve `Nullable(T)` semantics for any supported `T`:

* Explicit `NULL` values are exported as Iceberg nulls.
* Round-trip reads return `NULL` (not a default sentinel) for the same rows.
* Numeric (`Nullable(Int64)`, `Nullable(UInt64)`) and string-backed (`Nullable(String)`) cases are exercised.

### RQ.Iceberg.ExportPartition.DataTypes.Composite
version: 1.0

[ClickHouse] SHALL export the documented composite types into their Iceberg analogues:

* `Array(T)` for numeric (`Int32`, `UInt32`, `UInt64`) and string element types.
* `Map(K, V)` (verified for `Map(String, Int64)`).
* `Tuple(T1, T2, …)` mapped to an Iceberg struct, verified for a `(Int32, String)` tuple.

Element ordering and key/value pairings SHALL match the source after a round-trip.

### RQ.Iceberg.ExportPartition.DataTypes.UnsupportedRejection
version: 1.0

[ClickHouse] SHALL fail explicitly — and SHALL NOT silently coerce, downcast, or drop data — when an exported column has no supported Iceberg mapping in this release:

* Before 26.6: narrow integers `Int8` and `UInt8`, `Bool`, and `Decimal(p, s)`.
* `FixedString(N)`.
* From 26.6: `Decimal(p, s)` with precision `p > 38` (Iceberg decimal is limited to 38).
* `Enum8` (and its variants).
* `LowCardinality(T)` (including `Array(LowCardinality(String))`).

The rejection SHALL fire either when the destination is created or when the export is issued, before any data files are written.

### RQ.Iceberg.ExportPartition.DataTypes.ExportSurfaces
version: 1.0

[ClickHouse] SHALL preserve the same Iceberg type mapping and round-trip row equality when the export is issued as either `EXPORT PARTITION ID '<id>'` or `EXPORT PART '<part_name>'` against a `no_catalog` IcebergS3 destination (direct writes, no REST/Glue catalog on read-back).

### RQ.Iceberg.ExportPartition.Casting.SafeCasts
version: 1.0

[ClickHouse] SHALL apply the same safe positional column casts during `EXPORT PARTITION` that `INSERT INTO <iceberg_destination> SELECT * FROM <source>` applies when the MergeTree source and Iceberg destination schemas differ only by `canBeSafelyCast`-permitted type pairs. The exported rows and committed snapshot metadata SHALL match an INSERT SELECT benchmark on a twin destination.

**Regression module:** `iceberg.tests.export_partition.casting` (`casting.py`, `safe`).

### RQ.Iceberg.ExportPartition.Casting.LossyCasts
version: 1.0

Before 26.8, [ClickHouse] SHALL reject `EXPORT PARTITION` that would require a lossy cast when `export_merge_tree_part_allow_lossy_cast = 0`, and SHALL accept the export (with truncated values matching INSERT SELECT) when the setting is enabled. From 26.8 (Altinity/ClickHouse#2878) the setting is obsolete and [ClickHouse] SHALL always accept the export, with truncated values matching INSERT SELECT.

**Regression module:** `iceberg.tests.export_partition.casting` (`casting.py`, `lossy`).

### RQ.Iceberg.ExportPartition.SchemaCompatibility.PartitionKeyNameAndPosition
version: 1.0

[ClickHouse] SHALL verify, by name and position, that every top-level column owning a source `PARTITION BY` column or subcolumn occupies the same position in the destination schema (Altinity/ClickHouse#2134, closing #2123). Columns are otherwise matched positionally, like `INSERT INTO dest SELECT * FROM src`, so a partition-key column that has moved or been renamed WOULD otherwise receive the wrong values and change which Iceberg partitions the rows land in.

* If the destination column at that position has a different name, `EXPORT PARTITION` / `EXPORT PART` SHALL be rejected synchronously with `BAD_ARGUMENTS` whose message identifies the partition-key column.
* If that owning column contains a named `Tuple`, its element names SHALL be declared in the same order on both sides, recursively through nested tuples and through `Array` / `Map` containers. A layout mismatch SHALL be rejected with `BAD_ARGUMENTS`.
* This check does not itself verify type compatibility (for example `DateTime` timezone drift). Type mismatches remain subject to the existing positional cast gate (`canBeSafelyCast`, or `export_merge_tree_part_allow_lossy_cast = 1`).
* The check applies even when both tables' `PARTITION BY` expressions are textually identical.

**Regression module:** `iceberg.tests.export_partition.schema_compatibility` (`schema_compatibility.py`); also `partition_compatibility.py` (`reversed destination column order maps values by name`).

### RQ.Iceberg.ExportPartition.SchemaCompatibility.CreateTimeSchemas
version: 1.0

[ClickHouse] SHALL apply a consistent accept/reject oracle when the source MergeTree and Iceberg destination are created with schemas that already differ, without any subsequent `ALTER` (distinct from schema-evolution-between-exports):

* **Presence.** A column present on only one side SHALL cause a column-count mismatch. Under the default `export_merge_tree_part_schema_match_mode = 'POSITION'` with `export_merge_tree_part_ignore_extra_source_columns = 0`, mismatch in either direction SHALL be rejected with `NUMBER_OF_COLUMNS_DOESNT_MATCH` and SHALL NOT schedule an export.
* **Name.** Non-partition-key columns MAY differ in name; matching is positional. Partition-key owning columns MUST have the same name at the same position (see `SchemaCompatibility.PartitionKeyNameAndPosition`).
* **Type.** Differing types on a kept positional pair SHALL follow the casting rules (`SafeCasts` / `LossyCasts`); before 26.8, a lossy pair SHALL be rejected unless `export_merge_tree_part_allow_lossy_cast = 1`.
* **Position.** Swapping a partition-key owning column with a neighbour SHALL be rejected. Swapping equal-typed non-partition-key columns SHALL be accepted under positional matching.
* **Default.** Differing `DEFAULT` expressions on an otherwise compatible present column SHALL NOT by themselves reject the export of explicitly inserted values.

**Regression module:** `iceberg.tests.export_partition.schema_compatibility` (`schema_compatibility.py`).

## Committed Iceberg metadata

### RQ.Iceberg.ExportPartition.ManifestIntegrity.SnapshotChain
version: 1.0

[ClickHouse] SHALL extend the destination's snapshot list by exactly one append snapshot per successful export, and the resulting Iceberg metadata SHALL be internally consistent with the rows and files written:

* The new snapshot's `parent_snapshot_id` SHALL point at the previously current snapshot.
* The snapshot summary's `total-records` SHALL match the row count contributed by the export.
* Repeated exports SHALL form a single linear chain, never a branch.

**Regression module:** `iceberg.tests.export_partition.manifest_integrity` (`manifest_integrity.py`).

### RQ.Iceberg.ExportPartition.ManifestIntegrity.PartitionSpec
version: 1.0

[ClickHouse] SHALL emit manifests whose partition-spec field references the same source columns the MergeTree `PARTITION BY` was defined on, so external pruning by partition value works without manual remapping.

### RQ.Iceberg.ExportPartition.ManifestIntegrity.ColumnStats
version: 1.0

[ClickHouse] SHALL populate per–data-file column statistics in committed manifests sufficient for selective reads:

* `value_counts`, `null_value_counts`, `lower_bounds`, and `upper_bounds` are present for every required column on every data file.
* `value_counts` summed across all data files SHALL equal the total row count contributed by the export.

### RQ.Iceberg.ExportPartition.ManifestIntegrity.PathLayout
version: 1.0

[ClickHouse] SHALL write every data file under the destination Iceberg table's configured S3 prefix; no file SHALL escape that prefix or land in another table's directory.

### RQ.Iceberg.ExportPartition.ManifestIntegrity.ExternalReader
version: 1.0

[ClickHouse]'s exported metadata SHALL be interoperable, not just self-consistent. An independent Iceberg reader (PyIceberg, in the regression suite) SHALL list the snapshots, read the data files, and return row counts and column values that match the source slice.

### RQ.Iceberg.ExportPartition.CatalogIntegration.NoCatalog
version: 1.0

[ClickHouse] SHALL produce a `no_catalog` (`IcebergS3`) destination — where the warehouse `metadata.json` pointer is managed directly, with no external catalog — whose committed data is independently readable:

* The committed slice can be read through the `icebergS3` table function pointed at the same warehouse prefix.
* Dropping the destination table from ClickHouse SHALL NOT delete the committed data; the same files remain readable through `icebergS3`.

**Regression module:** `iceberg.tests.export_partition.catalogs` (`catalogs.py`).

### RQ.Iceberg.ExportPartition.CatalogIntegration.RestGlue
version: 1.0

[ClickHouse] SHALL commit exports through the same catalog-aware metadata paths used in production for **REST** and **Glue** (Hive-metastore-compatible) catalogs, registering the export with the configured catalog:

* After commit the new snapshot SHALL be visible through the same catalog object operators use for production (REST or Glue).
* An external Iceberg reader connected to the same catalog SHALL list the snapshot and read the data files written by ClickHouse.

## Transactions, idempotency, and concurrency

### RQ.Iceberg.ExportPartition.Transactions.SnapshotChain
version: 1.0

[ClickHouse] SHALL treat each successful Iceberg commit from `EXPORT PARTITION` as an **append** snapshot with monotonic snapshot / sequence semantics relative to the prior table state, and SHALL append exactly one snapshot per successful `EXPORT PARTITION` with no gaps or branches:

* Sequential exports of distinct partitions produce one append snapshot each, in order.
* Each new snapshot points at the previous one as its parent.

**Regression module:** `iceberg.tests.export_partition.transactions` (`transactions.py`).

### RQ.Iceberg.ExportPartition.Transactions.Idempotency
version: 1.0

[ClickHouse] SHALL guard against accidental duplicate commits via a ZooKeeper-backed live manifest keyed on `(source_table, destination_table, partition_id)`:

* A second `EXPORT PARTITION` for the same key submitted within `export_merge_tree_partition_manifest_ttl` SHALL be rejected (`EXPORT_PARTITION_ALREADY_EXPORTED`, historically `BAD_ARGUMENTS`).
* Setting `export_merge_tree_partition_force_export = 1` SHALL bypass the gate, at the operator's documented risk.
* Once `export_merge_tree_partition_manifest_ttl` has elapsed (or the prior export has been removed), the same key SHALL be exportable again.

### RQ.Iceberg.ExportPartition.Transactions.CrashRecovery
version: 1.0

[ClickHouse] SHALL keep the destination consistent across each documented commit-path failpoint:

* `iceberg_writes_non_retry_cleanup` — pre-publish failure leaves no half-published snapshot; the retry succeeds and produces exactly one append.
* `iceberg_export_after_commit_before_zk_completed` — a crash window between a successful Iceberg commit and the `COMPLETED` status update SHALL be detected on retry via the `clickhouse.export-partition-transaction-id` marker, so the recovery does not double-commit.
* `export_partition_status_change_throw` — a manifest status transition failure SHALL be retried internally without producing a duplicate commit.
* `iceberg_writes_post_publish_throw` — an exception thrown after a successful publish SHALL not invalidate the committed snapshot; the next read still sees the data.

### RQ.Iceberg.ExportPartition.ConcurrentWrites.MultiStatement
version: 1.0

[ClickHouse] SHALL serialize concurrent export work — including multiple `EXPORT PARTITION` clauses chained in one client batch — so that the destination's snapshot history stays **linear append-only** without corrupting metadata:

* Each distinct partition produces its own append snapshot; the snapshot chain remains linear.
* A duplicate export of the same partition inside a single `ALTER` SHALL commit at most once — repeats are absorbed by the same idempotency key as the cross-statement guard in `Transactions.Idempotency`.

**Regression module:** `iceberg.tests.export_partition.concurrent_writes` (`concurrent_writes.py`).

### RQ.Iceberg.ExportPartition.ConcurrentWrites.Interleaving
version: 1.0

[ClickHouse] SHALL keep direct `INSERT INTO <iceberg_table>` writes that happen after a scheduled but not-yet-committed `EXPORT PARTITION` from leaking into the export's snapshot:

* The export's snapshot summary reflects only the rows the export was scheduled to write.
* The direct insert lands in its own subsequent snapshot.

## Evolution and physical layout

### RQ.Iceberg.ExportPartition.SchemaEvolution.AcceptedAlterations
version: 1.0

[ClickHouse] SHALL permit the following destination schema changes between exports and SHALL preserve compatibility on the next `EXPORT PARTITION`:

* Adding a column on both sides; the new column receives null / default values for previously exported rows.
* Dropping a column on both sides; subsequent exports omit the dropped column.
* Renaming a column on both sides; previously exported rows remain readable under the new name.
* Widening a numeric column (verified for `Int32 → Int64`); already-exported rows remain readable, new exports use the wider type.

**Regression module:** `iceberg.tests.export_partition.schema_evolution` (`schema_evolution.py`).

### RQ.Iceberg.ExportPartition.SchemaEvolution.RejectedAlterations
version: 1.0

[ClickHouse] SHALL reject schema changes that would corrupt destination metadata or break round-trip reads:

* Schema drift on the source alone (without the matching destination change) SHALL fail the export rather than commit a mismatched snapshot.

### RQ.Iceberg.ExportPartition.SchemaEvolution.SchemaHistory
version: 1.0

[ClickHouse] SHALL surface destination schema changes as new entries in the Iceberg schema history. After an `ADD COLUMN` and re-export, the destination table SHALL expose at least one additional schema id reflecting the new column.

### RQ.Iceberg.ExportPartition.PartitionSpecEvolution
version: 1.0

[ClickHouse] SHALL maintain stable, correct partition metadata across sequential exports when the MergeTree and Iceberg tables share a fixed partition expression:

* A single Iceberg partition spec is reused across multiple exports rather than evolved with each commit.
* Partition tuples written into manifests match the originating MergeTree partition id.
* Multi-column partition specs preserve both columns across every export.

**Regression module:** `iceberg.tests.export_partition.partition_spec_evolution` (`partition_spec_evolution.py`).

### RQ.Iceberg.ExportPartition.StoragePaths.PathFormat
version: 1.0

[ClickHouse] SHALL honour `write_full_path_in_iceberg_metadata` and respect both path-format modes for `metadata.json` location strings:

* With `write_full_path_in_iceberg_metadata = 1` the `metadata.json` location SHALL be a fully-qualified `s3://…` URI.
* With the default (`= 0`) the `metadata.json` location SHALL be bucket-relative (no scheme prefix).

In both modes the destination remains readable through ClickHouse and through an external reader.

**Regression module:** `iceberg.tests.export_partition.storage_paths` (`storage_paths.py`).

### RQ.Iceberg.ExportPartition.StoragePaths.DeepPrefix
version: 1.0

[ClickHouse] SHALL accept Iceberg destinations whose warehouse prefix is many segments deep, and SHALL round-trip reads cleanly without truncating or rewriting the prefix.

### RQ.Iceberg.ExportPartition.StoragePaths.Isolation
version: 1.0

[ClickHouse] SHALL keep multiple Iceberg destinations under the same bucket strictly isolated:

* No data file or metadata file written for one destination appears under another's prefix.
* An export to one destination SHALL NOT modify another destination's snapshot list.

## Failure handling and multi-replica behaviour

### RQ.Iceberg.ExportPartition.DisasterRecovery.MovesControl
version: 1.0

[ClickHouse] SHALL surface export lifecycle states through `system.replicated_partition_exports` and SHALL hold an in-flight export at `PENDING` while `SYSTEM STOP MOVES` is in effect, resuming it to `COMPLETED` after `SYSTEM START MOVES`, with no rows lost or duplicated and no partial Iceberg snapshot left behind.

**Regression module:** `iceberg.tests.export_partition.disaster_recovery` (`disaster_recovery.py`).

### RQ.Iceberg.ExportPartition.DisasterRecovery.KillExport
version: 1.0

[ClickHouse] SHALL respect `KILL EXPORT PARTITION` from any documented in-flight phase:

* While moves are stopped (task held at `PENDING`), `KILL` transitions the row to `KILLED`.
* While the commit is being attempted, `KILL` still terminates the task and the row reaches `KILLED`.

In both cases no second snapshot ever appears, regardless of whether the kill arrived before or during the publish step.

### RQ.Iceberg.ExportPartition.DisasterRecovery.InvalidInputs
version: 1.0

[ClickHouse] SHALL reject malformed export inputs without leaving residue:

* `EXPORT PARTITION` to a destination table that does not exist SHALL fail synchronously with a clear error.
* `EXPORT PARTITION ID '<missing>'` for a partition that has no parts SHALL be a safe no-op — no failed task row, no partial snapshot, no orphaned files.

### RQ.Iceberg.ExportPartition.MultiReplicaRecovery.CrossReplicaConcurrency
version: 1.0

[ClickHouse] SHALL coordinate concurrent exports issued by different replicas of the same `ReplicatedMergeTree` table, preserving idempotency and snapshot linearity and converging to at most one successful commit per guarded export key:

* Two replicas exporting **different** partitions to the same destination SHALL produce two append snapshots in a linear chain with no row loss.
* Two replicas issuing the **same** export key SHALL produce exactly one snapshot — the duplicate is rejected by the cross-replica idempotency guard.

**Regression module:** `iceberg.tests.export_partition.multi_replica_recovery` (`multi_replica_recovery.py`).

### RQ.Iceberg.ExportPartition.MultiReplicaRecovery.InitiatorFailover
version: 1.0

[ClickHouse] SHALL allow a peer replica to finish an in-flight export when the initiator dies mid-commit:

* The surviving replica picks the work up from the Keeper-stashed manifest.
* The `clickhouse.export-partition-transaction-id` marker prevents a double-commit if the dead initiator had already published.
* The destination ends with exactly one append snapshot for the partition.

### RQ.Iceberg.ExportPartition.MultiReplicaRecovery.ZooKeeperBounce
version: 1.0

[ClickHouse] SHALL recover an in-flight export from a mid-commit ZooKeeper disturbance:

* Both a graceful `zkServer.sh restart` and a SIGKILL + `docker start` (single-replica and cross-replica variants) SHALL leave the export converging to `COMPLETED`.
* No replica observes a duplicate snapshot during or after the bounce.
* When two replicas were exporting different partitions, both still produce their own append snapshots in a linear chain.

### RQ.Iceberg.ExportPartition.MultiReplicaRecovery.RandomisedChaos
version: 1.0

[ClickHouse] SHALL keep the snapshot chain linear and consistent under randomised replica disruption (stress-only, gated by `--stress`):

* Killing a replica at randomly-chosen export-lifecycle phases (before commit, during commit, after `COMPLETED`) with random kill modes and restart policies SHALL converge to a terminal status with at most one snapshot per partition; for kills after `COMPLETED` the destination state SHALL remain unchanged.
* Repeatedly bouncing the initiating replica during a single export SHALL still produce at most one append snapshot.
* Exporting many partitions concurrently while a chaos thread randomly bounces a replica SHALL produce a linear, txn-id-tagged snapshot chain with no double-commits.

### RQ.Iceberg.ExportPartition.MultiReplicaRecovery.SettingDisabledFailover
version: 1.0

[ClickHouse] SHALL allow a peer replica to finish an in-flight export when the initiating client authenticates as a ClickHouse user whose profile fixes `allow_experimental_insert_into_iceberg = 0`, while `default` keeps the gate enabled on every replica:

* The initiating session SHALL parse and schedule `ALTER TABLE … EXPORT PARTITION` because the per-query setting overrides the restrictive profile default.
* The export SHALL reach `COMPLETED` and the destination SHALL hold every source row once the peer applies the gate-enabled profile for its background work.
* The `source_replica` recorded in `system.replicated_partition_exports` SHALL name the **initiating** replica encoded in the Keeper manifest when `ALTER TABLE … EXPORT PARTITION` runs (ClickHouse documents this column as “Name of the source replica.”); it SHALL NOT be rewritten when a peer replica performs the Iceberg commit work.

Iceberg regression containers bind one host `users.d` directory into every replica service; overriding `profiles/default` on “just clickhouse1” is not replica-local, so the regression adds a dedicated restrictive profile and a matching **SQL** ``CREATE USER`` identity (``GRANT`` cannot extend ``users_xml``-only users).

**Regression module:** `iceberg.tests.export_partition.replicas` (`replicas.py`).

### RQ.Iceberg.ExportPartition.DispatchTimeSchema.FailFast
version: 1.0

[ClickHouse] SHALL fail a replicated `EXPORT PARTITION` task immediately when a deterministic schema error is raised while a part is dispatched, instead of leaving the task `PENDING` until the task timeout. The error is raised when the source schema changes between the moment the export is accepted and the moment a part is dispatched:

* The task status SHALL become `FAILED` within seconds of the dispatch attempt.
* The exception SHALL be recorded in `last_exception_per_replica` of `system.replicated_partition_exports`.
* Nothing SHALL be committed to the Iceberg destination.

**Regression module:** `iceberg.tests.export_partition.dispatch_time_schema` (`dispatch_time_schema.py`).

### RQ.Iceberg.ExportPartition.DispatchTimeSchema.LaggingReplicaRetry
version: 1.0

[ClickHouse] SHALL NOT fail a replicated `EXPORT PARTITION` task because of a schema error raised on a replica that has not yet applied the source `ALTER` the export was accepted with. Such an error is not deterministic:

* The task SHALL stay `PENDING` while the replica is behind.
* The task SHALL reach `COMPLETED` with every source row in the destination once the replica applies the `ALTER`.

**Regression module:** `iceberg.tests.export_partition.dispatch_time_schema` (`dispatch_time_schema.py`).

## Observability and export settings

### RQ.Iceberg.ExportPartition.SystemMonitoring.ReplicatedPartitionExports
version: 1.0

[ClickHouse] SHALL fill every documented column of `system.partition_exports` (and its `system.replicated_partition_exports` alias) for a successful export, so the row is sufficient on its own to identify the source, the destination, the partition, the initiating replica (when the source is `Replicated*MergeTree`), and the resulting status without consulting other system tables.

For an Iceberg destination the commit-info columns SHALL name the files just written on both `Replicated*MergeTree` (persisted in ZooKeeper) and plain `MergeTree` (persisted in the on-disk task descriptor):

* `committed_metadata_file` SHALL be a real metadata path (`v<V>.metadata.json` / `v<V>-<uuid>.metadata.json`, or `<V>-<uuid>.metadata.json`), not the already-committed sentinel.
* `committed_manifest_list` SHALL name the `snap-*.avro` manifest list of the new snapshot.
* `committed_manifest_file` SHALL name the manifest file referenced by that list.
* `committed_marker_file` SHALL stay empty (that column is for plain object-storage destinations).

All four commit-info columns SHALL stay empty while the export is `PENDING` and after it is `KILLED` before a successful commit.

**Regression module:** `iceberg.tests.export_partition.system_monitoring` (`system_monitoring.py`).

### RQ.Iceberg.ExportPartition.SystemMonitoring.PartLog
version: 1.0

[ClickHouse] SHALL append one `system.part_log` row with `event_type = 'ExportPart'` for each part that is successfully exported as part of an `EXPORT PARTITION` task.

### RQ.Iceberg.ExportPartition.SystemMonitoring.ProfileEvents
version: 1.0

[ClickHouse] SHALL increment the documented `ProfileEvents` counters for a successful export, including `PartsExports` and the `ExportPartitionZooKeeper*` family that tracks Keeper round-trips made by the commit path.

### RQ.Iceberg.ExportPartition.SystemMonitoring.KilledProvenance
version: 1.0

[ClickHouse] SHALL preserve provenance and diagnostic fields on a killed export so the row remains attributable after the fact:

* `source_replica`, `create_time`, and identifying columns SHALL still match the original initiator and timing once the row has transitioned to `KILLED`.
* When the kill lands during the commit window, the same provenance fields and any diagnostic counters that were already populated SHALL remain readable for post-mortem analysis.

### RQ.Iceberg.ExportPartition.Settings.ParquetCompression
version: 1.0

[ClickHouse] SHALL forward `output_format_parquet_compression_method` to the Parquet writer used by `EXPORT PARTITION`, so the compression codec recorded inside committed data files reflects the requested setting.

### RQ.Iceberg.ExportPartition.Settings.SchemaMatchMode
version: 1.0

[ClickHouse] SHALL honour `export_merge_tree_part_schema_match_mode` on `EXPORT PART` / `EXPORT PARTITION` (Altinity/ClickHouse#2220, replacing #2111's `export_merge_tree_part_schema_mismatch_mode`). Possible values:

* `POSITION` (default). Columns are matched positionally, like `INSERT INTO dest SELECT * FROM src`. Column names are not otherwise considered.
* `NAME`. Every destination column is matched to a source column with the same exact, case-sensitive name, so destination columns MAY be declared in a different order — including partition-key owning columns. A destination column whose name is absent from the source SHALL throw `THERE_IS_NO_COLUMN`, with no positional fallback.

Together with `export_merge_tree_part_ignore_extra_source_columns` (default `0`):

* When `0`, every source column MUST have a corresponding destination column. A column-count mismatch in either direction SHALL be rejected synchronously with `NUMBER_OF_COLUMNS_DOESNT_MATCH`; no row SHALL appear in the export-status system table and the destination SHALL remain empty. In `NAME` mode, equal counts with a destination name missing from the source SHALL throw `THERE_IS_NO_COLUMN` instead.
* When `1`, a source column without a corresponding destination column SHALL be dropped and not exported. In `POSITION` mode this allows extra trailing source columns; in `NAME` mode, source columns whose name has no destination counterpart, including extras that are not trailing. A destination with more columns than the source SHALL still be rejected with `NUMBER_OF_COLUMNS_DOESNT_MATCH`.
* Dropping extras SHALL NOT bypass cast validation on kept columns: a lossy type pair on a kept column SHALL still be rejected under the lossy-cast gate.

The settings are recorded on the partition-export manifest so a non-initiating replica SHALL apply the same policy that scheduled the task.

**Regression module:** `iceberg.tests.export_partition.settings` (`settings.py`, `schema match mode`).

## Post-export destination operations

### RQ.Iceberg.ExportPartition.DirectWrites
version: 1.0

[ClickHouse] SHALL allow `INSERT INTO <iceberg_table>` against an Iceberg destination previously populated by `EXPORT PARTITION` (when `allow_experimental_insert_into_iceberg` is on), and SHALL keep the snapshot chain consistent when exports and direct inserts alternate:

* An `INSERT` after an export adds its own append snapshot without rewriting the export's snapshot.
* Alternating `EXPORT` and `INSERT` operations produce one snapshot per operation, in order, all readable through ClickHouse and external readers.

**Regression module:** `iceberg.tests.export_partition.direct_writes` (`direct_writes.py`).

### RQ.Iceberg.ExportPartition.Truncate
version: 1.0

[ClickHouse] SHALL support `TRUNCATE TABLE` against an Iceberg destination previously populated by `EXPORT PARTITION` (when truncate is enabled), clearing readable rows while leaving the table itself usable for subsequent writes.

**Regression module:** `iceberg.tests.export_partition.truncate` (`truncate.py`).

### RQ.Iceberg.ExportPartition.Truncate.RepopulateAfterTruncate
version: 1.0

[ClickHouse] SHALL allow a fresh `EXPORT PARTITION` to repopulate a truncated destination:

* The first export after a `TRUNCATE` produces a new append snapshot.
* Subsequent reads return the freshly-exported rows; no rows from before the truncate leak through.

### RQ.Iceberg.ExportPartition.Truncate.AfterDirectInsert
version: 1.0

[ClickHouse] SHALL behave correctly when `TRUNCATE TABLE` runs after a direct `INSERT INTO <iceberg_table>` (with no preceding export), clearing the inserted rows and leaving the destination empty and reusable.

### RQ.Iceberg.ExportPartition.MinMaxPruning
version: 1.0

[ClickHouse] SHALL write Iceberg manifest column statistics (`lower_bounds` / `upper_bounds`) during export such that reads of the destination with selective predicates exhibit min/max pruning — fewer files touched and reduced `read_rows` than a full scan — when data layout makes pruning possible. This SHALL hold both for equality predicates and for range predicates.

**Regression module:** `iceberg.tests.export_partition.minmax_pruning` (`minmax_pruning.py`).

## Source replica and ZooKeeper compatibility

### RQ.Iceberg.ExportPartition.ZooKeeperCompat
version: 1.0

[ClickHouse] SHALL recreate the **`/exports`** coordination subtree under a `ReplicatedMergeTree` table's ZooKeeper path during normal replica attach / restart flows, so tables whose ZooKeeper state predates the export feature — or has had `/exports` deleted by an operator — become eligible for `EXPORT PARTITION` after a documented recovery step (`SYSTEM RESTART REPLICA` or full server restart) without manual ZooKeeper surgery.

**Regression module:** `iceberg.tests.export_partition.zk_compat` (`zk_compat.py`).

## Destination sort order compatibility

### RQ.Iceberg.ExportPartition.SortOrderCompatibility.AcceptedSortOrders
version: 1.0

[ClickHouse] SHALL accept `EXPORT PARTITION` into an Iceberg destination whose default sort order is guaranteed by the source `ORDER BY`, because an export writes the rows of each part in the order the source stores them, without sorting. The sort order of the destination is guaranteed when it is a prefix of the source sorting key, every element being the source element at the same position or a monotonic function of it, in the same direction. In particular:

* A destination without a sort order SHALL always be accepted.
* A destination sort order identical to, or a strict prefix of, the source sorting key SHALL be accepted.
* A monotonic but not strictly monotonic function of a source element (for example `day`) SHALL be accepted as the last element of the destination sort order.
* A `DESC` element SHALL be accepted over a `DESC` source element, including a `Nullable` one whose NULLs are stored first.
* With `export_merge_tree_part_schema_match_mode = 'NAME'` the columns of the sort order SHALL be matched by name, not by position.

In every accepted case each exported data file SHALL be sorted by the destination sort order.

**Regression module:** `iceberg.tests.export_partition.sort_order_compatibility` (`sort_order_compatibility.py`).

### RQ.Iceberg.ExportPartition.SortOrderCompatibility.MismatchRejection
version: 1.0

[ClickHouse] SHALL reject `EXPORT PARTITION` synchronously with `BAD_ARGUMENTS` when the source `ORDER BY` does not guarantee the sort order of the Iceberg destination, including:

* A destination sort order longer than the source sorting key, or a source without a sorting key.
* A destination element that is not the source element at the same position (the first element skipped, or the elements in another order).
* A direction that differs from the source one.
* A non-strictly monotonic function (for example `day`) that is not the last element, or a cast that loses precision (`DateTime64(9)` to `DateTime64(6)`).
* A function that is not monotonic (for example `icebergBucket`).
* A `Nullable` source element whose NULL placement differs from the `null-order` of the destination field.
* With `export_merge_tree_part_schema_match_mode = 'POSITION'` (the default), a sort order column that is not at the same position, with the same name, in both tables.

In every rejected case nothing is scheduled and the destination stays empty.

**Regression module:** `iceberg.tests.export_partition.sort_order_compatibility` (`sort_order_compatibility.py`).
""",
)
