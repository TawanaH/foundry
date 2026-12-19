"""Deterministic PR body evidence gate (runs locally and in CI).

Blocks a PR from passing CI if verification evidence is missing:
  - Must contain a `## Verification` section (or `## Criteria` / `## Evidence`)
  - Must include a Markdown criteria table with at least one verified row
    (mapping acceptance criteria -> status -> concrete proof)
  - Must not leave placeholder text like `TODO` / `TBD` / `<proof>` in proof cells
  - When UI files are changed and `require_screenshots_on_ui` is True, must
    include at least one embedded screenshot/image (`![...](...)` or `<img ...>`)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable


HEADING_RE = re.compile(r"^#{1,3}\s+(?:verification|evidence|acceptance\s+criteria)\b", re.IGNORECASE | re.MULTILINE)
TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*\|", re.MULTILINE)
PLACEHOLDER_RE = re.compile(r"\b(?:TODO|TBD|FIXME|PENDING)\b|<[^>]+>", re.IGNORECASE)
IMAGE_RE = re.compile(r"!\[[^\]]*\]\([^)]+\)|<img\s+[^>]*src=", re.IGNORECASE)

UI_EXTENSIONS = (".tsx", ".jsx", ".vue", ".svelte", ".css", ".scss", ".html")


@dataclass(frozen=True)
class EvidenceResult:
    passed: bool
    errors: tuple[str, ...] = field(default_factory=tuple)
    criteria_rows: int = 0
    has_screenshots: bool = False

    def to_dict(self) -> dict[str, object]:
        return {
            "passed": self.passed,
            "errors": list(self.errors),
            "criteria_rows": self.criteria_rows,
            "has_screenshots": self.has_screenshots,
        }


def _extract_verification_section(body: str) -> str:
    match = HEADING_RE.search(body)
    if not match:
        return ""
    rest = body[match.end() :]
    next_heading = re.search(r"^#{1,2}\s+\S", rest, re.MULTILINE)
    return rest[: next_heading.start()] if next_heading else rest


def _parse_table_rows(section: str) -> list[list[str]]:
    lines = section.splitlines()
    rows: list[list[str]] = []
    in_table = False
    for idx, line in enumerate(lines):
        if TABLE_SEP_RE.match(line):
            in_table = True
            continue
        if in_table:
            stripped = line.strip()
            if not stripped or "|" not in stripped:
                in_table = False
                continue
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if any(cells):
                rows.append(cells)
    return rows


def check_pr_evidence(
    pr_body: str,
    *,
    changed_files: Iterable[str] = (),
    require_screenshots_on_ui: bool = False,
) -> EvidenceResult:
    body = pr_body or ""
    errors: list[str] = []

    section = _extract_verification_section(body)
    if not section.strip():
        errors.append("Missing `## Verification` section in PR body.")
        return EvidenceResult(passed=False, errors=tuple(errors))

    rows = _parse_table_rows(section)
    if not rows:
        errors.append(
            "Missing Markdown criteria table in `## Verification` "
            "(expected `| Criterion | Status | Proof |` with at least one verified row)."
        )
    else:
        for i, cells in enumerate(rows, start=1):
            if len(cells) < 2:
                errors.append(f"Criteria table row {i} must have at least Criterion and Proof columns.")
                continue
            proof_cell = cells[-1]
            if not proof_cell or len(proof_cell) < 3:
                errors.append(f"Criteria table row {i} has an empty Proof cell.")
            elif PLACEHOLDER_RE.search(proof_cell):
                errors.append(f"Criteria table row {i} contains placeholder text in Proof: `{proof_cell}`.")

    has_screenshots = bool(IMAGE_RE.search(body))
    if require_screenshots_on_ui:
        ui_touched = any(f.lower().endswith(UI_EXTENSIONS) for f in changed_files)
        if ui_touched and not has_screenshots:
            errors.append("UI files changed, but no screenshot/image was attached in the PR body.")

    return EvidenceResult(
        passed=not errors,
        errors=tuple(errors),
        criteria_rows=len(rows),
        has_screenshots=has_screenshots,
    )
