"""Layered TOML configuration for Foundry.

Resolution order (later wins):
  1. Built-in defaults (Gemini Neon High planner, Opus 5.5 High worker,
     Gemini Helium XHigh for verifier / reviewers / retro)
  2. Global user config:  ~/.config/foundry/foundry.toml (or $FOUNDRY_HOME/foundry.toml)
  3. Per-project config:  <project>/.foundry/foundry.toml

Each project can override individual agent roles, high-risk path patterns,
domain-skill hook rules, retry/watchdog limits, or GitHub labels without
duplicating the rest of the config.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


VALID_ROLES = (
    "planner",
    "worker",
    "verifier",
    "reviewer_standards",
    "reviewer_spec",
    "retro",
)

DEFAULT_HIGH_RISK_PATTERNS: tuple[str, ...] = (
    # CI & automation
    ".github/workflows/**",
    ".github/actions/**",
    ".gitlab-ci.yml",
    "Jenkinsfile",
    # Agent governance, skills & hooks ("a PR cannot weaken its own judge")
    "AGENTS.md",
    "**/AGENTS.md",
    "CLAUDE.md",
    "**/CLAUDE.md",
    "CODING_STANDARDS.md",
    ".foundry/**",
    ".claude/**",
    ".agents/**",
    ".cursor/**",
    "skills/**",
    "hooks/**",
    "**/hooks/**",
    # Check scripts, lint & test configs
    "scripts/check*",
    "scripts/risk*",
    "scripts/verify*",
    "eslint.config.*",
    ".eslintrc*",
    "biome.json",
    "biome.jsonc",
    "ruff.toml",
    ".ruff.toml",
    "mypy.ini",
    "pyrightconfig.json",
    "tsconfig*.json",
    "jest.config.*",
    "vitest.config.*",
    "pytest.ini",
    "tox.ini",
    ".pre-commit-config.yaml",
    # Dependencies & lockfiles
    "package.json",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "bun.lock",
    "bun.lockb",
    "pyproject.toml",
    "requirements*.txt",
    "poetry.lock",
    "uv.lock",
    "Cargo.toml",
    "Cargo.lock",
    "go.mod",
    "go.sum",
    "Gemfile",
    "Gemfile.lock",
    # Database migrations & schemas
    "**/migrations/**",
    "migrations/**",
    "alembic/**",
    "**/alembic/**",
    "prisma/schema.prisma",
    "prisma/migrations/**",
    "drizzle/**",
    "db/migrate/**",
    "db/schema.*",
    "**/*.sql",
    # Infrastructure & deployments
    "infra/**",
    "**/infra/**",
    "infrastructure/**",
    "terraform/**",
    "**/terraform/**",
    "**/*.tf",
    "**/*.tfvars",
    "pulumi/**",
    "cdk/**",
    "**/cdk/**",
    "cloudformation/**",
    "k8s/**",
    "kubernetes/**",
    "helm/**",
    "ansible/**",
    "Dockerfile*",
    "**/Dockerfile*",
    "docker-compose*.yml",
    "docker-compose*.yaml",
    "compose*.yml",
    "compose*.yaml",
    "fly.toml",
    "render.yaml",
    "vercel.json",
    "netlify.toml",
    "serverless.yml",
    "serverless.yaml",
    "samconfig.toml",
    "template.yaml",
    "**/deploy/**",
    "deploy/**",
    # Monetary impact: AWS, cloud, billing & payments
    "aws/**",
    "**/aws/**",
    "billing/**",
    "**/billing/**",
    "payments/**",
    "**/payments/**",
    "stripe/**",
    "**/stripe/**",
    "**/*billing*",
    "**/*payment*",
    "**/*pricing*",
    "**/*subscription*",
)

DEFAULT_LOW_RISK_PATTERNS: tuple[str, ...] = (
    "docs/**",
    "*.md",
    "**/*.md",
    "maestro/**",
    "e2e/**",
    "playwright/**",
    "scripts/**",
)


@dataclass(frozen=True)
class AgentSpec:
    role: str
    provider: str
    model: str
    options: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "provider": self.provider,
            "model": self.model,
            "options": dict(self.options),
        }

    def t3_cli_args(self) -> list[str]:
        """Return `--provider`, `--model`, and repeated `--option k=v` flags for `t3 thread start`."""
        if not self.provider or self.provider == "inherit":
            return []
        args = ["--provider", self.provider, "--model", self.model]
        for key, value in self.options.items():
            val_str = str(value).lower() if isinstance(value, bool) else str(value)
            args.extend(["--option", f"{key}={val_str}"])
        return args


@dataclass(frozen=True)
class DomainSkillRule:
    name: str
    skill: str
    path_globs: tuple[str, ...] = ()
    content_regex: str = ""
    reason: str = ""


@dataclass(frozen=True)
class WatchdogConfig:
    e2e_silence_seconds: int = 180
    ticket_poll_minutes: int = 30
    max_attempts: int = 3


@dataclass(frozen=True)
class LabelsConfig:
    ready: str = "ready-for-agent"
    in_progress: str = "foundry:in-progress"
    blocked: str = "foundry:blocked"


@dataclass(frozen=True)
class RiskConfig:
    high_patterns: tuple[str, ...] = DEFAULT_HIGH_RISK_PATTERNS
    low_patterns: tuple[str, ...] = DEFAULT_LOW_RISK_PATTERNS
    auto_merge_tiers: tuple[str, ...] = ("low", "medium")


@dataclass(frozen=True)
class FoundryConfig:
    repo: str = ""
    base_branch: str = "main"
    agents: dict[str, AgentSpec] = field(default_factory=dict)
    risk: RiskConfig = field(default_factory=RiskConfig)
    domain_skills: tuple[DomainSkillRule, ...] = ()
    watchdog: WatchdogConfig = field(default_factory=WatchdogConfig)
    labels: LabelsConfig = field(default_factory=LabelsConfig)
    retro_on_friction_only: bool = True
    require_pr_evidence: bool = True
    include_model_footer: bool = True
    sources: tuple[str, ...] = ()

    def agent_for(self, role: str) -> AgentSpec:
        if role not in self.agents:
            valid = ", ".join(sorted(self.agents))
            raise KeyError(f"Unknown agent role {role!r}. Valid roles: {valid}")
        return self.agents[role]


def default_agents() -> dict[str, AgentSpec]:
    return {
        "planner": AgentSpec(
            role="planner",
            provider="antigravity",
            model="gemini-4-neon",
            options={"thought_level": "high"},
        ),
        "worker": AgentSpec(
            role="worker",
            provider="claudeAgent",
            model="claude-opus-5-5",
            options={"effort": "high"},
        ),
        "verifier": AgentSpec(
            role="verifier",
            provider="antigravity",
            model="gemini-helium",
            options={"thought_level": "xhigh"},
        ),
        "reviewer_standards": AgentSpec(
            role="reviewer_standards",
            provider="antigravity",
            model="gemini-helium",
            options={"thought_level": "xhigh"},
        ),
        "reviewer_spec": AgentSpec(
            role="reviewer_spec",
            provider="antigravity",
            model="gemini-helium",
            options={"thought_level": "xhigh"},
        ),
        "retro": AgentSpec(
            role="retro",
            provider="antigravity",
            model="gemini-helium",
            options={"thought_level": "xhigh"},
        ),
    }


def foundry_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


def foundry_home() -> Path:
    override = os.environ.get("FOUNDRY_HOME")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".config" / "foundry"


def global_config_path() -> Path:
    return foundry_home() / "foundry.toml"


def project_config_path(project_dir: Path) -> Path:
    return project_dir / ".foundry" / "foundry.toml"


def _load_toml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    with path.open("rb") as fh:
        return tomllib.load(fh)


def _merge_agent(base: AgentSpec, raw: dict[str, Any]) -> AgentSpec:
    provider = str(raw.get("provider", base.provider))
    model = str(raw.get("model", base.model))
    if "options" in raw and isinstance(raw["options"], dict):
        options = dict(raw["options"])
    elif provider != base.provider or model != base.model:
        # Provider/model changed without explicit options: avoid leaking incompatible option keys.
        options = {}
    else:
        options = dict(base.options)

    # Shorthand option fields like `effort = "high"` or `thought_level = "xhigh"` directly on [agents.<role>].
    for key, value in raw.items():
        if key not in {"provider", "model", "options"}:
            options[key] = value

    return AgentSpec(role=base.role, provider=provider, model=model, options=options)


def _merge_layer(
    state: dict[str, Any],
    raw: dict[str, Any],
    source_label: str,
) -> None:
    if not raw:
        return
    state["sources"].append(source_label)

    project_sec = raw.get("project")
    if isinstance(project_sec, dict):
        if "repo" in project_sec:
            state["repo"] = str(project_sec["repo"])
        if "base_branch" in project_sec:
            state["base_branch"] = str(project_sec["base_branch"])

    workflow_sec = raw.get("workflow")
    if isinstance(workflow_sec, dict):
        if "retro_on_friction_only" in workflow_sec:
            state["retro_on_friction_only"] = bool(workflow_sec["retro_on_friction_only"])
        if "require_pr_evidence" in workflow_sec:
            state["require_pr_evidence"] = bool(workflow_sec["require_pr_evidence"])
        if "include_model_footer" in workflow_sec:
            state["include_model_footer"] = bool(workflow_sec["include_model_footer"])

    agents_sec = raw.get("agents")
    if isinstance(agents_sec, dict):
        for role, spec_raw in agents_sec.items():
            if not isinstance(spec_raw, dict):
                continue
            if role in state["agents"]:
                state["agents"][role] = _merge_agent(state["agents"][role], spec_raw)
            else:
                base = AgentSpec(role=role, provider="inherit", model="", options={})
                state["agents"][role] = _merge_agent(base, spec_raw)

    risk_sec = raw.get("risk")
    if isinstance(risk_sec, dict):
        if "high_patterns" in risk_sec:
            state["high_patterns"] = list(risk_sec["high_patterns"])
        if "extra_high_patterns" in risk_sec:
            state["high_patterns"].extend(str(p) for p in risk_sec["extra_high_patterns"])
        if "low_patterns" in risk_sec:
            state["low_patterns"] = list(risk_sec["low_patterns"])
        if "extra_low_patterns" in risk_sec:
            state["low_patterns"].extend(str(p) for p in risk_sec["extra_low_patterns"])
        if "auto_merge_tiers" in risk_sec:
            state["auto_merge_tiers"] = [str(t).lower() for t in risk_sec["auto_merge_tiers"]]

    watchdog_sec = raw.get("watchdog")
    if isinstance(watchdog_sec, dict):
        if "e2e_silence_seconds" in watchdog_sec:
            state["e2e_silence_seconds"] = int(watchdog_sec["e2e_silence_seconds"])
        if "ticket_poll_minutes" in watchdog_sec:
            state["ticket_poll_minutes"] = int(watchdog_sec["ticket_poll_minutes"])
        if "max_attempts" in watchdog_sec:
            state["max_attempts"] = int(watchdog_sec["max_attempts"])

    labels_sec = raw.get("labels")
    if isinstance(labels_sec, dict):
        for k in ("ready", "in_progress", "blocked"):
            if k in labels_sec:
                state["labels"][k] = str(labels_sec[k])

    hooks_sec = raw.get("hooks")
    if isinstance(hooks_sec, dict):
        raw_rules = hooks_sec.get("domain_skills")
        if isinstance(raw_rules, list):
            for item in raw_rules:
                if not isinstance(item, dict):
                    continue
                rule = DomainSkillRule(
                    name=str(item.get("name") or item.get("skill") or "domain-skill"),
                    skill=str(item["skill"]),
                    path_globs=tuple(str(g) for g in (item.get("path_globs") or [])),
                    content_regex=str(item.get("content_regex") or ""),
                    reason=str(item.get("reason") or ""),
                )
                # Replace rule with the same name so per-project configs can override global ones.
                state["domain_skills"] = [r for r in state["domain_skills"] if r.name != rule.name]
                state["domain_skills"].append(rule)


def load_config(
    project_dir: Path | str | None = None,
    *,
    global_path: Path | None = None,
) -> FoundryConfig:
    """Load layered Foundry config: built-in defaults -> global -> project override."""
    state: dict[str, Any] = {
        "repo": "",
        "base_branch": "main",
        "agents": default_agents(),
        "high_patterns": list(DEFAULT_HIGH_RISK_PATTERNS),
        "low_patterns": list(DEFAULT_LOW_RISK_PATTERNS),
        "auto_merge_tiers": ["low", "medium"],
        "domain_skills": [],
        "e2e_silence_seconds": 180,
        "ticket_poll_minutes": 30,
        "max_attempts": 3,
        "labels": {
            "ready": "ready-for-agent",
            "in_progress": "foundry:in-progress",
            "blocked": "foundry:blocked",
        },
        "retro_on_friction_only": True,
        "require_pr_evidence": True,
        "include_model_footer": True,
        "sources": [],
    }

    gpath = global_path if global_path is not None else global_config_path()
    _merge_layer(state, _load_toml(gpath), str(gpath))

    if project_dir is not None:
        pdir = Path(project_dir).expanduser().resolve()
        ppath = project_config_path(pdir)
        _merge_layer(state, _load_toml(ppath), str(ppath))

    return FoundryConfig(
        repo=state["repo"],
        base_branch=state["base_branch"],
        agents=state["agents"],
        risk=RiskConfig(
            high_patterns=tuple(dict.fromkeys(state["high_patterns"])),
            low_patterns=tuple(dict.fromkeys(state["low_patterns"])),
            auto_merge_tiers=tuple(state["auto_merge_tiers"]),
        ),
        domain_skills=tuple(state["domain_skills"]),
        watchdog=WatchdogConfig(
            e2e_silence_seconds=state["e2e_silence_seconds"],
            ticket_poll_minutes=state["ticket_poll_minutes"],
            max_attempts=state["max_attempts"],
        ),
        labels=LabelsConfig(**state["labels"]),
        retro_on_friction_only=state["retro_on_friction_only"],
        require_pr_evidence=state["require_pr_evidence"],
        include_model_footer=state["include_model_footer"],
        sources=tuple(state["sources"]),
    )
