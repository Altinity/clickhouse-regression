import time

from testflows.core import *
from testflows.asserts import error

from cas.soak_tests.oracle.checker import (
    AGGREGATE_SQL,
    CheckpointFailure,
    compare_aggregates,
    dryrun_subset_applicable,
    dryrun_subset_check,
    gc_fixpoint_reached,
    is_genuine_hang,
    parse_aggregates,
    require_clean_stale_edge,
    wait_for_pool_consistent,
)
from cas.soak_tests.oracle.fsck import dryrun_partial, fsck_count, parse_dryrun, parse_fsck_stdout

FSCK_CONFIG = "/etc/clickhouse-server/fsck-only.xml"
FSCK_DISK = "ca_ro"
# Progress chatter and the summary line. Everything else is a detail row.
_FSCK_DETAIL_FILTER = "walking refs|listing blobs|listing manifests|reachable="
# The checkpoint log keeps this many detail rows. The dryrun subset check
# runs only when the server file has no more than this, so the sample is the
# whole listing.
DETAIL_SAMPLE_LINES = 40


def _last_int(text):
    for tok in reversed((text or "").split()):
        if tok.isdigit():
            return int(tok)
    return None


def refresh_cluster_shells(self):
    """Drop dead docker-exec bash sessions after a node kill/restart."""
    cluster = getattr(self.context, "cluster", None)
    if cluster is None:
        return
    for name in ("clickhouse1", "clickhouse2"):
        try:
            cluster.close_bash(name)
        except Exception:
            pass


def _node_command_retry(self, node, cmd, timeout):
    last = None
    for attempt in range(1, 4):
        try:
            return node.command(cmd, timeout=timeout, no_checks=True)
        except Exception as e:
            last = e
            note(
                f"{node.name} command {type(e).__name__} ({e}); "
                f"refresh shell retry {attempt}/3"
            )
            refresh_cluster_shells(self)
            time.sleep(2)
    raise last


def _nodes(self):
    return list(self.context.nodes)


def _table_filter(table):
    if "." in table:
        database, name = table.split(".", 1)
    else:
        database, name = "ca_soak", table
    return f"database='{database}' AND table='{name}'"


@TestStep(When)
def query_aggregates(self, table, node=None):
    if node is None:
        node = self.context.node
    sql = AGGREGATE_SQL.format(table=table)
    tsv = node.query(sql).output.strip()
    return parse_aggregates(tsv)


@TestStep(Then)
def replicas_match_model(self, table, model, now):
    expected = model.aggregates(now)
    n1 = query_aggregates(table=table, node=self.context.node)
    n2 = query_aggregates(table=table, node=self.context.node2)
    try:
        compare_aggregates(expected, n1, n2)
    except CheckpointFailure as e:
        assert False, error(str(e))
    return expected, n1, n2


def _backlog(self, table):
    where = _table_filter(table)
    total = 0
    for node in _nodes(self):
        total += int(
            node.query(
                f"SELECT count() FROM system.replication_queue WHERE {where} "
                "FORMAT TabSeparated"
            ).output.strip()
            or "0"
        )
        total += int(
            node.query(
                f"SELECT count() FROM system.mutations WHERE {where} AND NOT is_done "
                "FORMAT TabSeparated"
            ).output.strip()
            or "0"
        )
        total += int(
            node.query(
                f"SELECT count() FROM system.merges WHERE {where} FORMAT TabSeparated"
            ).output.strip()
            or "0"
        )
    return total


def _merge_activity(self, table):
    where = _table_filter(table)
    active = 0
    for node in _nodes(self):
        active += int(
            node.query(
                f"SELECT count() FROM system.merges WHERE {where} FORMAT TabSeparated"
            ).output.strip()
            or "0"
        )
    return active


def _errored_queue(self, table):
    where = _table_filter(table)
    total = 0
    for node in _nodes(self):
        total += int(
            node.query(
                f"SELECT count() FROM system.replication_queue "
                f"WHERE {where} AND last_exception != '' FORMAT TabSeparated"
            ).output.strip()
            or "0"
        )
    return total


def _node_rows(node, sql):
    """Run a diagnostic query; never raise, a dead replica must not hide the stall."""
    try:
        res = node.query(sql + " FORMAT TSVRaw", no_checks=True)
        out = (res.output or "").strip()
        if getattr(res, "exitcode", 0) not in (0, None) or "Exception:" in out:
            return [f"query failed: {out[:200]}"]
        return out.splitlines()
    except Exception as e:
        return [f"query failed: {type(e).__name__}: {str(e)[:160]}"]


