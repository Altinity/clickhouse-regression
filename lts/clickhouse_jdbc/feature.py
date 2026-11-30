"""clickhouse-jdbc sub-suite feature loaded by the LTS orchestrator."""

import os
import subprocess

from testflows.core import *

from lts.clickhouse_jdbc.requirements.requirements import (
    SRS_105_ClickHouse_JDBC_Driver_clickhouse_jdbc_LTS_Testing,
    RQ_SRS_105_ClickHouseJDBC_TestSuite,
    RQ_SRS_105_ClickHouseJDBC_Compatibility_LTS,
)
from lts.steps.docker import pull_image, suite_results_dir
from lts.steps.tool_tests import run_tool_tests


@TestScenario
@Name("clickhouse image")
def check_started_images(self, images_log, clickhouse_image):
    """Check that the tests started ClickHouse from ``clickhouse_image`` and
    from no other ClickHouse image. The test harness picks the image from
    options that have changed between releases, and falls back to upstream
    ``clickhouse/clickhouse-server`` without an error."""
    with open(images_log) as log:
        images = sorted(set(log.read().split()))
    note(f"images of the containers Testcontainers started: {images}")
    if clickhouse_image not in images:
        fail(f"no container was started from {clickhouse_image}; started: {images}")
    others = [image for image in images if "clickhouse" in image and image != clickhouse_image]
    if others:
        fail(f"containers were also started from other ClickHouse images: {others}")


@TestFeature
@Name("clickhouse-jdbc")
@Specifications(SRS_105_ClickHouse_JDBC_Driver_clickhouse_jdbc_LTS_Testing)
@Requirements(
    RQ_SRS_105_ClickHouseJDBC_TestSuite("1.0"),
    RQ_SRS_105_ClickHouseJDBC_Compatibility_LTS("1.0"),
)
def feature(self, release="v0.11.2", maven_args="", timeout=7200):
    """Run the tests of the clickhouse-jdbc (V1) and jdbc-v2 (V2) modules of
    clickhouse-java at tag ``release`` and report each test, under ``v1`` and
    ``v2``.

    The tests start ClickHouse from the image themselves through the host
    Docker socket, so the runner uses the host network, and its work
    directory is mounted at the same path on the host and in the container.
    ``maven_args`` is appended to ``mvn verify``, for example
    ``-Dtest=ClickHouseConnectionTest -Dit.test=ClickHouseConnectionTest``.
    """
    clickhouse_image = self.context.clickhouse_image
    results_dir = suite_results_dir("clickhouse_jdbc")
    work_dir = os.path.join(results_dir, "work")
    images_log = os.path.join(results_dir, "logs", "testcontainers-images.log")

    with Given("the ClickHouse image is pulled"):
        pull_image(image=clickhouse_image)

    docker_api_version = subprocess.run(
        ["docker", "version", "--format", "{{.Server.APIVersion}}"],
        capture_output=True,
        text=True,
    ).stdout.strip()
    note(f"host Docker API version: {docker_api_version}")

    # The image of every container Testcontainers starts during the run.
    with open(images_log, "w") as log:
        events = subprocess.Popen(
            [
                "docker", "events",
                "--filter", "type=container",
                "--filter", "event=start",
                "--filter", "label=org.testcontainers=true",
                "--format", "{{.Actor.Attributes.image}}",
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
        )
    try:
        run_tool_tests(
            suite="clickhouse_jdbc",
            configs_dir=os.path.join(os.path.dirname(os.path.abspath(__file__)), "configs"),
            env={
                "RELEASE": release,
                "CLICKHOUSE_IMAGE": clickhouse_image,
                "WORK_DIR": work_dir,
                "JDBC_MAVEN_ARGS": maven_args,
                "TESTCONTAINERS_HOST_OVERRIDE": "localhost",
                "DOCKER_API_VERSION": docker_api_version,
            },
            mounts={
                work_dir: work_dir,
                "/var/run/docker.sock": "/var/run/docker.sock",
                "lts-maven-cache": "/root/.m2",
            },
            docker_args=["--network", "host"],
            timeout=timeout,
            xml_glob={
                "v1": "reports/clickhouse-jdbc/*.xml",
                "v2": "reports/jdbc-v2/*.xml",
            },
            strip_prefix="com.clickhouse.",
            # v0.11.2 on 26.8: V1 361 tests, none skipped (v0.9.9 on 26.3: 320);
            # V2 2803 tests, 21 skipped: the *DatabaseMetaDataWithEmptyFormatTest
            # classes throw SkipException for the tests they cannot run.
            # --jdbc-maven-args usually selects a subset, so the guards are relaxed.
            min_tests={"v1": 0, "v2": 0} if maven_args else {"v1": 300, "v2": 2600},
            max_skipped=None if maven_args else {"v1": 5, "v2": 25},
            # The servers are Testcontainers containers, removed by the tests.
            server_log=False,
        )
    finally:
        events.terminate()
        events.wait(timeout=30)
        Scenario(test=check_started_images)(
            images_log=images_log, clickhouse_image=clickhouse_image
        )
