"""Reusable steps for setting up and tearing down the Grafana + ClickHouse environment."""

import os
import subprocess
import time
import urllib.request

from testflows.core import *

from lts.steps.docker import (
    compose_command,
    compose_container,
    compose_down,
    save_compose_logs,
    suite_results_dir,
)

# Unique per run, so that two runs on one Docker host neither share nor tear
# down each other's containers, networks and volumes.
PROJECT_NAME = f"grafana-lts-{os.getpid()}"

# configs/init_schema.sql seeds default.test_grafana with this many rows, one
# every 10 seconds back from startup.
SEEDED_ROWS = 100


def _compose_cmd(compose_file):
    """Return the base docker compose command list."""
    return compose_command() + ["-f", compose_file, "-p", PROJECT_NAME]


@TestStep(Given)
def grafana_environment(
    self,
    configs_dir,
    clickhouse_image,
    grafana_version="latest",
    grafana_plugin_version="3.4.9",
    selenium_version="4.40.0",
):
    """Start the Grafana + ClickHouse + Selenium Docker Compose environment.

    Yields after services are up; tears down on exit.
    """
    compose_file = os.path.join(configs_dir, "docker-compose.yml")

    env = os.environ.copy()
    # The full reference, so registry ports and digests survive.
    env["CLICKHOUSE_IMAGE"] = clickhouse_image
    env["GRAFANA_VERSION"] = grafana_version
    env["GRAFANA_PLUGIN_VERSION"] = grafana_plugin_version
    env["SELENIUM_VERSION"] = selenium_version

    self.context.grafana_compose_file = compose_file
    self.context.grafana_compose_env = env

    note(
        f"Starting environment: ClickHouse={clickhouse_image}, "
        f"Grafana={grafana_version}, Plugin={grafana_plugin_version}"
    )

    try:
        result = subprocess.run(
            _compose_cmd(compose_file) + ["up", "-d", "--wait"],
            cwd=configs_dir,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=1800,
        )
    except subprocess.TimeoutExpired:
        fail("docker compose up -d --wait did not finish within 30 minutes")
    if result.returncode != 0:
        note(f"stdout: {result.stdout}")
        note(f"stderr: {result.stderr}")
        fail(f"docker compose up failed with exit code {result.returncode}")

    try:
        yield
    finally:
        note("Tearing down Grafana environment")
        logs_dir = os.path.join(suite_results_dir("grafana"), "logs")
        save_compose_logs(_compose_cmd(compose_file), env, logs_dir)
        compose_down(_compose_cmd(compose_file), env, logs_dir)


def clickhouse_container(context):
    """Return the container ID of the ClickHouse service of the environment
    that ``grafana_environment`` started in ``context``."""
    return compose_container(
        _compose_cmd(context.grafana_compose_file),
        context.grafana_compose_env,
        "clickhouse",
    )


