"""Manual CAS garbage-collection helpers."""

import json

from testflows.asserts import error
from testflows.core import *

# Builds that report the same version string return different
# ``SYSTEM CAS GC RUN`` columns, so the row's own keys select the shape.
# Each shape lists the columns the suite reads. A row must have all of them:
# a missing column fails the parse rather than being read as zero. Columns the
# suite does not read may come and go.
GC_RUN_SHAPES = {
    # The outcome is in two flags.
    "legacy": (
        "disk",
        "acquired_lease",
        "deferred",
        "objects_deleted",
        "manifests_deleted",
    ),
    # Named as in ``system.cas_gc_log``, with the outcome in ``status``.
    "typed": (
        "disk_name",
        "status",
        "blobs_deleted",
        "blobs_already_absent",
        "manifests_deleted",
    ),
}

# A failed or cancelled round raises instead of returning a row.
GC_RUN_STATUSES = ("Ok", "NotLeader", "TooFewChanges")


def gc_run_shape(row):
    """Return the name of the ``GC_RUN_SHAPES`` entry whose columns ``row`` has."""
    matching = [
        name
        for name, columns in GC_RUN_SHAPES.items()
        if all(column in row for column in columns)
    ]
    # A row with the columns of two shapes has two outcomes; reading one of
    # them would hide the other.
    assert len(matching) <= 1, error(
        f"SYSTEM CAS GC RUN row matches the shapes {matching}:\nrow: {row}"
    )
    if matching:
        return matching[0]

    differences = "\n".join(
        f"  {name}: missing {[column for column in columns if column not in row]}"
        for name, columns in GC_RUN_SHAPES.items()
    )
    assert False, error(
        f"unknown SYSTEM CAS GC RUN row shape:\n{differences}\nrow: {row}"
    )


def _flag(row, name):
    value = int(row[name])
    assert value in (0, 1), error(f"GC report flag {name} is not 0 or 1: {row}")
    return value


def parse_gc_run_report(output, disk):
    """Parse the one JSONEachRow object ``SYSTEM CAS GC RUN`` printed for ``disk``.

    Returns the same keys for every shape: ``disk``, ``shape``, ``status``
    (one of ``GC_RUN_STATUSES``), ``blobs_deleted`` and ``manifests_deleted``,
    and the parsed row as ``row`` for columns that differ between shapes.
    """
    rows = []
    for line in output.splitlines():
        line = line.strip()
        if line.startswith("{"):
            rows.append(json.loads(line))

    assert len(rows) == 1, error(
        f"SYSTEM CAS GC RUN '{disk}' did not return one row:\n{output}"
    )

    row = rows[0]
    shape = gc_run_shape(row)
    empty = [name for name in GC_RUN_SHAPES[shape] if row[name] is None]
    assert not empty, error(f"GC report for {disk} has NULL in {empty}: {row}")
    if shape == "legacy":
        acquired_lease = _flag(row, "acquired_lease")
        deferred = _flag(row, "deferred")
        if not acquired_lease:
            status = "NotLeader"
        elif deferred:
            status = "TooFewChanges"
        else:
            status = "Ok"
        parsed = {
            "disk": row["disk"],
            "status": status,
            "blobs_deleted": int(row["objects_deleted"]),
        }
    else:
        # New servers count a blob found absent as deleted too; old ones did not.
        parsed = {
            "disk": row["disk_name"],
            "status": row["status"],
            "blobs_deleted": int(row["blobs_deleted"]) - int(row["blobs_already_absent"]),
        }

    parsed["shape"] = shape
    parsed["row"] = row
    parsed["manifests_deleted"] = int(row["manifests_deleted"])
    assert parsed["disk"] == disk, error(row)
    assert parsed["status"] in GC_RUN_STATUSES, error(row)
    return parsed


def _run_report(node, disk):
    # The statement grammar ends at the disk name. FORMAT in the SQL is a
    # syntax error; the client --format option selects JSONEachRow instead.
    result = node.query(
        f"SYSTEM CAS GC RUN '{disk}'",
        settings=[("format", "JSONEachRow")],
    )
    return parse_gc_run_report(result.output, disk)


@TestStep(When)
@Name("run one garbage collection round")
def run_garbage_collection(self, disk, node=None):
    """Run one manual GC round on ``disk`` and return its report row.

    The row is the ``SYSTEM CAS GC RUN`` result. Reclamation is staged: a round
    condemns unreachable blobs, a later round graduates them, and a round after
    that deletes the bodies. ``blobs_deleted`` on the condemning round stays 0.
    """
    if node is None:
        node = self.context.node

    return _run_report(node, disk)


@TestStep(When)
@Name("run garbage collection on a CAS pool")
def collect_garbage(self, disk, nodes=None, rounds=4):
    """Run garbage collection on ``disk`` from every server mounting the pool.

    Returns one report dict per round per node, in the order the rounds ran.
    Reclamation is staged — a round condemns what it found unreachable and a
    later round deletes it — and only one server holds the collection lease at
    a time, so a single round on a single server proves nothing either way.
    """
    if nodes is None:
        nodes = self.context.nodes

    reports = []
    for _ in range(rounds):
        for node in nodes:
            reports.append(_run_report(node, disk))
    return reports


@TestStep(Given)
@Name("stop background garbage collection")
def stop_garbage_collection(self, disk, nodes=None):
    """Pause the background GC scheduler on ``disk`` on every given server.

    STOP is process-local and does not survive restart. Manual
    ``SYSTEM CAS GC RUN`` still runs. The scheduler is started again on
    every given node when this step finishes.
    """
    if nodes is None:
        nodes = self.context.nodes

    for node in nodes:
        node.query(f"SYSTEM CAS GC STOP '{disk}'")

    try:
        yield
    finally:
        with Finally("resume background garbage collection"):
            start_garbage_collection(disk=disk, nodes=nodes)


@TestStep(When)
@Name("start background garbage collection")
def start_garbage_collection(self, disk, nodes=None):
    """Resume the background GC scheduler on ``disk`` on every given server."""
    if nodes is None:
        nodes = self.context.nodes

    for node in nodes:
        node.query(f"SYSTEM CAS GC START '{disk}'")
