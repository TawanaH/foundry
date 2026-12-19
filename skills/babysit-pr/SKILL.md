---
name: babysit-pr
description: "Monitor a PR through CI and review bots without polling loops, enforcing the 3-attempt failure ladder (Step 12)."
---

# Babysit PR (Step 12)

## Waiting (Zero Polling Loops)
Never run `sleep` loops or `gh pr checks --watch` inside T3 Code:
- **In T3 Code:** Handle any current failures or comments first, then call `watch_pull_request` and end your turn. Call `unwatch_pull_request` before handing off, blocking, or asking the owner a question.
- **Outside T3 Code:** Check `gh pr checks <PR>` cleanly; fall back to REST (`gh api repos/<owner>/<repo>/commits/<sha>/check-runs`) if GraphQL rate limits are low.

## Handling CI & Review Bots
1. Act only on checks and comments newer than the latest push.
2. Separate genuine failures from CI flakes; inspect failed logs with `gh run view --log-failed`.
3. Verify every review-bot comment against actual code before editing—fix real bugs, and dismiss false positives with a concise written reason.
4. Keep fixes minimal; if review feedback starts expanding PR scope materially, stop and ask the owner.
5. Re-check `origin/<base>` before declaring ready—rebase cleanly if behind or conflicting (`watch_pull_request` alerts on conflicts, not being behind).

## 3-Attempt Failure Ladder
Track attempts across verification, review, and CI:
- **Attempt 1 fails:** diagnose root cause, fix, prove locally, re-run.
- **Attempt 2 fails:** question your shared assumption explicitly, fix, prove locally, re-run.
- **Attempt 3 fails:** **STOP.** Do not keep looping. Convert to (or open) a **Draft PR** with the partial diff and failure logs, label the issue `foundry:blocked`, unwatch the PR, and notify the owner.
