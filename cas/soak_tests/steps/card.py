"""Live helpers for scenario cards. No imports from cas.soak.

Background threads (mid-write GC, RSS sampler) MUST use HTTP, not TestFlows node.query.
"""

import os
import subprocess
import threading
import time
from pathlib import Path

from testflows.core import *
from testflows.asserts import error

from cas.soak_tests.oracle.events import cluster_events_delta
from cas.soak_tests.oracle.pool import POOL_PREFIXES, parse_pool_find
from cas.soak_tests.oracle.verdict import FAIL, Verdict
from cas.soak_tests.steps.checkpoint import (
    assert_pool_is_clean,
    cas_fsck,
    cas_gc_dryrun,
    gc_until_stable,
    quiesce,
)
from cas.soak_tests.steps.http import (
    QueryError,
    http_nodes_from_context,
    retry_on_aborted,
    retry_on_transport,
)
from cas.soak_tests.steps.observe import cluster_shape, gc_log_all, server_shape
from cas.tests.steps import compat

CLUSTER = "replicated_cluster"
# The server config sets these to 0 as well. The query settings cover a drop
# that runs before that config is the one loaded, including ON CLUSTER.
_DROP_LIMITS = "SETTINGS max_table_size_to_drop = 0, max_partition_size_to_drop = 0"
GC_SQL = "SYSTEM CAS GC RUN ca"
EVENTS_SQL = (
    "SELECT event, value FROM system.events "
    "WHERE event LIKE 'CAS%' OR event LIKE 'DiskS3%' OR event LIKE 'S3%' "
    "FORMAT TabSeparated"
)
RSS_SQL = (
    "SELECT value FROM system.asynchronous_metrics "
    "WHERE metric='MemoryResident' FORMAT TabSeparated"
)
RUSTFS_CONTAINER = os.environ.get(
    "CA_SOAK_TESTS_RUSTFS_CONTAINER", "cas_soak_tests_rustfs"
)
POOL_DIR = os.environ.get("CA_SOAK_TESTS_POOL_DIR", "/data/warehouse/soak_pool")


def run_cas_fsck(**kwargs):
    return cas_fsck(**kwargs)


def drive_gc_until_stable(**kwargs):
    return gc_until_stable(**kwargs)


def run_cas_gc_dryrun(**kwargs):
    return cas_gc_dryrun(**kwargs)


class ClusterView:
    """HTTP-backed replica list with the original soak.cluster shape (nodes/node1/node2)."""

    def __init__(self, http_nodes):
        self.node1 = http_nodes[0]
        self.node2 = http_nodes[1] if len(http_nodes) > 1 else http_nodes[0]
        self._nodes = list(http_nodes)

    def nodes(self):
        return list(self._nodes)


def cluster_from_context(context=None):
    context = context or current().context
    return ClusterView(http_nodes_from_context(context.nodes))


def create_ca_table(
    node,
    name,
    *,
    columns="id UInt64, payload String",
    order_by="id",
    partition_by=None,
    extra_settings=None,
    client_settings=None,
    wide=True,
    ttl=None,
    replica_path=None,
):
    settings = {
        "storage_policy": "'ca'",
        "search_orphaned_parts_disks": "'local'",
    }
    if wide:
        settings["min_bytes_for_wide_part"] = "0"
        settings["min_rows_for_wide_part"] = "0"
    if extra_settings:
        settings.update(extra_settings)
    setting_sql = ", ".join(f"{k}={v}" for k, v in settings.items())
    zk = replica_path or f"/clickhouse/tables/{{shard}}/{name}"
    create = (
        f"CREATE TABLE {name} ON CLUSTER {CLUSTER} ({columns}) "
        f"ENGINE = ReplicatedMergeTree('{zk}', '{{replica}}')"
    )
    if partition_by:
        create += f" PARTITION BY {partition_by}"
    create += f" ORDER BY ({order_by})"
    if ttl:
        create += f" TTL {ttl}"
    create += f" SETTINGS {setting_sql}"
    node.command(drop_table_sql(name, on_cluster=True), timeout=600)
    node.command(create, timeout=120, settings=client_settings)


