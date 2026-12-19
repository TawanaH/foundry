---
name: create-verification-skill
description: "Generate a project-local `verify-<app>` skill that drives the real app (web, CLI, API, or mobile) and captures verifiable proof (Step 6 setup)."
---

# Create Verification Skill

Every repo run through Foundry needs a scripted way to launch the real app, exercise user journeys, and capture evidence. Run this once per repo to generate `.claude/skills/verify-<app>/SKILL.md` (and `.agents/skills/verify-<app>/SKILL.md` if used).

## 1. Interview the Repo, Not the User
Inspect the codebase first; ask the user only what cannot be observed:
- **Surface:** Web UI, CLI/TUI, API/service, desktop app, or mobile app?
- **Run:** Exact local start command, ports, env vars, migrations, and seed data from an empty data dir.
- **Drive:** Existing harnesses first (Playwright, Maestro, `expect`/PTY, `curl`/HTTP scripts), then a clean surface-appropriate harness.
- **Observe:** Screenshots, terminal transcripts, HTTP responses, DB rows, files written, exit codes.
- **Isolate:** Can concurrent worktrees run side by side? Key ports/data dirs by branch or ephemeral port so runs never collide.

## 2. Generate `verify-<app>/SKILL.md`
Write a cold-readable skill with YAML frontmatter and 6 concrete sections (zero placeholders):
1. **Launch:** Exact startup from empty state + readiness check (usable, not just process up).
2. **Doctor:** One read-only health check (*process alive, right build, port ours, auth valid*).
3. **Drive:** Real commands/selectors (prefer ARIA labels, data attributes, route paths, CLI flags over coordinates). Always invoke long runs through `foundry watchdog --silence 180 -- <cmd>`.
4. **Evidence:** Exercise the real user path (no internal test-only backdoors). Capture action + resulting state + side effects (DB rows, files, screenshots) in a dedicated artifacts directory.
5. **Cleanup:** Kill only PIDs started by this run and clean scratch data—**never delete the saved evidence**.
6. **Criteria Table Output:** End every verification run with a Markdown table (`| Criterion | Status | Proof |`) ready for `foundry check-evidence` and the PR body.

## 3. Seed the Feature Map
Create `verify-<app>/features/README.md` plus one file per top user journey (3-5 to start), each with:
- `## Sub-features`
- `## How to get to it (user POV)`
- `## Driving it with <harness>`
- `## Gotchas`

## 4. Prove the Generated Skill Once
Execute the generated skill end-to-end once (launch → doctor → drive 1 feature → capture evidence → cleanup → verify evidence still exists) before finishing. An untested verification skill is a draft, not done.
