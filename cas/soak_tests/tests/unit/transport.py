import socket
import urllib.error

from testflows.core import *
from testflows.asserts import error

from cas.soak_tests.steps.http import (
    ABORTED_CODE,
    KEEPER_EXCEPTION_CODE,
    LEASE_ADMISSION_BUDGET_S,
    LEASE_ADMISSION_POLL_S,
    NODE_DOWN_CODES,
    QueryError,
    is_aborted,
    is_keeper_transient,
    is_node_down,
    is_socket_timeout,
    is_transport_error,
    retry_lease_admission,
    retry_on_transport,
)


def aborted_query_error():
    body = "Code: 236. DB::Exception: ... ABORTED, retry the operation. (ABORTED)"
    return QueryError("HttpNode(x:1)", 500, body, "INSERT INTO t VALUES")


def unknown_table_error():
    body = "Code: 60. DB::Exception: Table t does not exist. (UNKNOWN_TABLE)"
    return QueryError("HttpNode(x:1)", 500, body, "INSERT INTO t VALUES")


def query_cancelled_error():
    body = (
        "Code: 394. DB::Exception: Query was cancelled. (QUERY_WAS_CANCELLED) "
        "(version 26.6.1.1)"
    )
    return QueryError("HttpNode(localhost:8124)", 500, body, "INSERT INTO t VALUES")


def lease_pause_error():
    body = (
        "Code: 210. DB::Exception: content-addressed pool 'ca_soak_clickhouse1' -- "
        "resident readable runtime: the operation is no longer admitted -- the mount "
        "lease has too little time left for another request (writes are paused and "
        "resume once the lease renewal is confirmed), or this table's runtime was "
        "detached; TRANSIENT unavailability, not damage. (NETWORK_ERROR)"
    )
    return QueryError("HttpNode(localhost:8123)", 500, body, "INSERT INTO s01_huge SELECT 1")


def append_refused_before_send_error():
    body = (
        "Code: 210. DB::Exception: CAS write could not be committed (CAS ref-log "
        "append for namespace 'ca_soak_clickhouse1/store/x' txn 4-422 was refused "
        "BEFORE any request was sent — the append lane is NOT wedged); retrying "
        "later. (NETWORK_ERROR)"
    )
    return QueryError("HttpNode(localhost:8123)", 500, body, "INSERT INTO s02_first SELECT 1")


def lease_not_held_error():
    body = (
        "Code: 210. DB::Exception: content-addressed disk 'ca' -- mount lease not "
        "held; backing may be temporarily unreachable; TRANSIENT unavailability, "
        "not damage. (NETWORK_ERROR)"
    )
    return QueryError("HttpNode(localhost:8123)", 500, body, "INSERT INTO t VALUES")


def uncertain_put_error():
    body = (
        "Code: 210. DB::Exception: CAS write could not be committed (stageManifest: "
        "part-manifest PUT is UNCERTAIN (retry budget exhausted)); retrying later. "
        "(NETWORK_ERROR)"
    )
    return QueryError("HttpNode(localhost:8123)", 500, body, "INSERT INTO t VALUES")


def keeper_operation_timeout_error():
    body = (
        "Code: 999. Coordination::Exception: Coordination error: Operation timeout, "
        "path /clickhouse/tables/t/mutations. (KEEPER_EXCEPTION) (version 26.6.1.1)"
    )
    return QueryError("HttpNode(localhost:8123)", 500, body, "ALTER TABLE t DELETE WHERE 1")


@TestScenario
@Name("connection refused is transport")
def connection_refused_is_transport(self):
    err = urllib.error.URLError(ConnectionRefusedError(111, "Connection refused"))
    assert is_transport_error(err) is True, error()


@TestScenario
@Name("query error is not transport")
def query_error_is_not_transport(self):
    assert is_transport_error(aborted_query_error()) is False, error()
    assert is_transport_error(unknown_table_error()) is False, error()
    assert aborted_query_error().is_aborted is True, error()
    assert ABORTED_CODE == 236, error()


@TestScenario
@Name("query cancelled is node down but not transport")
def query_cancelled_is_node_down_but_not_transport(self):
    e = query_cancelled_error()
    assert is_transport_error(e) is False, error()
    assert e.is_node_down is True, error()
    assert is_node_down(e) is True, error()


@TestScenario
@Name("aborted is not node down")
def aborted_is_not_node_down(self):
    e = aborted_query_error()
    assert e.is_node_down is False, error()
    assert is_node_down(e) is False, error()


@TestScenario
@Name("node down codes include observed codes")
def node_down_codes_include_observed_codes(self):
    assert 394 in NODE_DOWN_CODES and 210 in NODE_DOWN_CODES, error()


@TestScenario
@Name("socket timeout classification")
def socket_timeout_classification(self):
    assert is_transport_error(socket.timeout("timed out")) is True, error()
    assert is_socket_timeout(socket.timeout("timed out")) is True, error()
    assert is_socket_timeout(ConnectionRefusedError(111, "Connection refused")) is False, error()


@TestScenario
@Name("retry recovers after node comes back")
def retry_recovers_after_node_comes_back(self):
    calls = {"n": 0}

    def attempt():
        calls["n"] += 1
        if calls["n"] <= 3:
            raise urllib.error.URLError(ConnectionRefusedError(111, "Connection refused"))
        return "ok"

    out = retry_on_transport(attempt, attempts=10, sleep_fn=lambda s: None)
    assert out == "ok", error()
    assert calls["n"] == 4, error()


@TestScenario
@Name("non transport error propagates immediately")
def non_transport_error_propagates_immediately(self):
    calls = {"n": 0}

    def attempt():
        calls["n"] += 1
        raise unknown_table_error()

    try:
        retry_on_transport(attempt, attempts=5, sleep_fn=lambda s: None)
        assert False, error("expected QueryError")
    except QueryError:
        assert calls["n"] == 1, error()


