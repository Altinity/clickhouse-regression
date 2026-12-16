"""S42 allocation-fault soak (P0)."""

import threading
import time

from cas.soak_tests.oracle.alloc_fault import classify_armed_exception
from cas.soak_tests.oracle.checker import settle_unaccounted
from cas.soak_tests.oracle.chaos import Fault, FaultAction, FaultTarget
from cas.soak_tests.oracle.fsck import fsck_count
from cas.soak_tests.oracle.lease import mount_lease_verdict
from cas.soak_tests.oracle.scenario import Scenario, register
from cas.soak_tests.oracle.verdict import Verdict
from cas.soak_tests.steps import card as C
from cas.soak_tests.steps.chaos import apply_fault
from cas.soak_tests.steps.observe import wait_cluster_healthy
from cas.tests.steps import compat

_TABLE = "s42_alloc"
_UNACCOUNTED_POLLS = 4
_UNACCOUNTED_PAUSE_S = 2.0
_EVENTS = (
    "CASRefNeedsRecovery",
    "QueryMemoryLimitExceeded",
    "CASRefAppendWedged",
    "CASRefAppendUnwedged",
    "CASRefAppendDefiniteFailure",
    "CASGCUnmatchedRemoveDeltas",
)
_POISON_LOG_NEEDLE = "NEEDS RECOVERY at"


def _fsck_once_unaccounted_settles(cluster, log, polls=_UNACCOUNTED_POLLS):
    """Return the fsck report after unaccounted has had GC rounds to fold in.

    A blob that is not in the current GC view is unaccounted for that round.
    One explicit GC round sits between samples. A count that is still non-zero
    when the poll budget ends is what the verdict fails. Dangling is not waited
    out.
    """
    last = {}
    samples = []
    while True:
        keep, _persistent = settle_unaccounted(samples, polls)
        if not keep:
            return last, samples
        if samples:
            try:
                C.gc_round(cluster.node1, timeout=120)
            except Exception as e:
                log(f"S42 unaccounted GC round {len(samples)} raised: {e}")
            time.sleep(_UNACCOUNTED_PAUSE_S)
        last = C.run_cas_fsck(detail=False) or {}
        samples.append(fsck_count(last, "unaccounted"))
        log(f"S42 unaccounted poll {len(samples)}: {samples[-1]}")


def _fsck_clean_verdict(label, rep):
    keys = ("dangling", "unaccounted")
    clean = compat.fsck_zero_check(rep or {}, keys)
    name = f"fsck {label}: dangling == 0 and unaccounted == 0"
    shown = compat.fsck_counts_text(rep or {}, keys)
    if clean is None:
        return Verdict.inconclusive(name, "0 / 0", f"fsck did not measure it: {shown}")
    return Verdict.check(name, "0 / 0", shown, clean)


def _events(node):
    names = "','".join(_EVENTS)
    try:
        txt = node.query(
            f"SELECT event, value FROM system.events WHERE event IN ('{names}') FORMAT TabSeparated"
        )
    except Exception as e:
        return compat.UnmeasuredCounters(f"{node.container}: {e}")
    out = {}
    for line in (txt or "").splitlines():
        if "\t" in line:
            k, v = line.split("\t", 1)
            try:
                out[k] = int(v)
            except ValueError:
                pass
    return {k: out.get(k, 0) for k in _EVENTS}


def _cluster_events(cluster):
    return {n.container: _events(n) for n in cluster.nodes()}


def _event_total(snap, name):
    """Sum of ``name`` over the nodes that answered: a lower bound when one did not."""
    return sum(
        int(per.get(name, 0)) for per in snap.values() if not isinstance(per, compat.UnmeasuredCounters)
    )


def _not_read(*snaps):
    """The "not read" texts of the nodes in ``snaps`` that did not answer."""
    return [str(per) for snap in snaps for per in snap.values() if isinstance(per, compat.UnmeasuredCounters)]


