"""Iceberg destination sort-order compatibility gate (Altinity/ClickHouse#3213).

An export writes the rows of each part in the order the source stores them,
without sorting. The sort order an Iceberg destination declares therefore holds
for the exported data files only when the source ``ORDER BY`` guarantees it. The
gate runs when the export is scheduled and rejects, with ``BAD_ARGUMENTS``, a
destination sort order that is not:

* a prefix of the source sorting key,
* whose every element is the source element at the same position, or a
  monotonic function of it, in the same direction,
* with a non-strictly monotonic function (``day``) only as the last element,
* and, for a ``Nullable`` element, with the ``null-order`` where MergeTree
  stores the NULLs (last for ``ASC``, first for ``DESC``).

The accept scenarios do not stop at ``COMPLETED``: they open every data file the
export committed and assert that its rows are sorted by the destination sort
order, which is the property the gate exists to protect.

Restricted to ``no_catalog``: the destination sort order is declared through
``ORDER BY`` on ``IcebergS3`` (ClickHouse writes ``nulls-first`` for every
field), and the catalog translators do not build a sort order.
"""

from testflows.asserts import error
from testflows.core import *

from helpers.common import getuid
from iceberg.requirements.export_partition import (
    RQ_Iceberg_ExportPartition_SortOrderCompatibility_AcceptedSortOrders,
    RQ_Iceberg_ExportPartition_SortOrderCompatibility_MismatchRejection,
)
from iceberg.tests.export_partition.steps.common import (
    create_replicated_mergetree,
    first_partition_id,
    insert_data,
)
from iceberg.tests.export_partition.steps.export_operations import (
    export_partition,
)
from iceberg.tests.export_partition.steps.export_status import (
    count_partition_export_rows,
)
from iceberg.tests.export_partition.steps.iceberg_destination import (
    _require_no_catalog,
    create_iceberg_destination,
)
from iceberg.tests.export_partition.steps.manifest_validation import (
    get_data_files,
    load_pyiceberg_table,
)
from iceberg.tests.export_partition.steps.verification import (
    assert_source_and_destination_match,
    count_rows_in_destination,
)

BAD_ARGUMENTS = 36

# ``write_full_path_in_iceberg_metadata`` makes ClickHouse emit absolute
# ``s3://`` URIs, which PyIceberg needs to open the data files from the host.
# It is read on the destination ``CREATE`` and on the ``EXPORT PARTITION``.
_FULL_PATHS_SETTING = ("write_full_path_in_iceberg_metadata", 1)

REVERSE_KEY = "allow_experimental_reverse_key = 1"
NULLABLE_KEY = "allow_nullable_key = 1"
NAME_MODE = ("export_merge_tree_part_schema_match_mode", "NAME")

COLUMNS = "id Int64, x DateTime64(6), y Int64, z Int64"
# Inserted out of order, so the sort of the part is what the export reads back.
ROWS = (
    "(1, '2024-03-05 01:00:00', 9, 1), "
    "(2, '2024-03-06 02:00:00', 5, 3), "
    "(3, '2024-03-05 20:00:00', 1, 2), "
    "(4, '2024-03-07 09:00:00', 7, 4)"
)


def _col(name):
    return lambda row: row[name]


def _day(name):
    return lambda row: row[name].date()


def _case(
    source_order_by,
    destination_order_by,
    keys=(),
    columns=COLUMNS,
    rows=ROWS,
    destination_columns=None,
    source_settings=(),
    export_settings=(),
    error_substring=None,
):
    """One case. ``keys`` is the destination sort order as
    ``(getter, descending)`` pairs, checked against the exported files."""
    return {
        "source_order_by": source_order_by,
        "destination_order_by": destination_order_by,
        "keys": keys,
        "columns": columns,
        "rows": rows,
        "destination_columns": destination_columns,
        "source_settings": list(source_settings),
        "export_settings": list(export_settings),
        "error_substring": error_substring,
    }


ACCEPTED = {
    "destination without a sort order": _case("(x, y)", ""),
    "same key": _case("(x, y)", "(x, y)", [(_col("x"), False), (_col("y"), False)]),
    "strict prefix": _case(
        "(x, y, z)", "(x, y)", [(_col("x"), False), (_col("y"), False)]
    ),
    "first element": _case("(x, y)", "(x)", [(_col("x"), False)]),
    "day of the last element": _case(
        "(x, y)", "toRelativeDayNum(x)", [(_day("x"), False)]
    ),
    "day after an identical prefix": _case(
        "(y, x)",
        "(y, toRelativeDayNum(x))",
        [(_col("y"), False), (_day("x"), False)],
    ),
    "descending prefix": _case(
        "(x DESC, y)",
        "(x DESC)",
        [(_col("x"), True)],
        source_settings=[REVERSE_KEY],
    ),
    "nullable descending, nulls first": _case(
        "(k DESC)",
        "(k DESC)",
        [(_col("k"), True)],
        columns="id Int64, k Nullable(Int64)",
        rows="(1, 10), (2, NULL), (3, 5), (4, NULL)",
        source_settings=[REVERSE_KEY, NULLABLE_KEY],
    ),
    "swapped columns matched by name": _case(
        "(x)",
        "(x)",
        [(_col("x"), False)],
        columns="id Int64, x Int64, y Int64",
        rows="(1, 3, 20), (2, 1, 10), (3, 2, 30)",
        destination_columns="id Int64, y Int64, x Int64",
        export_settings=[NAME_MODE],
    ),
}

