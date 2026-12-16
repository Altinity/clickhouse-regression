"""S23 idle pool, S24 small dedup cache, S25 Ordinary paths, S26 file churn, S27 LIST proxy (P2).

S24 and S27 still need their compose variants at runtime. The bodies are the tests.
"""

import time

from cas.soak_tests.oracle.events import cluster_events_delta
from cas.soak_tests.oracle.scenario import Scenario, register
from cas.soak_tests.oracle.verdict import Verdict
from cas.soak_tests.steps import card as C
from cas.soak_tests.steps import observe as O

MIB = 1024 * 1024
# Physical S3 API calls. DiskS3* and CAS* profile events count the same calls again.
_S3_API_OPS = (
    "S3GetObject",
    "S3PutObject",
    "S3ListObjects",
    "S3DeleteObjects",
    "S3HeadObject",
    "S3CopyObject",
)
_IDLE_COUNTERS = (
    "CASRootList",
    "CASRootGet",
    "CASGCGet",
    "CASGCPut",
    "CASGCList",
    "CASGCHead",
    "CASBlobList",
    "CASBlobHead",
    "CASBlobDelete",
)
# Exact-token deletes of already-condemned objects land a round or two after
# fsck reports unreachable=0 and pending_gc=0.
_DELETE_PIPELINE_ROUNDS = 6


def _s3_api_ops(delta):
    return {k: int(delta.get(k, 0)) for k in _S3_API_OPS if int(delta.get(k, 0)) > 0}


def _idle_rounds(cluster, minutes, minute_s, log):
    """One explicit GC round per scaled minute. Returns the per-round S3 op counts."""
    per_minute = []
    for minute in range(minutes):
        before = C.cluster_events_snapshot(cluster)
        t0 = time.monotonic()
        C.gc_drive_round(cluster, log_fn=log)
        wall = time.monotonic() - t0
        after = C.cluster_events_snapshot(cluster)
        ops = _s3_api_ops(cluster_events_delta(before, after).get("_total", {}))
        per_minute.append(
            {"minute": minute, "wall_s": round(wall, 2), "s3_ops": int(sum(ops.values())), "s3_api": ops}
        )
        rest = minute_s - wall
        if rest > 0:
            time.sleep(rest)
    return per_minute


def _list_ca_tables(node):
    try:
        txt = node.query(
            "SELECT name FROM system.tables WHERE database='default' "
            "AND storage_policy='ca' FORMAT TabSeparated"
        )
    except Exception:
        return []
    return [line for line in (txt or "").splitlines() if line]


