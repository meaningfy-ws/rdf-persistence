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


def _retrying_mounts(
    transport: httpx.AsyncBaseTransport | None, http: HttpSettings
) -> dict[str, httpx.AsyncBaseTransport] | None:
    """The ``all://`` mount that retries a connection, or none.

    It is a mount, not ``transport=``, so that httpx still reads ``HTTP_PROXY`` and ``HTTPS_PROXY``
    (more specific mounts win). ``ALL_PROXY`` claims the same ``all://`` key, so it is left alone
    (``getproxies`` is the source httpx reads the proxies from). A given transport is used as given.
    """
    if transport is not None or ALL_PROXY_SCHEME in getproxies():
        return None
    return {ALL_URLS: httpx.AsyncHTTPTransport(retries=http.max_attempts - 1)}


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
            transport=transport,
            mounts=_retrying_mounts(transport, http),
            timeout=httpx.Timeout(http.read_timeout_seconds, connect=http.connect_timeout_seconds),
        )

    async def request(self, method: HTTPMethod | str, url: str, **kwargs: Any) -> httpx.Response:
        """Send a request; a transport error raises the adapter's ``unavailable`` error."""
        try:
            return await self.client.request(method, url, **kwargs)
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