REJECTED = {
    # ``day`` merges values of ``x`` into ties that the rows are not ordered
    # by ``y`` within.
    "day is not the last element": _case(
        "(x, y)",
        "(toRelativeDayNum(x), y)",
        error_substring="non-strictly monotonic",
    ),
    "first element skipped": _case(
        "(x, y, z)", "(y)", error_substring="destination sort order"
    ),
    "wrong element order": _case(
        "(x, y)", "(y, x)", error_substring="destination sort order"
    ),
    "longer than the source key": _case("(x)", "(x, y)", error_substring="more than"),
    "unsorted source": _case("tuple()", "(x)", error_substring="more than"),
    "descending over ascending": _case(
        "(x)", "(x DESC)", error_substring="is DESCENDING"
    ),
    "ascending over descending": _case(
        "(x DESC)",
        "(x)",
        source_settings=[REVERSE_KEY],
        error_substring="is ASCENDING",
    ),
    # A hash is not monotonic: nothing relates its order to the source key.
    "bucket is not monotonic": _case(
        "(k)",
        "icebergBucket(8, k)",
        columns="id Int64, k Int64",
        rows="(1, 10), (2, 20)",
        error_substring="destination sort order",
    ),
    # MergeTree stores the NULLs of an ascending key last, while a table
    # created by ClickHouse declares ``nulls-first`` for every field.
    "nullable ascending, nulls-first destination": _case(
        "(k)",
        "(k)",
        columns="id Int64, k Nullable(Int64)",
        rows="(1, 10), (2, NULL)",
        source_settings=[NULLABLE_KEY],
        error_substring="nulls-first",
    ),
    # Columns are matched by position, so the destination ``x`` would receive
    # the values of the source ``y``, which are not sorted.
    "swapped columns matched by position": _case(
        "(x)",
        "(x)",
        columns="id Int64, x Int64, y Int64",
        rows="(1, 1, 20), (2, 2, 10)",
        destination_columns="id Int64, y Int64, x Int64",
        error_substring="same position",
    ),
    "renamed column": _case(
        "(x)",
        "(a)",
        columns="id Int64, x Int64, y Int64",
        rows="(1, 1, 20), (2, 2, 10)",
        destination_columns="id Int64, a Int64, y Int64",
        error_substring="same position",
    ),
    # The cast turns two distinct values into a tie that ``id`` would have to
    # order, but the rows are ordered by the full-precision value.
    "datetime64 precision loss": _case(
        "(ts, id)",
        "(ts, id)",
        columns="ts DateTime64(9), id Int64",
        rows=(
            "('2024-03-05 01:00:00.000000100', 9), "
            "('2024-03-05 01:00:00.000000200', 1)"
        ),
        destination_columns="ts DateTime64(6), id Int64",
        error_substring="non-strictly monotonic",
    ),
}


def _minio_credentials():
    ctx = current().context
    return ctx.minio_root_user, ctx.minio_root_password


def _compare(a, b, descending):
    """Order ``a`` against ``b`` in the sort direction: negative when ``a``
    sorts first. NULLs are first for a descending element and last for an
    ascending one, as MergeTree stores them."""
    if a is None or b is None:
        if a is None and b is None:
            return 0
        null_sign = -1 if descending else 1
        return null_sign if a is None else -null_sign
    result = (a > b) - (a < b)
    return -result if descending else result


def _unsorted_pair(rows, keys):
    """Return the first pair of consecutive rows that is out of order by
    ``keys`` (``(getter, descending)`` pairs), or ``None``."""
    for previous, current_row in zip(rows, rows[1:]):
        for getter, descending in keys:
            order = _compare(getter(previous), getter(current_row), descending)
            if order < 0:
                break
            if order > 0:
                return previous, current_row
    return None


def _read_data_file(table, data_file):
    import pyarrow.parquet as pq

    with table.io.new_input(data_file.file_path).open() as handle:
        return pq.read_table(handle).to_pylist()


def _create_source(case):
    source_table = f"mt_{getuid()}"
    with Given("create the source table with its ORDER BY"):
        create_replicated_mergetree(
            table_name=source_table,
            columns=case["columns"],
            partition_by="tuple()",
            order_by=case["source_order_by"],
            extra_settings=case["source_settings"] or None,
        )
    with And("insert rows out of order"):
        insert_data(table_name=source_table, values=case["rows"])
    return source_table


