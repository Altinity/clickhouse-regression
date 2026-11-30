"""clickhouse-sqlalchemy sub-suite feature loaded by the LTS orchestrator."""

import os

from testflows.core import *

from lts.clickhouse_sqlalchemy.requirements.requirements import (
    SRS_104_ClickHouse_SQLAlchemy_Dialect_clickhouse_sqlalchemy_LTS_Testing,
    RQ_SRS_104_ClickHouseSQLAlchemy_TestSuite,
    RQ_SRS_104_ClickHouseSQLAlchemy_Compatibility_LTS,
)
from lts.steps.tool_tests import run_tool_tests


@TestFeature
@Name("clickhouse-sqlalchemy")
@Specifications(SRS_104_ClickHouse_SQLAlchemy_Dialect_clickhouse_sqlalchemy_LTS_Testing)
@Requirements(
    RQ_SRS_104_ClickHouseSQLAlchemy_TestSuite("1.0"),
    RQ_SRS_104_ClickHouseSQLAlchemy_Compatibility_LTS("1.0"),
)
def feature(self, release="0.3.2", driver_release="0.2.10", timeout=3600):
    """Run the clickhouse-sqlalchemy test suite at tag ``release``, with
    clickhouse-driver ``driver_release``, against the ClickHouse image and
    report each test."""
    run_tool_tests(
        suite="clickhouse_sqlalchemy",
        configs_dir=os.path.join(os.path.dirname(os.path.abspath(__file__)), "configs"),
        build_args={"CLICKHOUSE_IMAGE": self.context.clickhouse_image},
        env={"RELEASE": release, "CLICKHOUSE_DRIVER_RELEASE": driver_release},
        timeout=timeout,
        # 0.3.2 on 26.3: 406 tests, none skipped.
        min_tests=390,
        max_skipped=5,
        # pytest exits with 1 when some tests failed; 2-5 mean it did not run properly
        ok_exit_codes=(0, 1),
    )