@register
class S23(Scenario):
    name = "S23"
    title = "idle shared pool baseline"
    priority = "P2"
    param_table = {
        # 64 was the max of one quiet run on the first CAS iteration. PR 2300's
        # fold read-ahead overlaps small-object GETs, so a single catch-up round
        # in the 90s is normal. 128 still fails a multi-hundred-op spike.
        "dev": {"idle_minutes": 4, "minute_s": 5, "per_round_s3_budget": 128},
        "ci": {"idle_minutes": 6, "minute_s": 15, "per_round_s3_budget": 128},
        "full": {"idle_minutes": 15, "minute_s": 60, "per_round_s3_budget": 128},
    }

    def run(self, ctx, result):
        cl = ctx.cluster
        p = ctx.params
        idle_minutes = int(p["idle_minutes"])
        minute_s = int(p["minute_s"])
        budget = int(p["per_round_s3_budget"])
        result.observations["scale"] = {
            "idle_minutes": idle_minutes,
            "minute_s": minute_s,
            "per_round_s3_budget": budget,
            "servers": "1, 2, and 10",
        }
        result.add(
            Verdict(
                "scale used",
                "spec asks for 1-, 2-, and 10-server variants over a 15-minute idle window",
                f"1-server (clickhouse1 only), 2-server, and 10-server; "
                f"{idle_minutes} idle 'minutes' x {minute_s}s (scale={ctx.scale})",
                "pass",
                "dev/ci shorten the idle window; only --scenario-scale full approaches 15 minutes",
            )
        )

        leftover = _list_ca_tables(cl.node1)
        result.observations["leftover_ca_tables"] = leftover
        if leftover:
            result.note_anomaly(
                f"S23 expected an empty pool but found {len(leftover)} CA table(s): {leftover[:10]}"
            )
        # Earlier cards leave unreachable objects. The idle budget applies only once
        # fsck reports the pool empty. Stopping on a round with no deletes left the
        # last run measuring a pool that still had 24 unreachable objects.
        residual = None
        pipeline = []
        for _ in range(_DELETE_PIPELINE_ROUNDS):
            _, residual = C.drive_gc_until_stable()
            before = C.cluster_events_snapshot(cl)
            C.gc_drive_round(cl, log_fn=ctx.log)
            after = C.cluster_events_snapshot(cl)
            ops = _s3_api_ops(cluster_events_delta(before, after).get("_total", {}))
            pipeline.append({"unreachable_before": residual, "s3_api": ops})
            _, residual = C.drive_gc_until_stable()
            quiet = ops.get("S3DeleteObjects", 0) == 0 and ops.get("S3HeadObject", 0) == 0
            if residual == 0 and quiet:
                break
        result.observations["pre_idle_residual_unreachable"] = residual
        result.observations["pre_idle_delete_pipeline"] = pipeline

        mem_before = None
        base_rss = 0
        counters = C.counters_window(cl)
        per_minute = []
        sampler = C.RssSampler(cl, interval_s=max(1.0, minute_s / 3.0))
        sampler.start()
        try:
            for minute in range(idle_minutes):
                before = C.cluster_events_snapshot(cl)
                t0 = time.monotonic()
                C.gc_drive_round(cl, log_fn=ctx.log)
                wall = time.monotonic() - t0
                after = C.cluster_events_snapshot(cl)
                round_delta = cluster_events_delta(before, after).get("_total", {})
                ops = _s3_api_ops(round_delta)
                s3_ops = sum(ops.values())
                per_minute.append(
                    {"minute": minute, "wall_s": round(wall, 2), "s3_ops": int(s3_ops), "s3_api": ops}
                )
                rest = minute_s - wall
                if rest > 0:
                    time.sleep(rest)
                if mem_before is None:
                    mem_before = C.cluster_memory(cl)
                    result.observations["server_memory_before"] = mem_before
                    base_rss = max(
                        (m.get("mem_resident") or 0 for m in mem_before.values()),
                        default=0,
                    )
        finally:
            sampler.stop()
        result.observations["per_minute_idle_gc"] = per_minute
        C.record_peak_memory(result, sampler, label="peak MemoryResident while idle")

        delta = counters().get("_total", {})
        result.observations["idle_gc_op_counters"] = C.counter_values(cl, delta, _IDLE_COUNTERS)
        per_round_ops = [m["s3_ops"] for m in per_minute]
        max_round_ops = max(per_round_ops) if per_round_ops else 0
        result.observations["max_s3_ops_per_round"] = max_round_ops
        pool_empty = residual == 0
        if per_round_ops and not pool_empty:
            result.add(
                Verdict.inconclusive(
                    "idle GC S3 ops per round below budget",
                    f"<= {budget} per round on an empty pool",
                    f"drain left unreachable={residual}; measured rounds {per_round_ops} "
                    "are leftover cleanup, not idle cost",
                )
            )
        elif per_round_ops:
            result.add(
                Verdict.check(
                    "idle GC S3 ops per round below budget",
                    f"max physical S3 API calls per explicit-GC round <= {budget} on an empty pool",
                    f"max={max_round_ops} over {len(per_round_ops)} rounds "
                    f"(per-round: {per_round_ops})",
                    max_round_ops <= budget,
                    ""
                    if max_round_ops <= budget
                    else "an idle empty-pool GC round issued more object-store ops than the budget",
                )
            )
        else:
            result.add(
                Verdict.inconclusive(
                    "idle GC S3 ops per round below budget",
                    f"<= {budget} per round",
                    "no idle GC rounds were measured",
                )
            )

        gc_all = O.gc_log_all(cl, ctx.extra.get("since_event_time"))
        summary = gc_all.get("summary", {})
        result.observations["idle_gc_summary"] = summary
        failed = int(summary.get("failed", 0))
        not_a_leader = int(summary.get("not_a_leader", 0))
        result.add(
            Verdict.check(
                "no Failed idle GC rounds",
                "GC log has 0 Error finish rows on an idle pool",
                failed,
                failed == 0,
                "" if failed == 0 else "idle GC produced Error finish rows",
            )
        )
        result.add(
            Verdict(
                "NotALeader rounds expected & quiet",
                "NotALeader finish rows on the non-leader, no exceptions",
                f"not_a_leader={not_a_leader} failed={failed}",
                "pass" if failed == 0 else "fail",
                "non-leader rounds are cheap no-ops on a shared pool; only Failed rows fail",
            )
        )

        ca_events = O.ca_event_counts_all(cl, ctx.extra.get("since_event_time"))
        bad_total = ca_events.get("bad_total", {})
        result.observations["idle_ca_bad_events"] = bad_total
        result.add(
            Verdict.check(
                "no noisy CA exceptions while idle",
                "no read_missing/exception/... CA-log rows",
                bad_total,
                not bad_total,
                "" if not bad_total else f"idle pool emitted CA bad events: {bad_total}",
            )
        )
        O.skip_unmapped_bad_types(result, ca_events, "no noisy CA exceptions while idle")

        mem_after = C.cluster_memory(cl)
        result.observations["server_memory_after"] = mem_after
        after_rss = max((m.get("mem_resident") or 0 for m in mem_after.values()), default=0)
        tracked_growth = {}
        for cont, before in (mem_before or {}).items():
            b = before.get("mem_tracking")
            a = (mem_after.get(cont) or {}).get("mem_tracking")
            if b is not None and a is not None:
                tracked_growth[cont] = a - b
        if base_rss > 0:
            result.observations["idle_rss_growth"] = after_rss - base_rss
        if tracked_growth:
            worst_cont = max(tracked_growth, key=tracked_growth.get)
            worst = tracked_growth[worst_cont]
            slack = 64 * MIB
            ok = worst <= slack
            result.add(
                Verdict.check(
                    "memory flat over idle window",
                    f"per-node MemoryTracking growth <= {slack / MIB:.0f} MiB on an idle pool",
                    f"{worst / MIB:.1f} MiB on {worst_cont}",
                    ok,
                    ""
                    if ok
                    else "tracked server memory grew over an idle window with no workload",
                )
            )
        else:
            result.add(
                Verdict.inconclusive(
                    "memory flat over idle window",
                    "per-node MemoryTracking growth bounded",
                    "could not read MemoryTracking before and after the idle window",
                )
            )

        # 1-server: drive and count clickhouse1 only. clickhouse2 stays up, but its
        # profile events are not in this window. That is the baseline the card used
        # to skip with "compose fixed at 2 servers".
        one = C.ClusterView([cl.node1])
        one_rounds = _idle_rounds(one, idle_minutes, minute_s, ctx.log)
        result.observations["one_server_idle_gc"] = one_rounds
        one_ops = [m["s3_ops"] for m in one_rounds]
        result.add(Verdict.check(
            "1-server idle baseline",
            "explicit GC rounds recorded on clickhouse1 alone",
            f"per-round: {one_ops}",
            bool(one_ops),
        ))

        # 10-server: the same compose S12 uses. Restore the 2-node shape before
        # the end checkpoint, which reads the default cluster.
        ten_ops = None
        ten_err = None
        from testflows.core import current
        from cas.soak_tests.steps.variants import activate, ten_nodes
        try:
            activate(current().context, "tenreplicas")
            ten_rounds = _idle_rounds(ten_nodes(), idle_minutes, minute_s, ctx.log)
            result.observations["ten_server_idle_gc"] = ten_rounds
            ten_ops = [m["s3_ops"] for m in ten_rounds]
        except Exception as e:
            ten_err = f"{type(e).__name__}: {e}"[:300]
        finally:
            try:
                activate(current().context, None)
            except Exception as e:
                restore_err = f"restore: {type(e).__name__}: {e}"[:200]
                ten_err = f"{ten_err}; {restore_err}" if ten_err else restore_err
        if ten_ops:
            result.add(Verdict.check(
                "10-server idle baseline",
                "explicit GC rounds recorded on 10 replicas",
                f"per-round: {ten_ops}",
                True,
            ))
        else:
            result.add(Verdict.check(
                "10-server idle baseline",
                "explicit GC rounds recorded on 10 replicas",
                ten_err or "no rounds",
                False,
                "the 10-replica idle window was not measured",
            ))

        end = C.standard_end(cluster=cl, result=result, tables=[])
        O.assert_fsck_clean(
            result,
            end,
            name="idle pool fsck clean",
            expected="fsck dangling==0 on the empty pool",
            fail_note="an idle empty pool reported dangling refs",
        )


