"""CAS ProfileEvents and CurrentMetrics helpers."""

import re

from testflows.core import *
from testflows.asserts import error

from cas.tests.steps import compat
from cas.tests.steps.compat import EVENT, GC_RUN_COLUMN, server_shape

BLOB_PUT = "CASBlobPut"

# Every CAS* ProfileEvent, keyed by ``compat`` shape.
CAS_PROFILE_EVENTS = compat.PROFILE_EVENTS

CAS_CURRENT_METRICS = (
    "CASPartFolderCacheBytes",
    "CASPartFolderCacheEntries",
    "CASManifestDecodeCacheBytes",
    "CASManifestDecodeCacheEntries",
    "CASHotKeyCacheBytes",
    "CASHotKeyCacheEntries",
    "CASBlobUploadPoolThreads",
    "CASBlobUploadPoolThreadsActive",
    "CASBlobUploadPoolThreadsScheduled",
)

_CAS_NAME = re.compile(r"^CAS[A-Za-z0-9]+$")

# Write-path counters a first insert of new content must move. From
# ProfileEvents.cpp / CasPartWriteTxn / CasInstrumentedBackend / CasRefLedger.
# GC, recovery, conflict, and mount-loss events stay at zero here.
INSERT_PROFILE_EVENTS = (
    "CASBlobPut",
    "CASBlobUploadFanoutBatches",
    "CASBlobUploadFanoutTasks",
    "CASManifestPut",
    "CASMetaPut",
    "CASMetaCreateClean",
    "CASRefBatchedMutations",
    "CASRefBatchFlushes",
    "CASConditionalWriteAttempts",
    "CASConditionalWriteCommitted",
)


def _int_map(output):
    """Parse ``name\\tvalue`` rows into ``{name: int}``."""
    out = {}
    for line in output.splitlines():
        if "\t" not in line:
            continue
        name, value = line.split("\t", 1)
        try:
            out[name] = int(value)
        except ValueError:
            pass
    return out


def _cas_name(name):
    """Reject anything that is not a bare CAS identifier before it goes into SQL."""
    if not _CAS_NAME.fullmatch(name):
        raise ValueError(f"not a CAS metric name: {name!r}")
    return name


def _event_value(node, server_event):
    result = node.query(
        f"SELECT value FROM system.events WHERE event = '{_cas_name(server_event)}' "
        "SETTINGS system_events_show_zero_values = 1"
    )
    value = result.output.strip()
    assert value.lstrip("-").isdigit(), error(
        f"{server_event} is not in system.events: {result.output}"
    )
    return int(value)


def _request_cells(node):
    return compat.parse_request_cells(node.query(compat.REQUEST_CELLS_QUERY).output)


def _request_cells_value(node, cells):
    return compat.request_cells_sum(_request_cells(node), cells)


def cas_event(node, name):
    """Return one CAS counter, including zero, by its name on old servers.

    ``compat.NAMES`` gives the event or the ``cas_requests_total`` cells that
    hold it on ``node``. Fails, naming the counter, when ``node`` has neither.
    """
    _cas_name(name)
    shape = server_shape(node)
    found = compat.lookup(shape, EVENT, name)
    if isinstance(found, compat.RequestCells):
        return _request_cells_value(node, found)
    return _event_value(node, compat.server_name(shape, EVENT, name))


def cas_event_if_counted(node, name):
    """Return ``cas_event`` for ``name``, or None when ``node`` has no counter for it."""
    found = compat.lookup(server_shape(node), EVENT, name)
    if found is None or isinstance(found, (compat.FromGcRunColumn, compat.FromGcRunStatus)):
        return None
    return cas_event(node, name)


def _source(shape, name):
    """``name`` and, when it differs, where ``shape`` servers count it and how."""
    found = compat.lookup(shape, EVENT, name)
    if found == name:
        return name
    item = compat.NAMES_BY_KEY[(EVENT, name)]
    how = f"; {item.reason}" if item.reason else ""
    return f"{name} ({compat.describe_source(found)} on {shape} servers{how})"


