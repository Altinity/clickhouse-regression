"""Shared helpers for scenario cards: standard end checkpoint, memory-peak recording, oracle checks."""

import time

from soak import compat
from soak.shape import cluster_shape, removed_event_reason

from ..framework import assertions, checkpoint, observe
from ..framework.report import Verdict


def assert_dangling_zero(result, fsck, name, expected="fsck dangling==0", fail_note=""):
    """Card-level dangling==0 check that is inconclusive when fsck never produced a count."""
    return assertions.assert_fsck_clean(
        result, fsck, name=name, expected=expected, fail_note=fail_note)


def standard_end(ctx, result, tables, *, table_filter=None, abandons=False,
                 expect_exception=False, optimize=True, allow_gc_failed=False):
    """Run the quiesced end checkpoint + common hard assertions for this run."""
    since = ctx.extra.get("since_event_time") or None
    return checkpoint.end_checkpoint(
        ctx, ctx.cluster, result, tables, table_filter=table_filter, abandons=abandons,
        expect_exception=expect_exception, since_event_time=since, optimize=optimize,
        allow_gc_failed=allow_gc_failed)


def record_peak_memory(result, sampler, *, budget_bytes=None, label="peak MemoryResident"):
    """Add a budget verdict for peak server RSS during the run (from the sampler's running max)."""
    peaks = sampler.peak_mem_resident or {}
    peak = max(peaks.values()) if peaks else None
    if peak is None:
        result.add(Verdict.inconclusive(label, "bounded", "no memory samples collected"))
        return None
    result.observations["peak_mem_resident_by_node"] = peaks
    if budget_bytes is not None:
        ok = peak <= budget_bytes
        result.add(Verdict.check(label, f"<= {budget_bytes/1e9:.2f} GB", f"{peak/1e9:.2f} GB", ok))
    else:
        result.add(Verdict(label, "(recorded; no fixed budget)", f"{peak/1e9:.2f} GB", "pass"))
    return peak


def assert_replicas_agree(result, cluster, query, name="replica agreement",
                          attempts=5, poll_s=2.0, sleep_fn=time.sleep):
    """Add a verdict that all replicas return the same value for `query`.

    Replication is asynchronous: sampled immediately after an INSERT/OPTIMIZE the peer replica may
    not have fetched the newest part yet, so a single-shot sample is a guaranteed false FAIL at
    small scales (2026-07-13 S06/S07 reruns: ch2 was sampled ~0.9 s before its fetch of the only
    data part landed). Re-poll a bounded number of times until the replicas converge. The oracle is
    NOT weakened into a tautology: a genuine divergence still FAILS once the `attempts` budget is
    exhausted — convergence to a COMMON value is the only way to pass. A transient per-node query
    error (readonly / keeper blip surfaces as an `ERROR:` value from `replicas_agree`) counts as
    disagreement and is retried the same way.
    """
    from ..framework.sql import replicas_agree
    agree, vals = replicas_agree(cluster, query)
    for _ in range(max(0, attempts - 1)):
        if agree:
            break
        sleep_fn(poll_s)
        agree, vals = replicas_agree(cluster, query)
    result.observations.setdefault("replica_values", {})[name] = vals
    result.add(Verdict.check(
        name, "all replicas equal", vals, agree,
        "" if agree else f"divergence persisted through {attempts} samples over "
                         f"~{poll_s * max(0, attempts - 1):.0f}s: {vals}"))
    return agree


def counters_window(ctx):
    """Return a (snapshot_before, finish) pair of callables to measure CA ProfileEvents over a window.
    Usage: before = counters_window(ctx); ...workload...; delta = before()  (delta is per-node+_total)."""
    cluster = ctx.cluster
    before = observe.cluster_events_snapshot(cluster)

    def finish(restarted=False):
        after = observe.cluster_events_snapshot(cluster)
        return observe.cluster_events_delta(before, after, restarted=restarted)
    return finish


def blob_count(ctx):
    """Current physical blob-object count from the pool shape (best-effort; None if un-probed)."""
    shape = observe.pool_shape(timeout_s=90)
    if not shape.get("_ok"):
        return None
    return shape["blobs"]["objects"]


def skip_if_removed(result, cluster, name, check_name):
    """Record `check_name` as skipped when the servers have no counter for the old event `name`.

    A delta reads such a counter as zero, so a check of it would pass without measuring anything.
    Returns True when the check is skipped."""
    reason = removed_event_reason(cluster, name)
    if reason:
        result.add(Verdict.skipped(check_name, reason))
    return bool(reason)


def per_query_value(cluster, profile_events, name):
    """`name` in a query's `ProfileEvents`, or "not counted per query: ..." when the servers do
    not count it per query."""
    reason = per_query_absence_reason(cluster, (name,))
    return f"not counted per query: {reason}" if reason else profile_events.get(name, 0)


