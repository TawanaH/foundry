"""Tests for deterministic risk-tier classification and merge-blocker hook."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from foundry.config import load_config
from foundry.risk import classify_paths, evaluate_pretool_hook


class RiskTierTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.cfg = load_config(global_path=Path(self._tmp.name) / "missing.toml")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_low_risk_docs_and_flows_allow_agent_merge(self) -> None:
        dec = classify_paths(["README.md", "docs/guide.md", "maestro/login.yaml"], self.cfg.risk)
        self.assertEqual(dec.tier, "low")
        self.assertTrue(dec.allow_agent_merge)

    def test_medium_risk_app_code_allows_agent_merge(self) -> None:
        dec = classify_paths(["src/components/Button.tsx", "assets/logo.png"], self.cfg.risk)
        self.assertEqual(dec.tier, "medium")
        self.assertTrue(dec.allow_agent_merge)

    def test_high_risk_judge_infra_and_monetary_paths_block_agent_merge(self) -> None:
        high_cases = [
            ".github/workflows/ci.yml",
            "AGENTS.md",
            "skills/tdd/SKILL.md",
            "hooks/pre-commit.sh",
            "eslint.config.mjs",
            "package.json",
            "pyproject.toml",
            "db/migrations/0003_add_index.sql",
            "infra/main.tf",
            "terraform/prod/vpc.tfvars",
            "Dockerfile",
            "aws/ecs-cluster.yaml",
            "src/billing/checkout.ts",
            "src/payments/stripe_webhook.py",
        ]
        for path in high_cases:
            with self.subTest(path=path):
                dec = classify_paths(["README.md", "src/app.py", path], self.cfg.risk)
                self.assertEqual(dec.tier, "high")
                self.assertFalse(dec.allow_agent_merge)
                self.assertTrue(any(f == path for f, _ in dec.high_matches))

    def test_pretool_hook_blocks_gh_pr_merge_on_high_risk(self) -> None:
        payload = {"tool_name": "Bash", "tool_input": {"command": "gh pr merge 42 --squash"}}
        with patch("foundry.risk.changed_files_pr", return_value=["src/app.py", "infra/eks.tf"]):
            allowed, msg = evaluate_pretool_hook(payload, self.cfg, Path(self._tmp.name))
        self.assertFalse(allowed)
        self.assertIn("BLOCKED", msg)
        self.assertIn("infra/eks.tf", msg)

    def test_pretool_hook_allows_gh_pr_merge_on_medium_risk(self) -> None:
        payload = {"tool_name": "Bash", "tool_input": {"command": "gh pr merge 42 --squash"}}
        with patch("foundry.risk.changed_files_pr", return_value=["src/app.py", "tests/test_app.py"]):
            allowed, _ = evaluate_pretool_hook(payload, self.cfg, Path(self._tmp.name))
        self.assertTrue(allowed)

    def test_pretool_hook_ignores_non_merge_commands(self) -> None:
        payload = {"tool_name": "Bash", "tool_input": {"command": "gh pr view 42"}}
        allowed, _ = evaluate_pretool_hook(payload, self.cfg, Path(self._tmp.name))
        self.assertTrue(allowed)


if __name__ == "__main__":
    unittest.main()
