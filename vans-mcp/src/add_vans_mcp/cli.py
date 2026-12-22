"""Upsert vans-mcp into the .mcp.json in the project root."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

CONFIG_RELATIVE = Path(".mcp.json")
SERVER_NAME = "vans-mcp"
# No slash at the end: VS Code compares this text with the OAuth resource of the server.
SERVER_URL = "https://mcp.vanscoding.com/mcp-oauth"

# The first form of this command wrote the server and a question for the key here.
OLD_CONFIG_RELATIVE = Path(".vscode") / "mcp.json"
OLD_INPUT_ID = "vcr_api_key"

# VS Code shows no error for a wrong tool name, so this command checks the names.
# This list is a copy of the tools in vans-mcp-server. Add each new tool here too.
TOOL_NAMES = (
    "generate_image",
    "web_search",
    "web_fetch",
    "notion_search_pages",
    "notion_read_page",
    "google_get_connect_url",
    "calendar_list_events",
    "calendar_find_free_time",
    "calendar_create_event",
    "calendar_update_event",
    "calendar_delete_event",
    "gmail_send_email",
    "tasks_list_tasklists",
    "tasks_list_tasks",
    "tasks_create_task",
    "tasks_update_task",
    "tasks_delete_task",
    "discord_get_connect_url",
    "discord_list_channels",
    "discord_read_messages",
    "discord_send_message",
    "local_status",
    "list_files",
    "read_file",
    "write_file",
    "bash",
    "list_my_tools",
    "use_my_tool",
)


def add_vans_mcp(cwd: Path, tools: Sequence[str] = ()) -> str:
    """Write the config. No ``tools`` means all tools."""
    unknown = [name for name in tools if name not in TOOL_NAMES]
    if unknown:
        raise ValueError(
            f"沒有這個工具：{', '.join(unknown)}\n可以用的工具：{', '.join(TOOL_NAMES)}"
        )

    path = cwd / CONFIG_RELATIVE
    existed = path.is_file()
    doc = _read_object(path, CONFIG_RELATIVE) if existed else {}
    servers = doc.setdefault("mcpServers", {})
    if not isinstance(servers, dict):
        raise ValueError(f"{CONFIG_RELATIVE.as_posix()} 的 mcpServers 必須是 JSON 物件")
    servers[SERVER_NAME] = {
        "type": "http",
        "url": SERVER_URL,
        "tools": list(dict.fromkeys(tools)) or ["*"],
    }

    # Read both files before the first write, so an error leaves both as they were.
    old_doc = _old_config_without_vans_mcp(cwd)
    _write(path, doc)
    message = f"{'updated' if existed else 'created'} {CONFIG_RELATIVE.as_posix()}"
    if old_doc is not None:
        _write(cwd / OLD_CONFIG_RELATIVE, old_doc)
        message += f"\nremoved old {SERVER_NAME} from {OLD_CONFIG_RELATIVE.as_posix()}"
    return message


def _old_config_without_vans_mcp(cwd: Path) -> dict[str, Any] | None:
    """The old config after the removal, or None if it has no vans-mcp."""
    path = cwd / OLD_CONFIG_RELATIVE
    # VS Code allows comments in this file. Parse it only if there is something to remove.
    if not path.is_file() or f'"{SERVER_NAME}"' not in path.read_text("utf-8-sig"):
        return None
    doc = _read_object(path, OLD_CONFIG_RELATIVE)
    servers = doc.get("servers")
    if not isinstance(servers, dict) or SERVER_NAME not in servers:
        return None
    del servers[SERVER_NAME]

    inputs = doc.get("inputs")
    if isinstance(inputs, list) and f"${{input:{OLD_INPUT_ID}}}" not in json.dumps(doc):
        doc["inputs"] = [
            item
            for item in inputs
            if not (isinstance(item, dict) and item.get("id") == OLD_INPUT_ID)
        ]
    return doc


def _read_object(path: Path, name: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8-sig").strip()
    if not raw:
        return {}
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"{name.as_posix()} 不是正確的 JSON（不能有註解），請修正後再跑一次：{exc}"
        ) from exc
    if not isinstance(doc, dict):
        raise ValueError(f"{name.as_posix()} 必須是 JSON 物件")
    return doc


def _write(path: Path, doc: dict[str, Any]) -> None:
    path.write_text(
        json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Upsert vans-mcp into the .mcp.json in the project root",
    )
    parser.add_argument(
        "--cwd",
        default="",
        help="Project root (default: current directory)",
    )
    parser.add_argument(
        "--tools",
        nargs="+",
        default=[],
        metavar="NAME",
        help="Install only these tools, for example: --tools generate_image "
        "(default: all tools)",
    )
    args = parser.parse_args(argv)
    cwd = Path(args.cwd).resolve() if args.cwd else Path.cwd()
    try:
        print(add_vans_mcp(cwd, args.tools))
    except (OSError, ValueError) as exc:
        print(f"add-vans-mcp 失敗：{exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
