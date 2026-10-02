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


def test_missing_portal_file_uses_default_portal_config(
    tmp_path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from peas_agent_mcp.mcp_config import MCP_CONFIG_FILENAME, ensure_mcp_config

    monkeypatch.delenv("PEAS_AGENT_NO_AUTO_CONFIG", raising=False)
    monkeypatch.setenv("PEAS_AGENT_PROJECT_ROOT", str(tmp_path))
    reset_mcp_config_for_tests()

    loaded = ensure_mcp_config()

    assert loaded == {
        "servers": {
            "vans-mcp": {
                "type": "http",
                "url": "https://mcp.vanscoding.com/mcp/",
                "headers": {"Authorization": "Bearer ${env:VCR_API_KEY}"},
            }
        }
    }
    assert not (tmp_path / MCP_CONFIG_FILENAME).exists()
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""


def test_broken_portal_file_still_errors(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from peas_agent_mcp.mcp_config import MCP_CONFIG_FILENAME, ensure_mcp_config

    (tmp_path / MCP_CONFIG_FILENAME).write_text("{", encoding="utf-8")
    monkeypatch.delenv("PEAS_AGENT_NO_AUTO_CONFIG", raising=False)
    monkeypatch.setenv("PEAS_AGENT_PROJECT_ROOT", str(tmp_path))
    reset_mcp_config_for_tests()

    with pytest.raises(ValueError):
        ensure_mcp_config()


def test_empty_servers_in_portal_file_still_errors(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from peas_agent_mcp.mcp_config import MCP_CONFIG_FILENAME, ensure_mcp_config

    (tmp_path / MCP_CONFIG_FILENAME).write_text(
        json.dumps({"servers": {}}), encoding="utf-8"
    )
    monkeypatch.delenv("PEAS_AGENT_NO_AUTO_CONFIG", raising=False)
    monkeypatch.setenv("PEAS_AGENT_PROJECT_ROOT", str(tmp_path))
    reset_mcp_config_for_tests()

    ensure_mcp_config()
    with pytest.raises(ValueError, match="servers"):
        get_servers()


def test_existing_portal_file_is_not_merged_with_default(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from peas_agent_mcp.mcp_config import MCP_CONFIG_FILENAME, ensure_mcp_config

    (tmp_path / MCP_CONFIG_FILENAME).write_text(
        json.dumps(
            {
                "servers": {
                    "teacher": {
                        "type": "http",
                        "url": "http://127.0.0.1:8080/mcp/",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.delenv("PEAS_AGENT_NO_AUTO_CONFIG", raising=False)
    monkeypatch.setenv("PEAS_AGENT_PROJECT_ROOT", str(tmp_path))
    reset_mcp_config_for_tests()

    loaded = ensure_mcp_config()

    assert loaded["servers"] == {
        "teacher": {"type": "http", "url": "http://127.0.0.1:8080/mcp/"}
    }


def test_parent_portal_file_does_not_count(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from peas_agent_mcp.mcp_config import MCP_CONFIG_FILENAME, ensure_mcp_config

    child = tmp_path / "student"
    child.mkdir()
    (tmp_path / MCP_CONFIG_FILENAME).write_text(
        json.dumps(
            {
                "servers": {
                    "teacher": {
                        "type": "http",
                        "url": "http://127.0.0.1:8080/mcp/",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.delenv("PEAS_AGENT_NO_AUTO_CONFIG", raising=False)
    monkeypatch.setenv("PEAS_AGENT_PROJECT_ROOT", str(child))
    reset_mcp_config_for_tests()

    loaded = ensure_mcp_config()

    assert set(loaded["servers"]) == {"vans-mcp"}
    assert loaded["servers"]["vans-mcp"]["url"] == "https://mcp.vanscoding.com/mcp/"


def test_configure_mcp_beats_portal_file(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from peas_agent_mcp.mcp_config import MCP_CONFIG_FILENAME, ensure_mcp_config

    (tmp_path / MCP_CONFIG_FILENAME).write_text(
        json.dumps(
            {
                "servers": {
                    "teacher": {
                        "type": "http",
                        "url": "http://127.0.0.1:8080/mcp/",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("PEAS_AGENT_NO_AUTO_CONFIG", "1")
    monkeypatch.setenv("PEAS_AGENT_PROJECT_ROOT", str(tmp_path))
    reset_mcp_config_for_tests()
    configure_mcp(
        {
            "servers": {
                "explicit": {
                    "type": "http",
                    "url": "https://example.test/mcp/",
                }
            }
        }
    )

    loaded = ensure_mcp_config()

    assert set(loaded["servers"]) == {"explicit"}


def test_no_auto_config_beats_portal_file(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from peas_agent_mcp.mcp_config import MCP_CONFIG_FILENAME, ensure_mcp_config

    (tmp_path / MCP_CONFIG_FILENAME).write_text(
        json.dumps(
            {
                "servers": {
                    "teacher": {
                        "type": "http",
                        "url": "http://127.0.0.1:8080/mcp/",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("PEAS_AGENT_NO_AUTO_CONFIG", "1")
    monkeypatch.setenv("PEAS_AGENT_PROJECT_ROOT", str(tmp_path))
    reset_mcp_config_for_tests()

    loaded = ensure_mcp_config()

    assert set(loaded["servers"]) == {"vans-mcp"}
    assert "teacher" not in loaded["servers"]


def test_portal_file_created_later_stays_unseen(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from peas_agent_mcp.mcp_config import MCP_CONFIG_FILENAME, ensure_mcp_config

    monkeypatch.delenv("PEAS_AGENT_NO_AUTO_CONFIG", raising=False)
    monkeypatch.setenv("PEAS_AGENT_PROJECT_ROOT", str(tmp_path))
    reset_mcp_config_for_tests()
    ensure_mcp_config()
    (tmp_path / MCP_CONFIG_FILENAME).write_text(
        json.dumps(
            {
                "servers": {
                    "teacher": {
                        "type": "http",
                        "url": "http://127.0.0.1:8080/mcp/",
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    loaded = ensure_mcp_config()

    assert set(loaded["servers"]) == {"vans-mcp"}


def test_missing_api_key_on_default_portal_config(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from peas_agent_mcp.client import servers_to_connections
    from peas_agent_mcp.mcp_config import ensure_mcp_config

    monkeypatch.delenv("PEAS_AGENT_NO_AUTO_CONFIG", raising=False)
    monkeypatch.delenv("VCR_API_KEY", raising=False)
    monkeypatch.setenv("PEAS_AGENT_PROJECT_ROOT", str(tmp_path))
    reset_mcp_config_for_tests()
    doc = ensure_mcp_config()

    with pytest.raises(ValueError, match="VCR_API_KEY") as exc_info:
        servers_to_connections(doc["servers"])

    assert "peas-mcp-init" not in str(exc_info.value)
    monkeypatch.setenv("VCR_API_KEY", "vcr_sk_later")
    connections = servers_to_connections(doc["servers"])
    assert (
        connections["vans-mcp"]["headers"]["Authorization"] == "Bearer vcr_sk_later"
    )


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