def _parts_to_do(self, table):
    """Total parts still waiting on unfinished mutations, summed over replicas."""
    where = _table_filter(table)
    total = 0
    for node in _nodes(self):
        for line in _node_rows(
            node,
            f"SELECT sum(parts_to_do) FROM system.mutations WHERE {where} AND NOT is_done",
        ):
            try:
                total += int(line.strip() or 0)
            except ValueError:
                pass
    return total


def _stall_snapshot(self, table):
    """Per replica: why mutations are not finishing.

    ``_backlog`` counts a mutation as one item however many parts it still has to
    rewrite, so a slow drain and a stall both look like a flat backlog. The
    ``parts_to_do`` and ``latest_fail_reason`` columns tell them apart.
    """
    where = _table_filter(table)
    out = {}
    for node in _nodes(self):
        name = getattr(node, "name", str(node))
        out[name] = {
            "replica": _node_rows(
                node,
                "SELECT is_readonly, is_leader, is_session_expired, queue_size, "
                "inserts_in_queue, merges_in_queue, log_max_index, log_pointer, "
                f"absolute_delay, active_replicas, total_replicas FROM system.replicas WHERE {where}",
            ),
            "mutations": _node_rows(
                node,
                "SELECT mutation_id, create_time, command, parts_to_do, is_killed, "
                "latest_failed_part, latest_fail_time, latest_fail_reason, "
                "arrayStringConcat(arraySlice(parts_to_do_names, 1, 5), ',') "
                f"FROM system.mutations WHERE {where} AND NOT is_done ORDER BY create_time",
            ),
            "queue": _node_rows(
                node,
                "SELECT type, create_time, num_tries, num_postponed, postpone_reason, "
                "last_exception FROM system.replication_queue "
                f"WHERE {where} ORDER BY create_time LIMIT 10",
            ),
            "merges": _node_rows(
                node,
                f"SELECT count(), max(elapsed) FROM system.merges WHERE {where}",
            ),
            "parts": _node_rows(
                node,
                "SELECT countIf(active), countIf(NOT active) "
                f"FROM system.parts WHERE {where}",
            ),
        }
    return out


def _stall_summary(history, snapshot):
    """One line saying slow drain or stall, then the evidence."""
    ptd = [h[2] for h in history]
    first, last = (ptd[0], ptd[-1]) if ptd else (None, None)
    if first is None or last is None:
        verdict = "unknown (no parts_to_do samples)"
    elif last < first:
        verdict = f"SLOW DRAIN: parts_to_do {first} -> {last}"
    elif last == 0:
        verdict = "no parts_to_do but mutations not done (mutation not finalised)"
    else:
        verdict = f"STALL: parts_to_do flat at {last}"
    return verdict


