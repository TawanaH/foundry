"""Deterministic PR risk-tier classifier & merge-blocker hook.

Core rule: "A PR cannot weaken its own judge—or spend your money."

Inspects every file path changed by a PR and classifies into:
  - high:   CI, skills, AGENTS.md, hooks, check scripts, lint/test configs,
            dependencies, DB migrations, infrastructure, AWS/cloud/billing
  - low:    docs, E2E flows, helper scripts (unless matched by high)
  - medium: everything else (application code under src/, assets, etc.)

The highest risk tier across all touched files wins.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from .config import FoundryConfig, RiskConfig


TIER_ORDER = {"low": 0, "medium": 1, "high": 2}


def _glob_to_regex(pattern: str) -> re.Pattern[str]:
    """Convert a POSIX glob with `**`, `*`, `?` into a compiled regex."""
    norm = pattern.strip().lstrip("/")
    out: list[str] = ["^"]
    i = 0
    n = len(norm)
    while i < n:
        ch = norm[i]
        if ch == "*":
            if i + 1 < n and norm[i + 1] == "*":
                if i + 2 < n and norm[i + 2] == "/":
                    out.append("(?:.+/)?")
                    i += 3
                else:
                    out.append(".*")
                    i += 2
            else:
                out.append("[^/]*")
                i += 1
        elif ch == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(ch))
            i += 1
    out.append("$")
    return re.compile("".join(out), re.IGNORECASE)


def _clean_path(path: str) -> str:
    clean = path.replace("\\", "/")
    while clean.startswith("./"):
        clean = clean[2:]
    return clean.lstrip("/")


def match_any(path: str, patterns: Iterable[str]) -> str | None:
    """Return the first matching pattern for a repo-relative POSIX path, or None."""
    clean = _clean_path(path)
    for pat in patterns:
        if _glob_to_regex(pat).match(clean):
            return pat
    return None


@dataclass(frozen=True)
class RiskDecision:
    tier: str  # "low" | "medium" | "high"
    allow_agent_merge: bool
    files: tuple[str, ...]
    high_matches: tuple[tuple[str, str], ...] = field(default_factory=tuple)
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "tier": self.tier,
            "allow_agent_merge": self.allow_agent_merge,
            "files_count": len(self.files),
            "high_matches": [{"file": f, "pattern": p} for f, p in self.high_matches],
            "reason": self.reason,
        }


def classify_paths(files: Iterable[str], risk: RiskConfig) -> RiskDecision:
    """Classify changed repo-relative paths. Highest tier wins."""
    normalized = tuple(_clean_path(f) for f in files if f.strip())
    if not normalized:
        return RiskDecision(
            tier="low",
            allow_agent_merge="low" in risk.auto_merge_tiers,
            files=(),
            high_matches=(),
            reason="no changed files",
        )

    high_matches: list[tuple[str, str]] = []
    highest = "low"

    for path in normalized:
        hi = match_any(path, risk.high_patterns)
        if hi is not None:
            high_matches.append((path, hi))
            highest = "high"
            continue

        lo = match_any(path, risk.low_patterns)
        if lo is None and TIER_ORDER["medium"] > TIER_ORDER[highest]:
            highest = "medium"

    allow = highest in risk.auto_merge_tiers
    if high_matches:
        sample = ", ".join(f"{f} ({p})" for f, p in high_matches[:5])
        extra = f" (+{len(high_matches) - 5} more)" if len(high_matches) > 5 else ""
        reason = f"HIGH risk paths touched: {sample}{extra}. Owner must merge."
    elif highest == "medium":
        reason = "MEDIUM risk (application code changed)."
    else:
        reason = "LOW risk (docs/flows/helper scripts only)."

    return RiskDecision(
        tier=highest,
        allow_agent_merge=allow,
        files=normalized,
        high_matches=tuple(high_matches),
        reason=reason,
    )


def changed_files_git(repo_dir: Path, base_ref: str = "origin/main") -> list[str]:
    """Return files changed between `base_ref` and HEAD (plus untracked/staged if any)."""
    res = subprocess.run(
        ["git", "-C", str(repo_dir), "diff", "--name-only", f"{base_ref}...HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"git diff failed against {base_ref}: {res.stderr.strip()}")
    return [line.strip() for line in res.stdout.splitlines() if line.strip()]


def changed_files_pr(pr_ref: str, repo: str = "") -> list[str]:
    """Fetch changed file paths for a GitHub PR via `gh`."""
    cmd = ["gh", "pr", "view", str(pr_ref), "--json", "files", "--jq", ".files[].path"]
    if repo:
        cmd.extend(["--repo", repo])
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"gh pr view failed: {res.stderr.strip()}")
    return [line.strip() for line in res.stdout.splitlines() if line.strip()]


MERGE_CMD_RE = re.compile(r"\bgh\s+pr\s+merge\b", re.IGNORECASE)


def evaluate_pretool_hook(payload: dict[str, Any], config: FoundryConfig, cwd: Path) -> tuple[bool, str]:
    """Evaluate a Claude/T3 PreToolUse hook payload on Bash tool calls.

    Returns (allowed, message). Blocks `gh pr merge` when risk tier is not in
    `config.risk.auto_merge_tiers` (e.g., HIGH risk).
    """
    tool_input = payload.get("tool_input") or {}
    command = str(tool_input.get("command") or "")
    if not MERGE_CMD_RE.search(command):
        return True, ""

    # Try to extract an explicit PR number and --repo from the command, else inspect git diff.
    pr_match = re.search(r"\bgh\s+pr\s+merge\s+(\d+|https?://\S+)", command)
    repo_match = re.search(r"(?:--repo|-R)\s+([^\s]+)", command)
    repo_arg = repo_match.group(1) if repo_match else config.repo

    try:
        if pr_match:
            files = changed_files_pr(pr_match.group(1), repo=repo_arg)
        else:
            files = changed_files_git(cwd, base_ref=f"origin/{config.base_branch}")
    except RuntimeError as exc:
        # Fail CLOSED on merge if we cannot determine what files the PR touches.
        return False, f"Foundry risk-tier hook blocked merge (could not inspect changed files: {exc})."

    decision = classify_paths(files, config.risk)
    if decision.allow_agent_merge:
        return True, f"Foundry risk-tier: {decision.tier.upper()} — agent merge allowed."

    return (
        False,
        f"Foundry risk-tier hook BLOCKED auto-merge ({decision.tier.upper()}): {decision.reason} "
        "Leave the PR open for the owner to review and merge.",
    )


def run_hook_stdin(config: FoundryConfig, cwd: Path) -> int:
    """Read PreToolUse JSON from stdin; exit 2 with stderr message to block."""
    raw = sys.stdin.read().strip()
    if not raw:
        return 0
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return 0

    allowed, message = evaluate_pretool_hook(payload, config, cwd)
    if not allowed:
        print(message, file=sys.stderr)
        return 2
    return 0
