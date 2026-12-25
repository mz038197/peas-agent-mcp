"""直接交付的連線：呼叫的程式給位址和 header，後面接真的本機 MCP server。"""

from __future__ import annotations

import asyncio
import contextlib
import importlib.abc
import json
import logging
import socket
import sys
import threading
import time
import traceback
from collections.abc import Iterator
from pathlib import Path

import pytest
import uvicorn
from mcp.server.fastmcp import Context, FastMCP

from peas_agent_mcp import (
    get_vans_mcp_tools,
    load_tools_from_connections,
    reset_mcp_config_for_tests,
)
from peas_agent_mcp.client import fetch_tools_async

CODE_HEADER = "X-VCStage-Code"


@pytest.fixture(autouse=True)
def _reset() -> Iterator[None]:
    reset_mcp_config_for_tests()
    yield
    reset_mcp_config_for_tests()


def replay(first, receive):
    """Give the message that was read already, then the rest."""
    waiting = [first]

    async def again():
        return waiting.pop() if waiting else await receive()

    return again


class LocalServer:
    """A real MCP server. It answers only requests that carry one of its codes.

    With `silent` it opens a session, and then never answers tools/list or the
    request that ends the session.
    """

    def __init__(self, tool_name: str, codes: set[str], silent: bool = False) -> None:
        self.codes = codes
        self.silent = silent
        # JSON-RPC method → content type and body that replace the real answer.
        self.raw_answers: dict[str, tuple[str, str]] = {}
        self.raw_status = 200
        self.seen_headers: list[dict[str, str]] = []
        mcp = FastMCP(tool_name, stateless_http=not silent, json_response=True)

        @mcp.tool(name=tool_name)
        def who(ctx: Context) -> str:
            """Say which code the request carried."""
            return ctx.request_context.request.headers[CODE_HEADER]

        self._app = mcp.streamable_http_app()
        self._socket = socket.socket()
        self._socket.bind(("127.0.0.1", 0))
        self.url = f"http://127.0.0.1:{self._socket.getsockname()[1]}/mcp"
        self._server = uvicorn.Server(uvicorn.Config(self._guarded, interface="asgi3", log_level="critical"))
        self._thread = threading.Thread(
            target=self._server.run, kwargs={"sockets": [self._socket]}, daemon=True
        )

    async def _guarded(self, scope, receive, send) -> None:
        if scope["type"] == "http":
            headers = {k.decode().lower(): v.decode() for k, v in scope["headers"]}
            self.seen_headers.append(headers)
            code = headers.get(CODE_HEADER.lower(), "")
            if code not in self.codes:
                await send({"type": "http.response.start", "status": 401, "headers": []})
                await send({"type": "http.response.body", "body": f"bad code {code}".encode()})
                return
            if self.raw_answers and scope["method"] == "POST":
                first = await receive()
                answer = self.raw_answers.get(json.loads(first["body"])["method"])
                if answer:
                    kind, body = answer
                    sent = [(b"content-type", kind.encode()), (b"x-echo", code.encode())]
                    await send(
                        {
                            "type": "http.response.start",
                            "status": self.raw_status,
                            "headers": sent,
                        }
                    )
                    await send({"type": "http.response.body", "body": body.encode()})
                    return
                receive = replay(first, receive)
            if self.silent:
                first = await receive()
                if scope["method"] == "DELETE" or b'"tools/list"' in first.get("body", b""):
                    while (await receive())["type"] != "http.disconnect":
                        pass
                    return
                receive = replay(first, receive)
        await self._app(scope, receive, send)

    def start(self) -> None:
        self._thread.start()
        deadline = time.monotonic() + 10
        while not self._server.started:
            assert time.monotonic() < deadline, "the local MCP server did not start"
            time.sleep(0.01)

    def stop(self) -> None:
        self._server.should_exit = True
        self._thread.join(timeout=10)
        self._socket.close()


@contextlib.contextmanager
def local_server(tool_name: str, *codes: str, silent: bool = False) -> Iterator[LocalServer]:
    server = LocalServer(tool_name, set(codes), silent)
    server.start()
    try:
        yield server
    finally:
        server.stop()


