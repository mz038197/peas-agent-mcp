"""Tests for ${env:} expansion and config loading."""

from __future__ import annotations

import json

import pytest

from peas_agent_mcp.mcp_config import (
    configure_mcp,
    expand_headers,
    expand_string,
    get_servers,
    reset_mcp_config_for_tests,
)


@pytest.fixture(autouse=True)
def _reset():
    reset_mcp_config_for_tests()
    yield
    reset_mcp_config_for_tests()


def test_expand_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VCR_API_KEY", "vcr_sk_test")
    assert expand_string("Bearer ${env:VCR_API_KEY}") == "Bearer vcr_sk_test"


def test_expand_headers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VCR_API_KEY", "vcr_sk_x")
    headers = expand_headers({"Authorization": "Bearer ${env:VCR_API_KEY}"})
    assert headers["Authorization"] == "Bearer vcr_sk_x"


def test_get_servers_requires_non_empty() -> None:
    configure_mcp({"servers": {}})
    with pytest.raises(ValueError, match="servers"):
        get_servers()


def test_ensure_loads_file(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    from peas_agent_mcp.mcp_config import MCP_CONFIG_FILENAME, ensure_mcp_config

    monkeypatch.delenv("PEAS_AGENT_NO_AUTO_CONFIG", raising=False)
    doc = {
        "servers": {
            "vans-mcp": {
                "type": "http",
                "url": "https://mcp.vanscoding.com/mcp/",
                "headers": {"Authorization": "Bearer ${env:VCR_API_KEY}"},
            }
        }
    }
    (tmp_path / MCP_CONFIG_FILENAME).write_text(
        json.dumps(doc), encoding="utf-8"
    )
    monkeypatch.setenv("PEAS_AGENT_PROJECT_ROOT", str(tmp_path))
    reset_mcp_config_for_tests()
    loaded = ensure_mcp_config()
    assert "vans-mcp" in loaded["servers"]
