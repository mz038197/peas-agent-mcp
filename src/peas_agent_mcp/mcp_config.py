"""Load peas-mcp.json and expand ${env:NAME} / ${input:id} placeholders."""

from __future__ import annotations

import json
import os
import re
from copy import deepcopy
from pathlib import Path
from typing import Any

from peas_agent_mcp.config import resolve_project_root

MCP_CONFIG_FILENAME = "peas-mcp.json"

DEFAULT_MCP_CONFIG: dict[str, Any] = {
    "servers": {
        "vans-mcp": {
            "type": "http",
            "url": "https://mcp.vanscoding.com/mcp/",
            "headers": {
                "Authorization": "Bearer ${env:VCR_API_KEY}",
            },
        }
    }
}

_ENV_PATTERN = re.compile(r"\$\{env:([A-Za-z_][A-Za-z0-9_]*)\}")
_INPUT_PATTERN = re.compile(r"\$\{input:([A-Za-z_][A-Za-z0-9_]*)\}")

_LOADED_DOC: dict[str, Any] | None = None
_AUTO_CONFIG_DONE = False


def default_mcp_config() -> dict[str, Any]:
    return deepcopy(DEFAULT_MCP_CONFIG)


def configure_mcp(doc: dict[str, Any]) -> None:
    """Explicitly set in-memory MCP config (tests / advanced use)."""
    global _LOADED_DOC, _AUTO_CONFIG_DONE
    if not isinstance(doc, dict):
        raise TypeError("MCP config must be a dict")
    _LOADED_DOC = deepcopy(doc)
    _AUTO_CONFIG_DONE = True


def reset_mcp_config_for_tests() -> None:
    global _LOADED_DOC, _AUTO_CONFIG_DONE
    _LOADED_DOC = None
    _AUTO_CONFIG_DONE = False


def _no_auto_config() -> bool:
    return os.environ.get("PEAS_AGENT_NO_AUTO_CONFIG", "").strip() in (
        "1",
        "true",
        "True",
        "yes",
        "YES",
    )


def _load_json(path: Path) -> dict[str, Any]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"{path.name} must be a JSON object")
    return raw


def ensure_mcp_config(*, project_root: Path | None = None) -> dict[str, Any]:
    """Resolve Portal 設定 once per process.

    Order: configure_mcp(), PEAS_AGENT_NO_AUTO_CONFIG, peas-mcp.json at the
    project root, then the in-memory 預設 Portal 設定 when that file is absent.
    A present file is used whole. Nothing is written to disk.
    """
    global _LOADED_DOC, _AUTO_CONFIG_DONE
    if _AUTO_CONFIG_DONE and _LOADED_DOC is not None:
        return _LOADED_DOC
    if _no_auto_config():
        if _LOADED_DOC is None:
            _LOADED_DOC = default_mcp_config()
        _AUTO_CONFIG_DONE = True
        return _LOADED_DOC

    root = project_root or resolve_project_root()
    path = root / MCP_CONFIG_FILENAME
    if path.is_file():
        _LOADED_DOC = _load_json(path)
    else:
        _LOADED_DOC = default_mcp_config()
    _AUTO_CONFIG_DONE = True
    return _LOADED_DOC


def _resolve_input_id(input_id: str) -> str:
    """Map ${input:vcr_api_key} → VCR_API_KEY env (optional advanced syntax)."""
    upper = input_id.upper()
    value = os.environ.get(upper, "").strip()
    if value:
        return value
    if input_id.lower() in ("vcr_api_key", "vcr-api-key"):
        return os.environ.get("VCR_API_KEY", "").strip()
    return ""


def expand_string(value: str) -> str:
    """Expand ${env:NAME} and ${input:id} in a single string."""

    def env_repl(match: re.Match[str]) -> str:
        name = match.group(1)
        return os.environ.get(name, "")

    def input_repl(match: re.Match[str]) -> str:
        return _resolve_input_id(match.group(1))

    out = _ENV_PATTERN.sub(env_repl, value)
    out = _INPUT_PATTERN.sub(input_repl, out)
    return out


def expand_headers(headers: dict[str, Any]) -> dict[str, str]:
    result: dict[str, str] = {}
    for key, val in headers.items():
        if not isinstance(key, str):
            continue
        if isinstance(val, str):
            result[key] = expand_string(val)
        else:
            result[key] = str(val)
    return result


def get_servers(doc: dict[str, Any] | None = None) -> dict[str, Any]:
    data = doc if doc is not None else ensure_mcp_config()
    servers = data.get("servers")
    if not isinstance(servers, dict) or not servers:
        raise ValueError(
            f"{MCP_CONFIG_FILENAME} 缺少非空的 servers。"
            "請執行 uv run peas-mcp-init 或參考 peas-mcp.example.json"
        )
    return servers