def _join_after_window(threads, stop_deadline, slack_s):
    """Join threads that may still be inside an open workload window.

    The join starts while the window is open: OPTIMIZE runs 30s in, and the
    writers keep looping until stop_deadline. slack_s is join_bound_s, how long
    a thread may live after the window closes. It is longer than query_timeout_s,
    so one in-flight query that honors its client timeout returns. A thread still
    alive after that is a hang.

    One shared deadline, so a stuck thread does not add its wait onto the next.
    """
    deadline = float(stop_deadline) + float(slack_s)
    for t in threads:
        remaining = deadline - time.time()
        if remaining > 0:
            t.join(timeout=remaining)
    return [t for t in threads if t.is_alive()]


def _block_counts(node, rows_per_insert):
    txt = node.query(
        f"SELECT intDiv(id, {rows_per_insert}) AS b, count() FROM {_TABLE} GROUP BY b FORMAT TabSeparated"
    )
    out = {}
    for line in (txt or "").splitlines():
        if "\t" in line:
            b, c = line.split("\t", 1)
            out[int(b)] = int(c)
    return out


def _view(node, rows_per_insert):
    checksum = node.query(C.table_checksum_query(_TABLE)).strip()
    parts = sorted(
        node.query(
            f"SELECT name FROM system.parts WHERE table = '{_TABLE}' AND active ORDER BY name FORMAT TabSeparated"
        ).split()
    )
    return {"checksum": checksum, "active_parts": parts, "block_counts": _block_counts(node, rows_per_insert)}


