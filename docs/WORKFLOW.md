# Foundry Workflow Reference (Steps 0–18)

| Step | Actor | Action | Skill / Tool |
|---|---|---|---|
| **0** | Owner + AI | Natural-language planning & batch decisions (auto-routes small 1-ticket vs. full grill + `GLOSSARY.md`/ADRs → spec → vertical slices) | `plan-work` (`planner`) |
| **1** | Owner | Approves drafted issue(s) ("looks good"); AI publishes to GitHub with `ready-for-agent` + `blocked_by` | `plan-work` + `gh` |
| **2** | Agent / Watcher | Picks next unblocked frontier ticket (1 issue = 1 PR) | `foundry run-next` / `next-ticket` |
| **3** | Agent / Runner | Creates isolated git worktree branched from `origin/<base>` | `t3 thread start --worktree` |
| **4** | Agent | Reads issue, parent spec, glossary & ADRs; asks human only on surprises | `implement` (`worker`) |
| **5** | Agent + Hook | Builds with vertical red→green TDD at seams; dormant `domain-hook` forces domain skills only when configured paths/patterns match | `implement` + `tdd` + `foundry domain-hook` |
| **6** | Agent (parallel) | Runs repo-local `verify-<app>` wrapped in 3-min E2E silence watchdog | `verify-<app>` + `foundry watchdog` (`verifier`) |
| **7** | Agent (parallel) | Runs 2-axis code review in parallel fresh contexts: Standards (12 Fowler smells) + Spec compliance | `code-review` (`reviewer_standards` + `reviewer_spec`) |
| **8** | Agent | Applies fixes resolving verification & review findings | `implement` (`worker`) |
| **9** | Agent | Produces Acceptance Criteria Table mapping each criterion to concrete proof | `foundry check-evidence` |
| **10** | Agent | Rebases and opens problem-first PR with criteria table + model footer; flips to Draft/`WIP:` on any pushback | `file-pr` + `full-stop` |
| **11** | CI | Runs lint, types, tests, and deterministic PR-body evidence gate | GitHub Actions (`foundry-evidence.yml`) |
| **12** | Agent | Monitors CI and review bots without polling loops; validates bot findings | `babysit-pr` (`watch_pull_request`) |
| **13** | Hook | Classifies all changed PR file paths into `LOW` / `MEDIUM` / `HIGH` (highest tier wins) | `foundry risk-tier --hook` |
| **14** | Agent | **Low / Medium:** Auto-merges once CI is green | `gh pr merge` |
| **15** | Owner | **High:** Hook blocks agent; PR waits for owner to review and merge | Human review |
| **16** | Agent *(friction only)* | Runs ticket retro only if friction/rework occurred; recurring errors become `/correct` PRs (which hit High gate) | `retro` + `correct` (`retro`) |
| **17** | Owner *(last ticket of spec)* | End-to-end acceptance test on the real app surface (web, CLI, API, or device) | Human walkthrough |
| **18** | Agent *(after Step 17)* | One spec-level retro PR + `verify-<app>` feature-map refresh (hits High gate) | `retro` + `maintain-verification-skill` |

## Failure Ladder (Max 3 Attempts)
`Failure (verify, CI, or review)` → `Attempt 1 (fix & re-run)` → `Attempt 2 (question assumption, fix & re-run)` → `Attempt 3 fails (stop)` → `Draft PR + foundry:blocked + notify owner`.

## Watchdogs
- **E2E Silence Watchdog:** Kills hung verification commands after **180 seconds (3 min)** with zero stdout/stderr output (`exit 124`).
- **Ticket Queue Watcher:** Polls for the next unblocked `ready-for-agent` frontier ticket every **30 minutes** (0 LLM tokens).
