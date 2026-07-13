"""Map peas-mcp.json servers → langchain-mcp-adapters connections."""

from __future__ import annotations

from typing import Any

from peas_agent_mcp.mcp_config import expand_headers


def ensure_trailing_slash(url: str) -> str:
    text = (url or "").strip()
    if not text:
        raise ValueError("MCP server url 不可為空")
    return text if text.endswith("/") else f"{text}/"


def map_transport(server_type: str | None) -> str:
    kind = (server_type or "http").strip().lower()
    if kind in ("http", "streamable_http", "streamable-http"):
        return "streamable_http"
    if kind == "stdio":
        raise ValueError(
            "第一版不支援 type=stdio；請使用 type=http 連到 mcp.vanscoding.com"
        )
    raise ValueError(f"不支援的 MCP server type: {server_type!r}（請用 http）")


def servers_to_connections(servers: dict[str, Any]) -> dict[str, dict[str, Any]]:
    connections: dict[str, dict[str, Any]] = {}
    for name, cfg in servers.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("servers 的鍵必須是非空字串")
        if not isinstance(cfg, dict):
            raise ValueError(f"servers[{name!r}] 必須是物件")

        url = ensure_trailing_slash(str(cfg.get("url") or ""))
        raw_headers = cfg.get("headers") if isinstance(cfg.get("headers"), dict) else {}
        headers = expand_headers(raw_headers)
        auth = (headers.get("Authorization") or "").strip()
        token = ""
        lower = auth.lower()
        if lower.startswith("bearer"):
            rest = auth[6:].strip()  # after "bearer"
            token = rest
        elif auth:
            token = auth
        if not token or token.startswith("${"):
            raise ValueError(
                f"servers[{name!r}] 的 Authorization 展開後缺少 API key。"
                "請設定環境變數 VCR_API_KEY（vcr_sk_... from Portal）。"
            )

        connections[name] = {
            "transport": map_transport(
                str(cfg.get("type")) if cfg.get("type") is not None else "http"
            ),
            "url": url,
            "headers": headers,
        }
    return connections


async def fetch_tools_async(connections: dict[str, dict[str, Any]]) -> list[Any]:
    from langchain_mcp_adapters.client import MultiServerMCPClient

    client = MultiServerMCPClient(connections)
    return await client.get_tools()
