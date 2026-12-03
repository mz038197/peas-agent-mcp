"""Public registry: get_vans_mcp_tools()."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from typing import Any

from peas_agent_mcp.client import fetch_tools_async, servers_to_connections
from peas_agent_mcp.mcp_config import ensure_mcp_config, get_servers

# Known tools on mcp.vanscoding.com (for include= validation / docs).
KNOWN_MCP_TOOL_NAMES: tuple[str, ...] = (
    "notion_search_pages",
    "notion_read_page",
    "google_get_connect_url",
    "calendar_list_events",
    "calendar_find_free_time",
    "calendar_create_event",
    "gmail_send_email",
)

# Gmail tools that mcp.vanscoding.com removed. include= refuses them locally.
REMOVED_GMAIL_TOOL_NAMES: frozenset[str] = frozenset(
    {
        "gmail_search_messages",
        "gmail_summarize_thread",
        "gmail_create_draft",
        "gmail_trash_message",
        "gmail_list_labels",
        "gmail_modify_labels",
        "gmail_delete_label",
        "gmail_mark_read",
        "gmail_mark_unread",
    }
)


def _run_sync(coro: Any) -> Any:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    raise RuntimeError(
        "get_vans_mcp_tools() 目前為同步 API，請在沒有 running event loop 的環境呼叫"
        "（例如一般 script / Streamlit sync 路徑）。"
    )


def get_vans_mcp_tools(
    *,
    include: Sequence[str] | None = None,
    server: str | None = None,
) -> list[Any]:
    """Load LangChain tools from the Portal 設定 (default: all tools).

    When `peas-mcp.json` is absent, the in-memory 預設 Portal 設定 is used.

    Args:
        include: If set, only return tools whose .name is in this list.
        server: If set, only connect to this key under servers.
    """
    if include is not None:
        removed = [name for name in include if name in REMOVED_GMAIL_TOOL_NAMES]
        if removed:
            raise ValueError(
                "mcp.vanscoding.com 已移除這些工具："
                + ", ".join(removed)
                + "。Gmail 只剩 gmail_send_email。"
            )

    doc = ensure_mcp_config()
    servers = get_servers(doc)
    if server is not None:
        if server not in servers:
            raise ValueError(
                f"找不到 servers[{server!r}]。可用：{sorted(servers)}"
            )
        servers = {server: servers[server]}

    if include is not None:
        if len(include) == 0:
            return []
        include_set = set(include)
    else:
        include_set = None

    connections = servers_to_connections(servers)
    tools = _run_sync(fetch_tools_async(connections))

    if include_set is not None:
        tools = [t for t in tools if getattr(t, "name", None) in include_set]
        found = {getattr(t, "name", None) for t in tools}
        missing = [name for name in include if name not in found]
        if missing:
            raise ValueError(
                "MCP server 未回傳這些工具："
                + ", ".join(missing)
                + "。請確認 mcp.vanscoding.com 已部署且 key 有效。"
            )
    return list(tools)
