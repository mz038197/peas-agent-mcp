"""直接交付的連線: tools from MCP servers that the caller hands over.

This path does not read the Portal 設定, does not expand placeholders and does
not write files. A failure text and the log never contain a header value.
"""

from __future__ import annotations

import asyncio
import functools
import ipaddress
import logging
import re
from collections.abc import Awaitable, Callable, Iterator, Mapping
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

import anyio
import httpx
from langchain_core.tools import BaseTool

from peas_agent_mcp.client import fetch_tools_async

DEFAULT_CONNECT_SECONDS = 30.0

_HEADER_NAME = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
_HEADER_VALUE = re.compile(r"(?:[\x21-\x7e]+(?:[ \t]+[\x21-\x7e]+)*)?")


# The loggers of the MCP client and its HTTP client. mcp.shared.session uses the root logger.
_CLIENT_LOGGERS = (
    None,
    "client",
    "mcp.client.streamable_http",
    "mcp.shared.tool_name_validation",
    "langchain_mcp_adapters.sessions",
    "httpx",
    "httpcore.connection",
    "httpcore.http11",
    "httpcore.http2",
    "httpcore.proxy",
    "httpcore.socks",
)

_quiet: ContextVar[bool] = ContextVar("peas_agent_mcp_quiet", default=False)


def _not_quiet(record: logging.LogRecord) -> bool:
    return not _quiet.get()


for _logger_name in _CLIENT_LOGGERS:
    logging.getLogger(_logger_name).addFilter(_not_quiet)


def _without_client_log[**P, T](work: Callable[P, Awaitable[T]]) -> Callable[P, Awaitable[T]]:
    """Run `work` without the log of the clients, only for this call and its tasks.

    A server can repeat a header in its answer, and the clients log parts of an
    answer. They can cut the text, so a search for the value is not enough.
    """

    @functools.wraps(work)
    async def quiet(*args: P.args, **kwargs: P.kwargs) -> T:
        token = _quiet.set(True)
        try:
            return await work(*args, **kwargs)
        finally:
            _quiet.reset(token)

    return quiet


class _UnusableConnection(ValueError):
    """The caller gave a connection that cannot be sent. The text is safe to show."""


@dataclass(frozen=True)
class LoadedTools:
    """Tools of the servers that answered, and the servers that did not.

    tools: in the order of the given servers. Two servers can give the same name.
    failed: server name → reason in Traditional Chinese, without header values.
    """

    tools: list[BaseTool]
    failed: dict[str, str]


async def load_tools_from_connections(
    servers: Mapping[str, Mapping[str, Any]],
    *,
    timeout: float = DEFAULT_CONNECT_SECONDS,
) -> LoadedTools:
    """Load LangChain tools from 直接交付的連線.

    Await it in the event loop of the caller. The tools are async only: call them
    with `ainvoke`. Each call of a tool opens its own connection with the headers
    that were given here.

    Args:
        servers: Server name → {"url": str, "headers": {name: value}}. The url and
            the headers are sent as they are. `headers` is optional.
        timeout: Seconds that each server has to give its tools. The servers load
            at the same time. It does not limit the later calls of a tool.
    """
    # The first import is slow. Do it before the time of the servers starts.
    import langchain_mcp_adapters.client  # noqa: F401

    results = await asyncio.gather(
        *(_load_one(name, server, timeout) for name, server in servers.items())
    )
    loaded = LoadedTools(tools=[], failed={})
    for name, result in zip(servers, results, strict=True):
        if isinstance(result, str):
            loaded.failed[name] = result
        else:
            loaded.tools.extend(result)
    return loaded


@_without_client_log
async def _load_one(name: str, server: Any, timeout: float) -> list[BaseTool] | str:
    """The tools of one server, or the reason why there are none."""
    try:
        connection = _connection(server)
        # anyio, not asyncio.timeout: the MCP client sends one more request when it
        # closes, and only an anyio scope cancels that request too.
        with anyio.fail_after(timeout):
            tools = await fetch_tools_async({name: connection})
    except Exception as error:  # noqa: BLE001 - one server must not stop the others
        return _reason(error, timeout)
    for tool in tools:
        tool.coroutine = _without_client_log(tool.coroutine)
    return tools


def _connection(server: Any) -> dict[str, Any]:
    if not isinstance(server, Mapping):
        raise _UnusableConnection("連線必須是物件，裡面有 url 和 headers")
    url = server.get("url")
    if not isinstance(url, str) or not url.strip():
        raise _UnusableConnection("url 不可為空")
    headers = server.get("headers") or {}
    # The HTTP client puts a value that it refuses into its error.
    if not isinstance(headers, Mapping) or not all(
        isinstance(key, str)
        and isinstance(value, str)
        and _HEADER_NAME.fullmatch(key)
        and _HEADER_VALUE.fullmatch(value)
        for key, value in headers.items()
    ):
        raise _UnusableConnection("headers 有不能送出的名稱或值")

    connection = {"transport": "streamable_http", "url": url, "headers": dict(headers)}
    if _is_this_computer(url):
        connection["httpx_client_factory"] = _client_without_proxy
    return connection


def _is_this_computer(url: str) -> bool:
    host = urlsplit(url).hostname or ""
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _client_without_proxy(
    headers: dict[str, str] | None = None,
    timeout: httpx.Timeout | None = None,
    auth: httpx.Auth | None = None,
) -> httpx.AsyncClient:
    """A proxy cannot reach this computer, and it must not see the headers."""
    return httpx.AsyncClient(headers=headers, timeout=timeout, auth=auth, trust_env=False)


def _causes(error: BaseException) -> Iterator[BaseException]:
    if isinstance(error, BaseExceptionGroup):
        for inner in error.exceptions:
            yield from _causes(inner)
    else:
        yield error


def _reason(error: Exception, timeout: float) -> str:
    """Say what went wrong. The text of an unknown error can repeat a header, so leave it out."""
    causes = list(_causes(error))
    for cause in causes:
        if isinstance(cause, _UnusableConnection):
            return str(cause)
        if isinstance(cause, httpx.HTTPStatusError):
            return f"server 回應錯誤（HTTP {cause.response.status_code}）"
        if isinstance(cause, TimeoutError):
            return f"{timeout:g} 秒內沒有回應"
    return f"連不上（{type(causes[0]).__name__}）"
