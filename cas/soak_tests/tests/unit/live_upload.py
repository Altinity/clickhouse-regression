from testflows.core import *
from testflows.asserts import error

from cas.soak_tests.steps.live_upload import LiveUploader, sync_command

_ON = {
    "UPLOAD_LOGS": "1",
    "SUITE_REPORT_BUCKET_PATH": "s3://bucket/x86/cas_soak/",
    "aws_endpoint_args": "--endpoint-url https://s3.example.com",
}


@TestScenario
@Name("live upload is off unless log upload and a report path are set")
def off_by_default(self):
    assert sync_command("/d", {}) is None, error()
    assert sync_command("/d", {**_ON, "UPLOAD_LOGS": "0"}) is None, error()
    assert sync_command("/d", {**_ON, "SUITE_REPORT_BUCKET_PATH": ""}) is None, error()
    up = LiveUploader("/d", env={})
    assert up.enabled is False and up.last_status == "off", error()
    up.start()
    up.join(timeout=2)
    assert not up.is_alive(), error()


@TestScenario
@Name("live upload command syncs only logs under a store_capture_live prefix")
def command_shape(self):
    cmd = sync_command("/d/store_capture", _ON)
    assert cmd[:4] == ["aws", "--endpoint-url", "https://s3.example.com", "s3"], error()
    assert cmd[4:7] == ["sync", "/d/store_capture", "s3://bucket/x86/cas_soak/store_capture_live/"], error()
    assert cmd[7:] == ["--exclude", "*", "--include", "*.log", "--only-show-errors"], error()
    plain = sync_command("/d", {**_ON, "aws_endpoint_args": ""})
    assert plain[:2] == ["aws", "s3"], error()


@TestScenario
@Name("live upload reports a failed sync and tries again")
def failure_is_remembered(self):
    calls = []

    def run(args, timeout=60):
        calls.append(args)
        return "exit 1: AccessDenied" if len(calls) == 1 else ""

    up = LiveUploader("/d", env=_ON, run=run)
    assert up.sync_once().startswith("exit 1"), error()
    assert up.sync_once() == "ok", error()
    assert len(calls) == 2, error()


@TestScenario
@Name("live upload survives a command that raises")
def raising_command(self):
    def run(args, timeout=60):
        raise OSError("no aws")

    up = LiveUploader("/d", env=_ON, run=run)
    assert up.sync_once() == "error: no aws", error()


@TestFeature
@Name("live upload")
def feature(self):
    for sc in loads(current_module(), Scenario):
        Scenario(run=sc)
