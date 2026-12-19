"""E2E silence watchdog — kills hung verification processes after N silent seconds.

Streams stdout and stderr live. Any byte written resets the silence timer.
If no output arrives for `silence_seconds` (default: 180s / 3 min), the entire
child process group is terminated cleanly and exits with code 124.
"""

from __future__ import annotations

import os
import selectors
import signal
import subprocess
import sys
import time
from typing import Sequence


SILENCE_EXIT_CODE = 124


def _terminate_process_group(proc: subprocess.Popen[bytes]) -> None:
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    except PermissionError:
        proc.terminate()

    deadline = time.monotonic() + 5.0
    while proc.poll() is None and time.monotonic() < deadline:
        time.sleep(0.05)

    if proc.poll() is None:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except PermissionError:
            proc.kill()


def run_with_silence_watchdog(
    cmd: Sequence[str],
    *,
    silence_seconds: float = 180.0,
    cwd: str | None = None,
) -> int:
    """Run `cmd`, streaming output and killing it if silent past `silence_seconds`."""
    if not cmd:
        raise ValueError("watchdog requires a command to run")
    if silence_seconds <= 0:
        raise ValueError("silence_seconds must be positive")

    proc = subprocess.Popen(
        list(cmd),
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    assert proc.stdout is not None and proc.stderr is not None

    sel = selectors.DefaultSelector()
    sel.register(proc.stdout, selectors.EVENT_READ, data=sys.stdout.buffer)
    sel.register(proc.stderr, selectors.EVENT_READ, data=sys.stderr.buffer)

    last_output = time.monotonic()
    timed_out = False

    try:
        while sel.get_map():
            remaining = silence_seconds - (time.monotonic() - last_output)
            if remaining <= 0:
                timed_out = True
                break

            events = sel.select(timeout=min(remaining, 0.25))
            for key, _ in events:
                stream = key.fileobj
                data = os.read(stream.fileno(), 4096)
                if not data:
                    sel.unregister(stream)
                    continue
                last_output = time.monotonic()
                key.data.write(data)
                key.data.flush()

            if proc.poll() is not None and not events:
                # Drain any buffered bytes before exiting.
                for key in list(sel.get_map().values()):
                    chunk = os.read(key.fileobj.fileno(), 4096)
                    if chunk:
                        key.data.write(chunk)
                        key.data.flush()
                    sel.unregister(key.fileobj)
                break

        if timed_out:
            _terminate_process_group(proc)
            sys.stderr.write(
                f"\n[foundry watchdog] Killed after {silence_seconds:.0f}s with no log output.\n"
            )
            sys.stderr.flush()
            return SILENCE_EXIT_CODE

        return proc.wait()
    finally:
        sel.close()
        for pipe in (proc.stdout, proc.stderr):
            try:
                pipe.close()
            except OSError:
                pass
