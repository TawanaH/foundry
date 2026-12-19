"""Tests for frontier ticket picking, T3 runner commands, and project onboarding."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from foundry.config import load_config
from foundry.installer import init_project, install_skills
from foundry.runner import branch_for_ticket, build_t3_start_command, build_worker_prompt
from foundry.tickets import Ticket, parse_body_blockers, select_frontier_ticket


class TicketsAndRunnerTests(unittest.TestCase):
    def test_parse_body_blockers(self) -> None:
        body = """
## What to build
Add export button.

## Blocked by
- #12
- #15
"""
        self.assertEqual(parse_body_blockers(body), [12, 15])
        self.assertEqual(parse_body_blockers("Blocked by: None (can start immediately)"), [])

    def test_select_frontier_ticket_skips_blocked_and_in_progress(self) -> None:
        issues = [
            {"number": 10, "title": "Already running", "state": "open", "labels": ["ready-for-agent", "foundry:in-progress"], "body": ""},
            {"number": 11, "title": "Blocked on 10", "state": "open", "labels": ["ready-for-agent"], "body": "Blocked by: #10"},
            {"number": 12, "title": "Unblocked ready", "state": "open", "labels": ["ready-for-agent"], "body": ""},
        ]
        ticket = select_frontier_ticket(
            issues,
            ready_label="ready-for-agent",
            exclude_labels={"foundry:in-progress", "foundry:blocked"},
            open_blocker_check=lambda num, _body: num == 11,
        )
        self.assertIsNotNone(ticket)
        assert ticket is not None
        self.assertEqual(ticket.number, 12)

    def test_t3_start_command_uses_worker_model_and_worktree(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp)
            cfg = load_config(project_dir=proj, global_path=proj / "missing.toml")
            ticket = Ticket(number=7, title="Add CSV export", url="https://github.com/o/r/issues/7", labels=("ready-for-agent",))
            cmd = build_t3_start_command(proj, "o/r", ticket, cfg)
            prompt = build_worker_prompt("o/r", ticket, cfg)

        self.assertEqual(cmd[:3], ["t3", "thread", "start"])
        self.assertIn("--worktree", cmd)
        self.assertIn("origin/main", cmd)
        self.assertIn("--branch", cmd)
        self.assertIn(branch_for_ticket(7), cmd)
        self.assertIn("claudeAgent", cmd)
        self.assertIn("claude-opus-5-5", cmd)
        self.assertIn("effort=high", cmd)
        self.assertIn("antigravity/gemini-helium", prompt)

    def test_init_project_and_install_skills(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / "sample"
            proj.mkdir()
            created = init_project(proj, repo="TawanaH/sample")
            self.assertEqual(len(created), 2)
            self.assertTrue((proj / ".foundry" / "foundry.toml").is_file())
            self.assertTrue((proj / ".github" / "workflows" / "foundry-evidence.yml").is_file())

            target_skills = root / "skills-target"
            linked = install_skills(targets=[target_skills])
            self.assertGreaterEqual(len(linked), 10)
            self.assertTrue((target_skills / "plan-work" / "SKILL.md").is_file())


if __name__ == "__main__":
    unittest.main()
