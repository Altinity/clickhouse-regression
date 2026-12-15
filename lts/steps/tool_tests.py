"""Run a tool's own test suite in a runner container and report each test."""

import glob
import os
import shutil

from testflows.core import *

from lts.steps.docker import (
    build_runner_image,
    run_container,
    suite_results_dir,
    tail,
)
from lts.steps.junit import report_junit_results
from lts.steps.server_log import SERVER_LOGS, check_server_log


def _for_feature(value, name):
    """Return ``value[name]`` for a per-feature dict, otherwise ``value``."""
    return value[name] if isinstance(value, dict) else value


def run_tool_tests(
    suite,
    configs_dir,
    env,
    build_args=None,
    mounts=None,
    docker_args=None,
    timeout=None,
    xml_glob="junit.xml",
    strip_prefix="",
    min_tests=1,
    max_skipped=None,
    ok_exit_codes=(0,),
    server_log=True,
):
    """Build ``configs_dir`` into a runner image, run it, and report its JUnit XML
    as features and scenarios nested under the current test.

    The runner writes JUnit XML under ``/results``, which is mounted from
    ``lts/_instances/<suite>``; ``xml_glob`` is relative to that directory.
    A dict ``{feature: glob}`` reports each glob under its own feature, and
    ``min_tests`` and ``max_skipped`` may then be dicts with the same keys.
    The build and test output go to ``lts/_instances/<suite>/logs``.
    ``mounts`` maps host paths (created if missing) or named volumes to
    container paths. The runner exits with the test tool's exit code, and the
    suite fails if it is not in ``ok_exit_codes``, because an internal error
    or a crash can leave partial JUnit XML in which every test passed.
    With ``server_log``, the runner copies the server logs to ``logs/`` and the
    error log is checked as the scenario ``clickhouse server log``; suites
    without a server in the runner turn it off.
    """
    results_dir = suite_results_dir(suite)
    for entry in os.listdir(results_dir):
        path = os.path.join(results_dir, entry)
        if entry == "logs":
            continue
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
        else:
            os.remove(path)
    for host_path in mounts or {}:
        if os.path.isabs(host_path) and not os.path.exists(host_path):
            os.makedirs(host_path)
    logs_dir = os.path.join(results_dir, "logs")
    for name in SERVER_LOGS:
        if os.path.exists(os.path.join(logs_dir, name)):
            os.remove(os.path.join(logs_dir, name))
    image = f"lts-{suite}-runner"

    with Given("runner image is built"):
        build_runner_image(
            context_dir=configs_dir,
            tag=image,
            build_args=build_args,
            log_path=os.path.join(logs_dir, "build.log"),
        )

    # And after Given makes this a setup step too. TestFlows never skips
    # setup steps, so --only can select single tests.
    with And("the tool's tests run in the runner container"):
        exitcode = run_container(
            image=image,
            name=f"lts-{suite}-{os.getpid()}",
            log_path=os.path.join(logs_dir, "test.log"),
            env=env,
            mounts={results_dir: "/results", **(mounts or {})},
            docker_args=docker_args,
            timeout=timeout,
        )

    globs = xml_glob if isinstance(xml_glob, dict) else {None: xml_glob}
    try:
        patterns = {
            name: os.path.join(results_dir, pattern) for name, pattern in globs.items()
        }
        if not any(glob.glob(pattern) for pattern in patterns.values()):
            fail(
                f"the runner wrote no JUnit XML ({', '.join(patterns.values())}), "
                "so the tests did not run. "
                f"Tail of {os.path.join(logs_dir, 'test.log')}:\n"
                + tail(os.path.join(logs_dir, "test.log"))
            )

        for name, pattern in patterns.items():
            if not glob.glob(pattern) and _for_feature(min_tests, name) == 0:
                note(f"no JUnit XML for {name}, none required")
                continue
            report = dict(
                xml_glob=pattern,
                strip_prefix=strip_prefix,
                min_tests=_for_feature(min_tests, name),
                max_skipped=_for_feature(max_skipped, name),
            )
            if name is None:
                report_junit_results(**report)
            else:
                with Feature(name, flags=TE):
                    report_junit_results(**report)
    finally:
        if server_log:
            Scenario(test=check_server_log)(logs_dir=logs_dir)

    if exitcode not in ok_exit_codes:
        fail(
            f"the runner exited with code {exitcode}, expected one of {list(ok_exit_codes)}. "
            f"Tail of {os.path.join(logs_dir, 'test.log')}:\n"
            + tail(os.path.join(logs_dir, "test.log"))
        )
