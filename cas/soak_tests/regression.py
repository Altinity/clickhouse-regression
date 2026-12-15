#!/usr/bin/env python3
"""CAS soak rewrite — TestFlows suite, separate from cas/soak.

Do not import cas.soak. Do not wrap python -m soak.run.

Examples:
  python3 cas/soak_tests/regression.py --clickhouse <deb-or-binary> --local --suite smoke
  python3 cas/soak_tests/regression.py --local --suite unit
  python3 cas/soak_tests/regression.py --clickhouse <deb-or-binary> --local --suite primitives
  python3 cas/soak_tests/regression.py --clickhouse <deb-or-binary> --local --suite phase1
  python3 cas/soak_tests/regression.py --clickhouse <deb-or-binary> --local --suite phase2
  python3 cas/soak_tests/regression.py --clickhouse <deb-or-binary> --local --suite scenarios --scenario S01
  python3 cas/soak_tests/regression.py --clickhouse <deb-or-binary> --local --suite scenarios --scenario P0 --scenario-scale dev
"""

import os
import sys
from testflows.core import *

append_path(sys.path, "../..")

from helpers.cluster import create_cluster
from helpers.argparser import (
    argparser_minio,
    CaptureClusterArgs,
    CaptureMinioArgs,
)
from helpers.common import experimental_analyzer

from cas.soak_tests.features import IMPLEMENTED_SUITES, LIVE_SUITES
from cas.soak_tests.oracle.scenario import parse_param_overrides
from cas.soak_tests.steps.cas_log import dump_cas_logs
from cas.soak_tests.steps.disk_capture import start_disk_sampler
from cas.soak_tests.steps.host_capture import start_host_sampler
from cas.soak_tests.steps.io_limit import apply_write_limit
from cas.soak_tests.steps.live_upload import start_live_upload
from cas.soak_tests.steps.reset import cleanup
from cas.soak_tests.steps.store_capture import dump_store_logs, start_store_sampler

_SUITE_DIR = os.path.dirname(os.path.abspath(__file__))


xfails = {}
ffails = {}


def argparser(parser):
    argparser_minio(parser)
    parser.add_argument(
        "--suite",
        type=str,
        default="smoke",
        help=(
            "Comma-separated suites: smoke, unit, primitives, phase1, phase2, "
            "phase3, scenarios, all. Default: smoke. Unimplemented suites skip."
        ),
    )
    parser.add_argument("--seed", type=int, default=1, help="Deterministic soak seed")
    parser.add_argument(
        "--phase1-ops",
        type=int,
        default=200,
        dest="phase1_ops",
        help="Phase 1 ledger length (default 200)",
    )
    parser.add_argument(
        "--phase1-checkpoint-every",
        type=int,
        default=50,
        dest="phase1_checkpoint_every",
        help="Phase 1 checkpoint interval in ops (default 50)",
    )
    parser.add_argument(
        "--phase1-workers",
        type=int,
        default=6,
        dest="phase1_workers",
        help="Phase 1 concurrent INSERT/OPTIMIZE workers (default 6)",
    )
    parser.add_argument(
        "--chaos-seed",
        type=int,
        default=None,
        dest="chaos_seed",
        help="Phase 2 chaos schedule seed (default: same as --seed)",
    )
    parser.add_argument(
        "--chaos-interval",
        type=int,
        default=90,
        dest="chaos_interval",
        help="Phase 2/3 mean inter-fault interval in seconds (default 90)",
    )
    parser.add_argument(
        "--phase3-duration",
        type=str,
        default="15m",
        dest="phase3_duration",
        help="Phase 3 wall-clock duration (default 15m; use 24h for full soak)",
    )
    parser.add_argument(
        "--min-ops-between-mutations",
        type=int,
        default=80,
        dest="min_ops_between_mutations",
        help="Phase 3 mutation thinning gap (default 80; 0 disables)",
    )
    parser.add_argument(
        "--no-chaos",
        action="store_true",
        dest="no_chaos",
        help="Phase 3: empty chaos schedule, including the converge restart",
    )
    parser.add_argument(
        "--scenario",
        type=str,
        default="S01",
        help="Scenario filter: name, P0/P1/P2, comma list, or all (default S01)",
    )
    parser.add_argument(
        "--ch-write-limit-mbps",
        type=int,
        default=0,
        dest="ch_write_limit_mbps",
        help=(
            "Cap each ClickHouse node's disk writes at this many MB/s (cgroup v2 io.max). "
            "0 disables it (default). See steps/io_limit.py for the caveat."
        ),
    )
    parser.add_argument(
        "--scenario-param",
        action="append",
        default=None,
        dest="scenario_params",
        metavar="KEY=VALUE",
        help=(
            "Override one scenario parameter, repeatable, e.g. --scenario-param blob_mib=5120. "
            "Applies to every selected card that has the key. Lets a CI dispatch change a "
            "size without a code change."
        ),
    )
    parser.add_argument(
        "--no-cleanup-between",
        action="store_true",
        default=False,
        dest="no_cleanup_between",
        help=(
            "Skip the cluster and data reset after every phase and scenario "
            "(steps/reset.py). On by default so one scenario cannot fill the disk "
            "for the next. Turn it off for a quick local run."
        ),
    )
    parser.add_argument(
        "--scenario-scale",
        type=str,
        default="dev",
        dest="scenario_scale",
        choices=("dev", "ci", "full"),
        help="Scenario scale profile (default dev)",
    )


def _parse_suites(raw: str):
    parts = [p.strip().lower() for p in raw.split(",") if p.strip()]
    if "all" in parts:
        return ["smoke", "unit", "primitives", "phase1", "phase2", "phase3", "scenarios"]
    return parts


