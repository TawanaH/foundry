"""T3 Code thread launcher for Foundry tickets (Steps 2-3)."""

from __future__ import annotations

import subprocess
from pathlib import Path

from .config import FoundryConfig, foundry_root
from .tickets import Ticket


def branch_for_ticket(ticket_num: int) -> str:
    return f"foundry/issue-{ticket_num}"


def build_worker_prompt(repo: str, ticket: Ticket, config: FoundryConfig) -> str:
    verifier = config.agent_for("verifier")
    rev_std = config.agent_for("reviewer_standards")
    rev_spec = config.agent_for("reviewer_spec")
    retro = config.agent_for("retro")
    fbin = foundry_root() / "bin" / "foundry"

    retro_rule = (
        "Run Step 16 (`retro` + `correct`) ONLY if this ticket hit friction, rework, retries, or human feedback."
        if config.retro_on_friction_only
        else "Run Step 16 (`retro` + `correct`) after merge."
    )
    footer_rule = (
        "Include `Created with <model> in <harness>.` at the bottom of the PR body."
        if config.include_model_footer
        else "Do not include an AI attribution footer."
    )

    return f"""Implement GitHub issue #{ticket.number} ({ticket.title}) in `{repo}`.

Follow the Foundry workflow (`implement` skill):
1. Read issue #{ticket.number} (`gh issue view {ticket.number} --repo {repo} --json title,body,comments,labels`), any parent spec, `GLOSSARY.md`, and relevant ADRs. Ask the owner ONLY if you hit an unexpected surprise or contradiction.
2. Build using strict vertical red->green TDD (`tdd` skill) at pre-agreed seams.
3. Run verification (`verifier` role: `{verifier.provider}/{verifier.model}`) and 2-axis code review in parallel via `delegate_task`:
   - `verifier`: run this repo's `verify-<app>` wrapped in `"{fbin}" watchdog --silence {config.watchdog.e2e_silence_seconds} -- ...`
   - `reviewer_standards` (`{rev_std.provider}/{rev_std.model}`): Standards + 12 Fowler smells
   - `reviewer_spec` (`{rev_spec.provider}/{rev_spec.model}`): Spec compliance
   (Look up exact options anytime with `"{fbin}" agent <role> --json`.)
4. Apply fixes (hard cap: {config.watchdog.max_attempts} attempts; if attempt {config.watchdog.max_attempts} fails, open a Draft PR with logs and stop).
5. Build the Acceptance Criteria Table mapping each criterion to concrete proof, and check it with `"{fbin}" check-evidence`.
6. Open the PR (`file-pr` + `full-stop`). {footer_rule}
7. Babysit CI (`babysit-pr` using `watch_pull_request`).
8. Before merging, run `"{fbin}" risk-tier --base origin/{config.base_branch}`:
   - Low/Medium + green CI -> merge.
   - High (CI, skills, AGENTS.md, hooks, lint/test configs, deps, migrations, infra, AWS/billing) -> DO NOT merge; leave open for the owner.
9. {retro_rule} (`retro` role: `{retro.provider}/{retro.model}`).
10. If this was the final ticket of a parent spec, notify the owner for Step 17 (Spec acceptance) and prepare Step 18 (Spec retro).
"""


def build_t3_start_command(
    project_dir: Path,
    repo: str,
    ticket: Ticket,
    config: FoundryConfig,
) -> list[str]:
    worker = config.agent_for("worker")
    cmd = [
        "t3",
        "thread",
        "start",
        "--title",
        f"foundry #{ticket.number}: {ticket.title[:60]}",
        "--worktree",
        f"origin/{config.base_branch}",
        "--branch",
        branch_for_ticket(ticket.number),
        *worker.t3_cli_args(),
        str(project_dir),
        "-",
    ]
    return cmd


def launch_ticket_in_t3(
    project_dir: Path,
    repo: str,
    ticket: Ticket,
    config: FoundryConfig,
    *,
    dry_run: bool = False,
) -> tuple[list[str], str]:
    """Label the issue in-progress and start an isolated T3 Code worktree thread."""
    cmd = build_t3_start_command(project_dir, repo, ticket, config)
    prompt = build_worker_prompt(repo, ticket, config)

    if dry_run:
        return cmd, ""

    # Mark in-progress before launching so the 30-min watcher won't double-pick.
    subprocess.run(
        [
            "gh",
            "issue",
            "edit",
            str(ticket.number),
            "--repo",
            repo,
            "--add-label",
            config.labels.in_progress,
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    res = subprocess.run(cmd, input=prompt, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"t3 thread start failed: {res.stderr.strip() or res.stdout.strip()}")
    return cmd, res.stdout.strip()
