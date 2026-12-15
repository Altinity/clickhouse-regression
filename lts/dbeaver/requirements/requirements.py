# These requirements were auto generated
# from software requirements specification (SRS)
# document by TestFlows v2.0.250110.1002922.
# Do not edit by hand but re-generate instead
# using 'tfs requirements generate' command.
from testflows.core import Specification
from testflows.core import Requirement

Heading = Specification.Heading

RQ_SRS_106_DBeaver_Driver = Requirement(
    name="RQ.SRS-106.DBeaver.Driver",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "The smoke checks SHALL use the ClickHouse JDBC driver and httpclient5 versions\n"
        "that the DBeaver ClickHouse plugin (`org.jkiss.dbeaver.ext.clickhouse/plugin.xml`)\n"
        "declares at the tested DBeaver release tag.\n"
        "\n"
    ),
    link=None,
    level=3,
    num="4.1.1",
)

RQ_SRS_106_DBeaver_SmokeChecks = Requirement(
    name="RQ.SRS-106.DBeaver.SmokeChecks",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "The following SHALL work against a ClickHouse server started from the LTS image:\n"
        "\n"
        "* connecting over HTTP and reading the server version with `SELECT VERSION()`\n"
        "* creating a dataset (database, MergeTree table and 100 rows) from the SQL editor\n"
        "* listing databases, table engines, tables and columns in the navigator\n"
        "* reading database and table statistics from `system.parts`\n"
        "* showing a table's DDL with `SHOW CREATE TABLE`\n"
        "* querying the dataset with `count()`, aggregates, `WHERE`, `GROUP BY`,\n"
        "  `ORDER BY ... LIMIT` and `ARRAY JOIN`, with exact expected results\n"
        "* reading rows of common types in the data editor\n"
        "* inserting rows with a batched prepared statement\n"
        "\n"
    ),
    link=None,
    level=3,
    num="4.2.1",
)

RQ_SRS_106_DBeaver_Compatibility_LTS = Requirement(
    name="RQ.SRS-106.DBeaver.Compatibility.LTS",
    version="1.0",
    priority=None,
    group=None,
    type=None,
    uid=None,
    description=(
        "The JDBC driver bundled with DBeaver and the SQL DBeaver sends SHALL be\n"
        "verified to work against the current Altinity ClickHouse LTS build.\n"
        "\n"
        "[DBeaver]: https://github.com/dbeaver/dbeaver\n"
    ),
    link=None,
    level=3,
    num="4.3.1",
)

