"""Tests for get_vans_mcp_tools include filtering."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from peas_agent_mcp.mcp_config import configure_mcp, reset_mcp_config_for_tests
from peas_agent_mcp import registry


@pytest.fixture(autouse=True)
def _reset(monkeypatch: pytest.MonkeyPatch):
    reset_mcp_config_for_tests()
    monkeypatch.setenv("PEAS_AGENT_NO_AUTO_CONFIG", "1")
    monkeypatch.setenv("VCR_API_KEY", "vcr_sk_test")
    yield
    reset_mcp_config_for_tests()


def test_include_filters(monkeypatch: pytest.MonkeyPatch) -> None:
    configure_mcp(
        {
            "servers": {
                "vans-mcp": {
                    "type": "http",
                    "url": "https://mcp.vanscoding.com/mcp/",
                    "headers": {"Authorization": "Bearer ${env:VCR_API_KEY}"},
                }
            }
        }
    )

    async def fake_fetch(connections: dict[str, Any]) -> list[Any]:
        assert "vans-mcp" in connections
        return [
            SimpleNamespace(name="notion_search_pages"),
            SimpleNamespace(name="notion_read_page"),
            SimpleNamespace(name="gmail_send_email"),
        ]

    monkeypatch.setattr(registry, "fetch_tools_async", fake_fetch)

    tools = registry.get_vans_mcp_tools(
        include=["notion_search_pages", "notion_read_page"]
    )
    assert [t.name for t in tools] == ["notion_search_pages", "notion_read_page"]


def test_include_missing_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    configure_mcp(
        {
            "servers": {
                "vans-mcp": {
                    "type": "http",
                    "url": "https://mcp.vanscoding.com/mcp/",
                    "headers": {"Authorization": "Bearer ${env:VCR_API_KEY}"},
                }
            }
        }
    )

    async def fake_fetch(connections: dict[str, Any]) -> list[Any]:
        return [SimpleNamespace(name="notion_search_pages")]

    monkeypatch.setattr(registry, "fetch_tools_async", fake_fetch)

    with pytest.raises(ValueError, match="未回傳"):
        registry.get_vans_mcp_tools(include=["notion_read_page"])


@pytest.mark.parametrize(
    "removed",
    [
        "gmail_search_messages",
        "gmail_summarize_thread",
        "gmail_create_draft",
        "gmail_trash_message",
        "gmail_list_labels",
        "gmail_modify_labels",
        "gmail_delete_label",
        "gmail_mark_read",
        "gmail_mark_unread",
    ],
)
def test_include_refuses_removed_gmail_tool(
    monkeypatch: pytest.MonkeyPatch, removed: str
) -> None:
    async def fake_fetch(connections: dict[str, Any]) -> list[Any]:
        raise AssertionError("must refuse before contacting the server")

    monkeypatch.setattr(registry, "fetch_tools_async", fake_fetch)

    with pytest.raises(ValueError, match=removed):
        registry.get_vans_mcp_tools(include=[removed])


def test_include_accepts_gmail_send_email(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_fetch(connections: dict[str, Any]) -> list[Any]:
        return [SimpleNamespace(name="gmail_send_email")]

    monkeypatch.setattr(registry, "fetch_tools_async", fake_fetch)

    tools = registry.get_vans_mcp_tools(include=["gmail_send_email"])
    assert [t.name for t in tools] == ["gmail_send_email"]