def _report_stall(self, table, stage_label, history):
    snapshot = _stall_snapshot(self, table)
    verdict = _stall_summary(history, snapshot)
    note(f"STALL DIAGNOSTICS {stage_label}: {verdict}")
    trail = history[:: max(1, len(history) // 12)] + history[-1:]
    note(
        "STALL DIAGNOSTICS drain trail (seconds, backlog, parts_to_do): "
        + "; ".join(f"{t:.0f}s,{b},{p}" for t, b, p in trail)
    )
    for name, sections in snapshot.items():
        for section, rows in sections.items():
            for row in rows or ["(none)"]:
                note(f"STALL DIAGNOSTICS {name} {section}: {row}")
    return verdict


# A SIGKILLed replica leaves its in-flight insert's block-number lock behind: an
# ephemeral Keeper node that lives until the dead session expires. Mutations on
# that partition cannot finish until then, with no parts_to_do and nothing to
# retry. configs/clickhouse/config.d/zookeeper.xml sets session_timeout_ms to
# 600000, so the drain must be willing to wait that long plus a margin.
KEEPER_SESSION_TIMEOUT_S = 600.0
LOCK_RELEASE_WAIT_S = KEEPER_SESSION_TIMEOUT_S + 90.0


def _drain(self, table, stage_label, timeout_s, no_progress_grace_s, absolute_cap_s):
    deadline = time.time() + timeout_s
    absolute_deadline = time.time() + max(
        absolute_cap_s, timeout_s + LOCK_RELEASE_WAIT_S
    )
    lock_wait_deadline = time.time() + LOCK_RELEASE_WAIT_S
    last_backlog = None
    last_progress_t = time.time()
    started_t = time.time()
    history = []
    while True:
        b = _backlog(self, table)
        if b == 0:
            return
        now = time.time()
        parts_to_do = _parts_to_do(self, table)
        history.append((now - started_t, b, parts_to_do))
        # Only mutations left and no parts to fetch or merge: the likely cause is
        # a dead session's insert lock, so give it until the session expires.
        waiting_for_lock_release = parts_to_do == 0 and now < lock_wait_deadline
        backlog_flat = True
        if last_backlog is None or b < last_backlog:
            last_backlog = b
            last_progress_t = now
            backlog_flat = False
        hang, reason = is_genuine_hang(
            backlog_flat=backlog_flat,
            active_merges=_merge_activity(self, table),
            errored_queue=_errored_queue(self, table),
            grace_exceeded=(now - last_progress_t) > no_progress_grace_s
            and not waiting_for_lock_release,
            budget_exceeded=now > deadline and not waiting_for_lock_release,
            absolute_cap_exceeded=now > absolute_deadline,
        )
        if hang:
            verdict = _report_stall(self, table, stage_label, history)
            raise CheckpointFailure(
                f"quiescence {stage_label}: backlog={b} reason={reason} [{verdict}]"
            )
        time.sleep(1)


def _query_until_writable(self, node, sql, timeout_s):
    """Retry while a restarted replica is still read-only.

    ``SELECT`` succeeds in that state, so ``wait_for_healthy`` returns, and the
    next ``SYSTEM SYNC REPLICA`` would otherwise fail the checkpoint at once.
    A replica that stays read-only for the whole timeout is a real failure.
    """
    deadline = time.time() + timeout_s
    last = ""
    while True:
        result = node.query(sql, timeout=timeout_s, no_checks=True)
        output = result.output or ""
        if result.exitcode == 0 and "Exception:" not in output:
            return
        last = output
        readonly = "TABLE_IS_READ_ONLY" in output or "Table is in readonly mode" in output
        if not readonly or time.time() >= deadline:
            raise CheckpointFailure(
                f"{getattr(node, 'name', node)}: {sql} failed: {output[:400]}"
            )
        note(f"{getattr(node, 'name', node)} is read-only; retrying {sql}")
        time.sleep(2)


@TestStep(When)
def quiesce(
    self,
    table,
    timeout_s=300,
    no_progress_grace_s=120.0,
    absolute_cap_s=1800.0,
    materialize_ttl=True,
):
    """Drain replication/mutations/merges, OPTIMIZE FINAL, optional MATERIALIZE TTL, re-drain.

    Returns server ``toUnixTimestamp(now())`` after convergence.
    """
    for node in _nodes(self):
        _query_until_writable(self, node, f"SYSTEM SYNC REPLICA {table}", timeout_s)
    _drain(self, table, "initial drain", timeout_s, no_progress_grace_s, absolute_cap_s)
    for node in _nodes(self):
        _query_until_writable(self, node, f"OPTIMIZE TABLE {table} FINAL", timeout_s)
        if materialize_ttl:
            _query_until_writable(
                self, node, f"ALTER TABLE {table} MATERIALIZE TTL", timeout_s
            )
    _drain(
        self,
        table,
        "after OPTIMIZE/MATERIALIZE TTL" if materialize_ttl else "after OPTIMIZE",
        timeout_s,
        no_progress_grace_s,
        absolute_cap_s,
    )
    return int(
        self.context.node.query(
            "SELECT toUnixTimestamp(now()) FORMAT TabSeparated"
        ).output.strip()
    )


def cas_fsck(*, node=None, disk=FSCK_DISK, detail=True, timeout=600):
    """Plain fsck helper. Progress is redirected to a file so TestFlows does not log every object."""
    self = current()
    if node is None:
        node = self.context.node
    query = "cas-fsck --detail" if detail else "cas-fsck"
    remote = "/tmp/cas-fsck.out"
    r = _node_command_retry(
        self,
        node,
        f'clickhouse disks --config-file {FSCK_CONFIG} --disk {disk} --query "{query}" '
        f'> {remote} 2>&1; echo __FSCK_EXIT__:$?',
        timeout,
    )
    exit_code = r.exitcode
    for line in (r.output or "").splitlines():
        if line.startswith("__FSCK_EXIT__:"):
            try:
                exit_code = int(line.split(":", 1)[1])
            except ValueError:
                pass
    # The summary line is first. A --detail scan then prints one row per object, so
    # `tail` drops `reachable=...` and the checkpoint sees dangling=None on a clean pool.
    # Keep the summary, then a short sample of everything that is not progress chatter.
    # Color and cursor codes sit in front of `reachable=`, so a start-of-line
    # match misses the summary and the checkpoint sees dangling as missing.
    dumped = _node_command_retry(
        self,
        node,
        f"grep -a -E 'reachable=' {remote} | head -n 5; "
        f"grep -a -Ev '{_FSCK_DETAIL_FILTER}' {remote} | head -n {DETAIL_SAMPLE_LINES}",
        timeout,
    )
    output = dumped.output or ""
    result = parse_fsck_stdout(output, exit_code=exit_code, detail=detail)
    result["stderr"] = output
    if detail:
        counted = _node_command_retry(
            self,
            node,
            f"grep -a -Ev '{_FSCK_DETAIL_FILTER}' {remote} | wc -l",
            timeout,
        )
        detail_lines = _last_int(counted.output)
        result["detail_line_count"] = detail_lines
        # Unknown length is a sample too: the subset check treats a missing
        # key as already deleted, which a partial file cannot support.
        result["detail_truncated"] = (
            detail_lines is None or detail_lines > DETAIL_SAMPLE_LINES
        )
    if detail:
        stale = _node_command_retry(
            self,
            node,
            f"grep -a -F 'stale-edge' {remote} | head -n 80",
            timeout,
        )
        sample = (stale.output or "").strip()
        if sample:
            result["stale_edge_sample"] = sample
            note("stale-edge detail sample:\n" + sample[:4000])
    return result


@TestStep(When)
def run_cas_fsck(self, node=None, disk=FSCK_DISK, detail=True, timeout=600):
    return cas_fsck(node=node, disk=disk, detail=detail, timeout=timeout)


def cas_gc_dryrun(*, node=None, disk=FSCK_DISK, timeout=600):
    self = current()
    if node is None:
        node = self.context.node
    r = _node_command_retry(
        self,
        node,
        f'clickhouse disks --config-file {FSCK_CONFIG} --disk {disk} --query "cas-gc-dryrun"',
        timeout,
    )
    if r.exitcode != 0:
        result = dryrun_partial(f"cas-gc-dryrun exited with {r.exitcode}", r.output)
    else:
        result = parse_dryrun(r.output)
    result["exit_code"] = r.exitcode
    result["stdout"] = r.output
    return result


@TestStep(When)
def run_cas_gc_dryrun(self, node=None, disk=FSCK_DISK, timeout=600):
    return cas_gc_dryrun(node=node, disk=disk, timeout=timeout)


AMBIGUOUS_BAND_EPS = 10
AMBIGUOUS_BAND_MAX_ATTEMPTS = 6


def wait_for_healthy(http_nodes, table, *, timeout_s=600.0, settle_s=2.0):
    """Both replicas answer /ping and can read ``table``. Raises CheckpointFailure on timeout."""
    deadline = time.time() + timeout_s

    def tables_loaded(node):
        try:
            node.query(f"SELECT count() >= 0 FROM {table}", timeout=5.0)
            return True
        except Exception:
            return False

    while True:
        if all(n.ping() for n in http_nodes) and all(tables_loaded(n) for n in http_nodes):
            time.sleep(settle_s)
            if all(n.ping() for n in http_nodes) and all(
                tables_loaded(n) for n in http_nodes
            ):
                return
        if time.time() > deadline:
            states = {repr(n): (n.ping(), tables_loaded(n)) for n in http_nodes}
            raise CheckpointFailure(
                f"node(s) never returned healthy-with-tables-loaded within {timeout_s:.0f}s: {states}"
            )
        time.sleep(1.0)


def gc_until_stable(*, polls=6, interval_s=2.0):
    """Poll summary fsck until unreachable settles. Residual is tracked, not failed."""
    history = []
    last = None
    for i in range(polls):
        last = cas_fsck(detail=False)
        u = fsck_count(last, "unreachable")
        history.append(u)
        note(f"gc poll {i + 1}: unreachable={u}")
        if u is not None and (u == 0 or gc_fixpoint_reached(history, stable=2)):
            break
        time.sleep(interval_s)
    residual = history[-1] if history else None
    if residual:
        note(f"gc residual unreachable={residual} (B140 M-F debris; tracked, not failed)")
    return last, residual


@TestStep(When)
def drive_gc_until_stable(self, polls=6, interval_s=2.0):
    """Poll summary fsck until unreachable settles. Residual is tracked, not failed."""
    return gc_until_stable(polls=polls, interval_s=interval_s)


@TestStep(Then)
def green_checkpoint(self, driver, table, model, label="checkpoint", phase=1):
    """Checkpoint: drain, quiesce, model==replicas, prune TTL, GC poll, clean pool.

    Phase 2/3 wait for HTTP-healthy replicas and a coherent fsck cut before asserting.
    """
    note(f"{label}: drain")
    driver.drain()
    if phase >= 2:
        note(f"{label}: wait_for_healthy")
        try:
            wait_for_healthy(driver.http_nodes, table)
        except CheckpointFailure as e:
            assert False, error(str(e))
        refresh_cluster_shells(self)
        try:
            wait_for_pool_consistent(
                lambda: run_cas_fsck(detail=False),
                log_fn=note,
            )
        except CheckpointFailure as e:
            assert False, error(str(e))

    now = quiesce(table=table)

    ttl_band_ambiguous = False
    for band_attempt in range(AMBIGUOUS_BAND_MAX_ATTEMPTS):
        if not model.ambiguous_band_nonempty(now, eps=AMBIGUOUS_BAND_EPS):
            break
        wait_s = AMBIGUOUS_BAND_EPS + 1
        note(
            f"{label}: ambiguous TTL band at now={now}; waiting {wait_s}s "
            f"(attempt {band_attempt + 1}/{AMBIGUOUS_BAND_MAX_ATTEMPTS})"
        )
        time.sleep(wait_s)
        now = quiesce(table=table)
    else:
        if model.ambiguous_band_nonempty(now, eps=AMBIGUOUS_BAND_EPS):
            note(
                f"{label}: TTL band still nonempty after {AMBIGUOUS_BAND_MAX_ATTEMPTS} waits; "
                "degrading to count-range"
            )
            ttl_band_ambiguous = True

    if not ttl_band_ambiguous:
        replicas_match_model(table=table, model=model, now=now)
    else:
        count_low = model.aggregates(now + AMBIGUOUS_BAND_EPS)["count"]
        count_high = model.aggregates(now - AMBIGUOUS_BAND_EPS)["count"]
        n1 = query_aggregates(table=table, node=self.context.node)
        n2 = query_aggregates(table=table, node=self.context.node2)
        for name, na in (("node1", n1), ("node2", n2)):
            assert count_low <= na["count"] <= count_high, error(
                f"TTL-band {name} count {na['count']} outside [{count_low}, {count_high}]"
            )

    pruned = model.prune_expired(now)
    if pruned:
        note(f"{label}: prune_expired reclaimed {pruned} rows")

    _, residual = drive_gc_until_stable()
    note(f"{label}: gc residual unreachable={residual}")

    fsck = run_cas_fsck(detail=True)
    if phase >= 2 and fsck.get("dangling") not in (0, None):
        try:
            fsck = wait_for_pool_consistent(
                lambda: run_cas_fsck(detail=True),
                log_fn=note,
            )
        except CheckpointFailure as e:
            assert False, error(str(e))
    dryrun = run_cas_gc_dryrun()
    pool_is_clean(fsck_result=fsck, dryrun_result=dryrun, detail=True)
    return now


def assert_pool_is_clean(fsck_result, dryrun_result, *, detail=True):
    dangling = fsck_result.get("dangling", None)
    assert dangling == 0, error(f"fsck dangling={dangling} (INV-NO-LOSS)")
    try:
        require_clean_stale_edge(fsck_result, detail=detail)
        if detail:
            applicable, why = dryrun_subset_applicable(fsck_result)
            if applicable and dryrun_result.get("entries") is None:
                note(f"dryrun subset skipped: {dryrun_result.get('unavailable')}")
            elif applicable:
                dryrun_subset_check(
                    fsck_result.get("detail") or [],
                    dryrun_result["entries"],
                    log_fn=note,
                )
                if dryrun_result.get("unavailable"):
                    note(f"dryrun subset incomplete, the printed rows only: {dryrun_result['unavailable']}")
            else:
                note(f"dryrun subset skipped: {why}")
    except CheckpointFailure as e:
        assert False, error(str(e))
    return fsck_result, dryrun_result


@TestStep(Then)
def pool_is_clean(self, fsck_result, dryrun_result, *, detail=True):
    return assert_pool_is_clean(fsck_result, dryrun_result, detail=detail)
