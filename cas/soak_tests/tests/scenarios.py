"""TestFlows runner for registered scenario cards."""

import os
import time

from testflows.core import *
from testflows.asserts import error

from cas.soak_tests.cards import select
from cas.soak_tests.oracle.verdict import FAIL, ScenarioResult, Verdict
from cas.soak_tests.steps.card import (
    apply_card_result,
    attach_server_err_tails,
    cluster_from_context,
    drop_table_both,
    drop_tables_like,
)
from cas.soak_tests.steps.chaos import ensure_clickhouse_daemon
from cas.soak_tests.steps.reset import cleanup
from cas.soak_tests.steps.variants import activate, restore, ten_nodes


def drop_error_should_fail_card(card_raised, drop_errors):
    """A cleanup drop fails the card only when the card itself did not already raise.

    The card exception is caught before ``finally``. ``sys.exc_info()`` is
    empty there, so a later drop error must not be raised over that result.
    """
    return bool(drop_errors) and not card_raised


def _ensure_cleanup_daemons():
    """Bring a killed replica's server back before DROP ON CLUSTER SYNC."""
    for index in (1, 2):
        name = os.environ.get(
            f"CA_SOAK_TESTS_NODE{index}_CONTAINER",
            f"soak_tests_env-clickhouse{index}-1",
        )
        try:
            ensure_clickhouse_daemon(name)
        except Exception as e:
            note(f"cleanup: {name} not started: {e}")


def _log(msg):
    print(msg, flush=True)


def cleanup_between(context, label):
    """Reset the cluster and its data after a card. Off with ``--no-cleanup-between``."""
    if not getattr(context, "cleanup_between", True):
        return []
    line, problems = cleanup(context, label)
    note(line)
    return problems


class _Ctx:
    def __init__(self, cluster, params, seed, scale, log):
        self.cluster = cluster
        self.params = params
        self.seed = seed
        self.scale = scale
        self.log = log
        self.extra = {}
        self.timestamp = int(time.time() * 1000)

    def write_json(self, name, obj):
        pass


_CLEANUP_LIKE = (
    "s01_%",
    "s02_%",
    "s03_%",
    "s04_%",
    "s05_%",
    "s06_%",
    "s07_%",
    "s08_%",
    "s09_%",
    "s10_%",
    "s11_%",
    "s12_%",
    "s13_%",
    "s14_%",
    "s15_%",
    "s16_%",
    "s17_%",
    "s18_%",
    "s19_%",
    "s20_%",
    "s21_%",
    "s22_%",
    "s23_%",
    "s24_%",
    "s25_%",
    "s26_%",
    "s27_%",
    "s28_%",
    "s29_%",
    "s30_%",
    "s31_%",
    "s32_%",
    "s33_%",
    "s34_%",
    "s35_%",
    "s36_%",
    "s37_%",
    "s38_%",
    "s39_%",
    "s40_%",
    "s41_%",
    "s42_%",
    "s43_%",
    "s44_%",
    "s45_%",
    "s46_%",
    "s47_%",
    "w3_%",
)


@TestScenario
def run_card(self, card_cls):
    seed = int(getattr(self.context, "soak_seed", 1))
    scale = str(getattr(self.context, "scenario_scale", "dev"))
    card = card_cls()
    params = card.resolve_params(scale, getattr(self.context, "scenario_params", None) or None)
    result = ScenarioResult(
        scenario=card.name,
        title=card.title,
        priority=card.priority,
        seed=seed,
        params=params,
    )
    cluster = cluster_from_context(self.context)
    ctx = _Ctx(cluster, params, seed, scale, _log)
    user = getattr(self.context, "minio_root_user", None)
    password = getattr(self.context, "minio_root_password", None)
    if user:
        os.environ["CA_SOAK_TESTS_S3_ACCESS_KEY"] = str(user)
    if password:
        os.environ["CA_SOAK_TESTS_S3_SECRET_KEY"] = str(password)
    try:
        ctx.extra["since_event_time"] = cluster.node1.scalar("SELECT toString(now())")
        result.observations["since_event_time"] = ctx.extra["since_event_time"]
    except Exception:
        ctx.extra["since_event_time"] = None
    note(f"{card.name}: {card.title} scale={scale} params={params}")
    card_raised = False
    try:
        activate(self.context, card.compose_variant)
        if card.compose_variant == "tenreplicas":
            cluster = ten_nodes()
        else:
            cluster = cluster_from_context(self.context)
        ctx.cluster = cluster
        for like in _CLEANUP_LIKE:
            drop_tables_like(cluster, like)
        try:
            if card.needs_infra:
                card.run_inconclusive(ctx, result)
            else:
                card.run(ctx, result)
        except Exception as e:
            card_raised = True
            note(f"{card.name} raised {type(e).__name__}: {e}")
            result.note_anomaly(f"raised {type(e).__name__}: {e}")
            result.add(
                Verdict(
                    "card completed",
                    "no uncaught exception",
                    f"{type(e).__name__}: {e}"[:500],
                    "fail",
                )
            )
    except Exception as e:
        # activate() and the cluster swap live in this try. A FAIL verdict is
        # applied below, outside it: apply_card_result raises, and catching that
        # here recorded the card's own failure as "variant switch raised Fail".
        card_raised = True
        note(f"{card.name} variant switch raised {type(e).__name__}: {e}")
        result.note_anomaly(f"variant switch raised {type(e).__name__}: {e}")
        result.add(
            Verdict(
                "cluster variant",
                card.compose_variant or "default",
                f"{type(e).__name__}: {e}"[:500],
                "fail",
            )
        )
    finally:
        # Try every name. One refused drop must not leave the rest of the
        # oversized tables behind. A replica left stopped (S45 kills its
        # victim) makes ON CLUSTER SYNC sit until the HTTP timeout.
        _ensure_cleanup_daemons()
        drop_errors = []
        for name in list(result.observations.get("tables", []) or []):
            try:
                drop_table_both(cluster, name)
            except Exception as e:
                drop_errors.append(e)
        for like in _CLEANUP_LIKE:
            try:
                drop_tables_like(cluster, like)
            except Exception as e:
                drop_errors.append(e)
        # A drop that did not happen fails the card. A card exception
        # already recorded stays the result; the drops above still ran.
        if drop_error_should_fail_card(card_raised, drop_errors):
            cleanup_between(self.context, card.name)
            raise drop_errors[0]
    result.finalize()
    if result.status == FAIL:
        try:
            attach_server_err_tails(result, cluster)
        except Exception as e:
            result.note_anomaly(f"server err log tail: {e}")
    cleanup_between(self.context, card.name)
    apply_card_result(result)


@TestFeature
@Name("scenarios")
def feature(self):
    """Registered cards, one at a time. Unregistered names are skipped."""
    spec = str(getattr(self.context, "scenario", "S01"))
    cards = select(spec)
    if not cards:
        skip(
            f"no implemented scenario cards match {spec!r}; "
            "registered: " + ", ".join(c.name for c in select("all") or ["(none)"])
        )
    try:
        for card_cls in cards:
            Scenario(test=run_card, name=f"{card_cls.name} {card_cls.title}", flags=TE)(
                card_cls=card_cls
            )
    finally:
        restore(self.context)
