"""Pluggable PreToolUse hook that enforces loading a domain skill before edits.

Dormant by default (zero noise when `hooks.domain_skills` has no rules).
When a rule in `foundry.toml` matches a file path glob or edited content regex,
the hook checks whether the required skill has been loaded in the current session
(via a small per-session state file or transcript marker). If not, it exits 2
with a clear instruction telling the agent to load that skill first.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from .config import DomainSkillRule, FoundryConfig
from .risk import match_any


EDIT_TOOLS = {"Edit", "MultiEdit", "Write", "edit_file", "write_file", "NotebookEdit"}


def _session_state_file(session_id: str) -> Path:
    base = Path(os.environ.get("FOUNDRY_STATE_DIR") or (Path.home() / ".cache" / "foundry" / "sessions"))
    safe_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", session_id or "default")
    return base / f"{safe_id}.json"


def mark_skill_loaded(session_id: str, skill_name: str) -> None:
    state_file = _session_state_file(session_id)
    state_file.parent.mkdir(parents=True, exist_ok=True)
    loaded: set[str] = set()
    if state_file.is_file():
        try:
            loaded.update(json.loads(state_file.read_text(encoding="utf-8")).get("skills", []))
        except (OSError, json.JSONDecodeError):
            pass
    loaded.add(skill_name)
    state_file.write_text(json.dumps({"skills": sorted(loaded)}, indent=2), encoding="utf-8")


def loaded_skills(session_id: str, transcript_path: str = "") -> set[str]:
    found: set[str] = set()
    state_file = _session_state_file(session_id)
    if state_file.is_file():
        try:
            found.update(json.loads(state_file.read_text(encoding="utf-8")).get("skills", []))
        except (OSError, json.JSONDecodeError):
            pass

    if transcript_path:
        tpath = Path(transcript_path)
        if tpath.is_file():
            try:
                text = tpath.read_text(encoding="utf-8", errors="ignore")
                for m in re.finditer(r'"skill"\s*:\s*"([^"]+)"', text):
                    found.add(m.group(1))
                for m in re.finditer(r"skills/([A-Za-z0-9_.-]+)/SKILL\.md", text):
                    found.add(m.group(1))
            except OSError:
                pass
    return found


def matching_rules(
    file_path: str,
    content: str,
    rules: tuple[DomainSkillRule, ...],
) -> list[DomainSkillRule]:
    matched: list[DomainSkillRule] = []
    for rule in rules:
        path_hit = bool(rule.path_globs) and match_any(file_path, rule.path_globs) is not None
        content_hit = bool(rule.content_regex) and bool(re.search(rule.content_regex, content))

        if rule.path_globs and rule.content_regex:
            hit = path_hit or content_hit
        else:
            hit = path_hit or content_hit

        if hit:
            matched.append(rule)
    return matched


def evaluate_domain_hook(
    payload: dict[str, Any],
    config: FoundryConfig,
    cwd: Path,
) -> tuple[bool, str]:
    """Check if an edit requires loading a domain skill first."""
    if not config.domain_skills:
        return True, ""

    tool_name = str(payload.get("tool_name") or "")
    tool_input = payload.get("tool_input") or {}
    session_id = str(payload.get("session_id") or os.environ.get("FOUNDRY_SESSION_ID") or "default")
    transcript_path = str(payload.get("transcript_path") or "")

    # Record when the agent invokes a Skill tool or reads a SKILL.md directly.
    if tool_name in {"Skill", "skill"}:
        skill = str(tool_input.get("skill") or tool_input.get("name") or "").strip()
        if skill:
            mark_skill_loaded(session_id, skill)
        return True, ""

    if tool_name in {"Read", "read_file"}:
        read_path = str(tool_input.get("file_path") or tool_input.get("Path") or "")
        m = re.search(r"skills/([A-Za-z0-9_.-]+)/SKILL\.md$", read_path.replace("\\", "/"))
        if m:
            mark_skill_loaded(session_id, m.group(1))
        return True, ""

    if tool_name not in EDIT_TOOLS:
        return True, ""

    raw_path = str(
        tool_input.get("file_path")
        or tool_input.get("Path")
        or tool_input.get("notebook_path")
        or ""
    )
    if not raw_path:
        return True, ""

    try:
        rel_path = str(Path(raw_path).resolve().relative_to(cwd.resolve()))
    except ValueError:
        rel_path = raw_path

    content_chunks = [
        str(tool_input.get("new_string") or ""),
        str(tool_input.get("content") or ""),
        str(tool_input.get("Content") or ""),
        str(tool_input.get("Replacement") or ""),
    ]
    for edit in tool_input.get("Edits") or []:
        if isinstance(edit, dict):
            content_chunks.append(str(edit.get("Replacement") or ""))
    content = "\n".join(c for c in content_chunks if c)

    hits = matching_rules(rel_path, content, config.domain_skills)
    if not hits:
        return True, ""

    already_loaded = loaded_skills(session_id, transcript_path=transcript_path)
    missing = [r for r in hits if r.skill not in already_loaded]
    if not missing:
        return True, ""

    lines = ["Foundry domain-skill hook blocked this edit until required skill(s) are loaded:"]
    for rule in missing:
        why = f" ({rule.reason})" if rule.reason else ""
        lines.append(f"  - Load skill `{rule.skill}` before editing `{rel_path}`{why}.")
    return False, "\n".join(lines)


def run_domain_hook_stdin(config: FoundryConfig, cwd: Path) -> int:
    raw = sys.stdin.read().strip()
    if not raw:
        return 0
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return 0

    allowed, message = evaluate_domain_hook(payload, config, cwd)
    if not allowed:
        print(message, file=sys.stderr)
        return 2
    return 0
