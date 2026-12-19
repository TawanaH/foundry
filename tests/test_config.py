"""Tests for layered Foundry TOML configuration and per-project overrides."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from foundry.config import load_config


class ConfigTests(unittest.TestCase):
    def test_builtin_default_agent_models(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = load_config(global_path=Path(tmp) / "missing.toml")

        self.assertEqual(cfg.agent_for("planner").provider, "antigravity")
        self.assertEqual(cfg.agent_for("planner").model, "gemini-4-neon")
        self.assertEqual(cfg.agent_for("planner").options, {"thought_level": "high"})

        self.assertEqual(cfg.agent_for("worker").provider, "claudeAgent")
        self.assertEqual(cfg.agent_for("worker").model, "claude-opus-5-5")
        self.assertEqual(cfg.agent_for("worker").options, {"effort": "high"})

        for role in ("verifier", "reviewer_standards", "reviewer_spec", "retro"):
            spec = cfg.agent_for(role)
            self.assertEqual(spec.provider, "antigravity", role)
            self.assertEqual(spec.model, "gemini-helium", role)
            self.assertEqual(spec.options, {"thought_level": "xhigh"}, role)

    def test_per_project_override_merges_over_global_and_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gpath = root / "global.toml"
            gpath.write_text(
                """
[agents.reviewer_standards]
provider = "codex"
model = "gpt-6.3-astra"
options = { reasoningEffort = "high" }

[risk]
extra_high_patterns = ["secrets/**"]
""",
                encoding="utf-8",
            )

            proj = root / "my-app"
            (proj / ".foundry").mkdir(parents=True)
            (proj / ".foundry" / "foundry.toml").write_text(
                """
[project]
repo = "TawanaH/my-app"
base_branch = "develop"

[agents.worker]
provider = "claudeAgent"
model = "claude-sonnet-5-5"
options = { effort = "medium" }

[risk]
extra_high_patterns = ["src/auth/**"]

[[hooks.domain_skills]]
name = "migrations"
skill = "postgres-migrations"
path_globs = ["**/migrations/**"]
reason = "Zero-downtime SQL rules"
""",
                encoding="utf-8",
            )

            cfg = load_config(project_dir=proj, global_path=gpath)

        self.assertEqual(cfg.repo, "TawanaH/my-app")
        self.assertEqual(cfg.base_branch, "develop")
        # Project overrode worker
        self.assertEqual(cfg.agent_for("worker").model, "claude-sonnet-5-5")
        self.assertEqual(cfg.agent_for("worker").options, {"effort": "medium"})
        # Global overrode reviewer_standards and stayed intact
        self.assertEqual(cfg.agent_for("reviewer_standards").provider, "codex")
        self.assertEqual(cfg.agent_for("reviewer_standards").model, "gpt-6.3-astra")
        # Planner stayed at built-in default
        self.assertEqual(cfg.agent_for("planner").model, "gemini-4-neon")
        # Both global and project extra high-risk patterns accumulated
        self.assertIn("secrets/**", cfg.risk.high_patterns)
        self.assertIn("src/auth/**", cfg.risk.high_patterns)
        self.assertEqual(len(cfg.domain_skills), 1)
        self.assertEqual(cfg.domain_skills[0].skill, "postgres-migrations")

    def test_t3_cli_args_format(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = load_config(global_path=Path(tmp) / "missing.toml")
        self.assertEqual(
            cfg.agent_for("worker").t3_cli_args(),
            [
                "--provider",
                "claudeAgent",
                "--model",
                "claude-opus-5-5",
                "--option",
                "effort=high",
            ],
        )


if __name__ == "__main__":
    unittest.main()
