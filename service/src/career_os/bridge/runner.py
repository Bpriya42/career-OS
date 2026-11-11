"""The only place that starts `node` (TP ADR-0025)."""

import os
import signal
import subprocess
import time
from dataclasses import dataclass

from career_os.bridge import env as benv
from career_os.bridge.paths import RootPaths
from career_os.bridge.scripts import SCRIPTS
from career_os.obs.events import span
from career_os.obs.redact import redact

TAIL_BYTES = 8192
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


@dataclass(frozen=True)
class BridgeResult:
    script: str
    args: list[str]
    exit_code: int  # -1 = timed out (process tree killed)
    stdout: str
    stderr_tail: str  # last 8 KB, already redacted
    duration_ms: int

    @property
    def ok(self) -> bool:
        return self.exit_code == 0


def node_version(node: str) -> str:
    try:
        return subprocess.run(
            [node, "--version"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
            creationflags=_NO_WINDOW,
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _kill_tree(proc: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(proc.pid)],
            capture_output=True,
            check=False,
            creationflags=_NO_WINDOW,
        )
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            proc.kill()


def _tail(data: bytes) -> str:
    text = data[-TAIL_BYTES:].decode("utf-8", errors="replace")
    return redact(text)


def run(
    cfg,
    src,
    script_key: str,
    args: list[str],
    *,
    timeout_s: int,
    stdin: str | None = None,
    task_id: int | None = None,
) -> BridgeResult:
    entry = SCRIPTS[script_key]  # KeyError = programming error: only registry scripts run
    script_path = benv.vendor_dir(cfg) / entry.file
    node = benv.node_path()
    root = RootPaths.for_cfg(cfg).root
    full_args = [str(a) for a in args]
    with span(src, "bridge", script_key, task_id=task_id) as h:
        t0 = time.monotonic()
        proc = subprocess.Popen(
            [node, str(script_path), *full_args],
            cwd=root,
            env=benv.child_env(root),
            stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=_NO_WINDOW,
            start_new_session=(os.name != "nt"),
        )
        try:
            out, err = proc.communicate(
                input=stdin.encode("utf-8") if stdin is not None else None, timeout=timeout_s
            )
            code = proc.returncode
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            out, err = proc.communicate()
            code = -1
        duration_ms = int((time.monotonic() - t0) * 1000)
        result = BridgeResult(
            script=script_key,
            args=full_args,
            exit_code=code,
            stdout=out.decode("utf-8", errors="replace"),
            stderr_tail=_tail(err),
            duration_ms=duration_ms,
        )
        h.detail.update(exitCode=code, durationMs=duration_ms, stderrTail=result.stderr_tail)
        h.status = "ok" if code == 0 else "partial" if code == 2 else "failed"
        return result
