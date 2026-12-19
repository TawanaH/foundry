"""Installation, project onboarding, and OS timer setup for Foundry."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from pathlib import Path

from .config import foundry_home, foundry_root, global_config_path, project_config_path


def init_global_config(*, force: bool = False) -> Path:
    dest = global_config_path()
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and not force:
        return dest
    template = foundry_root() / "templates" / "foundry.toml"
    shutil.copyfile(template, dest)
    return dest


def init_project(project_dir: Path, *, repo: str = "", force: bool = False) -> list[Path]:
    """Scaffold `.foundry/foundry.toml` and `.github/workflows/foundry-evidence.yml` in a project."""
    created: list[Path] = []
    pdir = project_dir.expanduser().resolve()

    cfg_path = project_config_path(pdir)
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    if not cfg_path.exists() or force:
        template = (foundry_root() / "templates" / "project-override.toml").read_text(encoding="utf-8")
        if repo:
            template = template.replace('# repo = "owner/name"', f'repo = "{repo}"')
        cfg_path.write_text(template, encoding="utf-8")
        created.append(cfg_path)

    wf_dir = pdir / ".github" / "workflows"
    wf_dir.mkdir(parents=True, exist_ok=True)
    wf_path = wf_dir / "foundry-evidence.yml"
    if not wf_path.exists() or force:
        shutil.copyfile(foundry_root() / "templates" / "pr-evidence-gate.yml", wf_path)
        created.append(wf_path)

    return created


def install_skills(targets: list[Path] | None = None) -> list[Path]:
    """Symlink all Foundry skills into Claude/Codex/T3 user skill directories."""
    skills_src = foundry_root() / "skills"
    skill_dirs = sorted(p for p in skills_src.iterdir() if p.is_dir() and (p / "SKILL.md").is_file())

    if targets is None:
        targets = [
            Path.home() / ".claude" / "skills",
            Path.home() / ".agents" / "skills",
        ]

    linked: list[Path] = []
    for target_root in targets:
        target_root.mkdir(parents=True, exist_ok=True)
        for skill_dir in skill_dirs:
            dest = target_root / skill_dir.name
            if dest.is_symlink() or dest.exists():
                if dest.is_symlink() and dest.resolve() == skill_dir.resolve():
                    linked.append(dest)
                    continue
                if dest.is_symlink():
                    dest.unlink()
                else:
                    continue
            dest.symlink_to(skill_dir)
            linked.append(dest)
    return linked


def render_hooks_json() -> str:
    """Return Claude/T3 settings.json hooks snippet pointing to this checkout's `bin/foundry`."""
    fbin = str(foundry_root() / "bin" / "foundry")
    template = (foundry_root() / "templates" / "claude-hooks.json").read_text(encoding="utf-8")
    return template.replace("__FOUNDRY_BIN__", fbin)


def install_schedule(project_dir: Path, *, interval_minutes: int = 30) -> list[Path]:
    """Install a 30-minute OS timer (systemd --user on Linux, launchd on macOS) for `foundry run-next`."""
    pdir = project_dir.expanduser().resolve()
    slug = "".join(ch if ch.isalnum() else "-" for ch in pdir.name.lower()).strip("-") or "project"
    fbin = str(foundry_root() / "bin" / "foundry")
    system = platform.system()

    if system == "Linux":
        unit_dir = Path.home() / ".config" / "systemd" / "user"
        unit_dir.mkdir(parents=True, exist_ok=True)
        service_path = unit_dir / f"foundry-watch-{slug}.service"
        timer_path = unit_dir / f"foundry-watch-{slug}.timer"

        service_path.write_text(
            f"""[Unit]
Description=Foundry ticket watcher for {pdir.name}

[Service]
Type=oneshot
WorkingDirectory={pdir}
Environment=PATH={os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin")}
ExecStart={fbin} run-next --project {pdir}
""",
            encoding="utf-8",
        )
        timer_path.write_text(
            f"""[Unit]
Description=Run Foundry ticket watcher for {pdir.name} every {interval_minutes} min

[Timer]
OnBootSec=2min
OnUnitActiveSec={interval_minutes}min
Persistent=true

[Install]
WantedBy=timers.target
""",
            encoding="utf-8",
        )
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
        subprocess.run(["systemctl", "--user", "enable", "--now", timer_path.name], check=False)
        return [service_path, timer_path]

    if system == "Darwin":
        agents_dir = Path.home() / "Library" / "LaunchAgents"
        agents_dir.mkdir(parents=True, exist_ok=True)
        plist_path = agents_dir / f"dev.foundry.watch.{slug}.plist"
        plist_path.write_text(
            f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>dev.foundry.watch.{slug}</string>
  <key>ProgramArguments</key>
  <array>
    <string>{fbin}</string>
    <string>run-next</string>
    <string>--project</string>
    <string>{pdir}</string>
  </array>
  <key>StartInterval</key><integer>{interval_minutes * 60}</integer>
  <key>RunAtLoad</key><true/>
</dict>
</plist>
""",
            encoding="utf-8",
        )
        subprocess.run(["launchctl", "unload", str(plist_path)], check=False)
        subprocess.run(["launchctl", "load", str(plist_path)], check=False)
        return [plist_path]

    raise RuntimeError(f"Unsupported OS for install-schedule: {system}")