def drop_table_sql(name, *, on_cluster=False, sync=True, if_exists=True):
    """DROP that is allowed to remove a table larger than the 50 GB default."""
    exists = "IF EXISTS " if if_exists else ""
    cluster = f" ON CLUSTER {CLUSTER}" if on_cluster else ""
    sync_sql = " SYNC" if sync else ""
    return f"DROP TABLE {exists}{name}{cluster}{sync_sql} {_DROP_LIMITS}"


def drop_table_both(cluster, name, timeout=600):
    """Drop `name` on the cluster. Retries a cut-off HTTP response, then tries the next node."""
    sql = drop_table_sql(name, on_cluster=True)
    last = None
    for node in cluster.nodes():
        try:
            retry_on_transport(
                lambda node=node: node.command(sql, timeout=timeout),
                attempts=4,
            )
            return
        except Exception as e:
            last = e
    if last is not None:
        raise last


def drop_tables_like(cluster, like, timeout=120):
    try:
        txt = cluster.node1.query(
            "SELECT name FROM system.tables WHERE database=currentDatabase() "
            f"AND name LIKE '{like}' FORMAT TabSeparated"
        )
    except Exception:
        return
    errors = []
    for name in (txt or "").splitlines():
        if name.strip():
            try:
                drop_table_both(cluster, name.strip(), timeout=timeout)
            except Exception as e:
                errors.append(e)
    if errors:
        raise errors[0]


def insert_random(
    node,
    table,
    *,
    rows,
    payload_bytes,
    op_id=0,
    extra_cols_select="",
    timeout=1200.0,
    settings=None,
):
    extra = f", {extra_cols_select}" if extra_cols_select else ""
    sql = (
        f"INSERT INTO {table} "
        f"SELECT {op_id} + number AS id, randomString({payload_bytes}) AS payload{extra} "
        f"FROM numbers({rows})"
    )
    s = {"max_insert_threads": 1}
    if settings:
        s.update(settings)

    def one():
        node.command(sql, timeout=timeout, settings=s)

    retry_on_transport(lambda: retry_on_aborted(one), attempts=5, retry_timeouts=False)


def insert_values(node, table, values_sql, *, timeout=600.0, settings=None):
    """INSERT ... VALUES / INSERT ... SELECT with caller-provided body, retry-wrapped."""
    sql = f"INSERT INTO {table} {values_sql}"

    def one():
        node.command(sql, timeout=timeout, settings=settings)

    retry_on_transport(lambda: retry_on_aborted(one), attempts=5, retry_timeouts=False)


