---
name: implement
description: "Orchestrate a Foundry ticket end-to-end inside an isolated worktree (Steps 2-18): TDD build, parallel verification + 2-axis code review, criteria table, PR filing, CI babysitting, risk-tier merge gate, and friction-only retro."
---

# Implement (Foundry Worker Runbook)

Take one approved GitHub issue (`ready-for-agent`) from isolated worktree to verified, CI-passing PR—and auto-merge only when the deterministic risk-tier check allows it.

## 1. Read Context (Step 4)
1. Fetch the issue (`gh issue view <N> --repo <owner/repo> --json title,body,comments,labels`) and any linked parent spec.
2. Read `GLOSSARY.md`, relevant ADRs under `docs/adr/`, and `.foundry/foundry.toml` if present.
3. The issue contains the owner's pre-approved decisions. Start immediately—ask the owner **only** if you hit a genuine surprise or contradiction.

## 2. Build With Strict TDD (Step 5)
1. Load the **`tdd`** skill and build in vertical **red → green** slices at the pre-agreed seams.
2. Run typecheck and affected tests continuously while editing; run the full test suite once before verification.
3. If a **domain-skill hook** blocks an edit, load the named skill immediately before retrying the edit.
4. Commit cleanly as you go.

## 3. Parallel Verification + 2-Axis Code Review (Steps 6-7)
Resolve your project's configured role models via `foundry agent <role> --json` (which honors `.foundry/foundry.toml` overrides over `~/.config/foundry/foundry.toml`), then run **in parallel** using `delegate_task`:
- **`verifier` role (Step 6):** Run the repo's `verify-<app>` skill wrapped in `foundry watchdog --silence 180 -- <verify-command>` so hung apps fail fast after 3 minutes of silence. Capture real before/after evidence (screenshots, logs, DB rows, transcripts).
- **`reviewer_standards` + `reviewer_spec` roles (Step 7):** Follow the **`code-review`** skill so both axes run in fresh contexts on their configured models.

## 4. Fix & Build Criteria Table (Steps 8-9)
1. Address every valid finding from `/verify` and `/code-review`, re-run affected checks, and commit fixes.
2. **Failure ladder (hard cap = 3 attempts):** If verification, code review, or CI fails 3 times on the same issue, stop immediately—push your WIP branch, open a **Draft PR** with the failure logs, label the issue `foundry:blocked`, and notify the owner.
3. Produce the **Acceptance Criteria Table** mapping every criterion from the issue to concrete proof:
   ```markdown
   ## Verification

   | Criterion | Status | Proof |
   |---|---|---|
   | <acceptance criterion> | Verified | <exact command/test/screenshot/DB proof> |
   ```
4. Validate locally with `foundry check-evidence` before opening the PR.

## 5. Open PR & Babysit CI (Steps 10-12)
1. Follow **`file-pr`** and **`full-stop`** to rebase onto `origin/<base>`, open a ready-for-review PR (including the criteria table and `Created with <model> in <harness>.`), and handle any human pushback by immediately marking it Draft + `WIP:`.
2. Follow **`babysit-pr`** using T3 Code's `watch_pull_request` (zero `sleep` loops) until CI (including the PR evidence gate) and review bots finish.

## 6. Risk-Tier Merge Gate (Steps 13-15)
Before merging, run:
```sh
foundry risk-tier --base origin/<base_branch>
```
- **Exit 0 (`LOW` or `MEDIUM`) + green CI:** Merge the PR cleanly (`gh pr merge --squash --delete-branch`).
- **Exit 2 (`HIGH` — CI, skills, `AGENTS.md`, hooks, lint/test configs, dependencies, DB migrations, infra, AWS/cloud/billing):** **Do NOT merge.** The `risk-tier` hook will also block any merge attempt. Leave the PR open and notify the owner to review and merge.

## 7. Friction-Only Retro & Spec Closeout (Steps 16-18)
1. **Step 16 (Friction only):** Skip `/retro` on clean 1-shot PRs. If this ticket hit retries, CI/verify failures, rework, or owner pushback, delegate to the `retro` role (`foundry agent retro --json`) running **`retro`** + **`correct`**. Any `/correct` PR naturally hits the High-risk gate for the owner.
2. **Steps 17-18 (Last ticket of a spec):** If this was the final open child ticket of a parent spec, notify the owner for **Step 17 (Spec acceptance)** on the real app surface, and queue **Step 18 (Spec retro)** (`retro` + `maintain-verification-skill`) once accepted.
