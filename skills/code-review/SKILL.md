---
name: code-review
description: "Two-axis parallel code review (Step 7): spawns fresh sub-agents for Standards (repo rules + 12 Fowler smells) and Spec compliance using configured Foundry role models."
---

# Two-Axis Code Review (Step 7)

Review changes since a base ref along two independent axes so neither masks the other:
- **Standards (`reviewer_standards`):** Does the diff follow this repo's coding standards and avoid code smells?
- **Spec (`reviewer_spec`):** Does the diff faithfully implement the originating issue/spec without scope creep?

## Process

1. **Pin the diff:** Confirm `git rev-parse <base>` and capture `git diff --merge-base <base>`, untracked files (`git ls-files --others --exclude-standard`), and `git log <base>..HEAD --oneline`. Fail fast if empty.
2. **Locate sources:**
   - **Spec source:** Originating GitHub issue + parent spec (if any).
   - **Standards sources:** `CODING_STANDARDS.md`, `CONTRIBUTING.md`, `AGENTS.md`, plus the 12-smell Fowler baseline below.
3. **Resolve configured models:** Run `foundry agent reviewer_standards --json` and `foundry agent reviewer_spec --json` so per-project `.foundry/foundry.toml` overrides are honored.
4. **Spawn both reviewers in parallel (fresh contexts via `delegate_task`):**

### Standards Sub-Agent Brief
Provide the diff, commit list, repo standards docs, and the 12-item Fowler baseline (repo standards always override the baseline; skip anything lint/types already enforce; baseline smells are judgment calls):
- **Mysterious Name** — unclear identifier → rename
- **Duplicated Code** — repeated logic shape → extract shared helper
- **Feature Envy** — reaches into another object's data more than its own → move closer to the data
- **Data Clumps** — same fields travelling together → bundle into one type
- **Primitive Obsession** — raw string/int standing in for a domain concept → give it a small type
- **Repeated Switches** — identical switch/if-cascade repeated → polymorphism or shared dispatch map
- **Shotgun Surgery** — one logical change scattered across many files → co-locate
- **Divergent Change** — one module edited for unrelated reasons → split by reason to change
- **Speculative Generality** — unused hooks/abstractions/params → delete and inline
- **Message Chains** — deep `a.b().c().d()` walks → hide behind one method
- **Middle Man** — thin pass-through wrapper → call target directly
- **Refused Bequest** — subclass ignoring parent behavior → prefer composition

Ask for exact file/line hunks, distinguishing hard repo-standard breaches from baseline judgment calls.

### Spec Sub-Agent Brief
Provide the diff, commit list, and full issue/spec text. Ask for:
- Missing or partial requirements (quote the spec line)
- Unasked-for scope creep
- Implemented-but-wrong behavior

## Output
Present `## Standards` and `## Spec` side by side **without merging or reranking** across axes, ending with a one-line count per axis.
