---
name: plan-work
description: "Auto-triggered natural-language planner for Foundry (Steps 0-1). Use whenever the user wants to plan a feature, start a new ticket, spec out work, or break an idea into GitHub issues. No slash commands required."
---

# Plan Work (Steps 0-1)

Turn a plain-English request into approved, agent-ready GitHub issue(s) labeled `ready-for-agent`.

## Route Automatically by Size

Before grilling, decide whether this is:
- **Small task (1 ticket / 1 PR):** focused bug fix or small isolated change. Ask only the clarifying questions genuinely needed, draft 1 ticket, get approval, and publish.
- **Multi-ticket feature (2+ PRs):** run the full 3-phase flow below (Grill & Model → Spec → Vertical-Slice Tickets).

## Phase 1: Grill & Domain Model

1. **Map a decision tree and work in rounds.** Each round asks only the **frontier** — decisions whose prerequisites are already settled.
2. **Format every question** with a number and a **recommended answer** phrased so replying "yes" accepts your recommendation:
   ```markdown
   **Q1 - <Title>:** <concise question + choices>
   -> Recommended: <default choice and why>
   ```
3. **Facts are your job; decisions are the owner's.** Look up codebase facts yourself (or via a fresh read-only subagent) instead of asking the user what the code does.
4. **Batch-approve human-dependent decisions upfront:** copy/wording, UI component choices, external/monetary trade-offs, and technical choices so coding agents only interrupt on true surprises.
5. **Living docs (when relevant):**
   - Challenge fuzzy or conflicting domain terms and update `GLOSSARY.md` inline (business vocabulary only, no code details).
   - Offer a `docs/adr/NNNN-<slug>.md` Architecture Decision Record **only** when a decision is all three: hard to reverse, surprising without context, and a genuine trade-off.

Stop Phase 1 only when the frontier is empty and the owner confirms shared understanding.

## Phase 2: Synthesize Spec (Multi-Ticket Features Only)

Do **not** ask new requirements questions here—synthesize what was already settled:
1. Propose the **testing seams** ("prefer existing seams; use the highest seam possible; ideal number is one") and confirm them with the owner.
2. Publish a parent spec GitHub issue using `GLOSSARY.md` terms and respecting ADRs:
   - `## Problem Statement` & `## Solution` (user POV)
   - `## User Stories` (numbered `As a <actor>, I want <feature>, so that <benefit>`)
   - `## Implementation Decisions` (modules, interfaces, schemas, approved copy/UI choices — **no file paths or code snippets** that go stale, except trimmed prototype snippets encoding a state machine/schema)
   - `## Testing Decisions` (observable behavior, seams, prior art)
   - `## Out of Scope`

## Phase 3: Slice Into Tracer-Bullet Tickets & Confirm (Step 1)

1. Break the work into **vertical slices** (narrow but complete paths across schema, API, UI, and tests; independently verifiable; sized for one fresh context window).
   - *Exception — wide mechanical refactors:* sequence as **expand → migrate in batches → contract** so CI stays green every step.
2. Declare explicit **`Blocked by`** edges (only genuine gates).
3. **Quiz the owner before creating issues:** show a numbered list with Title, Blocked by, What it delivers, and Approved decisions. Ask if granularity and dependencies look right.
4. Once the owner approves ("looks good"), publish in dependency order (blockers first) via `gh issue create`:
   - Link sub-issues to any parent spec and attach native GitHub `blocked_by` dependencies (`gh api repos/<owner>/<repo>/issues/<N>/dependencies/blocked_by -F issue_id=<id>`).
   - Label leaf tickets `ready-for-agent` (never label the parent spec `ready-for-agent`).
   - Do not include stale file paths or implementation scripts in ticket bodies—focus on observable behavior, approved decisions, and checkable `## Acceptance criteria`.