def _needs_cluster(suites):
    return any(s in suites for s in LIVE_SUITES)


@TestModule
@Name("cas soak tests")
@FFails(ffails)
@XFails(xfails)
@ArgumentParser(argparser)
@CaptureClusterArgs
@CaptureMinioArgs
def regression(
    self,
    cluster_args,
    clickhouse_version,
    stress=None,
    with_analyzer=False,
    minio_args=None,
    suite="smoke",
    seed=1,
    phase1_ops=200,
    phase1_checkpoint_every=50,
    phase1_workers=6,
    chaos_seed=None,
    chaos_interval=90,
    phase3_duration="15m",
    min_ops_between_mutations=80,
    no_chaos=False,
    scenario="S01",
    scenario_scale="dev",
    ch_write_limit_mbps=0,
    scenario_params=None,
    no_cleanup_between=False,
):
    """Independent TestFlows rewrite of CAS soak. See features.py for port stages."""
    suites = _parse_suites(suite)

    self.context.clickhouse_version = clickhouse_version
    self.context.soak_seed = seed
    self.context.phase1_ops = phase1_ops
    self.context.phase1_checkpoint_every = phase1_checkpoint_every
    self.context.phase1_workers = phase1_workers
    self.context.chaos_seed = seed if chaos_seed is None else chaos_seed
    self.context.chaos_interval = chaos_interval
    self.context.phase3_duration = phase3_duration
    self.context.min_ops_between_mutations = min_ops_between_mutations
    self.context.no_chaos = no_chaos
    self.context.scenario = scenario
    self.context.scenario_scale = scenario_scale
    self.context.cleanup_between = not no_cleanup_between
    self.context.scenario_params = parse_param_overrides(scenario_params)
    if self.context.scenario_params:
        note(f"scenario parameter overrides: {self.context.scenario_params}")
    if stress is not None:
        self.context.stress = stress

    minio_root_user = minio_args["minio_root_user"].value
    minio_root_password = minio_args["minio_root_password"].value
    self.context.minio_root_user = minio_root_user
    self.context.minio_root_password = minio_root_password

    if _needs_cluster(suites):
        nodes = {"clickhouse": ("clickhouse1", "clickhouse2")}
        with Given("docker-compose cluster (soak_tests_env)"):
            cluster = create_cluster(
                **cluster_args,
                nodes=nodes,
                configs_dir=current_dir(),
                environ={
                    "MINIO_ROOT_USER": minio_root_user,
                    "MINIO_ROOT_PASSWORD": minio_root_password,
                },
            )
            self.context.cluster = cluster

        self.context.node = cluster.node("clickhouse1")
        self.context.node2 = cluster.node("clickhouse2")
        self.context.nodes = [self.context.node, self.context.node2]

        with And("enable or disable experimental analyzer if needed"):
            for node in self.context.nodes:
                experimental_analyzer(node=node, with_analyzer=with_analyzer)

    store_sampler = None
    disk_sampler = None
    host_sampler = None
    live_upload = None
    if getattr(self.context, "cluster", None) is not None:
        capture_dir = os.path.join(_SUITE_DIR, "store_capture")
        store_sampler = start_store_sampler(capture_dir)
        disk_sampler = start_disk_sampler(capture_dir)
        host_sampler = start_host_sampler(capture_dir)
        live_upload = start_live_upload(capture_dir)
        note(f"live upload of store_capture: {live_upload.last_status}")
        for status in apply_write_limit(
            ch_write_limit_mbps,
            ("clickhouse1", "clickhouse2"),
            os.path.join(_SUITE_DIR, "_instances"),
        ):
            note(status)

    dispatch = {
        "smoke": "feature_smoke",
        "unit": "feature_unit",
        "primitives": "feature_primitives",
        "phase1": "feature_phase1",
        "phase2": "feature_phase2",
        "phase3": "feature_phase3",
        "scenarios": "feature_scenarios",
    }
    try:
        for name in suites:
            feature = dispatch.get(name)
            if feature is None:
                fail(f"unknown suite {name!r}; expected one of {', '.join(dispatch)}")
            Feature(run=load("cas.soak_tests.features", feature))
            # Scenario cards clean up after themselves. Every other live phase
            # leaves tables, pool data and local scratch behind.
            if (
                name in LIVE_SUITES
                and name != "scenarios"
                and self.context.cleanup_between
                and getattr(self.context, "cluster", None) is not None
            ):
                line, _problems = cleanup(self.context, f"after {name}")
                note(line)

        note(f"implemented suites: {', '.join(IMPLEMENTED_SUITES)}")
    finally:
        # The cluster step drops the data volume when this module returns.
        # cas_log is on that volume, so the dump has to happen here.
        if host_sampler is not None:
            host_sampler.stop()
        if disk_sampler is not None:
            disk_sampler.stop()
        if store_sampler is not None:
            store_sampler.stop()
            try:
                for status in dump_store_logs(os.path.join(_SUITE_DIR, "store_capture")):
                    note(f"store_capture {status}")
            except Exception as e:
                note(f"store_capture dump failed: {e}")
        if live_upload is not None and live_upload.enabled:
            note(f"live upload of store_capture, final sync: {live_upload.stop()}")
        if getattr(self.context, "cluster", None) is not None:
            try:
                for node, status in dump_cas_logs(os.path.join(_SUITE_DIR, "cas_log")):
                    note(f"cas_log {node}: {status}")
            except Exception as e:
                note(f"cas_log dump failed: {e}")


if main():
    regression()
