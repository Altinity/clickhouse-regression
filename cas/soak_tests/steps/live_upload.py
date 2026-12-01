"""Upload ``store_capture/`` while the run is going, so a dead runner leaves evidence.

The workflow uploads logs in its last step. When the runner is lost mid-run (it was, on
the first CI run of S01 full) that step never runs and everything is gone. This thread
syncs the capture files to the report bucket every ``interval_s`` seconds.

Off unless the workflow turned log upload on (``UPLOAD_LOGS=1``) and ``setup.sh`` set
``SUITE_REPORT_BUCKET_PATH``. Files land under ``<report path>/store_capture_live/``.

Nothing here raises. A failed sync is remembered in ``last_status`` and tried again.
"""

import os
import shlex
import threading

from cas.soak_tests.steps.store_capture import run_cmd


def sync_command(src_dir, env):
    """The ``aws s3 sync`` command for this environment, or ``None`` when upload is off."""
    if str(env.get("UPLOAD_LOGS", "")).strip() != "1":
        return None
    bucket = str(env.get("SUITE_REPORT_BUCKET_PATH", "")).strip().rstrip("/")
    if not bucket:
        return None
    return (
        ["aws"]
        + shlex.split(str(env.get("aws_endpoint_args", "")))
        + [
            "s3", "sync", src_dir, f"{bucket}/store_capture_live/",
            "--exclude", "*", "--include", "*.log", "--only-show-errors",
        ]
    )


class LiveUploader(threading.Thread):
    def __init__(self, src_dir, interval_s=60.0, env=None, run=run_cmd):
        super().__init__(daemon=True, name="live-upload")
        self.src_dir = src_dir
        self.interval_s = interval_s
        self._cmd = sync_command(src_dir, os.environ if env is None else env)
        self._run = run
        self._stop_evt = threading.Event()
        self.last_status = "off" if self._cmd is None else "not run yet"

    @property
    def enabled(self):
        return self._cmd is not None

    def sync_once(self):
        if self._cmd is None:
            return self.last_status
        try:
            out = self._run(self._cmd, timeout=120)
            self.last_status = "ok" if not out.strip() else out.strip()[:200]
        except Exception as e:
            self.last_status = f"error: {e}"
        return self.last_status

    def run(self):
        if self._cmd is None:
            return
        while not self._stop_evt.wait(self.interval_s):
            self.sync_once()

    def stop(self):
        """Stop the loop and do one last sync."""
        self._stop_evt.set()
        self.join(timeout=150)
        return self.sync_once()


def start_live_upload(src_dir, interval_s=60.0):
    up = LiveUploader(src_dir, interval_s)
    if up.enabled:
        up.start()
    return up
