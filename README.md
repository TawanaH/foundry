# foundry

An autonomous, risk-tiered **ticket-to-PR workflow toolkit** for [T3 Code](https://t3.codes), built in zero-dependency Python 3 (stdlib only).

Describe what you want in plain English, approve the drafted GitHub issues once, and let Foundry build each ticket in an isolated worktree with strict TDD, verify the real app in parallel with a 2-axis code review, enforce verification evidence in CI, auto-merge Low/Medium risk PRs, and block High-risk PRs for your sign-off.

---

## Workflow Overview

1. **Plan in natural language (Steps 0–1):** One auto-triggered skill (`plan-work`) routes small tasks to a single ticket or big features through grilling + `GLOSSARY.md`/ADRs → Spec → vertical-slice GitHub issues (`ready-for-agent` + `blocked_by`). No slash commands to memorize.
2. **Pick & isolate (Steps 2–4):** A zero-token Python watcher (`foundry run-next`) picks the next unblocked frontier ticket (1 issue = 1 PR) and launches a live **T3 Code** thread in an isolated git worktree (`origin/main`).
3. **Build with TDD + pluggable hooks (Step 5):** Strict vertical red→green TDD at public seams (`implement` + `tdd`). A dormant `PreToolUse` hook (`foundry domain-hook`) stays quiet until you configure path/content triggers that force-load domain skills.
4. **Parallel verify + 2-axis code review (Steps 6–9):**
   - **`verifier`:** Runs each repo's `verify-<app>` skill (generated once via `create-verification-skill` for Web/Playwright, CLI/PTY, API/DB, or Mobile) wrapped in a **3-minute E2E silence watchdog** (`foundry watchdog`), producing an Acceptance Criteria Table.
   - **`reviewer_standards` + `reviewer_spec`:** Two fresh-context sub-agents review Standards (repo docs + 12 Fowler code smells) and Spec compliance in parallel.
5. **Evidence-gated PR & CI babysitting (Steps 10–12):** Opens a problem-first PR (`file-pr` + `full-stop`, including model/harness footer and WIP-on-pushback), passes a **CI PR-body evidence gate**, and babysits CI with T3 Code's native `watch_pull_request` (`babysit-pr`). Hard cap of **3 attempts** → Draft PR + notification.
6. **Risk-tier merge gate (Steps 13–15):** `foundry risk-tier` inspects every changed file path (**highest tier wins**):
   - **Low** (docs, E2E flows, helper scripts) → **Agent merges** when CI is green.
   - **Medium** (app code under `src/`, assets, non-infra config) → **Agent merges** when CI is green.
   - **High** (CI, skills, `AGENTS.md`, hooks, check scripts, lint/test configs, dependencies, DB migrations, **infra / Terraform / CDK / Docker / deploy, and monetary-impact AWS / cloud / billing / payments**) → **Hook blocks. Owner merges.**
   > *"A PR cannot weaken its own judge—or spend your money."*
7. **Friction-only retro & spec closeout (Steps 16–18):** Skips `/retro` on clean 1-shot PRs. On tickets with friction/rework, runs `retro` + `correct` to turn recurring errors into structural/mechanical checks (which hit the High-risk gate). On the final ticket of a spec, notifies you for end-to-end acceptance, then lands one spec retro PR + verification feature-map refresh.

See [docs/WORKFLOW.md](docs/WORKFLOW.md) for the full numbered Step 0–18 reference.

---

## Dependencies

Foundry's Python backend uses **only the Python standard library** (no `pip install`, no virtualenv, no Node runtime required).

| Dependency | Minimum Version | Purpose |
|---|---|---|
| **Python 3** | `>= 3.11` | Runs `bin/foundry` CLI, hooks, watchdog, and `tomllib` config loader |
| **Git** | `>= 2.25` | Isolated worktrees (`git worktree`) and diff inspection |
| **GitHub CLI (`gh`)** | `>= 2.40` (authenticated) | Issues, `blocked_by` links, PR creation, CI checks, merging |
| **T3 Code (`t3`)** | Current release | Live worker threads (`t3 thread start`), cross-provider `delegate_task`, `watch_pull_request` |
| **OS Scheduler** *(optional)* | `systemd --user` (Linux) or `launchd` (macOS) | 30-minute ticket queue watcher (`foundry install-schedule`) |

Verify everything at once with:

```sh
./bin/foundry doctor
```

---

## Quickstart

```sh
# 1. Clone Foundry
git clone https://github.com/TawanaH/foundry.git
cd foundry

# 2. Create ~/.config/foundry/foundry.toml with your default models
./bin/foundry init

# 3. Symlink all skills into ~/.claude/skills and ~/.agents/skills
#    (and print the PreToolUse hooks snippet for your Claude/T3 settings.json)
./bin/foundry install --print-hooks

# 4. Onboard a target repository (adds .foundry/foundry.toml + PR evidence CI)
./bin/foundry init-project --project ~/dev/my-app
t3 project add ~/dev/my-app

# 5. Verify dependencies, auth, config, and skills
./bin/foundry doctor --project ~/dev/my-app

# 6. Enable the 30-minute ticket watcher (optional; or run `./bin/foundry run-next` manually)
./bin/foundry install-schedule --project ~/dev/my-app
```

---

## Default Models & Per-Project Overrides

Foundry resolves configuration in 3 layers (later wins):
1. Built-in defaults
2. Global config: `~/.config/foundry/foundry.toml` (override directory with `FOUNDRY_HOME`)
3. **Per-project override:** `<project>/.foundry/foundry.toml`

### Default Role Assignments

| Role | Pipeline Step(s) | Default Provider | Default Model | Default Option |
|---|---|---|---|---|
| `planner` | Steps 0–1 (grill, spec, tickets) | `antigravity` | `gemini-4-neon` | `thought_level = "high"` |
| `worker` | Steps 2–5, 8–12 (implement, TDD, PR, babysit) | `claudeAgent` | `claude-opus-5-5` | `effort = "high"` |
| `verifier` | Step 6 (`verify-<app>` + criteria table) | `antigravity` | `gemini-helium` | `thought_level = "xhigh"` |
| `reviewer_standards` | Step 7a (Standards + 12 Fowler smells) | `antigravity` | `gemini-helium` | `thought_level = "xhigh"` |
| `reviewer_spec` | Step 7b (Spec compliance) | `antigravity` | `gemini-helium` | `thought_level = "xhigh"` |
| `retro` | Steps 16 & 18 (friction retro + `/correct`) | `antigravity` | `gemini-helium` | `thought_level = "xhigh"` |

### Overriding Roles Per Project

In any repository's `.foundry/foundry.toml`, override only the roles, risk paths, or domain hooks you want to change:

```toml
[project]
repo = "TawanaH/my-app"
base_branch = "main"

[agents.worker]
provider = "claudeAgent"
model = "claude-sonnet-5-5"
options = { effort = "high" }

[agents.reviewer_standards]
provider = "codex"
model = "gpt-6.3-astra"
options = { reasoningEffort = "high" }

[risk]
extra_high_patterns = ["src/auth/**"]

[[hooks.domain_skills]]
name = "migrations"
skill = "postgres-migrations"
path_globs = ["**/migrations/**", "**/*.sql"]
reason = "Enforce zero-downtime migration rules"
```

Inspect the effective models for any project at any time:

```sh
./bin/foundry agent all --project ~/dev/my-app
./bin/foundry agent reviewer_standards --project ~/dev/my-app --json
```

---

## CLI Reference

| Command | Description |
|---|---|
| `foundry init [--force]` | Create `~/.config/foundry/foundry.toml` with default role models |
| `foundry init-project --project <dir>` | Scaffold `.foundry/foundry.toml` and `.github/workflows/foundry-evidence.yml` |
| `foundry install [--print-hooks]` | Symlink Foundry skills into `~/.claude/skills` and `~/.agents/skills` |
| `foundry hooks-config` | Print Claude/T3 `PreToolUse` hooks JSON (`risk-tier` + `domain-hook`) |
| `foundry agent <role\|all> [--project <dir>] [--json]` | Print resolved provider/model/options for a role |
| `foundry next-ticket [--project <dir>] [--json]` | Print the next unblocked `ready-for-agent` GitHub issue |
| `foundry run-next [--project <dir>] [--dry-run]` | Pick next frontier ticket and launch an isolated T3 Code worktree thread |
| `foundry risk-tier [--base <ref> \| --pr <N> \| --files ... \| --hook]` | Classify changed files (`LOW`/`MEDIUM`/`HIGH`) or run as `PreToolUse` merge blocker |
| `foundry domain-hook [--project <dir>]` | `PreToolUse` hook forcing configured domain skills before matching edits |
| `foundry check-evidence [--body-file <f>] [--require-ui-screenshots]` | Validate PR body contains a filled verification criteria table |
| `foundry watchdog [--silence 180] -- <cmd...>` | Stream output and kill hung processes after N silent seconds |
| `foundry install-schedule --project <dir> [--interval 30]` | Install `systemd --user` / `launchd` ticket watcher timer |
| `foundry doctor [--project <dir>]` | Check Python, git, `gh` auth, `t3`, config, and installed skills |

---

## Running Tests

```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

---

## Credits

Heavily inspired by https://x.com/verynormaldev

Also draws on open-source workflow patterns from [mattpocock/skills](https://github.com/mattpocock/skills) (grilling, specs, vertical slices, TDD, 2-axis review, retro), [pstack](https://github.com/backnotprop/pstack) (per-repo verification skill generation & `/correct`), and [t3dotgg/tstack](https://github.com/t3dotgg/tstack) (`file-pr`, `full-stop`, `babysit-pr`).
