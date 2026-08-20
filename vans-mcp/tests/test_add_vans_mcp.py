"""Workspace MCP Config: add-vans-mcp upserts .vscode/mcp.json."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from add_vans_mcp.cli import add_vans_mcp, main


def _mcp_path(cwd: Path) -> Path:
    return cwd / ".vscode" / "mcp.json"


def test_creates_workspace_mcp_config_with_input_variable(tmp_path: Path) -> None:
    message = add_vans_mcp(tmp_path)
    assert "created" in message
    doc = json.loads(_mcp_path(tmp_path).read_text(encoding="utf-8"))
    assert doc["servers"]["vans-mcp"] == {
        "type": "http",
        "url": "https://mcp.vanscoding.com/mcp/",
        "headers": {"Authorization": "Bearer ${input:vcr_api_key}"},
    }
    assert doc["inputs"] == [
        {
            "type": "promptString",
            "id": "vcr_api_key",
            "description": "Vans Coding API key (vcr_sk_...)",
            "password": True,
        }
    ]
    raw = _mcp_path(tmp_path).read_text(encoding="utf-8")
    assert "Bearer vcr_sk_" not in raw


def test_upserts_vans_mcp_and_keeps_other_servers(tmp_path: Path) -> None:
    path = _mcp_path(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(
            {
                "servers": {
                    "playwright": {"command": "npx", "args": ["-y", "@playwright/mcp"]},
                    "vans-mcp": {
                        "type": "http",
                        "url": "https://example.invalid/mcp/",
                        "headers": {"Authorization": "Bearer ${env:VCR_API_KEY}"},
                    },
                },
                "inputs": [
                    {
                        "type": "promptString",
                        "id": "other_token",
                        "description": "Other",
                        "password": True,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    message = add_vans_mcp(tmp_path)
    assert "updated" in message
    doc = json.loads(path.read_text(encoding="utf-8"))
    assert doc["servers"]["playwright"]["command"] == "npx"
    assert doc["servers"]["vans-mcp"]["headers"]["Authorization"] == (
        "Bearer ${input:vcr_api_key}"
    )
    ids = [item["id"] for item in doc["inputs"]]
    assert ids == ["other_token", "vcr_api_key"]


def test_replaces_existing_vcr_api_key_input(tmp_path: Path) -> None:
    path = _mcp_path(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(
            {
                "servers": {},
                "inputs": [
                    {
                        "type": "promptString",
                        "id": "vcr_api_key",
                        "description": "old",
                        "password": False,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    add_vans_mcp(tmp_path)
    doc = json.loads(path.read_text(encoding="utf-8"))
    assert doc["inputs"] == [
        {
            "type": "promptString",
            "id": "vcr_api_key",
            "description": "Vans Coding API key (vcr_sk_...)",
            "password": True,
        }
    ]


def test_rejects_invalid_json(tmp_path: Path) -> None:
    path = _mcp_path(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        add_vans_mcp(tmp_path)
    assert main(["--cwd", str(tmp_path)]) == 1


def test_cli_writes_under_cwd(tmp_path: Path) -> None:
    assert main(["--cwd", str(tmp_path)]) == 0
    assert _mcp_path(tmp_path).is_file()
