"""Altinity Grafana ClickHouse plugin sub-suite feature loaded by the LTS orchestrator."""

import os

from testflows.core import *

from lts.steps.docker import reset_suite_results_dir, suite_results_dir
from lts.steps.server_log import check_server_log, copy_server_logs

from lts.grafana.requirements.requirements import (
    SRS_102_Altinity_Grafana_ClickHouse_Plugin_LTS_Testing,
    RQ_SRS_102_Grafana_Environment,
    RQ_SRS_102_Grafana_Environment_SeleniumGrid,
)
from lts.grafana.steps.environment import (
    clickhouse_container,
    grafana_environment,
    wait_for_grafana,
    wait_for_selenium,
    wait_for_clickhouse_via_grafana,
)


@TestFeature
@Name("grafana")
@Specifications(SRS_102_Altinity_Grafana_ClickHouse_Plugin_LTS_Testing)
@Requirements(
    RQ_SRS_102_Grafana_Environment("1.0"),
    RQ_SRS_102_Grafana_Environment_SeleniumGrid("1.0"),
)
def feature(
    self,
    grafana_version="13.2.2",
    grafana_plugin_version="3.4.9",
    selenium_version="4.40.0",
):
    """Run Grafana plugin integration tests against a ClickHouse image."""
    reset_suite_results_dir("grafana")
    suite_dir = os.path.dirname(os.path.abspath(__file__))
    configs_dir = os.path.join(suite_dir, "configs")
    clickhouse_image = self.context.clickhouse_image

    self.context.configs_dir = configs_dir
    self.context.grafana_version = grafana_version
    self.context.grafana_plugin_version = grafana_plugin_version

    note(f"ClickHouse image: {clickhouse_image}")
    note(f"Grafana version: {grafana_version}")
    note(f"Grafana plugin version: {grafana_plugin_version}")

    with Given("Grafana and ClickHouse environment is up"):
        grafana_environment(
            configs_dir=configs_dir,
            clickhouse_image=clickhouse_image,
            grafana_version=grafana_version,
            grafana_plugin_version=grafana_plugin_version,
            selenium_version=selenium_version,
        )

    with And("Grafana is healthy"):
        wait_for_grafana()

    with And("Selenium Grid is ready"):
        wait_for_selenium()

    with And("ClickHouse is reachable from Grafana"):
        wait_for_clickhouse_via_grafana()

    try:
        Feature(run=load("lts.grafana.tests.login", "feature"))
        Feature(run=load("lts.grafana.tests.datasource_query", "feature"))
        Feature(run=load("lts.grafana.tests.dashboard_panel", "feature"))
    finally:
        logs_dir = os.path.join(suite_results_dir("grafana"), "logs")
        copy_server_logs(container=clickhouse_container(self.context), logs_dir=logs_dir)
        Scenario(test=check_server_log)(logs_dir=logs_dir)