def _create_destination(case, with_full_paths):
    minio_root_user, minio_root_password = _minio_credentials()
    return create_iceberg_destination(
        columns=case["destination_columns"] or case["columns"],
        partition_by="",
        order_by=case["destination_order_by"] or None,
        minio_root_user=minio_root_user,
        minio_root_password=minio_root_password,
        query_settings=[_FULL_PATHS_SETTING] if with_full_paths else None,
    )


@TestScenario
@Requirements(
    RQ_Iceberg_ExportPartition_SortOrderCompatibility_AcceptedSortOrders("1.0")
)
def accepted(self, case):
    """The destination sort order is guaranteed by the source ``ORDER BY``:
    the export completes and every data file is sorted by it."""
    minio_root_user, minio_root_password = _minio_credentials()
    source_table = _create_source(case)

    with And("create the Iceberg destination with its sort order"):
        destination = _create_destination(case, with_full_paths=True)

    with When("look up the partition id and export the partition"):
        partition_id = first_partition_id(table_name=source_table)
        export_partition(
            source_table=source_table,
            destination=destination,
            partition_id=partition_id,
            extra_settings=[_FULL_PATHS_SETTING] + case["export_settings"],
        )

    with Then("every source row reached the destination"):
        node = self.context.node
        expected = int(node.query(f"SELECT count() FROM {source_table}").output)
        actual = count_rows_in_destination(
            destination=destination,
            minio_root_user=minio_root_user,
            minio_root_password=minio_root_password,
        )
        assert actual == expected, error(
            f"expected {expected} rows in the destination, got {actual}"
        )

    if case["destination_columns"] is None:
        with And("source and destination rows are identical"):
            assert_source_and_destination_match(
                source_table=source_table,
                destination=destination,
                minio_root_user=minio_root_user,
                minio_root_password=minio_root_password,
                order_by="id",
            )

    if case["keys"]:
        with And("each exported data file is sorted by the destination sort order"):
            table = load_pyiceberg_table(
                destination=destination,
                minio_root_user=minio_root_user,
                minio_root_password=minio_root_password,
            )
            data_files = get_data_files(
                destination=destination,
                minio_root_user=minio_root_user,
                minio_root_password=minio_root_password,
            )
            assert data_files, error("the export committed no data files")
            for data_file in data_files:
                rows = _read_data_file(table, data_file)
                pair = _unsorted_pair(rows, case["keys"])
                assert pair is None, error(
                    f"{data_file.file_path} is not sorted by the destination "
                    f"sort order {case['destination_order_by']!r}: "
                    f"{pair[0]!r} is followed by {pair[1]!r}"
                )


@TestScenario
@Requirements(
    RQ_Iceberg_ExportPartition_SortOrderCompatibility_MismatchRejection("1.0")
)
def rejected(self, case):
    """The source ``ORDER BY`` does not guarantee the destination sort order:
    the export is rejected synchronously and nothing is written."""
    minio_root_user, minio_root_password = _minio_credentials()
    source_table = _create_source(case)

    with And("create the Iceberg destination with its sort order"):
        destination = _create_destination(case, with_full_paths=False)

    with And("look up the partition id"):
        partition_id = first_partition_id(table_name=source_table)

    with When("export the partition"):
        result = export_partition(
            source_table=source_table,
            destination=destination,
            partition_id=partition_id,
            exitcode=BAD_ARGUMENTS,
            message="BAD_ARGUMENTS",
            wait_for_completion=False,
            extra_settings=case["export_settings"] or None,
        )

    with Then("the error names the sort order check"):
        assert case["error_substring"] in result.output, error(
            f"expected {case['error_substring']!r} in the reject output, "
            f"got: {result.output}"
        )

    with And("nothing was scheduled"):
        scheduled = count_partition_export_rows(
            source_table=source_table,
            partition_id=partition_id,
            destination=destination,
        )
        assert scheduled == 0, error(
            f"expected 0 scheduled export rows for a synchronous reject, got {scheduled}"
        )

    with And("the destination is empty"):
        rows = count_rows_in_destination(
            destination=destination,
            minio_root_user=minio_root_user,
            minio_root_password=minio_root_password,
        )
        assert rows == 0, error(f"expected an empty destination, got {rows} rows")


@TestFeature
@Name("sort order compatibility")
def feature(self, minio_root_user, minio_root_password):
    """Destination sort-order gate (Altinity/ClickHouse#3213) on the Iceberg side."""
    _require_no_catalog(
        "the destination sort order is declared through ORDER BY on IcebergS3; "
        "the catalog translators do not build a sort order"
    )

    self.context.minio_root_user = minio_root_user
    self.context.minio_root_password = minio_root_password

    for name, case in ACCEPTED.items():
        Scenario(f"accept: {name}", test=accepted)(case=case)

    for name, case in REJECTED.items():
        Scenario(f"reject: {name}", test=rejected)(case=case)