def _described(node, name):
    return _source(server_shape(node), name)


def cas_event_grew(node, name, before):
    """Assert ``name`` is strictly larger than the saved baseline."""
    after = cas_event(node, name)
    assert after > before, error(
        f"{_described(node, name)}: before={before} after={after}"
    )
    return after


def cas_event_unchanged(node, name, before):
    """Assert ``name`` is still at the saved baseline."""
    after = cas_event(node, name)
    assert after == before, error(
        f"{_described(node, name)}: before={before} after={after}"
    )
    return after


def check_event_grew(node, name, before, gc_reports=()):
    """Assert that the counter ``name`` grew since ``before`` and return its value.

    When ``node`` reports the value in a column of the ``SYSTEM CAS GC RUN`` rows
    instead, sums that column over ``gc_reports`` (from ``collect_garbage``); when
    the value is a number of rows by status, counts those rows. When ``node`` has
    no source for it, skips the current step with the reason.
    """
    shape = server_shape(node)
    found = compat.lookup(shape, EVENT, name)
    if found is None:
        skip(reason=compat.absence_reason(shape, EVENT, name))
    if isinstance(found, compat.FromGcRunStatus):
        assert gc_reports, error(
            f"{name} is read from SYSTEM CAS GC RUN rows on {shape} servers; pass gc_reports"
        )
        statuses = [report["row"]["status"] for report in gc_reports]
        total = sum(1 for status in statuses if status in found.statuses)
        assert total > 0, error(f"{name}: no GC report has status {found.statuses}: {statuses}")
        return total
    if isinstance(found, compat.FromGcRunColumn):
        assert gc_reports, error(
            f"{name} is read from SYSTEM CAS GC RUN rows on {shape} servers; pass gc_reports"
        )
        total = sum(
            int(compat.row_value(report["row"], shape, GC_RUN_COLUMN, found.column))
            for report in gc_reports
        )
        column = compat.server_name(shape, GC_RUN_COLUMN, found.column)
        assert total > 0, error(
            f"{name}: {column} is 0 in every GC report: {[r['row'] for r in gc_reports]}"
        )
        return total
    return cas_event_grew(node, name, before)


def cas_gauge(node, name):
    """Return one CurrentMetrics gauge from ``system.metrics``."""
    name = _cas_name(name)
    result = node.query(f"SELECT value FROM system.metrics WHERE metric = '{name}'")
    value = result.output.strip()
    assert value.lstrip("-").isdigit(), error(
        f"{name} is not in system.metrics: {result.output}"
    )
    return int(value)


class CasEvents(dict):
    """``CAS*`` ProfileEvents of one server, with the ``compat`` shape of that server."""

    def __init__(self, values, shape):
        super().__init__(values)
        self.shape = shape


def cas_server_events(node):
    """All ``CAS*`` ProfileEvents on ``node`` under the server's own names, including zeros.

    ``system.events`` omits a counter that has never incremented unless
    ``system_events_show_zero_values = 1``. Without that, "not in the binary"
    and "still zero" look the same.
    """
    result = node.query(
        "SELECT event, value FROM system.events "
        "WHERE event LIKE 'CAS%' "
        "FORMAT TabSeparated "
        "SETTINGS system_events_show_zero_values = 1"
    )
    return _int_map(result.output)


def cas_events_snapshot(node):
    """``cas_server_events`` plus the ``compat.NAMES`` counters under their old names."""
    shape = server_shape(node)
    events = cas_server_events(node)
    cells = _request_cells(node) if shape == compat.NEW else {}
    snapshot = CasEvents(events, shape)
    snapshot.update(compat.suite_event_values(shape, events, cells))
    # A delta has no row for an unchanged counter, so check here that the
    # counters the delta helpers read exist.
    for name in (BLOB_PUT,) + _AVOIDED_OR_DEDUPED:
        if compat.lookup(shape, EVENT, name) is None:
            continue
        assert name in snapshot, error(
            f"{_source(shape, name)} is not counted on this server: {sorted(snapshot)}"
        )
    return snapshot


