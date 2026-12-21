# QA-STP012 ClickHouse 26.8 Long-Term Support Release  
# Software Test Plan

(c) 2026 Altinity Inc. All Rights Reserved.

**Author:** vzakaznikov

**Date:** Dec 10, 2026

## Execution Summary

**Completed:** Dec 11, 2026

**Test Results:**

* https://altinity-internal-test-reports.s3.amazonaws.com/index.html#reports/26.8.54-lts/

**Build Report:**

* https://s3.amazonaws.com/altinity-build-artifacts/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/50383573972/ci_run_report.html (release run)
* https://s3.amazonaws.com/altinity-build-artifacts/REFs/stable-26.8/4a452fa66dbb7e8062cc6a8b7018073ec1c87197/47588139805/ci_run_report.html - Some tests were executed with this build

**Summary:**

**Approved for release.**

## Table of Contents

* 1 [Introduction](#introduction)
* 2 [Timeline](#timeline)
* 3 [Human Resources And Assignments](#human-resources-and-assignments)
* 4 [Release Notes](#release-notes)
* 5 [Known Issues](#known-issues)
    * 5.1 [Open Issues](#open-issues)
    * 5.2 [Summary](#summary)
* 6 [Scope](#scope)
    * 6.1 [Automated Regression Tests](#automated-regression-tests)
        * 6.1.1 [Stateless](#stateless)
        * 6.1.2 [Stress and Fuzzing](#stress-and-fuzzing)
        * 6.1.3 [Integration](#integration)
        * 6.1.4 [SQL Compatibility](#sql-compatibility)
        * 6.1.5 [Unit](#unit)
        * 6.1.6 [Packaging](#packaging)
        * 6.1.7 [Altinity TestFlows Integration](#altinity-testflows-integration)
            * 6.1.7.1 [AES Encryption](#aes-encryption)
            * 6.1.7.2 [Aggregate Functions](#aggregate-functions)
            * 6.1.7.3 [Alter](#alter)
            * 6.1.7.4 [Atomic Insert](#atomic-insert)
            * 6.1.7.5 [Attach](#attach)
            * 6.1.7.6 [Base58](#base58)
            * 6.1.7.7 [Ontime Benchmark](#ontime-benchmark)
            * 6.1.7.8 [ClickHouse Keeper](#clickhouse-keeper)
            * 6.1.7.9 [ClickHouse Keeper Failover](#clickhouse-keeper-failover)
            * 6.1.7.10 [Data Types](#data-types)
            * 6.1.7.11 [DateTime64 Extended Range](#datetime64-extended-range)
            * 6.1.7.12 [Disk Level Encryption](#disk-level-encryption)
            * 6.1.7.13 [DNS](#dns)
            * 6.1.7.14 [Engines](#engines)
            * 6.1.7.15 [Example](#example)
            * 6.1.7.16 [Extended Precision Data Types](#extended-precision-data-types)
            * 6.1.7.17 [Functions](#functions)
            * 6.1.7.18 [Iceberg](#iceberg)
            * 6.1.7.19 [JWT Authentication](#jwt-authentication)
            * 6.1.7.20 [Kafka](#kafka)
            * 6.1.7.21 [Kerberos](#kerberos)
            * 6.1.7.22 [Key Value](#key-value)
            * 6.1.7.23 [LDAP](#ldap)
            * 6.1.7.24 [Lightweight Delete](#lightweight-delete)
            * 6.1.7.25 [Memory](#memory)
            * 6.1.7.26 [Parquet](#parquet)
            * 6.1.7.27 [Part Moves Between Shards](#part-moves-between-shards)
            * 6.1.7.28 [RBAC](#rbac)
            * 6.1.7.29 [S3](#s3)
            * 6.1.7.30 [Selects](#selects)
            * 6.1.7.31 [Session Timezone](#session-timezone)
            * 6.1.7.32 [Settings](#settings)
            * 6.1.7.33 [SSL Server](#ssl-server)
            * 6.1.7.34 [Tiered Storage](#tiered-storage)
            * 6.1.7.35 [Version](#version)
            * 6.1.7.36 [Window Functions](#window-functions)
    * 6.2 [Regression Tests with Sanitizers](#regression-tests-with-sanitizers)
        * 6.2.1 [ASAN + UBSAN](#asan--ubsan)
        * 6.2.2 [MSAN](#msan)
        * 6.2.3 [TSAN](#tsan)
        * 6.2.4 [Sanitizer Test Results Summary](#sanitizer-test-results-summary)
        * 6.2.5 [Identified Issues](#identified-issues)
        * 6.2.6 [Failure Justification](#failure-justification)
        * 6.2.7 [Conclusion](#conclusion)
    * 6.3 [Compatibility with Client Drivers](#compatibility-with-client-drivers)
        * 6.3.1 [Python `clickhouse_driver`](#python-clickhouse_driver)
        * 6.3.2 [ODBC `clickhouse-odbc`](#odbc-clickhouse-odbc)
        * 6.3.3 [SQLAlchemy](#sqlalchemy)
        * 6.3.4 [Java `clickhouse-jdbc`](#java-clickhouse-jdbc)
    * 6.4 [Backup `clickhouse-backup`](#backup-clickhouse-backup)
    * 6.5 [Compatibility With Operation on Kubernetes](#compatibility-with-operation-on-kubernetes)
        * 6.5.1 [Kubernetes `clickhouse-operator`](#kubernetes-clickhouse-operator)
        * 6.5.2 [Altinity.Cloud](#altinitycloud)
        * 6.5.3 [Terraform](#terraform)
    * 6.6 [Production Cluster Operation](#production-cluster-operation)
    * 6.7 [Upgrade and Downgrade](#upgrade-and-downgrade)
        * 6.7.1 [Upgrade](#upgrade)
        * 6.7.2 [Downgrade](#downgrade)
    * 6.8 [Compatibility With BI Tools](#compatibility-with-bi-tools)
        * 6.8.1 [Grafana](#grafana)
        * 6.8.2 [Tableau](#tableau)
        * 6.8.3 [Superset](#superset)
    * 6.9 [Docker Image Vulnerability Scanning](#docker-image-vulnerability-scanning)
        * 6.9.1 [Grype](#grype)


## Introduction

This test plan covers testing of ClickHouse 26.8 LTS (long-term support) Altinity Stable release.

Test results: https://altinity-internal-test-reports.s3.amazonaws.com/index.html#reports/26.8.54-lts/

## Timeline

The testing of 26.8.54 binaries SHALL be started on Dec 10, 2026 and be completed by Dec 11, 2026.

## Human Resources And Assignments

The following team members SHALL be dedicated to the release:

* Vitaliy Zakaznikov (manager)
* Davit Mnatobishvili (clickhouse-odbc, grafana, superset, DBeaver)
* Alsu Giliazova (regression, clickhouse-jdbc, sqlalchemy, clickhouse-driver)
* Carlos Raymundo (regression)
* Saba Momtselidze (clickhouse-operator)
* Vitalii Sviderskyi (clickhouse-backup, ACM, ACM backup, ACM upgrade and downgrade)
* Julian Huang (Tableau)
* Mikhail Filimonov (production clusters, support team feedback)

## Release Notes

* [TBD]

## Known Issues

* [FIXED] [DBeaver] [ClickHouse: "invalid version" error on connect to an Altinity server, JSON columns not shown as JSON](https://github.com/dbeaver/dbeaver/issues/43188) - DBeaver can't parse Altinity version strings such as `26.8.54.10001.altinitystable` and shows `JSON` values as `{a=1, b=[1, 2]}` instead of JSON. Fixed by [dbeaver/dbeaver#43197](https://github.com/dbeaver/dbeaver/pull/43197), first released in DBeaver 26.3.1; DBeaver 26.3.0 and earlier are affected, including 26.2.1 used in this testing

### Open Issues

* [sanitizers] [`ATTACH PARTITION` of a detached part with level `4294967295` aborts debug/sanitizer builds with `Logical error: 'level == MAX_LEVEL'`](https://github.com/Altinity/ClickHouse/issues/3109) — MSAN and TSAN (`alter_attach_partition_3`); release builds give the part a wrong name and later merges fail. Upstream bug, also in stable-26.3 and antalya-26.6, so not a regression in 26.8; not fixed upstream
* [sanitizers] [Second read of a Parquet file with an empty column name aborts debug/sanitizer builds with `Logical error: '!part.empty()'`](https://github.com/Altinity/ClickHouse/issues/3115) — TSAN (`parquet`, test `nameswithemoji`); release builds return `AMBIGUOUS_COLUMN_NAME`. Also in stable-26.3 and antalya-26.6, so not a regression in 26.8; fixed upstream in [#125134](https://github.com/ClickHouse/ClickHouse/pull/125134) (26.11), not backported; workaround: `SETTINGS schema_inference_use_cache_for_file=0`
* [sanitizers] [`atomic_insert`: `Logical error: 'Got unexpected tail_ptr'` when nodes share one transaction log](https://github.com/Altinity/ClickHouse/issues/2989) — ASAN and MSAN; experimental transactions only; also found in Antalya 26.8, pre-existing since at least 25.8
* [sanitizers] [`MEMORY_LIMIT_EXCEEDED` with RSS at the server limit](https://github.com/Altinity/ClickHouse/issues/2992) — ASAN (`aggregate_functions_1/3`, `rbac_1`); also found in Antalya 26.8
* [sanitizers] [LeakSanitizer: 137 bytes leaked in the LDAP client at shutdown](https://github.com/Altinity/ClickHouse/issues/2993) — ASAN (`ldap_role_mapping`; the test passes); minor; also found in Antalya 26.8

### Summary
Build report: https://s3.amazonaws.com/altinity-build-artifacts/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/50383573972/ci_run_report.html

> [!NOTE]
> **\*Pass** - tests passed with known fails

| Test Suite | Result | Comments |
| --- |-----------------------------------------------| --- |
| Stateless | [Pass](#stateless) | |
| Stress and Fuzzing | [Pass](#stress-and-fuzzing) | |
| Integration | [Pass](#integration) | |
| SQL Compatibility | [Pass](#sql-compatibility) | |
| Unit | [Pass](#unit) | |
| Packaging | [Pass](#packaging) | |
| AES Encryption | [Pass](#aes-encryption) | |
| Aggregate Functions | [Pass](#aggregate-functions) | |
| Alter | [Pass](#alter) | |
| Atomic Insert | [Pass](#atomic-insert) | |
| Attach | [Pass](#attach) | |
| Base58 | [Pass](#base58) | |
| Ontime Benchmark | [Pass](#ontime-benchmark) | |
| ClickHouse Keeper | [Pass](#clickhouse-keeper) | |
| ClickHouse Keeper Failover | [Pass](#clickhouse-keeper-failover) | |
| Data Types | [Pass](#data-types) | |
| DateTime64 Extended Range | [Pass](#datetime64-extended-range) | |
| Disk Level Encryption | [Pass](#disk-level-encryption) | |
| DNS | [Pass](#dns) | |
| Engines | [Pass](#engines) | |
| Example | [Pass](#example) | |
| Extended Precision Data Types | [Pass](#extended-precision-data-types) | |
| Functions | [Pass](#functions) | |
| Iceberg | [Pass](#iceberg) | |
| JWT Authentication | [Pass](#jwt-authentication) | |
| Kafka | [Pass](#kafka) | |
| Kerberos | [Pass](#kerberos) | |
| Key Value | [Pass](#key-value) | |
| LDAP | [Pass](#ldap) | |
| Lightweight Delete | [Pass](#lightweight-delete) | |
| Memory | [Pass](#memory) | |
| Parquet | [Pass](#parquet) | |
| Part Moves Between Shards | [Pass](#part-moves-between-shards) | |
| RBAC | [Pass](#rbac) | |
| S3 | [Pass](#s3) | |
| Selects | [Pass](#selects) | |
| Session Timezone | [Pass](#session-timezone) | |
| Settings | [Pass](#settings) | |
| SSL Server | [Pass](#ssl-server) | |
| Tiered Storage | [Pass](#tiered-storage) | |
| Version | [Pass](#version) | |
| Window Functions | [Pass](#window-functions) | |
| Python `clickhouse_driver` | [Pass](#python-clickhouse_driver) | 479 passed, 7 skipped, 0 failed. JSON tests skipped, driver has no native `JSON` support |
| ODBC `clickhouse-odbc` | [Pass](#odbc-clickhouse-odbc) | |
| SQLAlchemy | [Pass](#sqlalchemy) | 406 passed, 4 warnings |
| Java `clickhouse-jdbc` | [Pass](#java-clickhouse-jdbc) | Tests run: 3164, Failures: 0, Errors: 0, Skipped: 21 |
| Java `clickhouse-jdbc` (DBeaver) | [*Pass](#java-clickhouse-jdbc) | DBeaver 26.2.1. Known fail: `JSON` values not shown as JSON, [dbeaver/dbeaver#43188](https://github.com/dbeaver/dbeaver/issues/43188), fixed in DBeaver 26.3.1 |
| Backup `clickhouse-backup` | [Pass](#backup-clickhouse-backup) | |
| Kubernetes `clickhouse-operator` | [Pass](#kubernetes-clickhouse-operator) | Tests run: 132 scenarios, 127 OK, 5 Skip. 6 XFail steps |
| Altinity.Cloud | [Pass](#altinitycloud) | |
| Terraform | [*Pass](#terraform) | 38 scenarios: 35 OK, 1 Fail (flaky), 2 Skip |
| Production Cluster Operation | [Pass](#production-cluster-operation) | |
| Upgrade And Downgrade | [Pass](#upgrade-and-downgrade) | |
| Grafana | [Pass](#grafana) | |
| Tableau | [*Pass](#tableau) | 849 passed, 24 failed (97%). Expected fails. |
| Superset | [Pass](#superset) | |
| Grype | [Pass](#grype) | |

## Scope

The scope of testing ClickHouse 26.8 Altinity Stable LTS release SHALL be defined as follows.


### Automated Regression Tests

The following automated regression test suites SHALL be executed.

#### Stateless

Results:

* ARM Binary
 * [Stateless tests (arm_binary, parallel)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28arm_binary%2C%20parallel%29)
 * [Stateless tests (arm_binary, sequential)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28arm_binary%2C%20sequential%29)

* ARM ASan + UBSan (Azure)
 * [Stateless tests (arm_asan_ubsan, azure, parallel, 1/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28arm_asan_ubsan%2C%20azure%2C%20parallel%2C%201%2F8%29)
 * [Stateless tests (arm_asan_ubsan, azure, parallel, 2/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28arm_asan_ubsan%2C%20azure%2C%20parallel%2C%202%2F8%29)
 * [Stateless tests (arm_asan_ubsan, azure, parallel, 3/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28arm_asan_ubsan%2C%20azure%2C%20parallel%2C%203%2F8%29)
 * [Stateless tests (arm_asan_ubsan, azure, parallel, 4/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28arm_asan_ubsan%2C%20azure%2C%20parallel%2C%204%2F8%29)
 * [Stateless tests (arm_asan_ubsan, azure, parallel, 5/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28arm_asan_ubsan%2C%20azure%2C%20parallel%2C%205%2F8%29)
 * [Stateless tests (arm_asan_ubsan, azure, parallel, 6/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28arm_asan_ubsan%2C%20azure%2C%20parallel%2C%206%2F8%29)
 * [Stateless tests (arm_asan_ubsan, azure, parallel, 7/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28arm_asan_ubsan%2C%20azure%2C%20parallel%2C%207%2F8%29)
 * [Stateless tests (arm_asan_ubsan, azure, parallel, 8/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28arm_asan_ubsan%2C%20azure%2C%20parallel%2C%208%2F8%29)
 * [Stateless tests (arm_asan_ubsan, azure, sequential, 1/2)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28arm_asan_ubsan%2C%20azure%2C%20sequential%2C%201%2F2%29)
 * [Stateless tests (arm_asan_ubsan, azure, sequential, 2/2)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28arm_asan_ubsan%2C%20azure%2C%20sequential%2C%202%2F2%29)

* AMD Debug
 * [Stateless tests (amd_debug, parallel)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_debug%2C%20parallel%29)
 * [Stateless tests (amd_debug, sequential)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_debug%2C%20sequential%29)
 * [Stateless tests (amd_debug, distributed plan, s3 storage, parallel)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_debug%2C%20distributed%20plan%2C%20s3%20storage%2C%20parallel%29)
 * [Stateless tests (amd_debug, distributed plan, s3 storage, sequential)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_debug%2C%20distributed%20plan%2C%20s3%20storage%2C%20sequential%29)

* AMD ASan + UBSan
 * [Stateless tests (amd_asan_ubsan, distributed plan, parallel, 1/2)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_asan_ubsan%2C%20distributed%20plan%2C%20parallel%2C%201%2F2%29)
 * [Stateless tests (amd_asan_ubsan, distributed plan, parallel, 2/2)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_asan_ubsan%2C%20distributed%20plan%2C%20parallel%2C%202%2F2%29)
 * [Stateless tests (amd_asan_ubsan, db disk, distributed plan, sequential, 1/3)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_asan_ubsan%2C%20db%20disk%2C%20distributed%20plan%2C%20sequential%2C%201%2F3%29)
 * [Stateless tests (amd_asan_ubsan, db disk, distributed plan, sequential, 2/3)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_asan_ubsan%2C%20db%20disk%2C%20distributed%20plan%2C%20sequential%2C%202%2F3%29)
 * [Stateless tests (amd_asan_ubsan, db disk, distributed plan, sequential, 3/3)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_asan_ubsan%2C%20db%20disk%2C%20distributed%20plan%2C%20sequential%2C%203%2F3%29)

* AMD MSan
 * [Stateless tests (amd_msan, WasmEdge, parallel, 1/6)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_msan%2C%20WasmEdge%2C%20parallel%2C%201%2F6%29)
 * [Stateless tests (amd_msan, WasmEdge, parallel, 2/6)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_msan%2C%20WasmEdge%2C%20parallel%2C%202%2F6%29)
 * [Stateless tests (amd_msan, WasmEdge, parallel, 3/6)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_msan%2C%20WasmEdge%2C%20parallel%2C%203%2F6%29)
 * [Stateless tests (amd_msan, WasmEdge, parallel, 4/6)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_msan%2C%20WasmEdge%2C%20parallel%2C%204%2F6%29)
 * [Stateless tests (amd_msan, WasmEdge, parallel, 5/6)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_msan%2C%20WasmEdge%2C%20parallel%2C%205%2F6%29)
 * [Stateless tests (amd_msan, WasmEdge, parallel, 6/6)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_msan%2C%20WasmEdge%2C%20parallel%2C%206%2F6%29)
 * [Stateless tests (amd_msan, WasmEdge, sequential, 1/4)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_msan%2C%20WasmEdge%2C%20sequential%2C%201%2F4%29)
 * [Stateless tests (amd_msan, WasmEdge, sequential, 2/4)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_msan%2C%20WasmEdge%2C%20sequential%2C%202%2F4%29)
 * [Stateless tests (amd_msan, WasmEdge, sequential, 3/4)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_msan%2C%20WasmEdge%2C%20sequential%2C%203%2F4%29)
 * [Stateless tests (amd_msan, WasmEdge, sequential, 4/4)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_msan%2C%20WasmEdge%2C%20sequential%2C%204%2F4%29)

* AMD TSan
 * [Stateless tests (amd_tsan, parallel, 1/4)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_tsan%2C%20parallel%2C%201%2F4%29)
 * [Stateless tests (amd_tsan, parallel, 2/4)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_tsan%2C%20parallel%2C%202%2F4%29)
 * [Stateless tests (amd_tsan, parallel, 3/4)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_tsan%2C%20parallel%2C%203%2F4%29)
 * [Stateless tests (amd_tsan, parallel, 4/4)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_tsan%2C%20parallel%2C%204%2F4%29)
 * [Stateless tests (amd_tsan, sequential, 1/2)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_tsan%2C%20sequential%2C%201%2F2%29)
 * [Stateless tests (amd_tsan, sequential, 2/2)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_tsan%2C%20sequential%2C%202%2F2%29)
 * [Stateless tests (amd_tsan, s3 storage, parallel, 1/3)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_tsan%2C%20s3%20storage%2C%20parallel%2C%201%2F3%29)
 * [Stateless tests (amd_tsan, s3 storage, parallel, 2/3)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_tsan%2C%20s3%20storage%2C%20parallel%2C%202%2F3%29)
 * [Stateless tests (amd_tsan, s3 storage, parallel, 3/3)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_tsan%2C%20s3%20storage%2C%20parallel%2C%203%2F3%29)
 * [Stateless tests (amd_tsan, s3 storage, sequential, 1/2)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_tsan%2C%20s3%20storage%2C%20sequential%2C%201%2F2%29)
 * [Stateless tests (amd_tsan, s3 storage, sequential, 2/2)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stateless%20tests%20%28amd_tsan%2C%20s3%20storage%2C%20sequential%2C%202%2F2%29)


The standard `stateless` suite that consists of running SQL, python and bash scripts that check various features of the server.

#### Stress and Fuzzing

Results:

* Stress
 * [Stress test (amd_asan_ubsan)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stress%20test%20%28amd_asan_ubsan%29)
 * [Stress test (amd_debug)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stress%20test%20%28amd_debug%29)
 * [Stress test (amd_msan)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stress%20test%20%28amd_msan%29)
 * [Stress test (amd_tsan)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stress%20test%20%28amd_tsan%29)
 * [Stress test (arm_asan_ubsan)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stress%20test%20%28arm_asan_ubsan%29)
 * [Stress test (arm_asan_ubsan, s3)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stress%20test%20%28arm_asan_ubsan%2C%20s3%29)
 * [Stress test (arm_debug)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stress%20test%20%28arm_debug%29)
 * [Stress test (arm_msan)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stress%20test%20%28arm_msan%29)
 * [Stress test (arm_release)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stress%20test%20%28arm_release%29)
 * [Stress test (arm_tsan)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stress%20test%20%28arm_tsan%29)
 * [Stress test (azure, amd_msan)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stress%20test%20%28azure%2C%20amd_msan%29)
 * [Stress test (azure, amd_tsan)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Stress%20test%20%28azure%2C%20amd_tsan%29)

* AST Fuzzer
 * [AST fuzzer (amd_debug)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=AST%20fuzzer%20%28amd_debug%29)
 * [AST fuzzer (amd_msan)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=AST%20fuzzer%20%28amd_msan%29)
 * [AST fuzzer (amd_tsan)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=AST%20fuzzer%20%28amd_tsan%29)
 * [AST fuzzer (arm_asan_ubsan)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=AST%20fuzzer%20%28arm_asan_ubsan%29)

* BuzzHouse
 * [BuzzHouse (amd_debug)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=BuzzHouse%20%28amd_debug%29)
 * [BuzzHouse (amd_msan)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=BuzzHouse%20%28amd_msan%29)
 * [BuzzHouse (amd_tsan)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=BuzzHouse%20%28amd_tsan%29)
 * [BuzzHouse (arm_asan_ubsan)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=BuzzHouse%20%28arm_asan_ubsan%29)

Tests that look for server crashes, hang-ups, sanitizer errors and logical errors; they do not check query results.

* `stress` runs tests from the `stateless` suite in parallel to check for server hang-ups and crashes.
* `AST fuzzer` changes the syntax trees of queries from the `stateless` suite and runs the random queries on the server.
* `BuzzHouse` generates random tables, data and queries and runs them on the server.

#### Integration

Results:

* ARM Binary
 * [Integration tests (arm_binary, distributed plan, 1/4)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28arm_binary%2C%20distributed%20plan%2C%201%2F4%29)
 * [Integration tests (arm_binary, distributed plan, 2/4)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28arm_binary%2C%20distributed%20plan%2C%202%2F4%29)
 * [Integration tests (arm_binary, distributed plan, 3/4)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28arm_binary%2C%20distributed%20plan%2C%203%2F4%29)
 * [Integration tests (arm_binary, distributed plan, 4/4)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28arm_binary%2C%20distributed%20plan%2C%204%2F4%29)

* AMD ASan + UBSan
 * [Integration tests (amd_asan_ubsan, db disk, old analyzer, 1/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_asan_ubsan%2C%20db%20disk%2C%20old%20analyzer%2C%201%2F8%29)
 * [Integration tests (amd_asan_ubsan, db disk, old analyzer, 2/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_asan_ubsan%2C%20db%20disk%2C%20old%20analyzer%2C%202%2F8%29)
 * [Integration tests (amd_asan_ubsan, db disk, old analyzer, 3/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_asan_ubsan%2C%20db%20disk%2C%20old%20analyzer%2C%203%2F8%29)
 * [Integration tests (amd_asan_ubsan, db disk, old analyzer, 4/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_asan_ubsan%2C%20db%20disk%2C%20old%20analyzer%2C%204%2F8%29)
 * [Integration tests (amd_asan_ubsan, db disk, old analyzer, 5/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_asan_ubsan%2C%20db%20disk%2C%20old%20analyzer%2C%205%2F8%29)
 * [Integration tests (amd_asan_ubsan, db disk, old analyzer, 6/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_asan_ubsan%2C%20db%20disk%2C%20old%20analyzer%2C%206%2F8%29)
 * [Integration tests (amd_asan_ubsan, db disk, old analyzer, 7/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_asan_ubsan%2C%20db%20disk%2C%20old%20analyzer%2C%207%2F8%29)
 * [Integration tests (amd_asan_ubsan, db disk, old analyzer, 8/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_asan_ubsan%2C%20db%20disk%2C%20old%20analyzer%2C%208%2F8%29)

* AMD MSan
 * [Integration tests (amd_msan, 1/10)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_msan%2C%201%2F10%29)
 * [Integration tests (amd_msan, 2/10)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_msan%2C%202%2F10%29)
 * [Integration tests (amd_msan, 3/10)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_msan%2C%203%2F10%29)
 * [Integration tests (amd_msan, 4/10)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_msan%2C%204%2F10%29)
 * [Integration tests (amd_msan, 5/10)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_msan%2C%205%2F10%29)
 * [Integration tests (amd_msan, 6/10)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_msan%2C%206%2F10%29)
 * [Integration tests (amd_msan, 7/10)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_msan%2C%207%2F10%29)
 * [Integration tests (amd_msan, 8/10)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_msan%2C%208%2F10%29)
 * [Integration tests (amd_msan, 9/10)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_msan%2C%209%2F10%29)
 * [Integration tests (amd_msan, 10/10)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_msan%2C%2010%2F10%29)

* AMD TSan
 * [Integration tests (amd_tsan, 1/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_tsan%2C%201%2F8%29)
 * [Integration tests (amd_tsan, 2/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_tsan%2C%202%2F8%29)
 * [Integration tests (amd_tsan, 3/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_tsan%2C%203%2F8%29)
 * [Integration tests (amd_tsan, 4/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_tsan%2C%204%2F8%29)
 * [Integration tests (amd_tsan, 5/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_tsan%2C%205%2F8%29)
 * [Integration tests (amd_tsan, 6/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_tsan%2C%206%2F8%29)
 * [Integration tests (amd_tsan, 7/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_tsan%2C%207%2F8%29)
 * [Integration tests (amd_tsan, 8/8)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Integration%20tests%20%28amd_tsan%2C%208%2F8%29)


The standard `integration` suite of tests consists of various suites of automated tests that use [PyTest Framework](https://pytest.org) .

#### SQL Compatibility

Results:

* SQLLogic
 * [SQLLogic test](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=SQLLogic%20test)

* SQLTest
 * [SQLTest](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=SQLTest)

* SQLStorm
 * [SQLStorm test](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=SQLStorm%20test)

External SQL test suites that check that ClickHouse answers standard SQL and SQL written for other databases correctly.

* `sqllogictest` is the SQLite corpus of SQL queries and expected results.
* `sqltest` checks conformance with the SQL:2016 standard.
* `SQLStorm` runs about 18,000 queries on the DBA StackOverflow dataset, rewritten from PostgreSQL to the ClickHouse dialect. The job fails if the server crashes or fewer than 50% of the queries succeed.

#### Unit

Results:

* [Unit tests (asan_ubsan)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Unit%20tests%20%28asan_ubsan%29)
* [Unit tests (msan)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Unit%20tests%20%28msan%29)
* [Unit tests (tsan)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Unit%20tests%20%28tsan%29)
* [Unit tests (asan_ubsan, function_prop_fuzzer)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Unit%20tests%20%28asan_ubsan%2C%20function_prop_fuzzer%29)
* [Unit tests (msan, function_prop_fuzzer)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Unit%20tests%20%28msan%2C%20function_prop_fuzzer%29)
* [Unit tests (tsan, function_prop_fuzzer)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Unit%20tests%20%28tsan%2C%20function_prop_fuzzer%29)

The standard `unit` suite of C++ tests built with sanitizers. The `function_prop_fuzzer` jobs run only the `FunctionsStress.*` tests, which call SQL functions with random arguments.

#### Packaging

Results:

* Install Packages
 * [Install packages (amd_release)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Install%20packages%20%28amd_release%29)
 * [Install packages (arm_release)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Install%20packages%20%28arm_release%29)

* Compatibility Check
 * [Compatibility check (amd_release)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Compatibility%20check%20%28amd_release%29)
 * [Compatibility check (arm_release)](https://altinity-build-artifacts.s3.amazonaws.com/json.html?REF=v26.8.65.10001.altinitystable&sha=6ccec3fa315a8709e9d34ba492166de91fc71ec7&name_0=MasterCI&name_1=Compatibility%20check%20%28arm_release%29)

Tests of the release packages and binary as customers install them.

* `Install packages` installs the server, client and keeper `deb` and `rpm` packages in clean containers and starts the server and keeper with `systemctl`, `init.d` and the binary itself.
* `Compatibility check` fails if the binary needs a newer glibc than the supported maximum (2.4 on amd64, 2.18 on arm64), so that it runs on old Linux distributions.

#### Altinity TestFlows Integration

##### AES Encryption

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/aes_encryption/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/aes_encryption/report.html

Altinity AES Encryption tests.

##### Aggregate Functions

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/aggregate_functions1/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/aggregate_functions2/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/aggregate_functions3/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/aggregate_functions1/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/aggregate_functions2/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/aggregate_functions3/report.html
 
Altinity Aggregate Functions integration tests.

##### Alter

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/alter1/attach_partition/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/alter2/attach_partition/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/alter3/attach_partition/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/alter/move_partition/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/alter/replace_partition/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/alter1/attach_partition/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/alter2/attach_partition/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/alter3/attach_partition/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/alter/move_partition/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/alter/replace_partition/report.html

Altinity Alter tests.

##### Atomic Insert

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/atomic_insert/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/atomic_insert/report.html

Altinity Atomic Insert integration tests.

##### Attach

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/attach/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/attach/report.html

Altinity Attach tests.

##### Base58

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/base_58/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/base_58/report.html

Altinity Base58 encode and decode functions integration tests.

##### Ontime Benchmark

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/ontime_benchmark/aws_s3/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/ontime_benchmark/gcs/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/ontime_benchmark/minio/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/ontime_benchmark/aws_s3/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/ontime_benchmark/gcs/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/ontime_benchmark/minio/report.html

Altinity OnTime Benchmark tests.

##### ClickHouse Keeper

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/clickhouse_keeper1/no_ssl/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/clickhouse_keeper1/ssl/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/clickhouse_keeper2/no_ssl/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/clickhouse_keeper2/ssl/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/clickhouse_keeper1/no_ssl/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/clickhouse_keeper1/ssl/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/clickhouse_keeper2/no_ssl/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/clickhouse_keeper2/ssl/report.html

Altinity ClickHouse Keeper integration tests.

##### ClickHouse Keeper Failover

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/clickhouse_keeper_failover/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/clickhouse_keeper_failover/report.html

Altinity ClickHouse Keeper Failover integration tests.

##### Data Types

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/data_types/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/data_types/report.html

Altinity data types integration tests.

##### DateTime64 Extended Range

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/datetime64_extended_range/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/datetime64_extended_range/report.html

Altinity DateTime64 extended range integration tests.

##### Disk Level Encryption

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/disk_level_encryption/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/disk_level_encryption/report.html

Altinity Disk Level Encryption integration tests.

##### DNS

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/dns/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/dns/report.html

Altinity DNS integration tests.

##### Engines

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/engines/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/engines/report.html

Altinity Engines tests.

##### Example

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/example/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/example/report.html

Altinity Example tests.

##### Extended Precision Data Types

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/extended_precision_data_types/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/extended_precision_data_types/report.html

Altinity Extended Precision Data Types integration tests.

##### Functions

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/functions/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/functions/report.html

Altinity Functions tests.

##### Iceberg

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/iceberg1/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/iceberg2/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/iceberg1/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/iceberg2/report.html

Altinity Iceberg tests.

##### JWT Authentication

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/jwt_authentication/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/jwt_authentication/report.html

Altinity JWT Authentication tests.

##### Kafka

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/kafka/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/kafka/report.html

Altinity Kafka integration tests.

##### Kerberos

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/kerberos/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/kerberos/report.html

Altinity Kerberos integration tests.

##### Key Value

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/key_value/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/key_value/report.html

Altinity Key Value function tests.

##### LDAP

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/ldap/authentication/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/ldap/external_user_directory/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/ldap/role_mapping/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/ldap/authentication/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/ldap/external_user_directory/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/ldap/role_mapping/report.html

Altinity LDAP integration tests.

##### Lightweight Delete

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/lightweight_delete1/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/lightweight_delete2/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/lightweight_delete3/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/lightweight_delete4/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/lightweight_delete1/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/lightweight_delete2/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/lightweight_delete3/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/lightweight_delete4/report.html

Altinity Lightweight Delete integration tests.

##### Memory

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/memory/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/memory/report.html

Altinity Memory tests.

##### Parquet

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/parquet/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/parquetaws_s3/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/parquetminio/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/parquet/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/parquetaws_s3/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/parquetminio/report.html

Altinity Parquet format integration tests.

##### Part Moves Between Shards

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/part_moves_between_shards/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/part_moves_between_shards/report.html

Altinity Part Moves Between Shards integration tests.

##### RBAC

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/rbac1/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/rbac2/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/rbac3/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/rbac1/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/rbac2/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/rbac3/report.html

Altinity RBAC integration tests.

##### S3

AWS Results:
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/s31/aws_s3/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/s32/aws_s3/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/s31/aws_s3/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/s32/aws_s3/report.html

Azure Results:
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/s31/azure/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/s32/azure/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/s31/azure/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/s32/azure/report.html

GCS Results:
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/s31/gcs/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/s32/gcs/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/s31/gcs/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/s32/gcs/report.html

MinIO Results:
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/s31/minio/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/s32/minio/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/s33/minio/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/s31/minio/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/s32/minio/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/s33/minio/report.html

Export Parts Results:
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/s3part/minio/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/s3part/minio/report.html

Export Partition Results:
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/s3partition/minio/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/s3partition/minio/report.html

Altinity S3 integration tests.

##### Selects

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/selects/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/selects/report.html

Altinity Selects tests.

##### Session Timezone

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/session_timezone/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/session_timezone/report.html

Altinity Session Timezone tests.

##### Settings

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/settings/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/settings/report.html

Altinity Settings tests.

##### SSL Server

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/ssl_server1/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/ssl_server2/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/ssl_server3/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/ssl_server1/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/ssl_server2/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/ssl_server3/report.html

Altinity basic SSL server integration tests.

##### Tiered Storage

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/tiered_storage/local/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/tiered_storage/minio/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/tiered_storage/s3amazon/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/tiered_storage/s3gcs/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/tiered_storage/local/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/tiered_storage/minio/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/tiered_storage/s3amazon/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/tiered_storage/s3gcs/report.html

Altinity Tiered-Storage tests.

##### Version

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/version/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/version/report.html

Altinity Version tests.

##### Window Functions

Results:

* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/aarch64/with_analyzer/zookeeper/without_thread_fuzzer/window_functions/report.html
* https://altinity-build-artifacts.s3.amazonaws.com/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/regression/x86_64/with_analyzer/zookeeper/without_thread_fuzzer/window_functions/report.html

Altinity Window Functions integration tests.

### Regression Tests with Sanitizers

All sanitizer suites ran in the high-performance workflow (`run-regression-high-performance.yml`) on `26.8.54.10001.altinitytest`. ASAN and UBSAN are built together (`build_amd_asan_ubsan`), so one run covers both. Each run was executed twice: a full run, then one "Re-run failed jobs". The tables show the status after the re-run.

#### ASAN + UBSAN
Results:
* https://github.com/Altinity/clickhouse-regression/actions/runs/48364728579

#### MSAN
Results:
* https://github.com/Altinity/clickhouse-regression/actions/runs/48364736550

#### TSAN
Results:
* https://github.com/Altinity/clickhouse-regression/actions/runs/48364744003

#### Sanitizer Test Results Summary
| Sanitizer | Total Jobs | Failed | Timeouts | Primary Failure Mode |
|-----------|------------|--------|----------|---------------------|
| **UBSAN** | 76 | 15 (same jobs as ASAN) | 5 | No UBSAN report (`runtime error:`) in any log |
| **ASAN** | 76 | 15 | 5 | OOM kills (exit 137) on `parquet*`, `s3_minio_3`, `s3_hetzner_2`; `MEMORY_LIMIT_EXCEEDED` on `aggregate_functions_1/3`, `rbac_1` ([#2992](https://github.com/Altinity/ClickHouse/issues/2992)); 3h–6h job limits on long suites |
| **TSAN** | 76 | 12 | 7 | Job limits on long suites; two server aborts on assertions (`parquet`, `alter_attach_partition_3`); no ThreadSanitizer report |
| **MSAN** | 76 | 15 | 11 | Job limits on long suites; server aborts on assertions (`atomic_insert`, `alter_attach_partition_3`); no MemorySanitizer report |

#### Identified Issues
| Issue | UBSAN | ASAN | TSAN | MSAN | Type | GitHub Issue |
|-------|:-----:|:----:|:----:|:----:|------|--------------|
| `ATTACH PARTITION` of a detached part with level `4294967295` aborts the server: `Logical error: 'level == MAX_LEVEL'` (`alter_attach_partition_3`). Release builds don't abort, but give the part a wrong name and later merges fail. | - | - | ✓ | ✓ | **Bug** | [#3109](https://github.com/Altinity/ClickHouse/issues/3109) — upstream bug, also in upstream 26.8 and master; not fixed upstream. Also in stable-26.3 and antalya-26.6, so not a regression in 26.8 |
| Second read of a Parquet file with an empty column name aborts the server: `Logical error: '!part.empty()'` (`parquet`, test `nameswithemoji`). Release builds return `AMBIGUOUS_COLUMN_NAME`; on release, `clickhouse-regression` already marks `/parquet/datatypes/nameswithemoji/*` as xfail with the older message `Expected not empty name`. | - | - | ✓ | - | **Bug** | [#3115](https://github.com/Altinity/ClickHouse/issues/3115) — fixed upstream in [#125134](https://github.com/ClickHouse/ClickHouse/pull/125134) (26.11); **not backported to 26.8**. Also in stable-26.3 and antalya-26.6, so not a regression in 26.8 |
| `atomic_insert`: `Logical error: 'Got unexpected tail_ptr'` when nodes share one transaction log (experimental transactions) | - | ✓ | - | ✓ | **Bug** | [#2989](https://github.com/Altinity/ClickHouse/issues/2989) |
| `MEMORY_LIMIT_EXCEEDED` with RSS at the server limit (`aggregate_functions_1/3`, `rbac_1`) | - | ✓ | - | - | Needs investigation | [#2992](https://github.com/Altinity/ClickHouse/issues/2992) |
| LeakSanitizer: 137 bytes leaked in the LDAP client at shutdown (`ldap_role_mapping`; test passes) | ✓ | ✓ | - | - | Minor | [#2993](https://github.com/Altinity/ClickHouse/issues/2993) |
| OOM kills (exit 137) on high-memory suites (`parquet*`, `s3_minio_3`, `s3_hetzner_2`) | - | 5 | 1 | 2 | Infra | Expected — ASAN memory overhead; same as 26.3 |
| Job time limits (3h–6h) on long suites (`s3_*_1`, `tiered_storage_*`, `iceberg_2`, `aggregate_functions_2`, `alter_*_partition*`, `rbac_2/3`, `disk_level_encryption`) | 0 | 5 | 7 | 11 | Infra | Expected — sanitizer runtime overhead |

Both bugs, `level == MAX_LEVEL` ([#3109](https://github.com/Altinity/ClickHouse/issues/3109)) and `!part.empty()` ([#3115](https://github.com/Altinity/ClickHouse/issues/3115)), also exist in stable-26.3 (`26.3.77.10001.altinitytest`) and antalya-26.6 (`26.6.8.20004.altinityantalya`), so they are not regressions in 26.8. Only the abort on sanitizer builds is new, from 26.6 on, because upstream [ClickHouse/ClickHouse#105256](https://github.com/ClickHouse/ClickHouse/pull/105256) converted these asserts to `chasserts`. They are probably not release blockers.

#### Failure Justification
**1. Infrastructure (ASAN 10/15, MSAN 11/15, TSAN 7/12).** OOM kills under ASAN and job time limits under TSAN/MSAN. The logs of the jobs that hit a time limit show no failed tests at the cut-off. The jobs that left no artifacts (ASAN `rbac_2`, MSAN and TSAN `s3_*_1`) couldn't be checked. In the first run, 39 jobs lost their runner (MSAN 11, TSAN 28); none did in the re-run.

**2. Real bugs (MSAN 2/15, TSAN 2/12).** Three server aborts on assertions, which only debug and sanitizer builds check:

| Bug | Description | Status |
|-----|-------------|--------|
| **`level == MAX_LEVEL`** (MSAN, TSAN) | `ATTACH PARTITION` keeps a legacy-level flag after it resets the part level. Reproduced manually on debug builds of stable 26.8, upstream 26.8 and upstream master. | Not fixed upstream ([#109686](https://github.com/ClickHouse/ClickHouse/pull/109686) open). Also in stable-26.3 and antalya-26.6; not a regression in 26.8. Issue [#3109](https://github.com/Altinity/ClickHouse/issues/3109) |
| **`!part.empty()`** (TSAN) | The schema cache returns a column with an empty name on the second read of a file. Reproduced manually on stable 26.8 and upstream 26.8 debug builds; master doesn't abort. | Fixed upstream in [#125134](https://github.com/ClickHouse/ClickHouse/pull/125134), not in 26.8. Also in stable-26.3 and antalya-26.6; not a regression in 26.8. Workaround: `schema_inference_use_cache_for_file=0`. Issue [#3115](https://github.com/Altinity/ClickHouse/issues/3115) |
| **`Got unexpected tail_ptr`** (MSAN; ASAN in the first run) | Experimental transactions with several nodes. Pre-existing since at least 25.8. | [#2989](https://github.com/Altinity/ClickHouse/issues/2989) |

**3. Other (ASAN 5/15, MSAN 2/15, TSAN 3/12).** Known flaky or sanitizer-timing tests (`alter_attach_partition_3` on ASAN, `disk_level_encryption` and `s3_aws_2` on MSAN, `lightweight_delete` on TSAN), `MEMORY_LIMIT_EXCEEDED` ([#2992](https://github.com/Altinity/ClickHouse/issues/2992)), sanitizer-only `tiered_storage` leaves, and one TSAN job that exited with code 127 (`ldap_role_mapping`, cause unknown).

#### Conclusion
No ASAN, TSAN, MSAN or UBSAN error report was found; the only sanitizer report is the minor LDAP leak ([#2993](https://github.com/Altinity/ClickHouse/issues/2993)). The sanitizer runs found two upstream bugs, `level == MAX_LEVEL` ([#3109](https://github.com/Altinity/ClickHouse/issues/3109)) and `!part.empty()` ([#3115](https://github.com/Altinity/ClickHouse/issues/3115)). Both also exist in stable-26.3 and antalya-26.6, so they are not regressions in 26.8; only the abort on sanitizer builds is new (26.6+, upstream [#105256](https://github.com/ClickHouse/ClickHouse/pull/105256)), and they are probably not release blockers. In 26.8, both abort only debug and sanitizer builds. On release builds they cause a merge error after an unusual `ATTACH` and an `AMBIGUOUS_COLUMN_NAME` error on a repeated file read. The `!part.empty()` fix exists upstream (26.11) and can be backported. The remaining failures are expected sanitizer overhead (OOM under ASAN, job time limits under TSAN/MSAN).

### Compatibility with Client Drivers

The following client drivers SHALL be tested for compatibility:

#### Python `clickhouse_driver`

clickhouse-driver version: 
* 0.2.10

Results: 
* https://altinity-internal-test-reports.s3.amazonaws.com/index.html#reports/26.8.54-lts/lts_clickhouse_driver/

**Results:** 479 passed, 7 skipped, 0 failed (on 26.8.54; for comparison, 26.3.13: 371 passed, 113 skipped, 2 failed).

The 7 skipped tests are the 4 JSON tests below, 2 tests that only run when NumPy is not installed, and 1 certificate validation test.

**JSON type (driver compatibility gap, 4 tests skipped)**

clickhouse-driver 0.2.10 supports `Object('json')`, but ClickHouse removed that type in 25.11 in favor of native `JSON`:

* ClickHouse: [#85718](https://github.com/ClickHouse/ClickHouse/pull/85718) — removed `Object('json')`
* clickhouse-driver: [#478](https://github.com/mymarilyn/clickhouse-driver/pull/478) — native `JSON` type support (not yet released in 0.2.10)

Without a patch, JSON tests fail on both sides: with the old `Object('json')` syntax the server returns `Unknown data type family: Object`; with native `JSON` syntax the driver returns `Unknown type JSON`. Tests are skipped on 25.11+ via [`diff-26.3.patch`](https://github.com/Altinity/clickhouse-regression/blob/main/lts/clickhouse_driver/configs/patches/diff-26.3.patch) until the driver supports native JSON.

**DateTime timezone (fixed in ClickHouse 26.7)**

The 2 `test_use_client_timezone` failures seen on 26.3 ([#108038](https://github.com/ClickHouse/ClickHouse/issues/108038), `use_client_time_zone` ignored for string datetime literals in INSERT when `async_insert` is enabled) were fixed by [#109051](https://github.com/ClickHouse/ClickHouse/pull/109051) in 26.7. All `test_use_client_timezone` tests pass on 26.8.54.




The [clickhouse-driver](https://github.com/mymarilyn/clickhouse-driver) driver.

Compatibility with the [clickhouse-driver](https://github.com/mymarilyn/clickhouse-driver) driver.

#### ODBC `clickhouse-odbc`

clickhouse-odbc version: 
* v1.2.1.20220905

Results: 
* https://altinity-internal-test-reports.s3.amazonaws.com/index.html#reports/26.8.54-lts/lts_clickhouse_odbc/

The operation of [clickhouse-odbc](https://github.com/ClickHouse/clickhouse-odbc) driver.

#### SQLAlchemy

clickhouse-sqlalchemy version: 
* 0.3.2

Results: 
* https://altinity-internal-test-reports.s3.amazonaws.com/index.html#reports/26.8.54-lts/lts_clickhouse_sqlalchemy/

The [clickhouse-sqlalchemy](https://github.com/xzkostyan/clickhouse-sqlalchemy) ClickHouse dialect for SQLAlchemy.

#### Java `clickhouse-jdbc`

clickhouse-jdbc version: 
* v0.11.2

Results: 
* https://altinity-internal-test-reports.s3.amazonaws.com/index.html#reports/26.8.54-lts/lts_clickhouse_jdbc/

**Results:** Tests run: 3164, Failures: 0, Errors: 0, Skipped: 21 (clickhouse-jdbc v0.11.2 against ClickHouse 26.8.54.10001).

| Module | Tests run | Failures | Errors | Skipped |
| --- | --- | --- | --- | --- |
| `jdbc-v2` unit tests | 2002 | 0 | 0 | 0 |
| `jdbc-v2` integration tests | 801 | 0 | 0 | 21 |
| `clickhouse-jdbc` unit tests | 126 | 0 | 0 | 0 |
| `clickhouse-jdbc` integration tests | 235 | 0 | 0 | 0 |

DBeaver version: 
* 26.2.1 (bundled clickhouse-jdbc 0.10.0)

Results (DBeaver): 
* https://altinity-internal-test-reports.s3.amazonaws.com/index.html#reports/26.8.54-lts/lts_dbeaver/ - bundled driver
* https://altinity-internal-test-reports.s3.amazonaws.com/index.html#reports/26.8.54-lts/lts_dbeaver_ui/ - UI

Known issue: [dbeaver/dbeaver#43188](https://github.com/dbeaver/dbeaver/issues/43188). DBeaver can't parse Altinity server versions, logs `Can't determine ClickHouse server version for JSON rendering` on every connection, and shows `JSON` values as `{a=1, b=[1, 2]}` instead of JSON. Fixed by [dbeaver/dbeaver#43197](https://github.com/dbeaver/dbeaver/pull/43197) in DBeaver 26.3.1; DBeaver 26.3.0 and earlier, including 26.2.1 used here, are affected. Users who need `JSON` columns rendered as JSON should use DBeaver 26.3.1 or later.

The [clickhouse-jdbc](https://github.com/ClickHouse/clickhouse-jdbc) driver.

### Backup `clickhouse-backup`

Results: 
* https://altinity-internal-test-reports.s3.amazonaws.com/index.html#reports/26.8.54-lts/clickhouse-backup/

Results (ACM):
* https://altinity-internal-test-reports.s3.amazonaws.com/index.html#reports/26.8.54-lts/clickhouse-backup-acm/

Compatibility with the [clickhouse-backup](https://github.com/altinity/clickhouse-backup) utility.

### Compatibility With Operation on Kubernetes

#### Kubernetes `clickhouse-operator`

Note:
the build tag used for the run: altinityinfra/clickhouse-server:0-26.8.54.10001.altinitytest

clickhouse-operator version: 
* 0.27.4 (official Altinity/clickhouse-operator repo, latest at the time of the run)

Results: 
* [https://altinity-internal-test-reports.s3.amazonaws.com/index.html#reports/26.8.54-lts/clickhouse-operator/](https://altinity-internal-test-reports.s3.amazonaws.com/index.html#reports/26.8.54-lts/clickhouse-operator/)

Run summary (2026-12-10, 3h 11m, TestFlows, keeper_type=zookeeper, fips140_mode=only): 97.8% OK. Scenarios: 132 total, 127 OK, 5 Skip. Checks: 89 OK. Steps: 11183 total, 11087 OK, 90 Skip, 6 XFail.

Skipped scenarios:
* test_010013_1. Automatic schema propagation for shards
* test_010016_1. Test XML injection using unescaped settings
* test_010032. Test rolling update logic
* test_010051. Test ClickHouse metrics exclusion
* test_010064. Test CHK watch triggers CHI reconcile on keeper resource update

Compatibility with [clickhouse-operator](https://github.com/altinity/clickhouse-operator).

#### Altinity.Cloud

Results: 
* https://altinity-internal-test-reports.s3.amazonaws.com/index.html#reports/26.8.54-lts/acm-launch-and-upgrade/launch_with_26.8.57.10001.altinitytest/

Compatibility with Altinity.Cloud.

#### Terraform

Provider: altinity/altinitycloud 0.9.0

Command:
```
python ./terraform/run/aws.py --feature "byoc_clickhouse.clusters" --env-name autotest-aws-byoc-regression-kp --test-to-end --pause-on-fail "*" --log raw.log
```

Results: 
* https://altinity-internal-test-reports.s3.amazonaws.com/index.html#reports/26.8.54-lts/terraform/

Run summary (2026-12-15, 3h 3m, AWS BYOC, TestFlows 2.0.240813.1212956): 1 module, 1 feature (1 failed). Scenarios: 38 total, 35 OK, 1 Fail, 2 Skip. Examples: 5 OK. Steps: 939 total, 937 OK, 2 Fail.

Known fail (flaky):
* `/aws/clusters/cluster extra disks can be added`. The CHI of the cluster was not applied as configured within 900s.

Skipped scenarios:
* `/aws/clusters/cluster image can be changed`
* `/aws/clusters/cluster can be removed`

Compatibility with the Altinity.Cloud Terraform provider on a BYOC cluster.

### Production Cluster Operation

Results: OK

Approved by Mikhail Filimonov. 

### Upgrade and Downgrade

Results: 
* https://altinity-internal-test-reports.s3.amazonaws.com/index.html#reports/26.8.54-lts/acm-launch-and-upgrade/upgrade_downgrade_from_26.3.13.10001.altinitytest_to_26.8.57.10001.altinitytest/


The upgrade and downgrade.

#### Upgrade

* from 26.3 to 26.8

#### Downgrade

* From 26.8 to 26.3

### Compatibility With BI Tools

Compatibility with the following BI tools.

#### Grafana

Results: 
* https://altinity-internal-test-reports.s3.amazonaws.com/index.html#reports/26.8.54-lts/lts_grafana/

Compatibility with [Grafana].

#### Tableau

Results:
* Not yet available (blocked) due to licensing error. Will be updated as soon as issue is resolved.

Compatibility with [Tableau].

#### Superset

Results:
* https://altinity-internal-test-reports.s3.amazonaws.com/index.html#reports/26.8.54-lts/lts_superset_clickhouse_connect/ - clickhouse-connect
* https://altinity-internal-test-reports.s3.amazonaws.com/index.html#reports/26.8.54-lts/lts_superset_clickhouse_sqlalchemy/ - clickhouse-sqlalchemy

Compatibility with [Superset].

The tests were run against Superset version `4.1.1`. Currently, there is an issue with establishing a connection to ClickHouse in Superset `5.0.0 (latest)`, due to the absence of the `clickhouse-connect` library in the default setup. This default setup follows the same test procedure we used previously with version `4.1.1`.

### Docker Image Vulnerability Scanning

#### Grype

Results:
* [ClickHouse-Keeper](https://s3.amazonaws.com/altinity-build-artifacts/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/grype/altinityinfra_clickhouse-keeper_0-26.8.65.10001.altinitystable/results.html)
* [ClickHouse-Server Alpine](https://s3.amazonaws.com/altinity-build-artifacts/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/grype/altinityinfra_clickhouse-server_0-26.8.65.10001.altinitystable-alpine/results.html)
* [ClickHouse-Server Ubuntu](https://s3.amazonaws.com/altinity-build-artifacts/REFs/v26.8.65.10001.altinitystable/6ccec3fa315a8709e9d34ba492166de91fc71ec7/grype/altinityinfra_clickhouse-server_0-26.8.65.10001.altinitystable/results.html)



[Grype](https://github.com/anchore/grype) Docker image vulnerability scanner.

[Grafana]: https://grafana.com/
[Tableau]: https://www.tableau.com/
[Superset]: https://superset.apache.org/
[ClickHouse]: https://clickhouse.tech
[Git]: https://git-scm.com/
[GitHub]: https://github.com