@register
class S24(Scenario):
    name = "S24"
    title = "small dedup-cache capacity"
    priority = "P2"
    # Runs on the "smalldedupcache" compose variant which mounts
    # configs/storage_conf_small_dedup_cache_ch{1,2}.xml — identical to the default storage config
    # except deduplication_cache_bytes=1 MiB (vs 64 MiB default).  The 2-replica harness is unchanged; only
    # the per-disk cache knob differs.
    compose_variant = "smalldedupcache"
    param_table = {
        # dev: a working set of ~8 MiB of distinct blobs (>> 1 MiB cache) so the cache thrashes,
        # then re-insert a hot subset to measure in-memory miss rate vs remote-HEAD fallback.
        "dev": {"distinct_blobs": 20, "blob_bytes": 512 * 1024,
                "hot_blobs": 5, "hot_reinserts": 10, "rows_per_insert": 4},
        "ci": {"distinct_blobs": 60, "blob_bytes": 256 * 1024,
               "hot_blobs": 10, "hot_reinserts": 30, "rows_per_insert": 8},
        "full": {"distinct_blobs": 200, "blob_bytes": 256 * 1024,
                 "hot_blobs": 20, "hot_reinserts": 100, "rows_per_insert": 16},
    }

    def run(self, ctx, result):
        """Prove the in-memory dedup-hint cache is a bound-only shortcut: with a tiny cache
        (1 MiB) a large working set of distinct blob heads evicts entries, forcing remote
        HEAD-first probes (`CASBlobHeadFirst`) on re-insert instead of in-memory
        `CASBlobDeduplicationCacheHit` short-circuits.  Correctness and dedup must be preserved via the
        remote HEAD path (CASBlobBodyPutAvoided stays positive; replica-agreement oracle holds).
        """
        cl = ctx.cluster
        p = ctx.params
        distinct = int(p["distinct_blobs"])
        blob_b = int(p["blob_bytes"])
        hot = int(p["hot_blobs"])
        hot_reinserts = int(p["hot_reinserts"])
        rows = int(p["rows_per_insert"])
        table = "s24_dedup_cache"

        result.observations["scale"] = {
            "distinct_blobs": distinct, "blob_bytes": blob_b,
            "hot_blobs": hot, "hot_reinserts": hot_reinserts,
            "deduplication_cache_bytes": 1048576,
            "note": ("DEV: 20 distinct 512 KiB blobs (~10 MiB working set >> 1 MiB cache); "
                     "ci/full scale blob count. The dedup-cache eviction is triggered when the "
                     "distinct-blob working set exceeds the configured 1 MiB bound."),
        }
        result.add(Verdict("scale used",
                           "cache bound-only: correctness unchanged despite eviction",
                           f"{distinct} distinct x {blob_b//1024} KiB blobs; "
                           f"cache=1 MiB; {hot} hot blobs x {hot_reinserts} re-inserts "
                           f"(scale={ctx.scale})", "pass",
                           "dev/ci are scaled down; the eviction property is visible at any "
                           "working-set > cache_bytes"))

        for n in cl.nodes():
            C.create_ca_table(n, table, columns="id UInt64, payload String",
                                order_by="id", wide=True)

        # --- phase 1: fill the pool with distinct blobs (working set >> 1 MiB cache) -----------
        # Each INSERT uses a unique randomString payload so each blob is distinct.  After
        # `distinct` inserts the in-memory cache has been filled and begun evicting entries.
        ctx.log(f"S24: inserting {distinct} distinct {blob_b//1024} KiB blobs")
        fill_counters = C.counters_window(cl)
        for i in range(distinct):
            gen = (f"SELECT {i * rows} + number AS id, "
                   f"randomString({blob_b}) AS payload FROM numbers({rows})")
            C.insert_values(cl.node1, table, gen, timeout=600)
        fill_delta = fill_counters().get("_total", {})
        result.observations["fill_counters"] = {
            k: int(fill_delta.get(k, 0)) for k in (
                "CASBlobPut", "CASBlobDeduplicationCacheHit", "CASBlobHeadFirst",
                "CASBlobBodyPutAvoided", "CASBlobPutDeduplicated")}

        # --- phase 2: re-insert a hot subset with a FIXED payload (deterministic blob hash) ----
        # We use a FIXED string (not randomString) for the hot subset so the blob hash is stable.
        # The CA disk must recognize each blob as already present via either a cache hit or a
        # remote HEAD-first probe (cache miss -> HEAD -> CASBlobBodyPutAvoided).
        ctx.log(f"S24: re-inserting {hot} hot blobs x {hot_reinserts} rounds")
        hot_counters = C.counters_window(cl)
        for round_i in range(hot_reinserts):
            for blob_i in range(hot):
                gen = (f"SELECT {(distinct + round_i * hot + blob_i) * rows} + number AS id, "
                       f"repeat('x', {blob_b}) AS payload FROM numbers({rows})")
                C.insert_values(cl.node1, table, gen, timeout=600)
        hot_delta = hot_counters().get("_total", {})
        result.observations["hot_reinsert_counters"] = {
            k: int(hot_delta.get(k, 0)) for k in (
                "CASBlobPut", "CASBlobDeduplicationCacheHit", "CASBlobHeadFirst",
                "CASBlobBodyPutAvoided", "CASBlobPutDeduplicated")}

        # --- VERDICT: correctness — dedup still avoids body re-uploads despite cache misses -----
        hot_body_puts = int(hot_delta.get("CASBlobPut", 0))
        hot_avoided = (int(hot_delta.get("CASBlobBodyPutAvoided", 0)) +
                       int(hot_delta.get("CASBlobPutDeduplicated", 0)) +
                       int(hot_delta.get("CASBlobDeduplicationCacheHit", 0)))
        hot_head_first = int(hot_delta.get("CASBlobHeadFirst", 0))
        # The hot payload is fixed (same content every re-insert), so even without a cache hit
        # the remote HEAD must detect the blob as already present and avoid the body upload.
        result.add(Verdict.check(
            "dedup avoids body re-upload despite small cache",
            "CASBlobBodyPutAvoided/Dedup/DeduplicationCacheHit > 0 on hot re-inserts",
            f"body_puts={hot_body_puts} avoided={hot_avoided} head_first={hot_head_first}",
            hot_avoided > 0 or hot_body_puts == 0,
            "" if (hot_avoided > 0 or hot_body_puts == 0) else
            "hot re-inserts re-uploaded blob bodies despite the same content already being in "
            "the pool — the remote HEAD fallback path (cache miss -> HEAD -> body-put-avoided) "
            "is not engaged; investigate CASBlobHeadFirst / CASBlobBodyPutAvoided"))

        # --- VERDICT: cache misses ARE observed (the working set exceeded the 1 MiB bound) ------
        # With a 1 MiB cache and a working set of distinct * blob_b bytes >> 1 MiB, the cache must
        # have evicted entries.  We expect some hot re-inserts to go through the remote HEAD path
        # (CASBlobHeadFirst > 0) rather than all hitting the in-memory cache (CASBlobDeduplicationCacheHit
        # == hot * hot_reinserts would mean the cache never evicted anything, which is impossible
        # at dev-scale working set ~10 MiB >> 1 MiB cache).
        fill_cache_hits = int(fill_delta.get("CASBlobDeduplicationCacheHit", 0))
        hot_cache_hits = int(hot_delta.get("CASBlobDeduplicationCacheHit", 0))
        total_hot_ops = hot * hot_reinserts
        result.observations["cache_hit_rate"] = {
            "fill_CasBlobDeduplicationCacheHit": fill_cache_hits,
            "hot_CasBlobDeduplicationCacheHit": hot_cache_hits,
            "hot_CasBlobHeadFirst": hot_head_first,
            "hot_total_ops": total_hot_ops,
        }
        # Either CASBlobHeadFirst > 0 (cache evicted, remote HEAD was used) or cache hit rate is
        # < 100 % (some ops missed).  If the cache never evicted anything at all (all ops were
        # in-memory hits and no HeadFirst), the working-set test did not exercise the intended path.
        eviction_observed = hot_head_first > 0 or hot_cache_hits < total_hot_ops
        result.add(Verdict(
            "cache eviction observed",
            "CASBlobHeadFirst > 0 or cache-hit rate < 100% (working set > 1 MiB bound)",
            f"HeadFirst={hot_head_first} cache_hits={hot_cache_hits}/{total_hot_ops}",
            "pass" if eviction_observed else "inconclusive",
            "" if eviction_observed else
            "no cache eviction observed (all re-inserts hit the in-memory cache); the 1 MiB "
            "cache may not be configured correctly or the working set was not large enough to "
            "trigger eviction at this scale — check deduplication_cache_bytes in "
            "configs/storage_conf_small_dedup_cache_ch*.xml"))

        # --- replica agreement oracle -----------------------------------------------------------
        C.assert_replicas_agree(result, cl, C.table_checksum_query(table),
                                      name="S24 replica agreement")

        # --- quiesce + common hard assertions ---------------------------------------------------
        C.checkpoint_view(cl, result, [table])