@register
class S42(Scenario):
    name = "S42"
    title = "allocation-fault soak (query-thread): exception safety of the CAS post-durable window"
    priority = "P0"
    expect_exception = True
    param_table = {
        "dev": {
            "fault_probability": 2e-5,
            "burst_probability": 2e-4,
            "workload_s": 90,
            "burst_s": 15,
            "writers": 3,
            "readers": 2,
            "rows_per_insert": 400,
            "payload_bytes": 512,
            "query_timeout_s": 120,
            "join_bound_s": 180,
            "settle_s": 15,
            "restart_timeout_s": 240,
            "min_acked_blocks": 20,
        },
        "ci": {
            "fault_probability": 5e-5,
            "burst_probability": 5e-4,
            "workload_s": 420,
            "burst_s": 45,
            "writers": 5,
            "readers": 3,
            "rows_per_insert": 800,
            "payload_bytes": 1024,
            "query_timeout_s": 180,
            "join_bound_s": 300,
            "settle_s": 30,
            "restart_timeout_s": 300,
            "min_acked_blocks": 100,
        },
        "full": {
            "fault_probability": 1e-4,
            "burst_probability": 1e-3,
            "workload_s": 1800,
            "burst_s": 120,
            "writers": 8,
            "readers": 4,
            "rows_per_insert": 2000,
            "payload_bytes": 2048,
            "query_timeout_s": 300,
            "join_bound_s": 600,
            "settle_s": 60,
            "restart_timeout_s": 420,
            "min_acked_blocks": 400,
        },
    }

    def run(self, ctx, result):
        cl = ctx.cluster
        p = ctx.params
        node = cl.node1
        since = ctx.extra.get("since_event_time") or ""
        rows_per_insert = int(p["rows_per_insert"])
        payload = int(p["payload_bytes"])
        query_timeout = float(p["query_timeout_s"])
        result.observations["tables"] = [_TABLE]
        C.create_ca_table(node, _TABLE)
        armed_ok, armed_obs = False, ""
        for attempt in range(1, 6):
            try:
                node.query(
                    "SELECT sum(number) FROM numbers(20000000)",
                    timeout=60,
                    settings={"memory_tracker_fault_probability": 0.001, "max_untracked_memory": 0},
                )
                armed_obs = f"probe query SUCCEEDED on attempt {attempt}/5 with p=1e-3 over 2e7 numbers"
            except Exception as e:
                body = str(e)
                if "fault injected" in body:
                    armed_ok = True
                    armed_obs = f"MEMORY_LIMIT_EXCEEDED 'fault injected' on attempt {attempt}/5"
                    break
                armed_obs = f"unexpected error: {body[:200]}"
                break
        result.add(
            Verdict.check(
                "allocation-fault injection is armable through the driver's URL parameters",
                "a probe query throws MEMORY_LIMIT_EXCEEDED ... fault injected",
                armed_obs,
                armed_ok,
            )
        )
        ev_before = _cluster_events(cl)
        acked_blocks = set()
        acked_lock = threading.Lock()
        next_block = [0]
        block_lock = threading.Lock()
        injected_client_failures = [0]
        retry_later = [0]
        lease_count = [0]
        lease_sample = []
        transport_count = [0]
        transport_sample = []
        other_count = [0]
        other_sample = []

        def _keep_sample(bucket, body):
            snippet = str(body)[:240]
            if len(bucket) < 3 and snippet not in bucket:
                bucket.append(snippet)
        select_faults = [0]
        max_query_s = [0.0]
        stop_at = [time.time() + float(p["workload_s"])]
        probability = [float(p["fault_probability"])]

        def _settings():
            return {
                "memory_tracker_fault_probability": probability[0],
                "max_untracked_memory": 0,
                "async_insert": 0,
                "max_insert_threads": 1,
            }

        def _record_failure(exc):
            kind = classify_armed_exception(exc)
            if kind == "injected":
                injected_client_failures[0] += 1
            elif kind == "retry_later":
                # throwCasWriteRetryLater. The caller is told to retry; the consistency checks
                # are what decide whether the durable state survived.
                retry_later[0] += 1
            elif kind == "lease":
                lease_count[0] += 1
                _keep_sample(lease_sample, exc)
            elif kind == "transport":
                transport_count[0] += 1
                _keep_sample(transport_sample, exc)
            else:
                other_count[0] += 1
                _keep_sample(other_sample, exc)

        def writer():
            while time.time() < stop_at[0]:
                with block_lock:
                    b = next_block[0]
                    next_block[0] += 1
                base = b * rows_per_insert
                t0 = time.monotonic()
                try:
                    node.query(
                        f"INSERT INTO {_TABLE} SELECT {base} + number AS id, "
                        f"randomString({payload}) AS payload FROM numbers({rows_per_insert})",
                        timeout=query_timeout,
                        settings=_settings(),
                    )
                    with acked_lock:
                        acked_blocks.add(b)
                except Exception as e:
                    _record_failure(e)
                finally:
                    max_query_s[0] = max(max_query_s[0], time.monotonic() - t0)

        def reader():
            while time.time() < stop_at[0]:
                t0 = time.monotonic()
                try:
                    node.query(
                        f"SELECT count(), sum(sipHash64(id)), max(length(payload)) FROM {_TABLE} WHERE id % 7 = 0",
                        timeout=query_timeout,
                        settings=_settings(),
                    )
                except Exception:
                    select_faults[0] += 1
                finally:
                    max_query_s[0] = max(max_query_s[0], time.monotonic() - t0)
                time.sleep(0.2)

        threads = [threading.Thread(target=writer, daemon=True) for _ in range(int(p["writers"]))] + [
            threading.Thread(target=reader, daemon=True) for _ in range(int(p["readers"]))
        ]
        window_end = stop_at[0]
        ctx.log(f"S42 leg A: armed workload for {p['workload_s']}s at p={probability[0]}")
        for t in threads:
            t.start()
        time.sleep(min(float(p["workload_s"]) / 2, 30))
        try:
            node.query(f"OPTIMIZE TABLE {_TABLE}", timeout=query_timeout, settings=_settings())
        except Exception as e:
            _record_failure(e)
        hung = _join_after_window(threads, window_end, p["join_bound_s"])
        probability[0] = float(p["burst_probability"])
        burst_end = time.time() + float(p["burst_s"])
        stop_at[0] = burst_end
        burst = [threading.Thread(target=writer, daemon=True) for _ in range(int(p["writers"]))]
        for t in burst:
            t.start()
        hung += _join_after_window(burst, burst_end, p["join_bound_s"])
        ev_armed = _cluster_events(cl)
        armed = compat.cluster_counters_delta(ev_before, ev_armed)["_total"]
        armed_delta = {k: compat.lower_bound(armed, k) for k in _EVENTS}
        armed_not_read = _not_read(ev_before, ev_armed)
        result.observations["leg_a"] = {
            "acked_blocks": len(acked_blocks),
            "injected_client_failures": injected_client_failures[0],
        }
        result.add(
            Verdict.check(
                "no query hung past its bound",
                f"every workload thread finishes within {p['join_bound_s']}s after its window closes",
                f"{len(hung)} still alive",
                not hung,
            )
        )
        result.add(
            Verdict.check(
                "workload still made progress under faults (acked volume for the loss oracle)",
                f"acked blocks >= {int(p['min_acked_blocks'])}",
                f"{len(acked_blocks)}",
                len(acked_blocks) >= int(p["min_acked_blocks"]),
            )
        )
        time.sleep(float(p["settle_s"]))
        _, residual = C.drive_gc_until_stable()
        result.observations["leg_c_gc"] = {"residual_unreachable": residual}
        fsck_pre, pre_samples = _fsck_once_unaccounted_settles(cl, ctx.log)
        result.observations["unaccounted_polls_pre"] = pre_samples
        view_pre = {n.container: _view(n, rows_per_insert) for n in cl.nodes()}
        ctx.log("S42 leg C: restarting both servers")
        apply_fault(Fault(t_offset=0, target=FaultTarget.BOTH, action=FaultAction.RESTART, duration_s=0))
        healthy = wait_cluster_healthy(cl, timeout_s=int(p["restart_timeout_s"]), log_fn=ctx.log)
        result.add(
            Verdict.check("cluster comes back after the restart", "both replicas healthy", f"healthy={healthy}", healthy)
        )
        if not healthy:
            C.standard_end(cluster=cl, result=result, tables=[_TABLE], expect_exception=True)
            return
        for n in cl.nodes():
            try:
                n.command(f"SYSTEM SYNC REPLICA {_TABLE}", timeout=300)
            except Exception as e:
                ctx.log(f"S42 SYNC: {e}")
        view_post = {n.container: _view(n, rows_per_insert) for n in cl.nodes()}
        same = view_pre == view_post
        result.add(
            Verdict.check(
                "the post-restart view (rebuilt from the durable journal) equals the pre-restart view",
                "identical checksum, active part names and per-block row counts",
                "identical" if same else "diverged",
                same,
            )
        )
        post_blocks = view_post[node.container]["block_counts"]
        lost = sorted(b for b in acked_blocks if post_blocks.get(b, 0) != rows_per_insert)
        result.add(
            Verdict.check(
                "every ACKED insert's rows are present after the restart",
                "0 acked blocks missing rows",
                f"acked={len(acked_blocks)} lost={len(lost)}",
                not lost,
            )
        )
        C.assert_replicas_agree(result, cl, C.table_checksum_query(_TABLE), name="S42 replica agreement")
        fsck_post, post_samples = _fsck_once_unaccounted_settles(cl, ctx.log)
        result.observations["unaccounted_polls_post"] = post_samples
        for label, rep in (("pre-restart", fsck_pre), ("post-restart", fsck_post)):
            result.add(_fsck_clean_verdict(label, rep))
        ev_post = _cluster_events(cl)
        poison_total = int(armed_delta.get("CASRefNeedsRecovery", 0)) + _event_total(ev_post, "CASRefNeedsRecovery")
        not_read = armed_not_read + _not_read(ev_post)
        result.add(
            Verdict.reported(
                "CASRefNeedsRecovery (recovery latch after a durable append)",
                "recorded; lost rows, checksum, and fsck gate the run",
                f"at least {poison_total} ({'; '.join(not_read)})" if not_read else poison_total,
                "checkpoint publication still allocates after the ref-log PUT, so a fault there "
                "enters NeedsRecovery and replays",
            )
        )
        generic = int(injected_client_failures[0]) + int(armed_delta.get("QueryMemoryLimitExceeded", 0))
        if generic == 0:
            result.add(
                Verdict.inconclusive(
                    "allocation faults were actually injected (generic anti-vacuity)",
                    "> 0 injected allocation failures",
                    f"0 injected failures counted, not read: {'; '.join(armed_not_read)}"
                    if armed_not_read
                    else "0 injected failures — the arming path itself did not work",
                )
            )
        else:
            result.add(
                Verdict.check(
                    "allocation faults were actually injected (generic anti-vacuity)",
                    "> 0 injected allocation failures",
                    generic,
                    True,
                )
            )
        result.add(
            Verdict.reported(
                "post-durable install window traversal (reported, not gating)",
                "> 0 targeted signals",
                f"targeted={poison_total} generic={generic}",
                "green means the consistency oracle held, not that the target window was hit",
            )
        )
        logical_errors = 0
        probe_failed = False
        for n in cl.nodes():
            try:
                n.command("SYSTEM FLUSH LOGS")
                logical_errors += int(
                    n.scalar(
                        f"SELECT count() FROM system.text_log WHERE event_time >= '{since}' "
                        f"AND level <= 'Error' AND (message ILIKE '%LOGICAL_ERROR%' OR message ILIKE '%Logical error:%')"
                    )
                    or 0
                )
            except Exception:
                probe_failed = True
        if probe_failed:
            result.add(Verdict.inconclusive("zero LOGICAL_ERROR", "0", "text_log probe failed"))
        else:
            result.add(Verdict.check("zero LOGICAL_ERROR (queries may fail; invariants may not)", "0", logical_errors, logical_errors == 0))
        result.add(
            Verdict.reported(
                "CAS write retry-later under allocation faults",
                "recorded; not a lost transaction",
                retry_later[0],
                "Code 210 'could not be committed' is throwCasWriteRetryLater",
            )
        )
        result.add(mount_lease_verdict(lease_count[0], lease_sample))
        transport_shown = " | ".join(transport_sample)
        result.add(
            Verdict.reported(
                "client transport deaths while allocation faults are armed",
                "recorded; the server closes the response while writing Code 241",
                f"{transport_count[0]}" + (f" | {transport_shown}" if transport_shown else ""),
                "Code 71, a connection reset, or a read timeout is the client side of the injected fault",
            )
        )
        other_shown = " | ".join(other_sample)
        result.add(
            Verdict.check(
                "statements failed only with the injected allocation error, its transport death, or a retry-later",
                "0 statement failures of any other kind",
                f"{other_count[0]} other failures" + (f" | {other_shown}" if other_shown else ""),
                other_count[0] == 0,
            )
        )
        recovered, last_err = False, ""
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            try:
                C.insert_random(node, _TABLE, rows=rows_per_insert, payload_bytes=payload, op_id=(next_block[0] + 10) * rows_per_insert)
                recovered = True
                break
            except Exception as e:
                last_err = str(e)
                time.sleep(3)
        result.add(
            Verdict.check(
                "no permanently wedged ref lane (an unarmed write lands after the run)",
                "an INSERT succeeds within 120s of the restart",
                f"recovered={recovered}",
                recovered,
                "" if recovered else last_err[:200],
            )
        )
        C.standard_end(cluster=cl, result=result, tables=[_TABLE], expect_exception=True)
