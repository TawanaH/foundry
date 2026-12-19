---
name: full-stop
description: "PR lifecycle guardrails (Step 10): clean rebase, direct proof, WIP-on-pushback, and strict respect for the risk-tier merge gate."
---

# Full Stop Guardrails (Step 10)

## Permissions & Boundaries
- You may commit, push, rebase, and `--force-with-lease` on this ticket's `foundry/issue-<N>` branch.
- Never push directly to the default branch.
- Never bypass `foundry risk-tier`. If `foundry risk-tier` returns **HIGH** (exit 2), never merge, never enable GitHub auto-merge, and never enter a merge queue.

## WIP on Pushback
If an open PR receives **any** pushback, question, or change request from the owner:
1. Immediately mark it WIP before editing:
   - `gh pr ready --undo` (convert to draft)
   - Prefix the PR title with `WIP: `
   - Ensure GitHub auto-merge is disabled.
2. Keep draft + `WIP:` while iterating.
3. Once resolved, re-verified, and pushed, remove `WIP: ` and run `gh pr ready` so CI and review bots re-run cleanly.

## Handoff Summary
When handing off a High-risk PR (or a Draft PR after 3 failed attempts), report: PR URL, head SHA, risk tier, CI/review status, verification proof summary, and whether the PR is ready or Draft/WIP.