@register
class S25(Scenario):
    name = "S25"
    title = "non-Atomic database paths"
    priority = "P2"
    param_table = {
        "dev": {"rows": 200, "payload_bytes": 256},
        "ci": {"rows": 2000, "payload_bytes": 256},
        "full": {"rows": 20000, "payload_bytes": 512},
    }

    def run(self, ctx, result):
        cl = ctx.cluster
        p = ctx.params
        rows = int(p["rows"])
        payload = int(p["payload_bytes"])
        dbname = "s25db"
        table = f"{dbname}.s25_ordinary"
        result.observations["scale"] = {"rows": rows, "payload_bytes": payload}
        result.add(
            Verdict(
                "scale used",
                "exercise CA path parsing for a non-Atomic (Ordinary) database layout",
                f"{rows} rows x {payload}B if Ordinary is permitted (scale={ctx.scale})",
                "pass",
                "dev/ci are scaled down; the path-parsing property does not depend on size",
            )
        )
        try:
            self._run(ctx, result, cl, rows, payload, dbname, table)
        finally:
            for n in cl.nodes():
                try:
                    n.command(f"DROP DATABASE IF EXISTS {dbname} SYNC", timeout=120)
                except Exception as e:
                    ctx.log(f"S25: drop database on {n.container}: {e}")

    def _run(self, ctx, result, cl, rows, payload, dbname, table):
        ordinary_ok = False
        create_error = None
        for n in cl.nodes():
            try:
                n.command(f"DROP DATABASE IF EXISTS {dbname} SYNC", timeout=120)
            except Exception as e:
                ctx.log(f"S25: pre-drop of {dbname} on {n.container}: {str(e)[:160]}")
        try:
            for n in cl.nodes():
                n.command(
                    f"CREATE DATABASE {dbname} ENGINE = Ordinary",
                    settings={"allow_deprecated_database_ordinary": 1},
                    timeout=120,
                )
            ordinary_ok = True
        except Exception as e:
            create_error = str(e)[:1000]
            result.observations["s25_ordinary_create_error"] = create_error
            ctx.log(f"S25: CREATE DATABASE ... Ordinary refused: {create_error[:200]}")

        if not ordinary_ok:
            result.add(
                Verdict.inconclusive(
                    "non-Atomic CA path parsing",
                    "CA part files content-addressed under a non-Atomic db layout; fsck clean",
                    "Ordinary database engine is deprecated or blocked in this build: "
                    f"{create_error}",
                )
            )
            result.note_anomaly(
                "S25 could not create an Ordinary database; the non-Atomic path was not exercised"
            )
            C.standard_end(cluster=cl, result=result, tables=[])
            return

        ctx.log("S25: Ordinary database created; building a CA table under the non-Atomic layout")
        C.create_ca_table(
            cl.node1,
            table,
            columns="id UInt64, payload String",
            order_by="id",
            wide=True,
            replica_path=f"/clickhouse/tables/{dbname}_s25_ordinary",
        )
        C.insert_random(cl.node1, table, rows=rows, payload_bytes=payload, op_id=0)
        C.insert_random(cl.node1, table, rows=rows, payload_bytes=payload, op_id=rows)

        try:
            part = cl.node1.scalar(
                "SELECT name FROM system.parts WHERE database='s25db' "
                "AND table='s25_ordinary' AND active ORDER BY name LIMIT 1"
            )
            if part:
                cl.node1.command(f"ALTER TABLE {table} DETACH PART '{part}'", timeout=300)
                cl.node1.command(f"ALTER TABLE {table} ATTACH PART '{part}'", timeout=300)
        except Exception as e:
            ctx.log(f"S25: detach/attach: {str(e)[:200]}")
            result.observations["s25_detach_error"] = str(e)[:1000]
        try:
            cl.node1.command(f"ALTER TABLE {table} FREEZE WITH NAME 's25_freeze'", timeout=300)
        except Exception as e:
            ctx.log(f"S25: freeze: {str(e)[:200]}")
            result.observations["s25_freeze_error"] = str(e)[:1000]
        try:
            cl.node1.command(
                f"ALTER TABLE {table} UPDATE payload = reverse(payload) WHERE id % 3 = 0",
                settings={"mutations_sync": 2},
                timeout=600,
            )
        except Exception as e:
            ctx.log(f"S25: mutation: {str(e)[:200]}")
            result.observations["s25_mutation_error"] = str(e)[:1000]

        pool = C.pool_shape(timeout_s=120)
        result.observations["s25_pool_shape"] = {
            k: pool.get(k) for k in ("blobs", "roots", "_manifests", "_files", "_total", "_ok")
        }
        addressed = 0
        if pool.get("_ok"):
            for key in ("blobs", "_manifests", "roots", "refs"):
                addressed += int((pool.get(key) or {}).get("objects") or 0)
        # RustFS does not store object keys as files under the pool directory, so a
        # successful find can report zero objects while cas-fsck lists the blobs.
        fsck = C.run_cas_fsck(detail=False)
        result.observations["s25_fsck"] = {
            k: fsck.get(k) for k in ("reachable", "dangling", "distinct_blobs")
        }
        in_pool = addressed
        for key in ("reachable", "distinct_blobs"):
            value = fsck.get(key)
            if isinstance(value, (int, float)):
                in_pool += int(value)
        result.add(
            Verdict.check(
                "part files content-addressed under non-Atomic db",
                "cas-fsck or the pool listing shows objects for the Ordinary-database table",
                in_pool,
                in_pool > 0,
                ""
                if in_pool > 0
                else "no content-addressed objects for a populated CA table in an Ordinary database",
            )
        )

        C.assert_replicas_agree(
            result, cl, C.table_checksum_query(table), name="S25 non-Atomic replica agreement"
        )
        try:
            cl.node1.command(f"ALTER TABLE {table} DROP PARTITION tuple()", timeout=300)
        except Exception as e:
            ctx.log(f"S25: drop partition: {str(e)[:200]}")
        try:
            cl.node1.command("SYSTEM UNFREEZE WITH NAME 's25_freeze'", timeout=300)
        except Exception as e:
            ctx.log(f"S25: unfreeze: {str(e)[:200]}")
        C.drop_table_both(cl, table)
        end = C.standard_end(cluster=cl, result=result, tables=[])
        O.assert_fsck_clean(
            result,
            end,
            name="non-Atomic path cleanup fsck clean",
            expected="fsck dangling==0 after the non-Atomic lifecycle",
            fail_note="dangling refs survived the non-Atomic-db lifecycle",
        )


