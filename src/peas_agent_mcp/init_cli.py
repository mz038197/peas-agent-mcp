"""Scaffold peas-mcp.json in student projects."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from peas_agent_mcp.config import discover_project_root
from peas_agent_mcp.mcp_config import (
    DEFAULT_MCP_CONFIG,
    MCP_CONFIG_FILENAME,
    default_mcp_config,
)


def deep_merge_dict(base: dict, patch: dict) -> dict:
    out = dict(base)
    for key, val in patch.items():
        if key in out and isinstance(out[key], dict) and isinstance(val, dict):
            out[key] = deep_merge_dict(out[key], val)
        else:
            out[key] = val
    return out


def run_init(*, cwd: Path, merge: bool) -> list[str]:
    messages: list[str] = []
    config_path = cwd / MCP_CONFIG_FILENAME

    if config_path.is_file():
        if merge:
            try:
                existing = json.loads(config_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                existing = {}
            if not isinstance(existing, dict):
                existing = {}
            merged = deep_merge_dict(existing, DEFAULT_MCP_CONFIG)
            config_path.write_text(
                json.dumps(merged, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            messages.append(f"merged {MCP_CONFIG_FILENAME}")
        else:
            messages.append(
                f"skipped {MCP_CONFIG_FILENAME} (already exists; use --merge)"
            )
    else:
        config_path.write_text(
            json.dumps(default_mcp_config(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        messages.append(f"created {MCP_CONFIG_FILENAME}")
    return messages


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Create peas-mcp.json scaffold for peas-agent-mcp"
    )
    parser.add_argument("--cwd", default="", help="Project root (default: auto-discover)")
    parser.add_argument(
        "--merge",
        action="store_true",
        help="Merge missing servers.* keys into existing peas-mcp.json",
    )
    args = parser.parse_args(argv)

    cwd = Path(args.cwd).resolve() if args.cwd else discover_project_root()
    for line in run_init(cwd=cwd, merge=args.merge):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