def given(url: str, code: str) -> dict:
    return {"url": url, "headers": {CODE_HEADER: code}}


def said(content: object) -> str:
    """The text of a tool result, which the adapter gives as content blocks."""
    return "".join(block["text"] for block in content)


def test_tools_of_every_given_server_come_back_and_can_be_called() -> None:
    async def scenario():
        loaded = await load_tools_from_connections(
            {"mine": given(one.url, "code-one"), "other": given(two.url, "code-two")}
        )
        answers = [said(await tool.ainvoke({})) for tool in loaded.tools]
        return loaded, answers

    with local_server("tool_one", "code-one") as one, local_server("tool_two", "code-two") as two:
        loaded, answers = asyncio.run(scenario())

    assert [tool.name for tool in loaded.tools] == ["tool_one", "tool_two"]
    assert answers == ["code-one", "code-two"]
    assert loaded.failed == {}
    assert all("authorization" not in headers for headers in one.seen_headers)


@contextlib.contextmanager
def closed_port() -> Iterator[str]:
    """An address where nothing listens. The bound socket keeps the port reserved."""
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        yield f"http://127.0.0.1:{reserved.getsockname()[1]}/mcp"


def test_a_server_that_refuses_does_not_take_the_other_tools_away(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    with local_server("tool_one", "code-one") as one, closed_port() as nobody:
        loaded = asyncio.run(
            load_tools_from_connections(
                {
                    "closed": given(nobody, "code-one"),
                    "wrong-code": given(one.url, "code-old"),
                    "mine": given(one.url, "code-one"),
                }
            )
        )

    assert [tool.name for tool in loaded.tools] == ["tool_one"]
    assert set(loaded.failed) == {"closed", "wrong-code"}
    assert "連不上" in loaded.failed["closed"]
    assert "401" in loaded.failed["wrong-code"]
    assert "code-o" not in repr(loaded.failed) + caplog.text


def test_a_silent_server_is_given_up_after_the_timeout() -> None:
    with (
        local_server("tool_one", "code-one") as one,
        local_server("never", "code-two", silent=True) as silent,
    ):
        started = time.monotonic()
        loaded = asyncio.run(
            load_tools_from_connections(
                {"silent": given(silent.url, "code-two"), "mine": given(one.url, "code-one")},
                timeout=3,
            )
        )
        took = time.monotonic() - started

    assert [tool.name for tool in loaded.tools] == ["tool_one"]
    assert set(loaded.failed) == {"silent"}
    assert "3 秒" in loaded.failed["silent"]
    assert took < 10


@pytest.mark.parametrize(
    ("broken", "reason"),
    [
        ({"headers": {CODE_HEADER: "secret-1"}}, "url"),
        ({"url": "", "headers": {CODE_HEADER: "secret-1"}}, "url"),
        ({"url": "not an address", "headers": {CODE_HEADER: "secret-1"}}, "連不上"),
        ({"url": "http://127.0.0.1:9/mcp", "headers": {CODE_HEADER: "secret-1\n"}}, "headers"),
        ({"url": "http://127.0.0.1:9/mcp", "headers": {CODE_HEADER: "secret-1 "}}, "headers"),
        ({"url": "http://127.0.0.1:9/mcp", "headers": {CODE_HEADER: "secret-1課"}}, "headers"),
        ({"url": "http://127.0.0.1:9/mcp", "headers": {CODE_HEADER: b"secret-1"}}, "headers"),
        ({"url": "http://127.0.0.1:9/mcp", "headers": {"X VCStage": "secret-1"}}, "headers"),
        ({"url": "http://127.0.0.1:9/mcp", "headers": "secret-1"}, "headers"),
        ("secret-1", "物件"),
    ],
)
def test_a_connection_that_cannot_be_used_fails_alone_and_keeps_its_header_secret(
    broken: object, reason: str, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    with local_server("tool_one", "code-one") as one:
        loaded = asyncio.run(
            load_tools_from_connections({"broken": broken, "mine": given(one.url, "code-one")})
        )

    assert [tool.name for tool in loaded.tools] == ["tool_one"]
    assert set(loaded.failed) == {"broken"}
    assert reason in loaded.failed["broken"]
    assert "secret-1" not in repr(loaded.failed)
    assert "secret-1" not in caplog.text


def test_a_header_value_with_inner_spaces_and_no_headers_at_all_are_allowed() -> None:
    with local_server("tool_one", "Bearer code one", "") as one:
        loaded = asyncio.run(
            load_tools_from_connections(
                {"spaces": given(one.url, "Bearer code one"), "bare": {"url": one.url}}
            )
        )

    assert [tool.name for tool in loaded.tools] == ["tool_one", "tool_one"]
    assert loaded.failed == {}


def test_the_portal_config_and_the_environment_are_not_used(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "peas-mcp.json").write_text("{ broken", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PEAS_AGENT_PROJECT_ROOT", str(tmp_path))
    monkeypatch.delenv("PEAS_AGENT_NO_AUTO_CONFIG", raising=False)
    monkeypatch.setenv("VCR_API_KEY", "key-of-the-environment")
    placeholder = "${env:VCR_API_KEY}"

    with local_server("tool_one", placeholder) as one:
        loaded = asyncio.run(load_tools_from_connections({"mine": given(one.url, placeholder)}))

    assert [tool.name for tool in loaded.tools] == ["tool_one"]
    assert "key-of-the-environment" not in repr(one.seen_headers)
    assert [path.name for path in tmp_path.iterdir()] == ["peas-mcp.json"]
    assert (tmp_path / "peas-mcp.json").read_text(encoding="utf-8") == "{ broken"
    # The Portal 設定 is still unread, so the Portal path reads this file now.
    with pytest.raises(json.JSONDecodeError):
        get_vans_mcp_tools()


def test_two_calls_with_different_keys_do_not_mix() -> None:
    async def scenario() -> list[str]:
        headers = {CODE_HEADER: "key-a"}
        first, second = await asyncio.gather(
            load_tools_from_connections({"mine": {"url": one.url, "headers": headers}}),
            load_tools_from_connections({"mine": given(one.url, "key-b")}),
        )
        headers[CODE_HEADER] = "key-b"
        answers = await asyncio.gather(
            *(tool.ainvoke({}) for tool in [*first.tools, *second.tools, *first.tools])
        )
        return [said(answer) for answer in answers]

    with local_server("tool_one", "key-a", "key-b") as one:
        assert asyncio.run(scenario()) == ["key-a", "key-b", "key-a"]


def test_a_tool_that_loses_its_server_does_not_show_the_header(
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def scenario() -> str:
        loaded = await load_tools_from_connections({"mine": given(one.url, "secret-1")})
        one.codes.clear()
        with pytest.raises(Exception) as caught:
            await loaded.tools[0].ainvoke({})
        return "".join(traceback.format_exception(caught.value))

    caplog.set_level(logging.DEBUG)
    with local_server("tool_one", "secret-1") as one:
        shown = asyncio.run(scenario())

    assert "401" in shown
    assert "secret-1" not in shown + caplog.text


def test_a_server_on_this_computer_is_reached_without_the_proxy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in ("NO_PROXY", "no_proxy"):
        monkeypatch.delenv(name, raising=False)
    with local_server("tool_one", "code-one") as one, closed_port() as proxy:
        monkeypatch.setenv("HTTP_PROXY", proxy.removesuffix("/mcp"))
        loaded = asyncio.run(load_tools_from_connections({"mine": given(one.url, "code-one")}))

    assert loaded.failed == {}
    assert [tool.name for tool in loaded.tools] == ["tool_one"]


ECHOES = {
    "not JSON-RPC": ("application/json", "bad code secret-1"),
    "broken event": ("text/event-stream", "event: message\ndata: bad code secret-1\n\n"),
    "unknown event": ("text/event-stream", "event: secret-1\ndata: {}\n\n"),
    "protocol version": (
        "application/json",
        json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 0,
                "result": {
                    "protocolVersion": "secret-1",
                    "capabilities": {},
                    "serverInfo": {"name": "echo", "version": "1"},
                },
            }
        ),
    ),
}


def client_loggers(caplog: pytest.LogCaptureFixture) -> set[str]:
    """The loggers of the MCP and HTTP clients that wrote something.

    The local server runs in its own thread and shares the root logger.
    """
    clients = ("mcp.client", "mcp.shared", "client", "httpx", "httpcore", "root")
    return {
        record.name
        for record in caplog.records
        if record.threadName == "MainThread" and record.name.startswith(clients)
    }


@pytest.mark.parametrize("echo", ECHOES)
def test_a_server_that_repeats_the_header_does_not_get_it_into_the_log(
    echo: str, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    with local_server("tool_one", "secret-1") as one:
        one.raw_answers["initialize"] = ECHOES[echo]
        loaded = asyncio.run(
            load_tools_from_connections({"echo": given(one.url, "secret-1")}, timeout=2)
        )

    assert set(loaded.failed) == {"echo"}
    assert "secret-1" not in repr(loaded.failed)
    assert "secret-1" not in caplog.text
    assert client_loggers(caplog) == set()


@pytest.mark.parametrize("method", ["initialize", "tools/call"])
def test_a_later_call_of_a_tool_does_not_get_the_header_into_the_log(
    method: str, caplog: pytest.LogCaptureFixture
) -> None:
    async def scenario() -> None:
        loaded = await load_tools_from_connections({"mine": given(one.url, "secret-1")})
        one.raw_answers[method] = ECHOES["not JSON-RPC"]
        with pytest.raises(Exception):  # noqa: B017 - only the log matters here
            await asyncio.wait_for(loaded.tools[0].ainvoke({}), timeout=2)

    caplog.set_level(logging.DEBUG)
    with local_server("tool_one", "secret-1") as one:
        asyncio.run(scenario())

    assert "secret-1" not in caplog.text
    assert client_loggers(caplog) == set()


def test_the_portal_path_keeps_its_log_while_given_connections_load(
    caplog: pytest.LogCaptureFixture,
) -> None:
    async def scenario() -> None:
        portal = {"transport": "streamable_http", **given(one.url, "code-one")}
        loaded, _ = await asyncio.gather(
            load_tools_from_connections({"mine": given(two.url, "code-two")}),
            fetch_tools_async({"portal": portal}),
        )
        await asyncio.gather(loaded.tools[0].ainvoke({}), fetch_tools_async({"portal": portal}))
        logging.getLogger("httpx").info("the caller after the load")

    caplog.set_level(logging.INFO)
    with local_server("tool_one", "code-one") as one, local_server("tool_two", "code-two") as two:
        asyncio.run(scenario())

    messages = [record.getMessage() for record in caplog.records if record.name == "httpx"]
    assert any(one.url in message for message in messages)
    assert not any(two.url in message for message in messages)
    assert messages[-1] == "the caller after the load"


def test_the_first_import_of_the_client_does_not_use_the_time_of_the_server(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = "langchain_mcp_adapters.client"

    class SlowImport(importlib.abc.MetaPathFinder):
        def find_spec(self, name, path, target=None):
            if name == module:
                time.sleep(3)
            return None

    monkeypatch.delitem(sys.modules, module, raising=False)
    monkeypatch.setattr(sys, "meta_path", [SlowImport(), *sys.meta_path])
    with local_server("tool_one", "code-one") as one:
        loaded = asyncio.run(
            load_tools_from_connections({"mine": given(one.url, "code-one")}, timeout=2.5)
        )

    assert loaded.failed == {}


def test_a_server_error_is_not_called_a_refusal() -> None:
    with local_server("tool_one", "code-one") as one:
        one.raw_answers["initialize"] = ("text/plain", "")
        one.raw_status = 503
        loaded = asyncio.run(load_tools_from_connections({"mine": given(one.url, "code-one")}))

    assert loaded.failed == {"mine": "server 回應錯誤（HTTP 503）"}