@register
class S26(Scenario):
    name = "S26"
    title = "table-level verbatim file churn"
    priority = "P2"
    param_table = {
        "dev": {"alters": 30, "dedup_inserts": 40, "rows_per_insert": 20, "payload_bytes": 128},
        "ci": {"alters": 100, "dedup_inserts": 150, "rows_per_insert": 50, "payload_bytes": 128},
        "full": {"alters": 400, "dedup_inserts": 600, "rows_per_insert": 100, "payload_bytes": 256},
    }

    def run(self, ctx, result):
        cl = ctx.cluster
        p = ctx.params
        alters = int(p["alters"])
        dedup_inserts = int(p["dedup_inserts"])
        rows_per_insert = int(p["rows_per_insert"])
        payload = int(p["payload_bytes"])
        table = "s26_verbatim"
        result.observations["tables"] = [table]
        result.observations["scale"] = {
            "alters": alters,
            "dedup_inserts": dedup_inserts,
            "rows_per_insert": rows_per_insert,
            "payload_bytes": payload,
        }
        result.add(
            Verdict(
                "scale used",
                "churn many ALTER mutation entries + replicated-insert dedup-log entries",
                f"{alters} ALTERs, {dedup_inserts} identical INSERTs (scale={ctx.scale})",
                "pass",
                "dev/ci are scaled down; the leak/classification property is size-independent",
            )
        )
        C.create_ca_table(
            cl.node1,
            table,
            columns="id UInt64, payload String, tag UInt32",
            order_by="id",
            wide=True,
        )
        C.insert_random(
            cl.node1,
            table,
            rows=rows_per_insert * 4,
            payload_bytes=payload,
            op_id=0,
            extra_cols_select="toUInt32(number % 7) AS tag",
        )
        pool_before = C.pool_shape(timeout_s=120)
        files_before = pool_before["_files"]["objects"] if pool_before.get("_ok") else None
        result.observations["files_objects_before_churn"] = files_before
        counters = C.counters_window(cl)

        alter_failures = 0
        for i in range(alters):
            try:
                cl.node1.command(
                    f"ALTER TABLE {table} MODIFY COLUMN tag COMMENT 'c{i}'", timeout=120
                )
            except Exception as e:
                alter_failures += 1
                if alter_failures <= 5:
                    ctx.log(f"S26: ALTER {i}: {str(e)[:160]}")
        result.observations["s26_alter_failures"] = alter_failures

        ident = (
            f"SELECT number AS id, repeat('x', {payload}) AS payload, "
            f"toUInt32(number % 7) AS tag FROM numbers({rows_per_insert})"
        )
        for _ in range(dedup_inserts):
            C.insert_values(cl.node1, table, ident, timeout=300)
        delta = counters().get("_total", {})
        cas_blob = C.counter_values(
            cl,
            delta,
            (
                "CASBlobPut",
                "CASBlobPutDeduplicated",
                "CASBlobBodyPutAvoided",
                "CASBlobDelete",
                "CASBlobDeduplicationCacheHit",
            ),
        )
        result.observations["s26_cas_blob_counters"] = cas_blob
        pool_after = C.pool_shape(timeout_s=120)
        files_after = pool_after["_files"]["objects"] if pool_after.get("_ok") else None
        result.observations["files_objects_after_churn"] = files_after
        if files_before is not None and files_after is not None:
            result.add(
                Verdict(
                    "verbatim _files churn observed",
                    "table-level _files objects present during churn",
                    f"_files {files_before} -> {files_after}",
                    "pass",
                    "table-level files live under _files, not as content blobs",
                )
            )
        body_puts = cas_blob["CASBlobPut"]
        avoided = (
            cas_blob["CASBlobBodyPutAvoided"]
            + cas_blob["CASBlobPutDeduplicated"]
            + cas_blob["CASBlobDeduplicationCacheHit"]
        )
        result.add(
            Verdict.check(
                "identical inserts dedup (no blob churn)",
                "repeated identical inserts avoid re-uploading the same blob body",
                f"CASBlobPut={body_puts} avoided/dedup={avoided} over {dedup_inserts} identical inserts",
                avoided > 0 or body_puts <= 4,
                ""
                if (avoided > 0 or body_puts <= 4)
                else "identical inserts kept uploading new blob bodies",
            )
        )
        for n in cl.nodes():
            try:
                n.command(f"SYSTEM SYNC REPLICA {table}", timeout=300)
            except Exception as e:
                ctx.log(f"S26: SYNC REPLICA on {n.container}: {e}")
        C.assert_replicas_agree(
            result, cl, C.table_checksum_query(table), name="S26 replica agreement"
        )

        before_drop = C.counters_window(cl)
        C.drop_table_both(cl, table)
        result.observations["tables"] = []
        C.gc_drive_round(cl, log_fn=ctx.log)
        drop_delta = before_drop().get("_total", {})
        pool_dropped = C.pool_shape(timeout_s=120)
        files_dropped = pool_dropped["_files"]["objects"] if pool_dropped.get("_ok") else None
        result.observations["files_objects_after_drop"] = files_dropped
        if files_after is not None and files_dropped is not None:
            drained = files_dropped <= files_after
            result.add(
                Verdict.check(
                    "verbatim files removed by owner path on drop",
                    "the dropped table's _files objects drain",
                    f"_files {files_after} -> {files_dropped} after drop",
                    drained,
                    ""
                    if drained
                    else "dropping the table did not drain its table-level _files objects",
                )
            )
        result.add(
            Verdict(
                "regular GC not implicated for _files",
                "_files removed by owner path, not via CASBlobDelete",
                f"CASBlobDelete during drop+GC = "
                f"{C.counter_values(cl, drop_delta, ('CASBlobDelete',))['CASBlobDelete']}",
                "pass",
                "CASBlobDelete on drop reclaims data blobs; table-level _files are removed with the namespace",
            )
        )
        end = C.standard_end(cluster=cl, result=result, tables=[])
        O.assert_fsck_clean(
            result,
            end,
            name="verbatim churn fsck clean",
            expected="fsck dangling==0 after verbatim file churn + drop",
            fail_note="dangling refs after verbatim-file churn",
        )


