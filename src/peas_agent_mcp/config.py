"""Runtime project-root discovery (aligned with peas-agent-tools)."""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT_MARKERS = (".git", "pyproject.toml", "uv.lock")


def discover_project_root(start: Path | None = None) -> Path:
    """Walk up from start (default cwd) for repo markers; return start dir if none found."""
    current = (start or Path.cwd()).expanduser().resolve()
    if current.is_file():
        current = current.parent
    for candidate in (current, *current.parents):
        if any((candidate / marker).exists() for marker in PROJECT_ROOT_MARKERS):
            return candidate
    return current


def resolve_project_root(start: Path | None = None) -> Path:
    env_project = os.environ.get("PEAS_AGENT_PROJECT_ROOT")
    if env_project:
        return Path(env_project).expanduser().resolve()
    return discover_project_root(start)
