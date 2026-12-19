"""Environment & dependency check (`foundry doctor`)."""

from __future__ import annotations

import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from .config import global_config_path, load_config


@dataclass(frozen=True)
class CheckItem:
    name: str
    ok: bool
    detail: str


def run_doctor(project_dir: Path | None = None) -> list[CheckItem]:
    checks: list[CheckItem] = []

    py_ok = sys.version_info >= (3, 11)
    checks.append(
        CheckItem(
            "python3",
            py_ok,
            f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
            + ("" if py_ok else " (requires >= 3.11)"),
        )
    )

    for binary in ("git", "gh", "t3"):
        found = shutil.which(binary)
        checks.append(CheckItem(binary, bool(found), found or "not found in PATH"))

    if shutil.which("gh"):
        res = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True, check=False)
        checks.append(
            CheckItem(
                "gh-auth",
                res.returncode == 0,
                "authenticated" if res.returncode == 0 else "run `gh auth login`",
            )
        )

    gpath = global_config_path()
    checks.append(
        CheckItem(
            "global-config",
            gpath.is_file(),
            str(gpath) if gpath.is_file() else f"missing (run `foundry init` to create {gpath})",
        )
    )

    try:
        cfg = load_config(project_dir=project_dir)
        summary = ", ".join(f"{r}={s.provider}/{s.model}" for r, s in cfg.agents.items())
        checks.append(CheckItem("agent-config", True, summary))
    except Exception as exc:
        checks.append(CheckItem("agent-config", False, str(exc)))

    skills_dir = Path.home() / ".claude" / "skills" / "plan-work"
    checks.append(
        CheckItem(
            "skills-installed",
            skills_dir.exists(),
            str(skills_dir) if skills_dir.exists() else "not installed (run `foundry install`)",
        )
    )

    return checks