def cas_current_metrics(node):
    """All ``CAS*`` CurrentMetrics gauges on ``node``."""
    result = node.query(
        "SELECT metric, value FROM system.metrics "
        "WHERE metric LIKE 'CAS%' FORMAT TabSeparated"
    )
    return _int_map(result.output)


def cas_metrics(node):
    """All CAS ProfileEvents and CurrentMetrics on ``node``.

    Returns ``(events, gauges)`` under the server's own names. Events are
    cumulative counters; gauges are the live cache / thread-pool sizes from
    ``system.metrics``.
    """
    return cas_server_events(node), cas_current_metrics(node)


_AVOIDED_OR_DEDUPED = ("CASBlobPutDeduplicated", "CASBlobBodyPutAvoided")


def cas_events_delta(before, after):
    """Positive deltas of CAS counters between two ``cas_events_snapshot`` results."""
    assert before.shape == after.shape, error(
        f"snapshots of two server shapes: {before.shape} and {after.shape}"
    )
    delta = CasEvents({}, after.shape)
    for name, value in after.items():
        change = value - before.get(name, 0)
        if change > 0:
            delta[name] = change
    return delta


def _shape_of(delta):
    assert isinstance(delta, CasEvents), error(
        "pass a delta of cas_events_snapshot results, which carry the server shape"
    )
    return delta.shape


def blob_body_puts(delta):
    """Large blob body uploads in a CAS events delta."""
    _shape_of(delta)
    return int(delta.get(BLOB_PUT, 0))


def blob_puts_avoided_or_deduped(delta):
    """Dedup / body-put-avoided signal that a fetch reused existing blobs; None
    when the server does not count one of them."""
    shape = _shape_of(delta)
    if any(compat.lookup(shape, EVENT, name) is None for name in _AVOIDED_OR_DEDUPED):
        return None
    return sum(int(delta.get(name, 0)) for name in _AVOIDED_OR_DEDUPED)


@TestStep(Then)
@Name("assert the writer uploaded blob bodies")
def assert_blob_bodies_were_uploaded(self, delta):
    """Assert a writer's delta shows real blob uploads.

    This is the control for the relink proof: if the build never reports
    ``CASBlobPut`` then a flat counter on the reader proves nothing, so the
    absence of uploads on the writer is a harness failure, not a pass.
    """
    puts = blob_body_puts(delta)
    uploads = _source(delta.shape, BLOB_PUT)
    note(f"writer {uploads}={puts}")
    assert puts > 0, error(
        f"expected blob bodies to be published but {uploads}={puts}. Either the "
        f"payload was too small to create blob bodies or this build does not "
        f"report {uploads}, in which case counter-based proofs are not "
        f"meaningful here. Observed CAS counters: {sorted(delta)}"
    )
    return puts


@TestStep(Then)
@Name("assert the reader did not re-upload blob bodies")
def assert_no_blob_reupload_on_fetch(self, delta, writer_puts, tolerance=0.25):
    """Assert a reader's delta looks like relink/dedup rather than re-upload.

    The bound is relative to what the writer actually uploaded: a byte fetch
    that re-published the same content would approach ``writer_puts``.
    """
    puts = blob_body_puts(delta)
    uploads = _source(delta.shape, BLOB_PUT)
    avoided = blob_puts_avoided_or_deduped(delta)
    limit = max(1, int(writer_puts * tolerance))
    note(f"reader {uploads}={puts} (limit {limit}), avoided/deduped={avoided}")
    assert puts <= limit, error(
        f"reader re-uploaded blob bodies during fetch: {uploads}={puts} "
        f"against a writer that uploaded {writer_puts}; fetch should relink "
        f"shared content instead of copying it. Reader delta: {delta}"
    )
