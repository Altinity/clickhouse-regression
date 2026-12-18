"""Card helpers that read renamed counters run on fake servers of both shapes."""

from types import SimpleNamespace

import pytest

from soak import compat
from scenarios.framework.report import SKIPPED, ScenarioResult
from scenarios.tests.test_server_shape_observe import Cluster, Node


def _s41_leg(profile_events):
    return {
        "wall_s": 2.0,
        "query_log": {"profile_events": profile_events, "query_duration_ms": 2000, "written_bytes": 1 << 20},
        "trace_real_buckets": {"s3_network": 3, "_total": 4},
        "trace_real_thread_spread": {"top_fraction": 0.5},
        "parts": {"new_parts": 2},
    }


@pytest.mark.parametrize("shape", [compat.OLD, compat.NEW])
def test_s41_verdicts_run_on_both_shapes(shape):
    from scenarios.cards.s41_wide_insert_baseline import S41

    compat._shapes.clear()
    ctx = SimpleNamespace(cluster=Cluster(Node(shape, {})))
    result = ScenarioResult(scenario="S41", title="t", priority="P1", seed=1)
    S41()._verdicts(ctx, result, _s41_leg({"S3PutObject": 1}), _s41_leg({"CASBlobPut": 3}), 10)
    statuses = {v.name: v.status for v in result.verdicts}
    expected = "pass" if shape == compat.OLD else SKIPPED
    assert statuses["(d) HEAD-before-PUT dedup-gate share"] == expected
    assert statuses["(e) S3 op budget (CA leg)"] == expected


def test_s09_counter_reads_the_lower_bound_of_a_gap():
    from scenarios.cards import s09_s11_mutations as s09

    assert s09._counter({"CASBlobPut": 2}, "CASBlobPut") == 2
    assert s09._counter(compat.UnmeasuredCounters("ch2: x", {"CASBlobPut": 3}), "CASBlobPut") == 3


@pytest.mark.parametrize("shape", [compat.OLD, compat.NEW])
def test_s15_event_totals_count_mapped_types(shape):
    from scenarios.cards import s15_s18_shards_lifecycle as s15

    compat._shapes.clear()
    cluster = Cluster(Node(shape, {}))
    events = {"per_node": {"ch1": {"by_event_type": {"ref_drop": 2}}, "ch2": {"by_event_type": {"ref_drop": 1}}}}
    totals = s15._event_totals(cluster, events, ("ref_drop", "ref_publish"))
    assert totals["ref_drop"] == 3
    if shape == compat.OLD:
        assert totals["ref_publish"] == 0
    else:
        assert totals["ref_publish"].startswith("not counted: ref_publish has no successor")


@pytest.mark.parametrize("card", ["s28_s33_corner.S30", "s34_s35_d1_churn.S34"])
@pytest.mark.parametrize("shape", [compat.OLD, compat.NEW])
def test_gc_batch_stops_at_an_idle_round(monkeypatch, card, shape):
    import importlib

    module_name, class_name = card.split(".")
    module = importlib.import_module(f"scenarios.cards.{module_name}")
    cls = getattr(module, class_name)
    rounds = []
    monkeypatch.setattr(module.gc_mod, "gc_drive_round", lambda cl, log_fn=None: rounds.append(1))
    monkeypatch.setattr(cls, "_count_root_dirs", staticmethod(lambda: 3))
    compat._shapes.clear()
    cl = Cluster(Node(shape, {"system.events": "CASRootList\t1", compat.REQUEST_CELLS_QUERY: ""}))
    last = cls._measure_gc_batch(SimpleNamespace(log=print), cl, 7)
    assert len(rounds) == 1 and last["drain_rounds"] == 1
    assert last["CASRootGet"] == 0 and last["root_dirs"] == 3 and last["after_iter"] == 7