SRS_106_DBeaver_JDBC_Compatibility_Smoke_Testing = Specification(
    name="SRS-106 DBeaver JDBC Compatibility Smoke Testing",
    description=None,
    author=None,
    date=None,
    status=None,
    approved_by=None,
    approved_date=None,
    approved_version=None,
    version=None,
    group=None,
    type=None,
    link=None,
    uid=None,
    parent=None,
    children=None,
    headings=(
        Heading(name="Introduction", level=1, num="1"),
        Heading(name="Terminology", level=1, num="2"),
        Heading(name="How the Tests Work", level=1, num="3"),
        Heading(name="Driver Selection", level=2, num="3.1"),
        Heading(name="ClickHouse Server", level=2, num="3.2"),
        Heading(name="Checks", level=2, num="3.3"),
        Heading(name="Expected Results", level=2, num="3.4"),
        Heading(name="Reporting", level=2, num="3.5"),
        Heading(name="Requirements", level=1, num="4"),
        Heading(name="Driver", level=2, num="4.1"),
        Heading(name="RQ.SRS-106.DBeaver.Driver", level=3, num="4.1.1"),
        Heading(name="Smoke Checks", level=2, num="4.2"),
        Heading(name="RQ.SRS-106.DBeaver.SmokeChecks", level=3, num="4.2.1"),
        Heading(name="Compatibility", level=2, num="4.3"),
        Heading(name="RQ.SRS-106.DBeaver.Compatibility.LTS", level=3, num="4.3.1"),
    ),
    requirements=(
        RQ_SRS_106_DBeaver_Driver,
        RQ_SRS_106_DBeaver_SmokeChecks,
        RQ_SRS_106_DBeaver_Compatibility_LTS,
    ),
    content=r"""
# SRS-106 DBeaver JDBC Compatibility Smoke Testing
# Software Requirements Specification

## Table of Contents

* 1 [Introduction](#introduction)
* 2 [Terminology](#terminology)
* 3 [How the Tests Work](#how-the-tests-work)
    * 3.1 [Driver Selection](#driver-selection)
    * 3.2 [ClickHouse Server](#clickhouse-server)
    * 3.3 [Checks](#checks)
    * 3.4 [Expected Results](#expected-results)
    * 3.5 [Reporting](#reporting)
* 4 [Requirements](#requirements)
    * 4.1 [Driver](#driver)
        * 4.1.1 [RQ.SRS-106.DBeaver.Driver](#rqsrs-106dbeaverdriver)
    * 4.2 [Smoke Checks](#smoke-checks)
        * 4.2.1 [RQ.SRS-106.DBeaver.SmokeChecks](#rqsrs-106dbeaversmokechecks)
    * 4.3 [Compatibility](#compatibility)
        * 4.3.1 [RQ.SRS-106.DBeaver.Compatibility.LTS](#rqsrs-106dbeavercompatibilitylts)

## Introduction

This SRS covers a compatibility smoke test of the ClickHouse JDBC driver that
[DBeaver] Community Edition bundles, against ClickHouse LTS builds. The checks
replay what a user does in DBeaver: connect, create a dataset, query it,
browse the navigator, open a table and edit its data, using the same JDBC
driver and the same SQL as the DBeaver ClickHouse plugin.

DBeaver itself is not run. Its startup, plugin runtime, classloading,
connection dialogs and result grid are not tested, so a passing run shows that
the driver and SQL DBeaver uses work with the LTS build, not that DBeaver as a
whole does.

## Terminology

- **LTS** — Long-Term Support ClickHouse release.
- **Navigator** — the DBeaver tree of databases, tables and columns.
- **Check** — one step of the replayed DBeaver session, reported as one test.

## How the Tests Work

### Driver Selection

DBeaver's ClickHouse plugin declares its JDBC driver as Maven artifacts in
`plugins/org.jkiss.dbeaver.ext.clickhouse/plugin.xml`, for example
`maven:/com.clickhouse:clickhouse-jdbc:RELEASE[0.10.0]`. DBeaver downloads the
driver when a user first connects; `RELEASE[...]` lets it pick a newer release,
with the version in brackets as the default.

The suite reads this file from the DBeaver repository at the tag given by
`--dbeaver-version` (default `26.2.1`) and takes the bracketed
`com.clickhouse:clickhouse-jdbc` and
`org.apache.httpcomponents.client5:httpclient5` versions from it: for 26.2.1,
clickhouse-jdbc 0.10.0 and httpclient5 5.4.4. The runner then resolves exactly
those artifacts, with their dependencies, from Maven Central. A DBeaver
install that picked a newer driver release, or a build that bundles its
drivers, may use a different version than the one tested.

### ClickHouse Server

The runner container is built from the ClickHouse image under test and starts
the server through the image's `/entrypoint.sh`, so the server runs with the
image's own configuration. The checks connect as a DBeaver user does, over
HTTP to `jdbc:clickhouse://localhost:8123/default` as the `default` user.

### Checks

`lts/dbeaver/configs/Smoke.java` replays a DBeaver session as 18 checks, run in
this order through one connection. SQL marked as DBeaver's is copied from the
DBeaver ClickHouse plugin source.

| Check | What it does |
|---|---|
| `connect` | Opens the connection with the bundled driver |
| `server version` | Runs `SELECT VERSION()`, as DBeaver does on connect |
| `create dataset` | Creates database `lts_dbeaver` and MergeTree table `events` (`id`, `name`, `created`, `score Nullable(Float64)`, `tags Array(String)`) and inserts 100 rows, as a user would from the SQL editor |
| `navigator databases` | Lists schemas and catalogs through `DatabaseMetaData` |
| `navigator table engines` | Runs DBeaver's `SELECT name FROM system.table_engines` |
| `navigator tables` | Runs DBeaver's `system.tables` query for the navigator |
| `navigator columns` | Lists the table's columns through `DatabaseMetaData.getColumns` |
| `database statistics` | Runs DBeaver's per-database `system.parts` statistics query |
| `table statistics` | Runs DBeaver's per-table `system.parts` statistics query |
| `table ddl` | Runs `SHOW CREATE TABLE`, as the DDL tab does |
| `query count` | `count()` and `count(score)` |
| `query aggregates` | `sum`, `min`, `max`, `avg` and `uniqExact` |
| `query where` | Filters with `WHERE`, including `IS NULL` |
| `query group by` | Groups by `id % 5` |
| `query order by limit` | `ORDER BY id DESC LIMIT 3` |
| `query array join` | `ARRAY JOIN` on the `tags` array |
| `data editor read` | Reads every row with typed getters, as the data editor does |
| `data editor insert` | Inserts rows with a batched prepared statement and reads them back |

### Expected Results

Every check compares with exact values, not just with the absence of an
error. The values follow from the rows `create dataset` inserts: `id` from 0 to
99, `score` NULL for every fifth row, and two tags per row. For example,
`count()` must be 100, `count(score)` 80, `sum(id)` 4950, and grouping by
`id % 5` must give five groups of 20 rows.

A check that uses the dataset fails when `create dataset` fails, so the first
failed check is the one to read.

### Reporting

`Smoke.java` writes each check as a JUnit testcase, and the suite reports each
as a TestFlows scenario under `/lts/dbeaver/smoke/`. The suite fails if fewer
than 18 checks are reported. The runner's output, with one `OK` or `FAIL` line
and a stack trace per failed check, is kept in
`lts/_instances/dbeaver/logs/test.log`.

## Requirements

### Driver

#### RQ.SRS-106.DBeaver.Driver
version: 1.0

The smoke checks SHALL use the ClickHouse JDBC driver and httpclient5 versions
that the DBeaver ClickHouse plugin (`org.jkiss.dbeaver.ext.clickhouse/plugin.xml`)
declares at the tested DBeaver release tag.

### Smoke Checks

#### RQ.SRS-106.DBeaver.SmokeChecks
version: 1.0

The following SHALL work against a ClickHouse server started from the LTS image:

* connecting over HTTP and reading the server version with `SELECT VERSION()`
* creating a dataset (database, MergeTree table and 100 rows) from the SQL editor
* listing databases, table engines, tables and columns in the navigator
* reading database and table statistics from `system.parts`
* showing a table's DDL with `SHOW CREATE TABLE`
* querying the dataset with `count()`, aggregates, `WHERE`, `GROUP BY`,
  `ORDER BY ... LIMIT` and `ARRAY JOIN`, with exact expected results
* reading rows of common types in the data editor
* inserting rows with a batched prepared statement

### Compatibility

#### RQ.SRS-106.DBeaver.Compatibility.LTS
version: 1.0

The JDBC driver bundled with DBeaver and the SQL DBeaver sends SHALL be
verified to work against the current Altinity ClickHouse LTS build.

[DBeaver]: https://github.com/dbeaver/dbeaver
""",
)
