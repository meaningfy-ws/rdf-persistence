"""The base of the HTTP adapters (PD-28a): one client with explicit timeouts, a transport for test doubles,
and one place that turns a transport error into the adapter's own "unavailable" error.

A connection that cannot be opened is tried again, ``max_attempts`` times in all; a request that
reached the server is never sent again.
"""

from http import HTTPMethod
from types import TracebackType
from typing import Any, ClassVar, Self
from urllib.request import getproxies

import httpx
from pydantic import BaseModel

from rdf_persistence.core.adapters.generated.rp_core_adapters import HttpSettings
from rdf_persistence.core.domain.exceptions import PersistenceError
from rdf_persistence.core.domain.media import CONTENT_TYPE, JSON

EMPTY_JSON_OBJECT = "{}"
ALL_URLS = "all://"
ALL_PROXY_SCHEME = "all"  # the key ``getproxies`` gives ``ALL_PROXY`` and ``all_proxy``


def json_body(body: BaseModel | None) -> dict[str, Any]:
    """The ``request`` arguments that send ``body`` as JSON, leaving out what is unset; ``{}`` when there is none."""
    content = body.model_dump_json(exclude_none=True) if body else EMPTY_JSON_OBJECT
    return {"content": content, "headers": {CONTENT_TYPE: JSON}}


def _retrying_arguments(
    transport: httpx.AsyncBaseTransport | None, http: HttpSettings
) -> dict[str, Any]:
    """The client arguments (``transport`` or ``mounts``) that make it retry a connection, or none.

    A given transport is used as given. With no ``http``, ``https`` or ``all`` proxy in ``getproxies``
    (the source httpx reads the proxies from) there is no environment proxy to lose, so the retrying
    transport is the client's ``transport=``: httpx mounts each ``NO_PROXY`` host at the client's base
    transport, which would otherwise not retry. With an ``http`` or ``https`` proxy it is the ``all://``
    mount, so that httpx still reads ``HTTP_PROXY`` and ``HTTPS_PROXY`` (more specific mounts win).
    ``ALL_PROXY`` claims the same ``all://`` key, so it is left alone.
    """
    if transport is not None:
        return {}
    proxies = getproxies()
    if ALL_PROXY_SCHEME in proxies:
        return {}
    retrying = httpx.AsyncHTTPTransport(retries=http.max_attempts - 1)
    if proxies.keys() & {"http", "https"}:
        return {"mounts": {ALL_URLS: retrying}}
    return {"transport": retrying}


class HttpAdapter:
    """An adapter over one HTTP server.

    A subclass names the server (``service``, for messages) and the error that means it cannot be
    reached (``unavailable``).
    """

    service: ClassVar[str]
    unavailable: ClassVar[type[PersistenceError]]

    def __init__(
        self,
        *,
        base_url: str = "",
        auth: httpx.Auth | None = None,
        headers: dict[str, str] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
        http: HttpSettings | None = None,
    ) -> None:
        """Open the client; ``http`` sets its timeouts (the defaults of ``HttpSettings`` if none)."""
        http = http or HttpSettings()
        self.client = httpx.AsyncClient(
            base_url=base_url,
            auth=auth,
            headers=headers,
            **({"transport": transport} | _retrying_arguments(transport, http)),
            timeout=httpx.Timeout(http.read_timeout_seconds, connect=http.connect_timeout_seconds),
        )

    async def request(self, method: HTTPMethod | str, url: str, **kwargs: Any) -> httpx.Response:
        """Send a request; a transport error raises the adapter's ``unavailable`` error."""
        try:
            return await self.client.request(method, url, **kwargs)
        except httpx.HTTPError as error:
            raise self.unavailable(f"{self.service} is unreachable: {error}") from error

    async def stream_bytes(
        self, method: HTTPMethod | str, path: str, *, max_bytes: int, **kwargs: Any
    ) -> tuple[int, httpx.Headers, bytes]:
        """Send a request and read the body as a stream; past ``max_bytes`` the stream is closed.

        Answers the status, the headers and the body, which is cut at the first chunk that passes
        ``max_bytes`` (so it may hold more than ``max_bytes``: a caller compares its length). A
        transport error, also one that breaks the body off, raises the adapter's ``unavailable`` error.
        """
        body = bytearray()
        try:
            async with self.client.stream(method, path, **kwargs) as response:
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > max_bytes:
                        break
                return response.status_code, response.headers, bytes(body)
        except httpx.HTTPError as error:
            raise self.unavailable(f"{self.service} is unreachable: {error}") from error

    async def aclose(self) -> None:
        """Close the HTTP client."""
        await self.client.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.aclose()