def pool_shape(timeout_s=120.0):
    """Object count + bytes by prefix via `find` inside the RustFS container.

    Timeout/failure yields `_ok=False` with no `_total` — never fake zeros that a card
    could mistake for an empty pool.
    """
    empty = {p: {"objects": 0, "bytes": 0} for p in POOL_PREFIXES}
    empty["other"] = {"objects": 0, "bytes": 0}
    empty["_ok"] = False
    cmd = (
        f"cd {POOL_DIR} 2>/dev/null && find . -type f 2>/dev/null | "
        "xargs -r stat -c '%s\\t%n' 2>/dev/null"
    )
    try:
        proc = subprocess.run(
            [
                "docker",
                "exec",
                RUSTFS_CONTAINER,
                "timeout",
                str(int(timeout_s)),
                "sh",
                "-c",
                cmd,
            ],
            capture_output=True,
            text=True,
            timeout=timeout_s + 10,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        return empty
    if proc.returncode != 0 and not proc.stdout:
        return empty
    return parse_pool_find(proc.stdout)


def count_root_dirs(timeout_s=60.0):
    """First-level dirs under soak_pool/roots — proxy for GC namespace fanout."""
    cmd = f"find {POOL_DIR}/roots -maxdepth 1 -type d 2>/dev/null | wc -l"
    try:
        proc = subprocess.run(
            ["docker", "exec", RUSTFS_CONTAINER, "sh", "-c", cmd],
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
    except Exception:
        return None
    try:
        return max(0, int(proc.stdout.strip().splitlines()[-1]) - 1)
    except (ValueError, IndexError):
        return None


def blob_body_puts(delta):
    return int(delta.get("CASBlobPut", 0) or 0)


def counter_values_sum(cluster, deltas, name):
    """``counter_values`` of ``name`` summed over the windows ``deltas``: an int when
    every window was read, else the first "not read" text with the summed lower bound."""
    parts = [counter_values(cluster, delta, (name,)) for delta in deltas]
    read = [part[name] for part in parts if isinstance(part[name], int)]
    if len(read) == len(parts):
        return {name: sum(read)}
    missing = next(part[name] for part in parts if not isinstance(part[name], int))
    return {name: missing, compat.at_least_key(name): sum(compat.floor_of(part, name) for part in parts)}


REUSE_TERMS = ("CASBlobBodyPutAvoided", "CASBlobPutDeduplicated")


def blob_reuse(cluster, delta, terms=REUSE_TERMS):
    """``(reused, values)``: whether a write reused stored blob bodies, by ``terms``.

    ``reused`` is True when a term grew on the nodes that answered, False when every term,
    or its upper bound (``compat.UPPER_BOUNDS``), was read as 0, and None otherwise.
    """
    values = counter_values(cluster, delta, terms)
    if any(compat.lower_bound(delta, term) > 0 for term in terms):
        return True, values
    counted = [
        values[term] if isinstance(values[term], int) else values.get(compat.UPPER_BOUNDS.get(term))
        for term in terms
    ]
    return (False if all(v == 0 for v in counted) else None), values


def idle_round(values):
    """True when ``CASGCDelete`` and ``CASRootGet`` in ``values`` are zero. New
    servers do not count ``CASGCDelete``; there its upper bound must be zero."""
    deletes = values["CASGCDelete"]
    if not isinstance(deletes, int):
        deletes = values.get(compat.GC_DELETES_AT_MOST)
    return deletes == 0 and values["CASRootGet"] == 0


def decided(name, expected, observed, ok, note=""):
    """``Verdict.check`` of ``ok``, or ``Verdict.inconclusive`` when ``ok`` is None
    (a counter that was not read could decide it)."""
    if ok is None:
        return Verdict.inconclusive(name, expected, f"{observed}")
    return Verdict.check(name, expected, observed, ok, note)


def counter_at_most(values, name, limit):
    """``(ok, shown)`` for "``name`` in ``counter_values`` output stays at most ``limit``".

    ``ok`` is None when a counter that was not read could decide it; ``shown`` names
    the lower bound then.
    """
    value = values[name]
    floor = compat.floor_of(values, name)
    shown = value if isinstance(value, int) else f"at least {floor} ({value})"
    return compat.within_limit(value, floor, limit), shown


def counter_at_least(values, name, minimum):
    """``(ok, shown)`` for "``name`` in ``counter_values`` output reaches ``minimum``",
    as ``counter_at_most``."""
    value = values[name]
    floor = compat.floor_of(values, name)
    shown = value if isinstance(value, int) else f"at least {floor} ({value})"
    return compat.reaches(value, floor, minimum), shown


def root_gets_grew(first, last, grew):
    """Whether ``CASRootGet`` grew from GC batch ``first`` to ``last`` by ``grew(a, b)``;
    None when a batch with a node down cannot tell (``compat.grew_from``)."""
    return compat.grew_from(
        first.get("CASRootGet"),
        last.get("CASRootGet"),
        compat.floor_of(last, "CASRootGet"),
        grew,
        first_floor=compat.floor_of(first, "CASRootGet"),
    )


def measure_idle_gc_batch(cluster, after_iter, log_fn=print):
    """Drive GC until an idle round (``idle_round``); return fanout counters."""
    last = {}
    for attempt in range(20):
        before = cluster_events_snapshot(cluster)
        t0 = time.monotonic()
        gc_drive_round(cluster, log_fn=log_fn)
        wall = time.monotonic() - t0
        after = cluster_events_snapshot(cluster)
        delta = cluster_events_delta(before, after).get("_total", {})
        last = {
            "after_iter": after_iter,
            "gc_wall_s": round(wall, 3),
            "drain_rounds": attempt + 1,
            **counter_values(
                cluster, delta, ("CASRootList", "CASRootGet", "CASGCGet", "CASGCDelete")
            ),
            "root_dirs": count_root_dirs(),
        }
        if idle_round(last):
            break
    return last


def manifests_shape(timeout_s=120.0):
    shape = pool_shape(timeout_s=timeout_s)
    if not shape.get("_ok"):
        return {"_ok": False}
    return {
        "_ok": True,
        "_manifests": shape.get("_manifests"),
        "refs": shape.get("refs"),
        "_total": shape.get("_total"),
    }


def gc_drive_round(cluster, timeout=120.0, log_fn=print, node_index=0):
    node = cluster.nodes()[node_index]
    try:
        gc_round(node, timeout=timeout)
        return 1
    except QueryError as e:
        if getattr(e, "is_aborted", False):
            log_fn(f"GC round on {node.container} raced background tick (ABORTED) — benign")
            return 0
        raise


def table_checksum_query(table):
    return (
        f"SELECT count(), sum(sipHash64(*)) FROM {table} FORMAT TabSeparated"
    )


def replicas_agree(cluster, query):
    vals = {}
    for node in cluster.nodes():
        try:
            vals[node.container] = node.query(query).strip()
        except Exception as e:
            vals[node.container] = f"ERROR: {e}"
    distinct = set(vals.values())
    return (
        len(distinct) == 1 and not any(v.startswith("ERROR") for v in vals.values())
    ), vals


_DIVERGENCE_SECTIONS = (
    ("rows per part", "SELECT _part, count() AS rows, sum(cityHash64(*)) AS hash FROM {t} GROUP BY _part ORDER BY _part"),
    (
        "parts",
        "SELECT name, active, rows, level, disk_name, modification_time, remove_time, partition_id, min_block_number, "
        "max_block_number, part_type FROM system.parts WHERE database = currentDatabase() AND table = '{t}' "
        "ORDER BY partition_id, min_block_number, max_block_number, level, name",
    ),
    (
        "mutations",
        "SELECT mutation_id, command, create_time, parts_to_do, is_done, latest_fail_reason "
        "FROM system.mutations WHERE database = currentDatabase() AND table = '{t}' ORDER BY mutation_id",
    ),
    (
        "replication queue",
        "SELECT position, node_name, type, create_time, new_part_name, source_replica, num_tries, last_exception, "
        "num_postponed, postpone_reason FROM system.replication_queue "
        "WHERE database = currentDatabase() AND table = '{t}' ORDER BY position",
    ),
    (
        "replica state",
        "SELECT is_readonly, is_session_expired, queue_size, inserts_in_queue, merges_in_queue, part_mutations_in_queue, "
        "absolute_delay, log_pointer, log_max_index, last_queue_update_exception, zookeeper_exception "
        "FROM system.replicas WHERE database = currentDatabase() AND table = '{t}'",
    ),
    (
        "part log",
        "SELECT event_time, event_type, part_name, rows, error, exception, merged_from FROM system.part_log "
        "WHERE database = currentDatabase() AND table = '{t}' ORDER BY event_time_microseconds",
    ),
)
_DIVERGENCE_MAX_LINES = 400


def _table_of(query):
    import re

    m = re.search(r"\bFROM\s+(?:\w+\.)?(\w+)", query, re.IGNORECASE)
    return m.group(1) if m else None


def dump_divergence(result, cluster, query, name, table=None):
    """Record each replica's view of the table when replicas disagree, so it can be diagnosed later.

    Parts, mutations, queue, replica state and part log from every node, into
    ``result.observations["divergence_dump"]`` and the run log. Never raises.
    """
    table = table or _table_of(query)
    if not table:
        return
    dump = {}
    for node in cluster.nodes():
        per_node = {}
        try:
            node.query("SYSTEM FLUSH LOGS", timeout=60)
        except Exception:
            pass
        for label, sql in _DIVERGENCE_SECTIONS:
            try:
                out = node.query(sql.format(t=table) + " FORMAT TSVWithNames", timeout=60).strip()
            except Exception as e:
                out = f"ERROR: {type(e).__name__}: {str(e)[:200]}"
            lines = out.splitlines()
            if len(lines) > _DIVERGENCE_MAX_LINES:
                lines = lines[:1] + lines[-_DIVERGENCE_MAX_LINES:] + [f"(truncated to the last {_DIVERGENCE_MAX_LINES} rows)"]
            per_node[label] = "\n".join(lines)
        dump[node.container] = per_node
    result.observations.setdefault("divergence_dump", {})[name] = dump
    for container, per_node in dump.items():
        for label, text in per_node.items():
            note(f"DIVERGENCE {name} [{container}] {label}:\n{text}")


def assert_replicas_agree(
    result, cluster, query, name="replica agreement", attempts=5, poll_s=2.0, sleep_fn=time.sleep, table=None
):
    agree, vals = replicas_agree(cluster, query)
    for _ in range(max(0, attempts - 1)):
        if agree:
            break
        sleep_fn(poll_s)
        agree, vals = replicas_agree(cluster, query)
    result.observations.setdefault("replica_values", {})[name] = vals
    if not agree and not any(str(v).startswith("ERROR") for v in vals.values()):
        try:
            dump_divergence(result, cluster, query, name, table)
        except Exception as e:
            note(f"divergence dump failed: {e}")
    if not agree and any(str(v).startswith("ERROR") for v in vals.values()):
        result.add(
            Verdict.inconclusive(
                name,
                "all replicas equal",
                f"replica query error after {attempts} samples: {vals}",
            )
        )
        return False
    result.add(
        Verdict.check(
            name,
            "all replicas equal",
            vals,
            agree,
            ""
            if agree
            else (
                f"divergence persisted through {attempts} samples over "
                f"~{poll_s * max(0, attempts - 1):.0f}s: {vals}"
            ),
        )
    )
    return agree


def events_snapshot(node) -> dict:
    """Counters of ``node`` by name. On new servers the old CAS names are added from
    their successors, so a delta of two snapshots reads them by the old name.

    A node that does not answer, the shape probe included, gives
    ``compat.UnmeasuredCounters``, which raises when a counter is read. A shape the
    suite does not know still raises ``AssertionError``. When only the request
    cells of a new server are not read, the other counters still are
    (``compat.request_cells_unread``).
    """
    try:
        shape = server_shape(node)
        txt = node.query(EVENTS_SQL)
    except AssertionError:
        raise
    except Exception as e:
        return compat.UnmeasuredCounters(f"{node.container}: {e}")
    cells, cells_error = "", ""
    if shape == compat.NEW:
        try:
            cells = node.query(compat.REQUEST_CELLS_QUERY)
        except Exception as e:
            cells_error = f"{node.container}: {e}"
    out = {}
    for line in txt.splitlines():
        if "\t" in line:
            k, v = line.split("\t", 1)
            try:
                out[k] = int(v)
            except ValueError:
                pass
    out.update(compat.suite_event_values(shape, out, compat.parse_request_cells(cells)))
    return compat.request_cells_unread(cells_error, out) if cells_error else out


def removed_event_reason(cluster, name):
    """Why the servers of ``cluster`` have no counter for ``name``; empty when they have one."""
    return compat.absence_reason(cluster_shape(cluster), compat.EVENT, name)


def per_query_value(cluster, profile_events, name):
    """``name`` in a query's ``ProfileEvents``, or "not counted per query: ..." when the
    servers do not count it per query."""
    reason = per_query_absence_reason(cluster, (name,))
    return f"not counted per query: {reason}" if reason else profile_events.get(name, 0)


def per_query_absence_reason(cluster, names):
    """Why the query ``ProfileEvents`` of ``cluster`` lack some of ``names``; empty when they have all.

    New servers count backend requests only in the server-wide ``cas_requests_total``.
    """
    shape = cluster_shape(cluster)
    missing = [n for n in names if not isinstance(compat.lookup(shape, compat.EVENT, n), str)]
    if not missing:
        return ""
    return (
        f"{', '.join(missing)} not counted per query on {shape} servers: "
        "cas_requests_total is server-wide"
    )


def counter_values(cluster, delta, names):
    """``{name: delta value}`` for observations; a counter the servers do not have
    maps to a "not counted" text, and every counter of a window with a node that
    did not answer to a "not read" text, instead of a zero; there
    ``compat.at_least_key`` keeps what the other nodes measured (read it with
    ``compat.floor_of``)."""
    out = {}
    for name in names:
        value = compat.read_value(delta, name)
        if value is None:
            out[name] = str(delta)
            out[compat.at_least_key(name)] = compat.lower_bound(delta, name)
            continue
        reason = removed_event_reason(cluster, name)
        out[name] = f"not counted: {reason}" if reason else value
        bound = compat.read_value(delta, compat.UPPER_BOUNDS[name]) if reason and name in compat.UPPER_BOUNDS else None
        if bound is not None:
            out[compat.UPPER_BOUNDS[name]] = bound
    return out


def skip_if_removed(result, cluster, name, check_name):
    """Record ``check_name`` as skipped when the servers have no counter for ``name``.

    A delta reads such a counter as zero, so a check of it would pass vacuously.
    Returns True when the check is skipped.
    """
    reason = removed_event_reason(cluster, name)
    if reason:
        result.add(Verdict.skipped(check_name, reason))
    return bool(reason)


def cluster_events_snapshot(cluster) -> dict:
    return {n.container: events_snapshot(n) for n in cluster.nodes()}


def counters_window(cluster):
    """Snapshot now; the returned ``finish(restarted=False)`` gives the per-node delta
    (``compat.cluster_counters_delta``)."""
    before = cluster_events_snapshot(cluster)

    def finish(restarted=False):
        after = cluster_events_snapshot(cluster)
        return cluster_events_delta(before, after, restarted=restarted)

    return finish


def server_memory(node):
    """MemoryResident and MemoryTracking in bytes. A probe gap is None, not 0."""

    def _q(sql):
        try:
            v = node.scalar(sql)
            return int(v) if v not in (None, "") else None
        except Exception:
            return None

    return {
        "mem_resident": _q(
            "SELECT value FROM system.asynchronous_metrics WHERE metric='MemoryResident'"
        ),
        "mem_tracking": _q(
            "SELECT toUInt64(value) FROM system.metrics WHERE metric='MemoryTracking'"
        ),
    }


def cluster_memory(cluster):
    return {n.container: server_memory(n) for n in cluster.nodes()}


def server_rss(node):
    try:
        v = node.scalar(RSS_SQL)
        return int(v) if v not in (None, "") else None
    except Exception:
        return None


def cluster_rss_peak(cluster):
    vals = [server_rss(n) for n in cluster.nodes()]
    present = [v for v in vals if v]
    return max(present) if present else None


class RssSampler(threading.Thread):
    """Poll MemoryResident over HTTP. Safe from a background thread."""

    def __init__(self, cluster, interval_s=2.0):
        super().__init__(daemon=True, name="rss-sampler")
        self.cluster = cluster
        self.interval_s = interval_s
        self.stop_event = threading.Event()
        self.peak_mem_resident = {}
        self.error = None

    def run(self):
        try:
            while not self.stop_event.is_set():
                self._sample()
                self.stop_event.wait(self.interval_s)
            self._sample()
        except Exception as e:
            self.error = e

    def _sample(self):
        for node in self.cluster.nodes():
            rss = server_rss(node)
            if rss is None:
                continue
            self.peak_mem_resident[node.container] = max(
                self.peak_mem_resident.get(node.container, 0), rss
            )

    def start_and_stop(self):
        self.start()
        return self

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *exc):
        self.stop()

    def stop(self):
        self.stop_event.set()
        self.join(timeout=10)


def record_peak_memory(result, sampler, *, budget_bytes=None, label="peak MemoryResident"):
    peaks = sampler.peak_mem_resident or {}
    peak = max(peaks.values()) if peaks else None
    if peak is None:
        result.add(Verdict.inconclusive(label, "bounded", "no memory samples collected"))
        return None
    result.observations["peak_mem_resident_by_node"] = peaks
    if budget_bytes is not None:
        ok = peak <= budget_bytes
        result.add(Verdict.check(label, f"<= {budget_bytes / 1e9:.2f} GB", f"{peak / 1e9:.2f} GB", ok))
    else:
        result.add(Verdict(label, "(recorded; no fixed budget)", f"{peak / 1e9:.2f} GB", "pass"))
    return peak


def gc_round(node, timeout=120.0):
    node.command(GC_SQL, timeout=timeout)


def log_fn(msg):
    note(msg)


def checkpoint_view(cluster, result, tables, **_ignored):
    """standard_end plus the dict shape the original cards read back."""
    fsck = standard_end(cluster=cluster, result=result, tables=tables)
    if not isinstance(fsck, dict):
        fsck = {}
    return {
        "fsck_final": fsck,
        "fsck_detail": fsck,
        "residual_unreachable": result.observations.get("gc_residual_unreachable"),
    }


def standard_end(*, cluster, result, tables, optimize=True, expect_exception=False, allow_gc_failed=False):
    """Quiesce, one explicit GC round, fsck dangling==0, dryrun subset."""
    del optimize, allow_gc_failed
    if expect_exception:
        note("end checkpoint: skipping quiesce (expect_exception card)")
    else:
        # A card that killed or restarted a node left its cached shell dead.
        from cas.soak_tests.steps.chaos import refresh_node_shells

        refresh_node_shells()
        for table in tables:
            note(f"end checkpoint: quiesce {table}")
            try:
                quiesce(table=table, materialize_ttl=False)
            except Exception as e:
                note(f"end checkpoint: quiesce {table} raised: {e}")
                result.add(
                    Verdict.check(
                        f"end checkpoint quiesce {table}",
                        "replication and mutations drained",
                        f"raised {type(e).__name__}: {str(e)[:200]}",
                        False,
                    )
                )
    try:
        gc_round(cluster.node1, timeout=120)
    except Exception as e:
        note(f"end checkpoint: explicit GC raised: {e}")
    _, residual = drive_gc_until_stable()
    result.observations["gc_residual_unreachable"] = residual
    fsck = run_cas_fsck(detail=False)
    dryrun = run_cas_gc_dryrun()
    if not isinstance(fsck, dict):
        fsck = {}
    stored = {k: v for k, v in fsck.items() if k not in ("stdout", "stderr")}
    result.observations["fsck_final"] = stored
    result.observations["gc_all"] = gc_log_all(
        cluster, result.observations.get("since_event_time")
    )
    dangling = fsck.get("dangling")
    if dangling is None:
        result.add(
            Verdict.inconclusive(
                "fsck dangling", "0", "fsck summary unavailable"
            )
        )
    else:
        result.add(Verdict.check("fsck dangling", "0", dangling, dangling == 0))
        if dangling == 0:
            assert_pool_is_clean(fsck, dryrun, detail=False)
    return fsck


def apply_card_result(result):
    """Map card status onto TestFlows: FAIL fails, inconclusive/pass/skipped are OK."""
    result.finalize()
    fsck = result.observations.get("fsck_final")
    if isinstance(fsck, dict) and isinstance(fsck.get("detail"), list):
        fsck = dict(fsck)
        fsck["detail"] = {"rows": len(fsck["detail"])}
        result.observations["fsck_final"] = fsck
    note(result.to_markdown())
    if result.status == FAIL:
        fail(f"{result.scenario} status=FAIL")
    return result


def attach_server_err_tails(result, cluster, lines=200):
    """Keep the tail of each node's server error log on a failed card.

    The bind-mounted log rotates during a long run. The tail is copied into the
    scenario observations before that happens.
    """
    root = Path(__file__).resolve().parents[1] / "_instances"
    tails = {}
    for node in cluster.nodes():
        path = root / node.container / "logs" / "clickhouse-server.err.log"
        try:
            text = path.read_text(errors="replace")
        except OSError as e:
            tails[node.container] = f"unavailable: {e}"
            continue
        kept = text.splitlines()[-lines:]
        tails[node.container] = "\n".join(kept)
    result.observations["server_err_log_tail"] = tails
