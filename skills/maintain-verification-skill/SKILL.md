---
name: maintain-verification-skill
description: "Keep a repo's `verify-<app>` skill and feature map aligned with recent changes (run during Step 18 spec retro or when app flows drift)."
---

# Maintain Verification Skill

Keep `.claude/skills/verify-<app>/` honest as the codebase evolves.

## Process
1. Inspect commits merged since the last update to `verify-<app>/`.
2. Identify added, renamed, or removed routes, CLI subcommands, API endpoints, env vars, or seed requirements.
3. Update `verify-<app>/SKILL.md` (Launch, Doctor, Drive, Cleanup) and add/update files in `verify-<app>/features/` so every user-facing journey matches current behavior.
4. Run `verify-<app>` wrapped in `foundry watchdog --silence 180 -- ...` on at least one updated journey to prove the skill still works end to end and leaves proof intact after cleanup.
5. Include the updated verification skill and feature map in the Step 18 Spec Retro PR (which automatically passes through the High-risk owner-merge gate).
