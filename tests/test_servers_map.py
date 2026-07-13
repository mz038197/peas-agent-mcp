"""Tests for servers → connection mapping."""

from __future__ import annotations

import pytest

from peas_agent_mcp.client import (
    ensure_trailing_slash,
    map_transport,
    servers_to_connections,
)
from peas_agent_mcp.mcp_config import reset_mcp_config_for_tests


@pytest.fixture(autouse=True)
def _reset():
    reset_mcp_config_for_tests()
    yield
    reset_mcp_config_for_tests()


def test_trailing_slash() -> None:
    assert ensure_trailing_slash("https://mcp.vanscoding.com/mcp") == (
        "https://mcp.vanscoding.com/mcp/"
    )
    assert ensure_trailing_slash("https://mcp.vanscoding.com/mcp/") == (
        "https://mcp.vanscoding.com/mcp/"
    )


def test_map_transport_http() -> None:
    assert map_transport("http") == "streamable_http"
    assert map_transport("streamable_http") == "streamable_http"


def test_map_transport_stdio_rejected() -> None:
    with pytest.raises(ValueError, match="stdio"):
        map_transport("stdio")


def test_servers_to_connections(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VCR_API_KEY", "vcr_sk_abc")
    connections = servers_to_connections(
        {
            "vans-mcp": {
                "type": "http",
                "url": "https://mcp.vanscoding.com/mcp",
                "headers": {"Authorization": "Bearer ${env:VCR_API_KEY}"},
            }
        }
    )
    assert connections["vans-mcp"]["transport"] == "streamable_http"
    assert connections["vans-mcp"]["url"] == "https://mcp.vanscoding.com/mcp/"
    assert connections["vans-mcp"]["headers"]["Authorization"] == "Bearer vcr_sk_abc"


def test_missing_key_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VCR_API_KEY", raising=False)
    with pytest.raises(ValueError, match="VCR_API_KEY"):
        servers_to_connections(
            {
                "vans-mcp": {
                    "type": "http",
                    "url": "https://mcp.vanscoding.com/mcp/",
                    "headers": {"Authorization": "Bearer ${env:VCR_API_KEY}"},
                }
            }
        )
