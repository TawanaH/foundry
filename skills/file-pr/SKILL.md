---
name: file-pr
description: "Open a concise, problem-first Pull Request with verification criteria table and model/harness footer (Step 10)."
---

# File PR (Step 10)

1. **Pre-flight check:** Check if a PR already exists for this branch. Review the full diff against `origin/<base>` and scan title, body, quotes, and attachments for secrets or private info.
2. **Title:** Follow repo commit/PR conventions and explain *why the change matters*, not implementation jargon.
3. **Body:** Lead with a plain-English **problem → solution** (no file-by-file implementation inventory), link `Closes #<N>`, and include the verified **`## Verification`** criteria table (checked via `foundry check-evidence`) plus screenshots for UI changes:
   ```markdown
   <1-3 sentences explaining the user problem and what changed.>

   Closes #<N>

   ## Verification

   | Criterion | Status | Proof |
   |---|---|---|
   | <criterion> | Verified | <exact command/test/screenshot/DB proof> |

   Created with <human-readable model> in <harness>.
   ```
4. **Model footer:** Always include `Created with <model> in <harness>.` using the human-readable model name (plus any subagent models that wrote code), unless `workflow.include_model_footer = false` in config.
5. **Open ready-for-review:** Open a real PR (not draft) so CI and review bots run (`gh pr create`, falling back to `gh api repos/<owner>/<repo>/pulls` on GraphQL rate limits). Only open a **Draft PR** when stopping on Attempt 3 of the failure ladder.
