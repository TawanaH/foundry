---
name: retro
description: "Friction-only ticket retrospective (Step 16) and spec-level retrospective (Step 18) to systematically harden the agent's environment."
---

# Retro (Steps 16 & 18)

Improve the **agent's environment**, not by lecturing the model, but by fixing navigation, checks, and rules.

## When to Run
- **Step 16 (Ticket retro):** Skip on clean 1-shot PRs (`workflow.retro_on_friction_only = true`). Run **only** if the ticket had friction: CI failures, verify retries, review rework, domain-hook surprises, or human comments.
- **Step 18 (Spec retro):** Always run once after the owner finishes Step 17 (Spec acceptance) on the final ticket of a spec.

## Audit 7 Categories
1. **Navigation:** Where did the agent waste time hunting for files? Add a crisp pointer.
2. **Automated checks:** What mistake should a linter, typecheck, test, or CI job have caught? Check existing scripts first so unwired checks get wired instead of reinvented.
3. **Coding standards:** Mechanical violations get deterministic checks (invoke **`correct`**). Reserve `CODING_STANDARDS.md` strictly for judgment calls read by the *reviewer* agent (not the context-pressured worker).
4. **`AGENTS.md` hygiene:** Keep `AGENTS.md` tiny (mostly navigation pointers). Move heavy rules out to standards/checks.
5. **No-ops:** Delete stale or ignored instructions that don't actually change agent behavior.
6. **Tool economy:** Streamline slow, noisy, or token-heavy commands.
7. **Information access:** Expose missing logs or read-only diagnostics.

## Output & Follow-Up
- For any **recurring mistake class** (seen 2+ times), invoke **`correct`** to open a mechanical-check PR (which automatically hits the High-risk owner-merge gate).
- On **Step 18 (Spec retro)**, also invoke **`maintain-verification-skill`** to keep the repo's `verify-<app>` feature map current, and land everything in **one summary PR** for the owner to review and merge.
