---
name: correct
description: "Turn recurring agent mistakes into structural/mechanical checks so they cannot happen again (Step 16 follow-up PR)."
---

# Correct (Make Recurring Mistakes Impossible)

Assume every future contributor is an agent that sees only the files it opens, copies the nearest example, and takes the shortest path that compiles.

## 1. Identify Mistake Classes
Inspect recent commits, reverts, review findings, retry logs, and workaround comments. Group failures into **mistake classes** (a class qualifies once it has happened **twice**, or once for a clear reproducible guardrail gap).

## 2. Fix at the Highest Level That Works
Always try higher levels first before falling back:
1. **Architecture:** Give state one owner and each task one supported path. Hide internals so wrong imports fail. Delete legacy patterns an agent might copy.
2. **Types → Lint / CI check:** Make bad code fail typechecking or a deterministic lint/CI check whose error message names the right replacement file, type, or function.
3. **Behavioral test:** Add or tighten a test at the public seam that fails when the mistake recurs and survives internal refactors.
4. **Docs / agent rules (last resort):** Only for judgment calls that cannot be checked mechanically. Delete any old rule once a mechanical check supersedes it.

## 3. Prove & Ship
1. **Prove the new check fails on a real past mistake** before committing it.
2. Run the exact same check locally and in CI.
3. Open a focused `/correct` PR citing each mistake class, evidence, chosen fix level, and why a higher level couldn't catch it.
4. Because `/correct` modifies checks, CI, hooks, or agent docs, **Step 13 (`foundry risk-tier`) automatically classifies it as HIGH** so the owner reviews and merges every new judge.
