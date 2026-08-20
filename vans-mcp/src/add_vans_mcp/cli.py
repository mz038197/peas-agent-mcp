"""Upsert vans-mcp into the workspace .vscode/mcp.json."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

MCP_RELATIVE = Path(".vscode") / "mcp.json"
SERVER_NAME = "vans-mcp"
INPUT_ID = "vcr_api_key"

VANS_MCP_SERVER: dict[str, Any] = {
    "type": "http",
    "url": "https://mcp.vanscoding.com/mcp/",
    "headers": {"Authorization": f"Bearer ${{input:{INPUT_ID}}}"},
}

VCR_API_KEY_INPUT: dict[str, Any] = {
    "type": "promptString",
    "id": INPUT_ID,
    "description": "Vans Coding API key (vcr_sk_...)",
    "password": True,
}


def add_vans_mcp(cwd: Path) -> str:
    path = cwd / MCP_RELATIVE
    existed = path.is_file()
    doc: dict[str, Any] = {"servers": {}, "inputs": []}
    if existed:
        raw = path.read_text(encoding="utf-8").strip()
        if raw:
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                raise ValueError(f"{MCP_RELATIVE.as_posix()} 必須是 JSON 物件")
            doc = parsed

    servers = doc.get("servers")
    if not isinstance(servers, dict):
        servers = {}
        doc["servers"] = servers
    servers[SERVER_NAME] = dict(VANS_MCP_SERVER)

    inputs = doc.get("inputs")
    if not isinstance(inputs, list):
        inputs = []
        doc["inputs"] = inputs
    replaced = False
    for i, item in enumerate(inputs):
        if isinstance(item, dict) and item.get("id") == INPUT_ID:
            inputs[i] = dict(VCR_API_KEY_INPUT)
            replaced = True
            break
    if not replaced:
        inputs.append(dict(VCR_API_KEY_INPUT))

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(doc, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return f"{'updated' if existed else 'created'} {MCP_RELATIVE.as_posix()}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Upsert vans-mcp into workspace .vscode/mcp.json",
    )
    parser.add_argument(
        "--cwd",
        default="",
        help="Project root (default: current directory)",
    )
    args = parser.parse_args(argv)
    cwd = Path(args.cwd).resolve() if args.cwd else Path.cwd()
    try:
        print(add_vans_mcp(cwd))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"add-vans-mcp 失敗：{exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
