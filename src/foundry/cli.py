"""Command-line interface for Foundry."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .config import VALID_ROLES, load_config
from .doctor import run_doctor
from .domain_hook import run_domain_hook_stdin
from .evidence import check_pr_evidence
from .installer import (
    init_global_config,
    init_project,
    install_schedule,
    install_skills,
    render_hooks_json,
)
from .risk import changed_files_git, changed_files_pr, classify_paths, run_hook_stdin
from .runner import launch_ticket_in_t3
from .tickets import detect_repo_slug, find_next_ticket
from .watchdog import run_with_silence_watchdog


def _resolve_repo(args: argparse.Namespace, project_dir: Path, cfg_repo: str) -> str:
    repo = getattr(args, "repo", "") or cfg_repo or detect_repo_slug(project_dir)
    if not repo:
        raise SystemExit("Could not determine GitHub repo (pass --repo owner/name or set project.repo in foundry.toml).")
    return repo


def cmd_init(args: argparse.Namespace) -> int:
    dest = init_global_config(force=args.force)
    print(f"Global config ready at {dest}")
    return 0


def cmd_init_project(args: argparse.Namespace) -> int:
    pdir = Path(args.project).expanduser().resolve()
    repo = args.repo or detect_repo_slug(pdir)
    created = init_project(pdir, repo=repo, force=args.force)
    if not created:
        print(f"Project files already exist in {pdir} (pass --force to overwrite).")
    else:
        for path in created:
            print(f"Created {path}")
    return 0


def cmd_install(args: argparse.Namespace) -> int:
    linked = install_skills()
    print(f"Linked {len(linked)} skill entries.")
    if args.print_hooks:
        print("\nAdd this to your Claude/T3 settings.json hooks section:\n")
        print(render_hooks_json())
    return 0


def cmd_hooks_config(_args: argparse.Namespace) -> int:
    print(render_hooks_json())
    return 0


def cmd_agent(args: argparse.Namespace) -> int:
    pdir = Path(args.project).expanduser().resolve() if args.project else Path.cwd()
    cfg = load_config(project_dir=pdir)

    if args.role == "all":
        payload = {role: spec.to_dict() for role, spec in cfg.agents.items()}
        if args.json:
            print(json.dumps(payload, indent=2))
        else:
            for role, spec in cfg.agents.items():
                opts = ", ".join(f"{k}={v}" for k, v in spec.options.items()) or "-"
                print(f"{role:20s}  {spec.provider}/{spec.model}  ({opts})")
        return 0

    spec = cfg.agent_for(args.role)
    if args.json:
        print(json.dumps(spec.to_dict(), indent=2))
    else:
        opts = ", ".join(f"{k}={v}" for k, v in spec.options.items()) or "-"
        print(f"{spec.role}: {spec.provider}/{spec.model} ({opts})")
    return 0


def cmd_risk_tier(args: argparse.Namespace) -> int:
    pdir = Path(args.project).expanduser().resolve() if args.project else Path.cwd()
    cfg = load_config(project_dir=pdir)

    if args.hook:
        return run_hook_stdin(cfg, pdir)

    if args.files:
        files = list(args.files)
    elif args.pr:
        files = changed_files_pr(args.pr, repo=args.repo or cfg.repo)
    else:
        base = args.base or f"origin/{cfg.base_branch}"
        files = changed_files_git(pdir, base_ref=base)

    decision = classify_paths(files, cfg.risk)
    if args.json:
        print(json.dumps(decision.to_dict(), indent=2))
    else:
        verdict = "AGENT CAN MERGE" if decision.allow_agent_merge else "OWNER MUST MERGE (BLOCKED)"
        print(f"Risk tier: {decision.tier.upper()} — {verdict}")
        print(decision.reason)

    return 0 if decision.allow_agent_merge else 2


def cmd_domain_hook(args: argparse.Namespace) -> int:
    pdir = Path(args.project).expanduser().resolve() if args.project else Path.cwd()
    cfg = load_config(project_dir=pdir)
    return run_domain_hook_stdin(cfg, pdir)


def cmd_check_evidence(args: argparse.Namespace) -> int:
    if args.body_file:
        body = Path(args.body_file).read_text(encoding="utf-8")
    elif args.body is not None:
        body = args.body
    else:
        body = sys.stdin.read()

    result = check_pr_evidence(
        body,
        changed_files=args.files or (),
        require_screenshots_on_ui=args.require_ui_screenshots,
    )
    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
    elif result.passed:
        print(f"PR evidence gate passed ({result.criteria_rows} verified criteria).")
    else:
        print("PR evidence gate FAILED:", file=sys.stderr)
        for err in result.errors:
            print(f"  - {err}", file=sys.stderr)

    return 0 if result.passed else 1


def cmd_watchdog(args: argparse.Namespace) -> int:
    cmd = list(args.command)
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        raise SystemExit("Usage: foundry watchdog [--silence 180] -- <command...>")
    return run_with_silence_watchdog(cmd, silence_seconds=float(args.silence))


def cmd_next_ticket(args: argparse.Namespace) -> int:
    pdir = Path(args.project).expanduser().resolve() if args.project else Path.cwd()
    cfg = load_config(project_dir=pdir)
    repo = _resolve_repo(args, pdir, cfg.repo)
    ticket = find_next_ticket(repo, cfg)
    if ticket is None:
        if args.json:
            print("null")
        else:
            print(f"No unblocked `{cfg.labels.ready}` tickets found in {repo}.")
        return 1

    if args.json:
        print(json.dumps(ticket.to_dict(), indent=2))
    else:
        print(f"#{ticket.number} {ticket.title}\n{ticket.url}")
    return 0


def cmd_run_next(args: argparse.Namespace) -> int:
    pdir = Path(args.project).expanduser().resolve() if args.project else Path.cwd()
    cfg = load_config(project_dir=pdir)
    repo = _resolve_repo(args, pdir, cfg.repo)
    ticket = find_next_ticket(repo, cfg)
    if ticket is None:
        print(f"No unblocked `{cfg.labels.ready}` tickets found in {repo}.")
        return 0

    cmd, thread_id = launch_ticket_in_t3(pdir, repo, ticket, cfg, dry_run=args.dry_run)
    if args.dry_run:
        print(f"[dry-run] Would launch #{ticket.number} ({ticket.title}):")
        print(" ", " ".join(cmd))
        return 0

    print(f"Launched #{ticket.number} ({ticket.title}) in T3 thread: {thread_id}")
    return 0


def cmd_install_schedule(args: argparse.Namespace) -> int:
    pdir = Path(args.project).expanduser().resolve() if args.project else Path.cwd()
    cfg = load_config(project_dir=pdir)
    minutes = args.interval or cfg.watchdog.ticket_poll_minutes
    created = install_schedule(pdir, interval_minutes=minutes)
    for path in created:
        print(f"Installed {path}")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    pdir = Path(args.project).expanduser().resolve() if args.project else Path.cwd()
    checks = run_doctor(project_dir=pdir)
    all_ok = True
    for item in checks:
        icon = "OK  " if item.ok else "FAIL"
        print(f"[{icon}] {item.name:18s} {item.detail}")
        if not item.ok:
            all_ok = False
    return 0 if all_ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="foundry",
        description="Foundry — autonomous ticket-to-PR workflow toolkit for T3 Code.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_init = sub.add_parser("init", help="Create ~/.config/foundry/foundry.toml with default models.")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing global config.")
    p_init.set_defaults(func=cmd_init)

    p_proj = sub.add_parser("init-project", help="Scaffold .foundry/foundry.toml and PR evidence CI in a repo.")
    p_proj.add_argument("--project", default=".", help="Path to target repository.")
    p_proj.add_argument("--repo", default="", help="GitHub owner/repo (auto-detected from origin if omitted).")
    p_proj.add_argument("--force", action="store_true", help="Overwrite existing files.")
    p_proj.set_defaults(func=cmd_init_project)

    p_inst = sub.add_parser("install", help="Symlink Foundry skills into ~/.claude/skills and ~/.agents/skills.")
    p_inst.add_argument("--print-hooks", action="store_true", help="Also print Claude/T3 hooks JSON snippet.")
    p_inst.set_defaults(func=cmd_install)

    p_hooks = sub.add_parser("hooks-config", help="Print Claude/T3 PreToolUse hooks JSON for risk-tier & domain-hook.")
    p_hooks.set_defaults(func=cmd_hooks_config)

    p_agent = sub.add_parser("agent", help="Resolve the configured provider/model/options for a role.")
    p_agent.add_argument("role", choices=[*VALID_ROLES, "all"], help="Role name or `all`.")
    p_agent.add_argument("--project", default="", help="Project directory for per-project overrides.")
    p_agent.add_argument("--json", action="store_true", help="Output JSON.")
    p_agent.set_defaults(func=cmd_agent)

    p_risk = sub.add_parser("risk-tier", help="Classify changed files into LOW/MEDIUM/HIGH (or run as PreToolUse hook).")
    p_risk.add_argument("--project", default="", help="Project directory.")
    p_risk.add_argument("--base", default="", help="Git base ref (default: origin/<base_branch>).")
    p_risk.add_argument("--pr", default="", help="Inspect a GitHub PR number/URL via gh.")
    p_risk.add_argument("--repo", default="", help="GitHub owner/repo for --pr.")
    p_risk.add_argument("--files", nargs="*", help="Explicit list of changed file paths to classify.")
    p_risk.add_argument("--hook", action="store_true", help="Run as Claude/T3 PreToolUse stdin hook.")
    p_risk.add_argument("--json", action="store_true", help="Output JSON.")
    p_risk.set_defaults(func=cmd_risk_tier)

    p_dom = sub.add_parser("domain-hook", help="PreToolUse hook enforcing configured domain skills before edits.")
    p_dom.add_argument("--project", default="", help="Project directory.")
    p_dom.set_defaults(func=cmd_domain_hook)

    p_ev = sub.add_parser("check-evidence", help="Verify PR body contains a filled verification criteria table.")
    p_ev.add_argument("--body-file", default="", help="Path to file containing PR body (else reads stdin).")
    p_ev.add_argument("--body", default=None, help="Inline PR body text.")
    p_ev.add_argument("--files", nargs="*", help="Changed files (used with --require-ui-screenshots).")
    p_ev.add_argument("--require-ui-screenshots", action="store_true", help="Require an image when UI files change.")
    p_ev.add_argument("--json", action="store_true", help="Output JSON.")
    p_ev.set_defaults(func=cmd_check_evidence)

    p_wd = sub.add_parser("watchdog", help="Run a command with an E2E silence timeout (default 180s).")
    p_wd.add_argument("--silence", type=float, default=180.0, help="Max silent seconds before killing process group.")
    p_wd.add_argument("command", nargs=argparse.REMAINDER, help="Command to execute (after `--`).")
    p_wd.set_defaults(func=cmd_watchdog)

    p_next = sub.add_parser("next-ticket", help="Print the next unblocked ready-for-agent GitHub issue.")
    p_next.add_argument("--project", default="", help="Project directory.")
    p_next.add_argument("--repo", default="", help="GitHub owner/repo.")
    p_next.add_argument("--json", action="store_true", help="Output JSON.")
    p_next.set_defaults(func=cmd_next_ticket)

    p_run = sub.add_parser("run-next", help="Pick the next frontier ticket and launch it in a T3 Code worktree thread.")
    p_run.add_argument("--project", default="", help="Project directory.")
    p_run.add_argument("--repo", default="", help="GitHub owner/repo.")
    p_run.add_argument("--dry-run", action="store_true", help="Print the t3 command without launching.")
    p_run.set_defaults(func=cmd_run_next)

    p_sched = sub.add_parser("install-schedule", help="Install OS timer (systemd/launchd) for periodic ticket polling.")
    p_sched.add_argument("--project", default=".", help="Project directory.")
    p_sched.add_argument("--interval", type=int, default=0, help="Poll interval in minutes (default: from config).")
    p_sched.set_defaults(func=cmd_install_schedule)

    p_doc = sub.add_parser("doctor", help="Check Python, git, gh, t3, config, and installed skills.")
    p_doc.add_argument("--project", default="", help="Optional project directory.")
    p_doc.set_defaults(func=cmd_doctor)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
