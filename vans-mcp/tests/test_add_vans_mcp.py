"""Workspace MCP Config: add-vans-mcp upserts the project root .mcp.json."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from add_vans_mcp.cli import main

ALL_TOOLS_SERVER = {
    "type": "http",
    "url": "https://mcp.vanscoding.com/mcp-oauth",
    "tools": ["*"],
}
OLD_SERVER = {
    "type": "http",
    "url": "https://mcp.vanscoding.com/mcp/",
    "headers": {"Authorization": "Bearer ${input:vcr_api_key}"},
}
OLD_INPUT = {
    "type": "promptString",
    "id": "vcr_api_key",
    "description": "Vans Coding API key (vcr_sk_...)",
    "password": True,
}
OTHER_INPUT = {"type": "promptString", "id": "other_token", "description": "Other"}
PLAYWRIGHT = {"command": "npx", "args": ["-y", "@playwright/mcp"]}
MY_TOOLS = {
    "command": "uv",
    "args": ["run", "--no-sync", "python", "-m", "shell.my_tools_stdio"],
}


def _run(cwd: Path, *args: str) -> int:
    return main(["--cwd", str(cwd), *args])


def _write(path: Path, doc: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc), encoding="utf-8")


def _read(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def config(tmp_path: Path) -> Path:
    return tmp_path / ".mcp.json"


@pytest.fixture
def old_config(tmp_path: Path) -> Path:
    return tmp_path / ".vscode" / "mcp.json"


def test_creates_config_with_all_tools_and_no_key(
    tmp_path: Path, config: Path, old_config: Path
) -> None:
    assert _run(tmp_path) == 0
    assert _read(config) == {"mcpServers": {"vans-mcp": ALL_TOOLS_SERVER}}
    assert not old_config.exists()


def test_tools_option_installs_only_the_named_tools(
    tmp_path: Path, config: Path
) -> None:
    assert _run(tmp_path, "--tools", "generate_image") == 0
    assert _read(config)["mcpServers"]["vans-mcp"]["tools"] == ["generate_image"]


def test_second_run_replaces_the_tool_list(tmp_path: Path, config: Path) -> None:
    _run(tmp_path, "--tools", "generate_image")
    _run(tmp_path, "--tools", "generate_image", "web_search", "web_search")
    assert _read(config)["mcpServers"]["vans-mcp"]["tools"] == [
        "generate_image",
        "web_search",
    ]
    _run(tmp_path)
    assert _read(config)["mcpServers"]["vans-mcp"] == ALL_TOOLS_SERVER


def test_unknown_tool_is_refused_and_nothing_is_written(
    tmp_path: Path, config: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(tmp_path, "--tools", "generate_image", "generate_imag") == 1
    out = capsys.readouterr().out
    assert "沒有這個工具：generate_imag\n" in out
    assert "web_search" in out
    assert not config.exists()


def test_keeps_other_servers_and_settings(tmp_path: Path, config: Path) -> None:
    _write(
        config,
        {"mcpServers": {"my-tools": MY_TOOLS, "vans-mcp": OLD_SERVER}, "other": 1},
    )
    assert _run(tmp_path) == 0
    assert _read(config) == {
        "mcpServers": {"my-tools": MY_TOOLS, "vans-mcp": ALL_TOOLS_SERVER},
        "other": 1,
    }


def test_removes_the_old_entry_and_its_key_question(
    tmp_path: Path, config: Path, old_config: Path
) -> None:
    _write(
        old_config,
        {
            "servers": {"playwright": PLAYWRIGHT, "vans-mcp": OLD_SERVER},
            "inputs": [OTHER_INPUT, OLD_INPUT],
        },
    )
    assert _run(tmp_path) == 0
    assert _read(old_config) == {
        "servers": {"playwright": PLAYWRIGHT},
        "inputs": [OTHER_INPUT],
    }
    assert _read(config)["mcpServers"]["vans-mcp"] == ALL_TOOLS_SERVER


def test_keeps_the_key_question_that_another_server_uses(
    tmp_path: Path, old_config: Path
) -> None:
    other = {**OLD_SERVER, "url": "https://example.invalid/mcp/"}
    _write(
        old_config,
        {"servers": {"other": other, "vans-mcp": OLD_SERVER}, "inputs": [OLD_INPUT]},
    )
    assert _run(tmp_path) == 0
    assert _read(old_config) == {"servers": {"other": other}, "inputs": [OLD_INPUT]}


def test_old_config_without_vans_mcp_is_not_touched(
    tmp_path: Path, old_config: Path
) -> None:
    text = '{\n  // my comment\n  "servers": {}\n}\n'
    old_config.parent.mkdir()
    old_config.write_text(text, encoding="utf-8")
    assert _run(tmp_path) == 0
    assert old_config.read_text(encoding="utf-8") == text


def test_same_command_twice_gives_the_same_files(
    tmp_path: Path, config: Path, old_config: Path
) -> None:
    _write(old_config, {"servers": {"vans-mcp": OLD_SERVER}, "inputs": [OLD_INPUT]})
    _run(tmp_path, "--tools", "generate_image")
    first = (config.read_bytes(), old_config.read_bytes())
    assert _run(tmp_path, "--tools", "generate_image") == 0
    assert (config.read_bytes(), old_config.read_bytes()) == first


@pytest.mark.parametrize("text", ["{not json", "[]", '{"mcpServers": []}'])
def test_unreadable_config_is_refused_and_kept(
    tmp_path: Path, config: Path, capsys: pytest.CaptureFixture[str], text: str
) -> None:
    config.write_text(text, encoding="utf-8")
    assert _run(tmp_path) == 1
    assert ".mcp.json" in capsys.readouterr().out
    assert config.read_text(encoding="utf-8") == text


def test_unreadable_old_config_with_vans_mcp_stops_before_any_write(
    tmp_path: Path,
    config: Path,
    old_config: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    old_config.parent.mkdir()
    old_config.write_text('{"servers": {"vans-mcp": {} /* c */}}', encoding="utf-8")
    assert _run(tmp_path) == 1
    assert ".vscode/mcp.json" in capsys.readouterr().out
    assert not config.exists()


def test_reads_a_config_with_a_byte_order_mark(tmp_path: Path, config: Path) -> None:
    config.write_text(
        json.dumps({"mcpServers": {"my-tools": MY_TOOLS}}), encoding="utf-8-sig"
    )
    assert _run(tmp_path) == 0
    assert _read(config)["mcpServers"]["my-tools"] == MY_TOOLS
