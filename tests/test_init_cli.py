"""Tests for peas-mcp-init."""

from __future__ import annotations

import json
from pathlib import Path

from peas_agent_mcp.init_cli import run_init
from peas_agent_mcp.mcp_config import MCP_CONFIG_FILENAME


def test_init_creates_file(tmp_path: Path) -> None:
    messages = run_init(cwd=tmp_path, merge=False)
    assert any("created" in m for m in messages)
    path = tmp_path / MCP_CONFIG_FILENAME
    doc = json.loads(path.read_text(encoding="utf-8"))
    assert doc["servers"]["vans-mcp"]["headers"]["Authorization"] == (
        "Bearer ${env:VCR_API_KEY}"
    )


def test_init_skips_existing(tmp_path: Path) -> None:
    path = tmp_path / MCP_CONFIG_FILENAME
    path.write_text('{"servers": {}}', encoding="utf-8")
    messages = run_init(cwd=tmp_path, merge=False)
    assert any("skipped" in m for m in messages)
