"""Tests for the pluggable domain-skill PreToolUse hook."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from foundry.config import load_config
from foundry.domain_hook import evaluate_domain_hook


class DomainHookTests(unittest.TestCase):
    def test_dormant_when_no_rules_configured(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg = load_config(global_path=Path(tmp) / "missing.toml")
            payload = {
                "tool_name": "Edit",
                "tool_input": {"file_path": f"{tmp}/src/anim.tsx", "new_string": "useSharedValue(0)"},
                "session_id": "sess-dormant",
            }
            allowed, msg = evaluate_domain_hook(payload, cfg, Path(tmp))
            self.assertTrue(allowed)
            self.assertEqual(msg, "")

    def test_blocks_matching_edit_until_skill_loaded(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / "app"
            (proj / ".foundry").mkdir(parents=True)
            (proj / ".foundry" / "foundry.toml").write_text(
                """
[[hooks.domain_skills]]
name = "animations"
skill = "animate-expo"
path_globs = ["src/**/animations/**"]
content_regex = "react-native-reanimated"
reason = "Enforce 60fps UI-thread animations"
""",
                encoding="utf-8",
            )
            cfg = load_config(project_dir=proj, global_path=root / "missing.toml")

            old_state = os.environ.get("FOUNDRY_STATE_DIR")
            os.environ["FOUNDRY_STATE_DIR"] = str(root / "state")
            try:
                edit_payload = {
                    "tool_name": "Edit",
                    "session_id": "sess-1",
                    "tool_input": {
                        "file_path": str(proj / "src/ui/animations/Card.tsx"),
                        "new_string": "import Animated from 'react-native-reanimated'",
                    },
                }

                # First attempt: blocked because `animate-expo` has not been loaded yet.
                allowed, msg = evaluate_domain_hook(edit_payload, cfg, proj)
                self.assertFalse(allowed)
                self.assertIn("animate-expo", msg)

                # Agent loads the skill.
                skill_payload = {
                    "tool_name": "Skill",
                    "session_id": "sess-1",
                    "tool_input": {"skill": "animate-expo"},
                }
                allowed_skill, _ = evaluate_domain_hook(skill_payload, cfg, proj)
                self.assertTrue(allowed_skill)

                # Retry edit: now allowed!
                allowed_after, _ = evaluate_domain_hook(edit_payload, cfg, proj)
                self.assertTrue(allowed_after)
            finally:
                if old_state is None:
                    os.environ.pop("FOUNDRY_STATE_DIR", None)
                else:
                    os.environ["FOUNDRY_STATE_DIR"] = old_state


if __name__ == "__main__":
    unittest.main()