@TestScenario
@Name("query cancelled is retried and recovers")
def query_cancelled_is_retried_and_recovers(self):
    calls = {"n": 0}

    def attempt():
        calls["n"] += 1
        if calls["n"] <= 2:
            raise query_cancelled_error()
        return "ok"

    assert retry_on_transport(attempt, attempts=10, sleep_fn=lambda s: None) == "ok", error()
    assert calls["n"] == 3, error()


@TestScenario
@Name("retry timeouts false does not multiply")
def retry_timeouts_false_does_not_multiply(self):
    calls = {"n": 0}

    def attempt():
        calls["n"] += 1
        raise TimeoutError("timed out")

    try:
        retry_on_transport(
            attempt, attempts=5, sleep_fn=lambda s: None, retry_timeouts=False
        )
        assert False, error("expected TimeoutError")
    except TimeoutError:
        assert calls["n"] == 1, error()


@TestScenario
@Name("keeper operation timeout is retried")
def keeper_operation_timeout_is_retried(self):
    e = keeper_operation_timeout_error()
    assert e.is_keeper_transient is True, error()
    assert is_keeper_transient(e) is True, error()
    assert KEEPER_EXCEPTION_CODE == 999, error()
    calls = {"n": 0}

    def attempt():
        calls["n"] += 1
        if calls["n"] <= 2:
            raise e
        return "ok"

    assert retry_on_transport(attempt, attempts=10, sleep_fn=lambda s: None) == "ok", error()
    assert calls["n"] == 3, error()


@TestScenario
@Name("persistent aborted is absorbed by transport envelope")
def persistent_aborted_is_absorbed_by_transport_envelope(self):
    err = aborted_query_error()
    assert is_aborted(err), error()
    calls = {"n": 0}

    def fn():
        calls["n"] += 1
        if calls["n"] < 4:
            raise err
        return "ok"

    slept = []
    assert retry_on_transport(fn, attempts=10, sleep_fn=slept.append) == "ok", error()
    assert calls["n"] == 4, error()
    assert len(slept) == 3, error()


@TestScenario
@Name("lease admission pause is not a lost lease or a node-down")
def lease_admission_pause_is_not_a_lost_lease_or_a_node_down(self):
    pause = lease_pause_error()
    refused = append_refused_before_send_error()
    lost = lease_not_held_error()
    uncertain = uncertain_put_error()
    assert pause.is_lease_admission_pause is True, error()
    assert refused.is_lease_admission_pause is True, error()
    assert lost.is_lease_admission_pause is False, error()
    assert uncertain.is_lease_admission_pause is False, error()
    assert pause.is_node_down is False, error()
    assert is_node_down(pause) is False, error()
    assert lost.is_node_down is True, error()
    assert uncertain.is_node_down is True, error()


@TestScenario
@Name("lease admission pause retries through one ttl")
def lease_admission_pause_retries_through_one_ttl(self):
    clock = {"t": 0.0}
    slept = []
    calls = {"n": 0}

    def mono():
        return clock["t"]

    def sleep(seconds):
        slept.append(seconds)
        clock["t"] += seconds

    def attempt():
        calls["n"] += 1
        if calls["n"] < 3:
            raise lease_pause_error()
        return "ok"

    out = retry_lease_admission(attempt, sleep_fn=sleep, monotonic=mono)
    assert out == "ok", error()
    assert calls["n"] == 3, error()
    assert slept == [LEASE_ADMISSION_POLL_S, LEASE_ADMISSION_POLL_S], error()


@TestScenario
@Name("lease admission pause stops after one ttl")
def lease_admission_pause_stops_after_one_ttl(self):
    clock = {"t": 0.0}
    slept = []
    calls = {"n": 0}

    def mono():
        return clock["t"]

    def sleep(seconds):
        slept.append(seconds)
        clock["t"] += seconds

    def attempt():
        calls["n"] += 1
        raise append_refused_before_send_error()

    try:
        retry_lease_admission(attempt, sleep_fn=sleep, monotonic=mono)
        assert False, error("expected QueryError")
    except QueryError as e:
        assert e.is_lease_admission_pause, error()
    assert sum(slept) == LEASE_ADMISSION_BUDGET_S, error()
    assert clock["t"] == LEASE_ADMISSION_BUDGET_S, error()
    assert calls["n"] == len(slept) + 1, error()


@TestScenario
@Name("transport retry does not multiply a lease pause")
def transport_retry_does_not_multiply_a_lease_pause(self):
    calls = {"n": 0}

    def attempt():
        calls["n"] += 1
        raise lease_pause_error()

    try:
        retry_on_transport(attempt, attempts=5, sleep_fn=lambda s: None)
        assert False, error("expected QueryError")
    except QueryError as e:
        assert e.is_lease_admission_pause, error()
    assert calls["n"] == 1, error()


@TestScenario
@Name("backoff is bounded and capped")
def backoff_is_bounded_and_capped(self):
    sleeps = []

    def attempt():
        raise OSError("down")

    try:
        retry_on_transport(
            attempt,
            attempts=8,
            backoff_s=0.5,
            max_backoff_s=8.0,
            sleep_fn=sleeps.append,
        )
        assert False, error("expected OSError")
    except OSError:
        assert len(sleeps) == 7, error()
        assert all(s <= 8.0 for s in sleeps), error()
        assert sleeps[0] == 0.5 and sleeps[-1] == 8.0, error()


@TestFeature
@Name("transport")
def feature(self):
    for scenario in loads(current_module(), Scenario):
        Scenario(run=scenario)
