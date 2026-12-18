"""S45 decommission victim with hidden Removing catalog entries (P1)."""

import os
import subprocess
import time

from cas.soak_tests.cards._p1 import scale_verdict
from cas.soak_tests.oracle.scenario import Scenario, register
from cas.soak_tests.oracle.verdict import Verdict
from cas.soak_tests.steps import card as C
from cas.soak_tests.steps import observe as O
from cas.soak_tests.steps.chaos import ensure_clickhouse_daemon, refresh_node_shells
from cas.soak_tests.steps.checkpoint import FSCK_CONFIG, FSCK_DISK

_VICTIM_SRID = os.environ.get("CA_SOAK_TESTS_VICTIM_SRID", "ca_soak_clickhouse2")
_TABLE_PREFIX = "s45_victim"
_CH1 = os.environ.get("CA_SOAK_TESTS_NODE1_CONTAINER", "soak_tests_env-clickhouse1-1")
_CH2 = os.environ.get("CA_SOAK_TESTS_NODE2_CONTAINER", "soak_tests_env-clickhouse2-1")
# Code defaults: cas_mount_lease_ttl_ms=30000, cas_mount_renew_period_ms=10000.
# GC fences a stable mount after ttl + ttl/20 + one renew period. The card drives the
# rounds, then allows one configured GC interval plus a short slack for a slow round.
_DEFAULT_LEASE_TTL_MS = 30_000
_DEFAULT_LEASE_RENEW_MS = 10_000
_DEFAULT_GC_INTERVAL_S = 60
_FENCE_SLACK_S = 15.0
_LEASE_POLL_INTERVAL_S = 5.0
_DISK_CONFIG = "/etc/clickhouse-server/config.xml"


def _run_drop_member(container, srid, timeout_s=300.0):
    cmd = [
        "docker",
        "exec",
        container,
        "clickhouse",
        "disks",
        "--config-file",
        FSCK_CONFIG,
        "--disk",
        FSCK_DISK,
        "--query",
        f"cas-drop-member {srid}",
    ]
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
    out = {"exit_code": p.returncode, "stdout": p.stdout, "stderr": p.stderr}
    for line in (p.stdout or "").splitlines():
        if "=" in line:
            k, _, v = line.partition("=")
            try:
                out[k.strip()] = int(v.strip())
            except ValueError:
                out[k.strip()] = v.strip()
    return out


def _disk_config_int(container, key, default):
    """Read one integer from the server's merged disk config. Absent keys use `default`."""
    cmd = [
        "docker",
        "exec",
        container,
        "clickhouse",
        "extract-from-config",
        "--config-file",
        _DISK_CONFIG,
        "--key",
        key,
    ]
    try:
        completed = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except Exception:
        return default
    text = (completed.stdout or "").strip()
    if completed.returncode != 0 or not text:
        return default
    try:
        return int(text)
    except ValueError:
        return default


def _fence_wait_s(container):
    """Observation window from the server's lease TTL and renew period, plus one GC interval."""
    prefix = "storage_configuration.disks.ca"
    ttl_ms = _disk_config_int(container, f"{prefix}.cas_mount_lease_ttl_ms", _DEFAULT_LEASE_TTL_MS)
    renew_ms = _disk_config_int(container, f"{prefix}.cas_mount_renew_period_ms", _DEFAULT_LEASE_RENEW_MS)
    gc_s = _disk_config_int(container, f"{prefix}.cas_gc_interval_sec", _DEFAULT_GC_INTERVAL_S)
    ttl_s = ttl_ms / 1000.0
    renew_s = renew_ms / 1000.0
    observation_s = ttl_s + ttl_s / 20.0 + renew_s
    return {
        "ttl_ms": ttl_ms,
        "renew_ms": renew_ms,
        "gc_interval_s": gc_s,
        "bound_s": observation_s + gc_s + _FENCE_SLACK_S,
    }


def _run_drop_member_after_fence(container, srid, gc_node, log, bound_s):
    """Retry until GC fences the killed member, or the observation window has passed.

    cas-drop-member does not treat expires_at_ms as proof of death. A killed process
    leaves an unfenced lease. claimMount reclaims that lease once GC has seen the same
    mount token hold still for the observation threshold. Driving GC on the survivor
    is what starts and completes that window.
    """
    deadline = time.monotonic() + bound_s
    last = _run_drop_member(container, srid)
    while last.get("exit_code") != 0 and "alive or contended" in (last.get("stderr") or ""):
        if time.monotonic() >= deadline:
            break
        try:
            C.gc_round(gc_node, timeout=120)
        except Exception as e:
            log(f"S45 GC while waiting for the mount fence: {e}")
        remain = deadline - time.monotonic()
        if remain <= 0:
            break
        time.sleep(min(_LEASE_POLL_INTERVAL_S, remain))
        last = _run_drop_member(container, srid)
    return last


_REJOIN_TIMEOUT_S = 900.0


