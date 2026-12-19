---
name: tdd
description: "Strict vertical Test-Driven Development at public seams (Step 5). Enforces red-before-green cycles and blocks common AI test anti-patterns."
---

# Test-Driven Development (Step 5)

Work in tight vertical **red → green** loops. Consult these rules before and during every cycle.

Read `GLOSSARY.md` (if present) so test names and public APIs match the project's domain vocabulary, and respect ADRs in the area you touch.

## Seams: Where Tests Live
A **seam** is the public boundary where you observe behavior without reaching into internals.
- Write tests **only at pre-agreed seams** (from the spec/issue). If seams aren't stated, write down the proposed public seam and what it catches before writing tests.
- Good tests read like specifications (*"blocks auto-merge when a PR touches Terraform files"*) and survive internal refactors unchanged.

## Rules of the Loop
1. **Red before green:** Write *one* failing test first, run it to confirm it fails for the right reason, then write only enough code to make it pass.
2. **One vertical slice at a time:** One seam, one test, one minimal implementation—then repeat. Never bulk-write all tests before writing implementation.
3. **No refactoring inside the loop:** Keep the cycle strictly red → green. Structural cleanup belongs to the code-review stage (Steps 7-8).

## 4 Anti-Patterns to Block
- **Implementation-coupled:** Mocking internal collaborators, asserting private method calls, or reaching into private state. *Tell:* breaks on refactor even when behavior is unchanged.
- **Tautological:** Recomputing expected values using the same logic as the code under test. Expected values must come from an independent source of truth (known-good literal, worked example, spec).
- **Mock drift:** Boundary mocks returning shapes or errors the real dependency never produces. Ground mocks in real types, recorded fixtures, or contract tests.
- **Horizontal slicing:** Writing a whole suite of tests before any code exists, which locks in imagined structure rather than real behavior.