def _get_compose_service_host_port(compose_file, env, service, container_port):
    """Discover the ephemeral host port mapped to ``service:container_port``."""
    result = subprocess.run(
        _compose_cmd(compose_file) + ["port", service, str(container_port)],
        env=env,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        fail(
            f"Failed to discover host port for {service}:{container_port}: "
            f"{result.stderr}"
        )
    return result.stdout.strip()


def _get_selenium_host_port(compose_file, env):
    """Backwards-compatible alias used elsewhere in this module."""
    return _get_compose_service_host_port(compose_file, env, "selenium", 4444)


@TestStep(Given)
def wait_for_grafana(self, timeout=180):
    """Wait until Grafana health endpoint responds.

    The ``grafana/grafana`` image does not ship ``curl``, so probing
    via ``docker compose exec`` is unreliable. Instead, we discover the host
    port mapped to Grafana's container port 3000 and probe it from the host.
    Falls back to a docker-exec wget probe if no host port is published.
    """
    compose_file = self.context.grafana_compose_file
    env = self.context.grafana_compose_env

    addr = ""
    try:
        addr = _get_compose_service_host_port(compose_file, env, "grafana", 3000)
    except Exception:
        addr = ""

    deadline = time.time() + timeout
    if addr:
        health_url = f"http://{addr}/api/health"
        note(f"Probing Grafana health at {health_url}")
        while time.time() < deadline:
            try:
                resp = urllib.request.urlopen(health_url, timeout=5)
                if resp.status == 200:
                    note("Grafana is healthy")
                    return
            except Exception:
                pass
            time.sleep(5)
        fail(f"Grafana did not become healthy within {timeout}s")

    note(
        "Grafana port 3000 is not published to the host; falling back to "
        "in-container wget probe"
    )
    while time.time() < deadline:
        result = subprocess.run(
            _compose_cmd(compose_file)
            + [
                "exec",
                "-T",
                "grafana",
                "wget",
                "-q",
                "-O",
                "-",
                "http://localhost:3000/api/health",
            ],
            env=env,
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            note("Grafana is healthy")
            return
        time.sleep(5)
    fail(f"Grafana did not become healthy within {timeout}s")


@TestStep(Given)
def wait_for_selenium(self, timeout=120):
    """Wait until Selenium Grid is ready and store its URL in context."""
    compose_file = self.context.grafana_compose_file
    env = self.context.grafana_compose_env

    addr = _get_selenium_host_port(compose_file, env)
    selenium_url = f"http://{addr}"
    status_url = f"{selenium_url}/wd/hub/status"

    note(f"Selenium Grid mapped to {selenium_url}")

    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            resp = urllib.request.urlopen(status_url, timeout=5)
            if resp.status == 200:
                note("Selenium Grid is ready")
                self.context.selenium_url = selenium_url
                return
        except Exception:
            pass
        time.sleep(5)
    fail(f"Selenium Grid did not become ready within {timeout}s")


@TestStep(Given)
def wait_for_clickhouse_via_grafana(self, timeout=60):
    """Verify ClickHouse is reachable from the Docker network.

    First ensures ClickHouse itself is healthy (exec into the ClickHouse
    container), then verifies Grafana can reach it via the Docker network.
    """
    compose_file = self.context.grafana_compose_file
    env = self.context.grafana_compose_env

    deadline = time.time() + timeout

    # First: make sure ClickHouse is healthy by querying it directly
    while time.time() < deadline:
        result = subprocess.run(
            _compose_cmd(compose_file)
            + [
                "exec",
                "-T",
                "clickhouse",
                "clickhouse-client",
                "--query",
                "SELECT 1",
            ],
            env=env,
            capture_output=True,
            text=True,
        )
        if result.returncode == 0 and "1" in result.stdout:
            note("ClickHouse is healthy (direct exec)")
            break
        note(
            f"ClickHouse not ready: rc={result.returncode} "
            f"stdout={result.stdout.strip()!r} stderr={result.stderr.strip()[:200]!r}"
        )
        time.sleep(3)
    else:
        fail(f"ClickHouse container not healthy within {timeout}s")

    # Second: verify Grafana can reach ClickHouse over the network
    while time.time() < deadline:
        result = subprocess.run(
            _compose_cmd(compose_file)
            + [
                "exec",
                "-T",
                "grafana",
                "wget",
                "-q",
                "-O",
                "-",
                "--timeout=5",
                "http://clickhouse:8123/?query=SELECT+1",
            ],
            env=env,
            capture_output=True,
            text=True,
        )
        if result.returncode == 0 and "1" in result.stdout:
            note("ClickHouse is reachable from Grafana container")
            return
        note(
            f"Grafana->ClickHouse probe: rc={result.returncode} "
            f"stdout={result.stdout.strip()!r} stderr={result.stderr.strip()[:200]!r}"
        )
        time.sleep(3)
    fail(f"ClickHouse not reachable from Grafana within {timeout}s")