def _rejoin_victim(ctx, gc_node, timeout_s=_REJOIN_TIMEOUT_S):
    """Bring the decommissioned victim back, waiting for GC to clear its old life.

    A retired server-root refuses to start while catalog rows of its previous life are
    still `removing` (Code 236). GC removes them over several rounds, so drive GC on
    the survivor and retry the start until the victim stays up and the cluster is healthy.
    """
    deadline = time.monotonic() + timeout_s
    last = "not attempted"
    while True:
        try:
            C.gc_round(gc_node, timeout=120)
        except Exception as e:
            ctx.log(f"S45 GC while waiting to rejoin the victim: {e}")
        try:
            ensure_clickhouse_daemon(_CH2)
            if O.wait_cluster_healthy(ctx.cluster, timeout_s=60, log_fn=ctx.log):
                return True, ""
            last = "victim started but cluster not healthy"
        except Exception as e:
            last = str(e)[:300]
            ctx.log(f"S45 victim not up yet: {last}")
        if time.monotonic() >= deadline:
            return False, f"not healthy within {timeout_s:.0f}s: {last}"
        time.sleep(_LEASE_POLL_INTERVAL_S)


@register
class S45(Scenario):
    name = "S45"
    title = "decommission a victim member with hidden Removing catalog entries"
    priority = "P1"
    param_table = {
        "dev": {"victim_tables": 3, "rows_per_table": 100},
        "ci": {"victim_tables": 6, "rows_per_table": 500},
        "full": {"victim_tables": 12, "rows_per_table": 2000},
    }

    def run(self, ctx, result):
        cl = ctx.cluster
        p = ctx.params
        node = cl.node1
        victim = cl.node2
        tables = [f"{_TABLE_PREFIX}_{i}" for i in range(int(p["victim_tables"]))]
        result.observations["tables"] = list(tables)
        scale_verdict(
            result,
            "cas-drop-member sweeps hidden Removing rows on a killed replica",
            f"{len(tables)} tables (scale={ctx.scale})",
        )
        for t in tables:
            C.create_ca_table(node, t)
            C.insert_random(node, t, rows=int(p["rows_per_table"]), payload_bytes=64)
            try:
                victim.command(f"SYSTEM SYNC REPLICA {t}", timeout=60)
            except Exception as e:
                ctx.log(f"S45 SYNC {t}: {e}")
        for t in tables:
            try:
                node.query(C.drop_table_sql(t, sync=False), timeout=600)
            except Exception as e:
                ctx.log(f"S45 DROP on node1 {t}: {e}")
            try:
                victim.query(C.drop_table_sql(t, sync=False), timeout=600)
            except Exception as e:
                ctx.log(f"S45 DROP on victim {t}: {e}")
        result.observations["tables"] = []
        ctx.log(f"S45: killing victim {_CH2}")
        timing = _fence_wait_s(_CH1)
        result.observations["fence_wait"] = timing
        ctx.log(
            "S45 fence wait: "
            f"ttl_ms={timing['ttl_ms']} renew_ms={timing['renew_ms']} "
            f"gc_interval_s={timing['gc_interval_s']} bound_s={timing['bound_s']:.1f}"
        )
        killed = subprocess.run(["docker", "kill", _CH2], capture_output=True, text=True, timeout=60)
        if killed.returncode != 0:
            result.add(
                Verdict.inconclusive(
                    "cas-drop-member exits cleanly",
                    "exit_code == 0",
                    f"docker kill failed: {killed.stderr[:200]}",
                )
            )
            return
        try:
            report = _run_drop_member_after_fence(_CH1, _VICTIM_SRID, node, ctx.log, timing["bound_s"])
            result.observations["drop_member_report"] = {
                k: v for k, v in report.items() if k not in ("stdout", "stderr")
            }
            result.add(
                Verdict.check(
                    "cas-drop-member exits cleanly",
                    "exit_code == 0",
                    f"exit_code={report.get('exit_code')}",
                    report.get("exit_code") == 0,
                    f"stderr: {(report.get('stderr') or '')[:400]}",
                )
            )
            namespaces_removed = report.get("namespaces_removed")
            already = report.get("namespaces_already_removed")
            accounted = None
            if isinstance(namespaces_removed, int) or isinstance(already, int):
                accounted = int(namespaces_removed or 0) + int(already or 0)
            if not accounted:
                result.add(
                    Verdict.inconclusive(
                        "hidden Removing rows are accounted for",
                        f">= {len(tables)}",
                        f"namespaces_removed={namespaces_removed} already_removed={already}",
                    )
                )
            else:
                result.add(
                    Verdict.check(
                        "hidden Removing rows are accounted for",
                        f">= {len(tables)}",
                        f"namespaces_removed={namespaces_removed} already_removed={already}",
                        accounted >= len(tables),
                    )
                )
            _, residual = C.drive_gc_until_stable()
            result.observations["gc_residual_unreachable"] = residual
            fsck = C.run_cas_fsck(detail=False)
            O.assert_fsck_clean(result, fsck)
        finally:
            ctx.log(f"S45: restarting victim {_CH2} so later cards have a 2-replica cluster")
            subprocess.run(["docker", "start", _CH2], capture_output=True, timeout=120)
            refresh_node_shells()
            healthy, detail = _rejoin_victim(ctx, node)
            result.add(
                Verdict.check(
                    "victim rejoins and the cluster is healthy for later cards",
                    "2-replica cluster healthy",
                    "healthy" if healthy else detail,
                    healthy,
                    "later cards run ON CLUSTER DDL against a dead replica",
                )
            )