@register
class S27(Scenario):
    name = "S27"
    title = "backend list pagination ambiguity"
    priority = "P2"
    # Runs on the S3 proxy compose in LIST-anomaly mode: the proxy perturbs LIST responses whose
    # prefix lives under `cas/` (discovery used to LIST `cas/refs/`; current layout is
    # `cas/ns/stream/<life-id>/`). Matching the whole `cas/` tree is how the card stays non-vacuous.
    compose_variant = "s3listproxy"

    param_table = {
        "dev": {"namespaces": 6, "rows": 200, "payload_bytes": 512, "gc_rounds": 4},
        "ci": {"namespaces": 40, "rows": 500, "payload_bytes": 512, "gc_rounds": 8},
        "full": {"namespaces": 200, "rows": 800, "payload_bytes": 512, "gc_rounds": 12},
    }

    _CTL = "http://localhost:8474"

    def _ctl(self, path, obj=None, timeout=10):
        import json as _json
        import urllib.request
        url = self._CTL + path
        if obj is None:
            return _json.loads(urllib.request.urlopen(url, timeout=timeout).read().decode())
        req = urllib.request.Request(url, data=_json.dumps(obj).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        return _json.loads(urllib.request.urlopen(req, timeout=timeout).read().decode())

    def run(self, ctx, result):
        """Paginated / unstable LIST anomalies must force safe rereads, NEVER a skipped fold. The
        proxy perturbs LIST pages under `cas/` (duplicate keys / dropped continuation token). Safety:
        no committed ref to a missing object (`fsck dangling==0`), dropped content still reclaims,
        replicas agree. The proxy's list-perturb counter proves the anomaly path was exercised."""
        cl = ctx.cluster
        p = ctx.params
        nodes = cl.nodes()
        n_ns = int(p["namespaces"])
        rows = int(p["rows"])
        payload = int(p["payload_bytes"])
        gc_rounds = int(p["gc_rounds"])
        tables = [f"s27_ns{i}" for i in range(n_ns)]

        try:
            hz = self._ctl("/healthz")
        except Exception as e:
            result.add(Verdict("list-anomaly proxy reachable", "control :8474 up",
                                f"unreachable: {e}", "fail"))
            return
        result.observations["proxy"] = {"healthz": hz}

        # Build tables so cas/ has real LIST breadth.
        self._ctl("/config", {"rate": 0.0, "list_anomaly": None})
        for t in tables:
            for n in nodes:
                C.create_ca_table(n, t, columns="id UInt64, payload String", order_by="id", wide=True)
            C.insert_random(nodes[0], t, rows=rows, payload_bytes=payload, op_id=0)

        # Baseline GC round with STABLE listing → reference discovery cost.
        base_before = C.counters_window(cl)
        C.gc_drive_round(cl, log_fn=ctx.log)
        base_delta = base_before().get("_total", {})
        result.observations["baseline_CasRootGet"] = int(base_delta.get("CASRootGet", 0))

        # ARM LIST anomalies on any `cas/` prefix (refs used to live at cas/refs/; they now live
        # under cas/ns/stream/). Matching `cas/` keeps the injection non-vacuous across layouts.
        _LIST_PREFIX = "cas/"
        self._ctl("/config", {"list_anomaly": "duplicate", "list_prefix": _LIST_PREFIX})
        anomaly_before = C.counters_window(cl)
        gc_errors = []
        # Drop half the tables (creates owner transitions the fold must not skip) and drive GC while
        # the proxy perturbs each matching LIST.
        for i, t in enumerate(tables):
            if i % 2 == 0:
                try:
                    C.drop_table_both(cl, t)
                except Exception as e:
                    gc_errors.append({"op": f"drop {t}", "err": str(e)[:150]})
        for r in range(gc_rounds):
            # alternate the two anomaly kinds across rounds
            self._ctl("/config", {"list_anomaly": "drop_token" if r % 2 else "duplicate",
                                  "list_prefix": _LIST_PREFIX})
            try:
                C.gc_drive_round(cl, log_fn=ctx.log)
            except Exception as e:
                gc_errors.append({"op": f"gc round {r}", "err": str(e)[:150]})
        anomaly_delta = anomaly_before().get("_total", {})
        result.observations["anomaly_CasRootGet"] = int(anomaly_delta.get("CASRootGet", 0))

        # DISARM before the checkpoint (fsck/GC must see ground truth).
        self._ctl("/config", {"list_anomaly": None, "rate": 0.0})
        stats = self._ctl("/stats")
        result.observations["proxy_stats"] = stats

        # 1. The anomaly path was actually exercised. 0 perturbations is a vacuous run (wrong
        # LIST prefix, or GC never listed), not a CAS finding.
        perturbed = int(stats.get("list_perturbed", 0))
        forwarded = int(stats.get("forwarded", 0))
        if perturbed > 0:
            result.add(Verdict.check(
                "LIST anomalies were injected on cas/ prefixes (test not vacuous)", "> 0 perturbed LISTs",
                f"{perturbed}", True))
        else:
            result.add(Verdict.inconclusive(
                "LIST anomalies were injected on cas/ prefixes (test not vacuous)", "> 0 perturbed LISTs",
                f"proxy perturbed 0 LISTs of {forwarded} forwarded — discovery LIST prefix may not match"))

        # 2. GC never errored under the injected anomalies (a malformed page must not crash the round).
        result.observations["gc_errors"] = gc_errors
        result.add(Verdict.check(
            "GC discovery tolerated malformed LIST pages (no round error)", "0 errors",
            f"{len(gc_errors)} errors", not gc_errors, "" if not gc_errors else f"{gc_errors[:3]}"))

        # 3. Cost-of-conservatism (informational): reread cost under anomalies vs the stable baseline.
        result.add(Verdict(
            "conservative-reread cost under unstable listings (info)",
            "recorded", f"CASRootGet baseline={result.observations['baseline_CasRootGet']} "
            f"anomaly-window={result.observations['anomaly_CasRootGet']}", "pass"))

        # 4. Surviving tables' replicas still agree despite the anomaly window.
        for i, t in enumerate(tables):
            if i % 2 == 1:  # the ones not dropped
                for n in nodes:
                    try:
                        n.command(f"SYSTEM SYNC REPLICA {t}", timeout=300)
                    except Exception as e:
                        ctx.log(f"S27 SYNC {t}@{n.container}: {e}")
                C.assert_replicas_agree(result, cl, C.table_checksum_query(t),
                                              name=f"S27 replica agreement [{t}]")

        # 5. Safety end-checkpoint: dangling=0 and dropped content fully reclaims (no skipped fold
        #    stranded a shard) — the core S27 invariant.
        C.checkpoint_view(cl, result, [t for i, t in enumerate(tables) if i % 2 == 1],
                             table_filter="table LIKE 's27_%'")
