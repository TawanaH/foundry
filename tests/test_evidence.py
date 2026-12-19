"""Tests for the deterministic PR body evidence gate."""

from __future__ import annotations

import unittest

from foundry.evidence import check_pr_evidence


class EvidenceGateTests(unittest.TestCase):
    def test_passes_with_filled_criteria_table(self) -> None:
        body = """
Fixes broken CSV export when filenames include spaces.

Closes #14

## Verification

| Criterion | Status | Proof |
|---|---|---|
| Export quotes filenames with spaces | Verified | `pytest tests/test_export.py` (3 passed) |
| Browser download triggers cleanly | Verified | Playwright screenshot ![after](https://example.com/after.png) |

Created with Claude Opus 5.5 in T3 Code.
"""
        res = check_pr_evidence(body, changed_files=["src/Export.tsx"], require_screenshots_on_ui=True)
        self.assertTrue(res.passed, res.errors)
        self.assertEqual(res.criteria_rows, 2)
        self.assertTrue(res.has_screenshots)

    def test_fails_when_verification_section_missing(self) -> None:
        res = check_pr_evidence("Just a summary with no proof.")
        self.assertFalse(res.passed)
        self.assertTrue(any("Verification" in e for e in res.errors))

    def test_fails_when_proof_cell_has_placeholder(self) -> None:
        body = """
## Verification

| Criterion | Status | Proof |
|---|---|---|
| Works | Verified | TODO add screenshot |
"""
        res = check_pr_evidence(body)
        self.assertFalse(res.passed)
        self.assertTrue(any("placeholder" in e for e in res.errors))

    def test_fails_when_ui_changed_without_screenshot_if_required(self) -> None:
        body = """
## Verification

| Criterion | Status | Proof |
|---|---|---|
| Button renders | Verified | `npm test` passed |
"""
        res = check_pr_evidence(body, changed_files=["src/Button.tsx"], require_screenshots_on_ui=True)
        self.assertFalse(res.passed)
        self.assertTrue(any("screenshot" in e.lower() for e in res.errors))


if __name__ == "__main__":
    unittest.main()