def per_query_absence_reason(cluster, names):
    """Why the per-query `ProfileEvents` of the servers lack some of the old events `names`; empty
    when they have all. New servers count backend requests only in the server-wide
    `cas_requests_total`."""
    shape = cluster_shape(cluster)
    missing = [n for n in names if not isinstance(compat.lookup(shape, compat.EVENT, n), str)]
    if not missing:
        return ""
    return (f"{', '.join(missing)} not counted per query on {shape} servers: "
            "cas_requests_total is server-wide")


def counter_values(cluster, delta, names):
    """`{name: delta value}` for observations; a counter the servers do not have maps to a
    "not counted" text, and every counter of a window with a node that did not answer to a
    "not read" text, instead of a zero; there `compat.at_least_key` keeps what the other nodes
    measured (read it with `compat.floor_of`)."""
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


REUSE_TERMS = ("CASBlobBodyPutAvoided", "CASBlobPutDeduplicated")


def counter_values_sum(cluster, deltas, name):
    """`counter_values` of `name` summed over the windows `deltas`: an int when every window was
    read, else the first "not read" text with the summed lower bound."""
    parts = [counter_values(cluster, delta, (name,)) for delta in deltas]
    read = [part[name] for part in parts if isinstance(part[name], int)]
    if len(read) == len(parts):
        return {name: sum(read)}
    missing = next(part[name] for part in parts if not isinstance(part[name], int))
    return {name: missing, compat.at_least_key(name): sum(compat.floor_of(part, name) for part in parts)}


def blob_reuse(cluster, delta, terms=REUSE_TERMS):
    """`(reused, values)`: whether a write reused stored blob bodies, by `terms`.

    `reused` is True when a term grew on the nodes that answered, False when every term,
    or its upper bound (`compat.UPPER_BOUNDS`), was read as 0, and None otherwise.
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
    """True when `CASGCDelete` and `CASRootGet` in `values` (from `counter_values`) are zero.
    New servers do not count `CASGCDelete`; there its upper bound must be zero."""
    deletes = values["CASGCDelete"]
    if not isinstance(deletes, int):
        deletes = values.get(compat.GC_DELETES_AT_MOST)
    return deletes == 0 and values["CASRootGet"] == 0


def decided(name, expected, observed, ok, note=""):
    """`Verdict.check` of `ok`, or `Verdict.inconclusive` when `ok` is None (a counter that was
    not read could decide it)."""
    if ok is None:
        return Verdict.inconclusive(name, expected, f"{observed}")
    return Verdict.check(name, expected, observed, ok, note)


def counter_at_most(values, name, limit):
    """`(ok, shown)` for "`name` in `counter_values` output stays at most `limit`".

    `ok` is None when a counter that was not read could decide it; `shown` names the lower
    bound then."""
    value = values[name]
    floor = compat.floor_of(values, name)
    shown = value if isinstance(value, int) else f"at least {floor} ({value})"
    return compat.within_limit(value, floor, limit), shown


def counter_at_least(values, name, minimum):
    """`(ok, shown)` for "`name` in `counter_values` output reaches `minimum`", as
    `counter_at_most`."""
    value = values[name]
    floor = compat.floor_of(values, name)
    shown = value if isinstance(value, int) else f"at least {floor} ({value})"
    return compat.reaches(value, floor, minimum), shown


def root_gets_grew(first, last, grew):
    """Whether `CASRootGet` grew from GC batch `first` to `last` by `grew(a, b)`; None when a
    batch with a node down cannot tell (`compat.grew_from`)."""
    return compat.grew_from(first.get("CASRootGet"), last.get("CASRootGet"),
                            compat.floor_of(last, "CASRootGet"), grew,
                            first_floor=compat.floor_of(first, "CASRootGet"))


def cas_log_type_absence(cluster, types):
    """`{type: reason}` for the old `system.cas_log` event types that `observe.ca_event_counts`
    cannot count on the servers of `cluster`; empty on old servers."""
    if cluster_shape(cluster) == compat.OLD:
        return {}
    counted = {old for (old, outcome) in compat.CAS_LOG_TYPES if outcome is None}
    return {t: compat.CAS_LOG_UNMAPPED.get(t, f"{t} has no single successor in system.cas_log")
            for t in types if t not in counted}


def skip_uncounted_bad_types(result, ca_events, check_name):
    """Record a skipped verdict for the bad `system.cas_log` types that `ca_events`
    (`observe.ca_event_counts_all`) could not count; `check_name` then covers only the rest."""
    unmapped = ca_events.get("unmapped_bad") or {}
    if unmapped:
        result.add(Verdict.skipped(
            f"{check_name}: {', '.join(sorted(unmapped))}",
            "; ".join(unmapped[t] for t in sorted(unmapped))))
