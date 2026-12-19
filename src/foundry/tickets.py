"""GitHub frontier ticket picker (1 issue = 1 PR, 0 LLM tokens).

Selects the next open issue labeled `ready-for-agent` (not already in progress
or blocked) whose `blocked_by` dependencies are all closed.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import FoundryConfig


BLOCKED_BY_LINE_RE = re.compile(r"blocked\s+by\s*:?\s*(.+)", re.IGNORECASE)
ISSUE_REF_RE = re.compile(r"#(\d+)")


@dataclass(frozen=True)
class Ticket:
    number: int
    title: str
    url: str
    labels: tuple[str, ...]
    body: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "number": self.number,
            "title": self.title,
            "url": self.url,
            "labels": list(self.labels),
        }


def detect_repo_slug(project_dir: Path) -> str:
    """Detect `owner/repo` from git remote `origin`."""
    res = subprocess.run(
        ["git", "-C", str(project_dir), "remote", "get-url", "origin"],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        return ""
    url = res.stdout.strip()
    m = re.search(r"github\.com[:/]([^/]+/[^/.]+?)(?:\.git)?$", url)
    return m.group(1) if m else ""


def parse_body_blockers(body: str) -> list[int]:
    """Extract fallback `#123` references from a `Blocked by` section in an issue body."""
    blockers: list[int] = []
    in_section = False
    for line in (body or "").splitlines():
        stripped = line.strip()
        if re.match(r"^#{1,3}\s+blocked\s+by\b", stripped, re.IGNORECASE):
            in_section = True
            continue
        if in_section and stripped.startswith("#"):
            in_section = False
            continue
        if in_section:
            if "none" in stripped.lower():
                continue
            blockers.extend(int(n) for n in ISSUE_REF_RE.findall(stripped))
        else:
            m = BLOCKED_BY_LINE_RE.search(stripped)
            if m and "none" not in m.group(1).lower():
                blockers.extend(int(n) for n in ISSUE_REF_RE.findall(m.group(1)))
    return sorted(set(blockers))


def _gh_json(args: list[str]) -> Any:
    res = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args[:4])} failed: {res.stderr.strip()}")
    return json.loads(res.stdout or "null")


def fetch_native_blockers(repo: str, issue_num: int) -> list[tuple[int, str]]:
    """Return `(number, state)` for GitHub native `blocked_by` dependencies."""
    res = subprocess.run(
        ["gh", "api", f"repos/{repo}/issues/{issue_num}/dependencies/blocked_by"],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        return []
    try:
        items = json.loads(res.stdout or "[]")
    except json.JSONDecodeError:
        return []
    if not isinstance(items, list):
        return []
    return [(int(it["number"]), str(it.get("state") or "").lower()) for it in items if "number" in it]


def fetch_issue_state(repo: str, issue_num: int) -> str:
    data = _gh_json(["api", f"repos/{repo}/issues/{issue_num}"])
    return str((data or {}).get("state") or "").lower()


def select_frontier_ticket(
    issues: list[dict[str, Any]],
    *,
    ready_label: str,
    exclude_labels: set[str],
    open_blocker_check: Any,
) -> Ticket | None:
    """Pure selection logic: pick the oldest ready issue with zero open blockers."""
    candidates: list[dict[str, Any]] = []
    for raw in issues:
        if str(raw.get("state") or "open").lower() != "open":
            continue
        labels = {
            str(lbl["name"] if isinstance(lbl, dict) else lbl)
            for lbl in (raw.get("labels") or [])
        }
        if ready_label not in labels:
            continue
        if labels & exclude_labels:
            continue
        candidates.append(raw)

    # Oldest issue number first (FIFO).
    candidates.sort(key=lambda it: int(it["number"]))

    for raw in candidates:
        num = int(raw["number"])
        body = str(raw.get("body") or "")
        if open_blocker_check(num, body):
            continue
        labels = tuple(
            str(lbl["name"] if isinstance(lbl, dict) else lbl)
            for lbl in (raw.get("labels") or [])
        )
        return Ticket(
            number=num,
            title=str(raw.get("title") or ""),
            url=str(raw.get("url") or raw.get("html_url") or ""),
            labels=labels,
            body=body,
        )
    return None


def find_next_ticket(repo: str, config: FoundryConfig) -> Ticket | None:
    """Query GitHub for the next unblocked frontier ticket in `repo`."""
    raw_issues = _gh_json(
        [
            "issue",
            "list",
            "--repo",
            repo,
            "--state",
            "open",
            "--label",
            config.labels.ready,
            "--limit",
            "50",
            "--json",
            "number,title,url,state,labels,body",
        ]
    )
    if not isinstance(raw_issues, list):
        return None

    state_cache: dict[int, str] = {}

    def has_open_blocker(issue_num: int, body: str) -> bool:
        native = fetch_native_blockers(repo, issue_num)
        for dep_num, dep_state in native:
            state_cache[dep_num] = dep_state
            if dep_state != "closed":
                return True

        for dep_num in parse_body_blockers(body):
            if dep_num == issue_num:
                continue
            if dep_num not in state_cache:
                state_cache[dep_num] = fetch_issue_state(repo, dep_num)
            if state_cache[dep_num] != "closed":
                return True
        return False

    return select_frontier_ticket(
        raw_issues,
        ready_label=config.labels.ready,
        exclude_labels={config.labels.in_progress, config.labels.blocked},
        open_blocker_check=has_open_blocker,
    )
