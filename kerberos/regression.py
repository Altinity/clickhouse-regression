#!/usr/bin/env python3
import os
import sys
from testflows.core import *
from platform import processor as current_cpu

append_path(sys.path, "..")

from helpers.cluster import create_cluster
from helpers.argparser import argparser, CaptureClusterArgs
from helpers.common import check_clickhouse_version, experimental_analyzer, check_with_msan
from kerberos.requirements.requirements import *

xfails = {
    "config/principal and realm specified/:": [
        (Fail, "https://github.com/ClickHouse/ClickHouse/issues/26197")
    ],
    # MSAN aborts on every kerberos request: bufferToString strips trailing
    # NUL bytes from opaque AP-REP tokens, causing krb5 ASN.1 decoder to read
    # uninitialized memory. Fixed upstream in CH#103114 (26.6), not backported to 26.3.
    "/kerberos/*": [
        (
            Fail,
            "https://github.com/ClickHouse/ClickHouse/pull/103114 - not backported to stable-26.3",
            lambda test: check_with_msan(test)
            and check_clickhouse_version("<26.6")(test),
        ),
        (
            Error,
            "https://github.com/ClickHouse/ClickHouse/pull/103114 - not backported to stable-26.3",
            lambda test: check_with_msan(test)
            and check_clickhouse_version("<26.6")(test),
        ),
    ],
}

ffails = {
    "/kerberos/multiple authentication methods with kerberos/kerberos with valid until and other authentication methods": (
        Skip,
        "valid until for multiple auth methods is not supported before 24.12",
        check_clickhouse_version("<24.12"),
    ),
    "/kerberos/multiple authentication methods with kerberos/multiple auth methods with kerberos": (
        Skip,
        "multiple auth methods are not supported before 24.9",
        check_clickhouse_version("<24.9"),
    ),
    "/kerberos/multiple authentication methods with kerberos/add kerberos auth to existing user": (
        Skip,
        "multiple auth methods are not supported before 24.9",
        check_clickhouse_version("<24.9"),
    ),
    "/kerberos/multiple authentication methods with kerberos/revoke kerberos auth from existing user": (
        Skip,
        "multiple auth methods are not supported before 24.9",
        check_clickhouse_version("<24.9"),
    ),
    "/kerberos/multiple authentication methods with kerberos/kerberos with valid until": (
        Skip,
        "valid until was introduced in 23.9",
        check_clickhouse_version("<23.9"),
    ),
}


@TestModule
@Name("kerberos")
@ArgumentParser(argparser)
@Requirements(RQ_SRS_016_Kerberos("1.0"))
@XFails(xfails)
@FFails(ffails)
@CaptureClusterArgs
def regression(
    self,
    cluster_args,
    clickhouse_version,
    stress=None,
    with_analyzer=False,
):
    """ClickHouse Kerberos authentication test regression module."""
    nodes = {
        "clickhouse": ("clickhouse1", "clickhouse2", "clickhouse3"),
        "kerberos": ("kerberos",),
    }

    self.context.clickhouse_version = clickhouse_version

    if stress is not None:
        self.context.stress = stress

    folder_name = os.path.basename(current_dir())
    if current_cpu() == "aarch64":
        env = f"{folder_name}_env_arm64"
    else:
        env = f"{folder_name}_env"
    self.context.env = env

    with Given("docker-compose cluster"):
        cluster = create_cluster(
            **cluster_args,
            nodes=nodes,
            configs_dir=current_dir(),
        )
        self.context.cluster = cluster

    with And("I enable or disable experimental analyzer if needed"):
        for node in nodes["clickhouse"]:
            experimental_analyzer(node=cluster.node(node), with_analyzer=with_analyzer)

    Feature(run=load("kerberos.tests.generic", "generic"), flags=TE)
    Feature(run=load("kerberos.tests.config", "config"), flags=TE)
    Feature(run=load("kerberos.tests.parallel", "parallel"), flags=TE)
    Feature(
        run=load("kerberos.tests.with_other_auth_methods", "feature"),
        flags=TE,
    )


if main():
    regression()
