"""Tests for the E2E silence watchdog."""

from __future__ import annotations

import sys
import unittest

from foundry.watchdog import SILENCE_EXIT_CODE, run_with_silence_watchdog


class WatchdogTests(unittest.TestCase):
    def test_passes_normal_command(self) -> None:
        rc = run_with_silence_watchdog(
            [sys.executable, "-c", "print('hello'); raise SystemExit(0)"],
            silence_seconds=2.0,
        )
        self.assertEqual(rc, 0)

    def test_resets_silence_timer_when_output_streams(self) -> None:
        code = (
            "import time\n"
            "for i in range(4):\n"
            "    print(i, flush=True)\n"
            "    time.sleep(0.15)\n"
        )
        rc = run_with_silence_watchdog([sys.executable, "-c", code], silence_seconds=0.45)
        self.assertEqual(rc, 0)

    def test_kills_hung_silent_process_with_exit_124(self) -> None:
        rc = run_with_silence_watchdog(
            [sys.executable, "-c", "import time; time.sleep(10)"],
            silence_seconds=0.35,
        )
        self.assertEqual(rc, SILENCE_EXIT_CODE)


if __name__ == "__main__":
    unittest.main()
