"""PEAS Agent MCP Portal client — LangChain tools from Vans MCP Gateway."""

from peas_agent_mcp.client import (
    ensure_trailing_slash,
    fetch_tools_async,
    map_transport,
    servers_to_connections,
)
from peas_agent_mcp.config import PROJECT_ROOT_MARKERS, discover_project_root, resolve_project_root
from peas_agent_mcp.given import LoadedTools, load_tools_from_connections
from peas_agent_mcp.init_cli import main as peas_mcp_init_main
from peas_agent_mcp.mcp_config import (
    DEFAULT_MCP_CONFIG,
    MCP_CONFIG_FILENAME,
    configure_mcp,
    default_mcp_config,
    ensure_mcp_config,
    expand_headers,
    expand_string,
    get_servers,
    reset_mcp_config_for_tests,
)
from peas_agent_mcp.registry import KNOWN_MCP_TOOL_NAMES, get_vans_mcp_tools

__all__ = [
    "DEFAULT_MCP_CONFIG",
    "KNOWN_MCP_TOOL_NAMES",
    "LoadedTools",
    "MCP_CONFIG_FILENAME",
    "PROJECT_ROOT_MARKERS",
    "configure_mcp",
    "default_mcp_config",
    "discover_project_root",
    "ensure_mcp_config",
    "ensure_trailing_slash",
    "expand_headers",
    "expand_string",
    "fetch_tools_async",
    "get_servers",
    "get_vans_mcp_tools",
    "load_tools_from_connections",
    "map_transport",
    "peas_mcp_init_main",
    "reset_mcp_config_for_tests",
    "resolve_project_root",
    "servers_to_connections",
]
