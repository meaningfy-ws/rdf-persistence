"""The base of the HTTP adapters: one client with explicit timeouts, and transport errors mapped to the adapter's own error (PD-28a)."""

import httpx
import pytest

from rdf_persistence.core.adapters._http import HttpAdapter
from rdf_persistence.core.adapters.generated.rp_core_adapters import HttpSettings
from rdf_persistence.core.domain.exceptions import PersistenceError

pytestmark = pytest.mark.spec(none="design decision PD-28a")


class ProbeUnavailableError(PersistenceError):
    """The error this test adapter raises when its server cannot be reached."""


class Probe(HttpAdapter):
    service = "Probe"
    unavailable = ProbeUnavailableError


def probe_answering(handler) -> Probe:
    return Probe(base_url="http://probe.test", transport=httpx.MockTransport(handler))


async def test_a_request_goes_through_the_given_transport() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(204)

    async with probe_answering(handler) as probe:
        response = await probe.request("GET", "/ping")
    assert response.status_code == 204, "the response comes through the given transport"
    assert str(seen[0].url) == "http://probe.test/ping", "the request went to the URL asked for"


async def test_a_transport_error_becomes_the_adapters_unavailable_error() -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    async with probe_answering(refuse) as probe:
        with pytest.raises(ProbeUnavailableError, match="Probe is unreachable"):
            await probe.request("GET", "/ping")


@pytest.mark.spec(
    "rp-settings",
    "Deployment values are generated settings with today's defaults",
    confidence="medium",
)
async def test_the_timeouts_default_to_five_seconds_to_connect_and_thirty_to_read() -> None:
    """TC-25 at the adapter: no group given, the client waits as the toolkit always did."""
    async with probe_answering(lambda _r: httpx.Response(200)) as probe:
        timeout = probe.client.timeout
    assert timeout.connect == 5.0, "connecting waits five seconds"
    assert timeout.read == 30.0, "reading waits thirty seconds"


@pytest.mark.spec(
    "rp-settings",
    "Deployment values are generated settings with today's defaults",
    confidence="medium",
)
async def test_the_timeouts_come_from_the_http_settings_given() -> None:
    """TC-28 (the base of FusekiStore): the client's timeout is built from the group."""
    probe = Probe(
        base_url="http://probe.test",
        http=HttpSettings(connect_timeout_seconds=2.5, read_timeout_seconds=7),
        transport=httpx.MockTransport(lambda _r: httpx.Response(200)),
    )
    async with probe:
        timeout = probe.client.timeout
    assert timeout.connect == 2.5, "the connect timeout is the group's"
    assert timeout.read == 7.0, "the read timeout is the group's"


PROXY_VARIABLES = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "NO_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
    "no_proxy",
)


@pytest.fixture
def no_proxy_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in PROXY_VARIABLES:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def transport_calls(monkeypatch: pytest.MonkeyPatch) -> list[tuple[dict, httpx.AsyncHTTPTransport]]:
    """Patch ``httpx.AsyncHTTPTransport`` as ``_http`` sees it with a factory that records each call (a third-party name)."""
    real = httpx.AsyncHTTPTransport
    calls: list[tuple[dict, httpx.AsyncHTTPTransport]] = []

    def factory(*args, **kwargs):
        transport = real(*args, **kwargs)
        calls.append((kwargs, transport))
        return transport

    monkeypatch.setattr(httpx, "AsyncHTTPTransport", factory)
    return calls


def retry_transports(calls, retries: int) -> list[httpx.AsyncHTTPTransport]:
    """The transports built with only ``retries`` (httpx's own builds pass other arguments)."""
    return [transport for kwargs, transport in calls if kwargs == {"retries": retries}]


@pytest.mark.spec(
    "rp-aggregate-store",
    "An HTTP adapter tries a connection again",
    "the attempts follow the setting",
)
@pytest.mark.parametrize("attempts", [1, 3, 5])
async def test_a_client_without_a_transport_mounts_a_retrying_one(
    attempts: int, no_proxy_environment: None, transport_calls: list
) -> None:
    """TC-1.2a: the connection is tried again ``max_attempts - 1`` times (D-1)."""
    probe = Probe(base_url="http://probe.test", http=HttpSettings(max_attempts=attempts))
    async with probe:
        built = retry_transports(transport_calls, attempts - 1)
        mounted = probe.client._transport_for_url(httpx.URL("http://probe.test/x"))
    assert len(built) == 1, "one transport was built with retries of max_attempts - 1"
    assert mounted is built[0], "the client sends through that transport"


@pytest.mark.spec(
    "rp-aggregate-store",
    "An HTTP adapter tries a connection again",
    "a store that stays unreachable",
)
async def test_a_connection_that_cannot_be_opened_is_unavailable(
    no_proxy_environment: None,
) -> None:
    """TC-1.2c: the retries end in the adapter's own error."""
    async with Probe(base_url="http://127.0.0.1:1", http=HttpSettings(max_attempts=2)) as probe:
        with pytest.raises(ProbeUnavailableError, match="Probe is unreachable"):
            await probe.request("GET", "/ping")


@pytest.mark.spec(
    "rp-aggregate-store",
    "An HTTP adapter tries a connection again",
    "a request that reached the server is not sent again",
)
async def test_a_given_transport_is_used_as_given(
    no_proxy_environment: None, transport_calls: list
) -> None:
    """TC-1.2d: no retry is added around a transport the caller gave."""
    calls = 0

    def time_out(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("slow", request=request)

    async with probe_answering(time_out) as probe:
        with pytest.raises(ProbeUnavailableError):
            await probe.request("GET", "/ping")
    assert calls == 1, "the given transport was called once"
    assert not retry_transports(transport_calls, 2), "no retrying transport was built"


@pytest.mark.spec(
    "rp-aggregate-store", "An HTTP adapter tries a connection again", "an environment proxy is kept"
)
async def test_an_environment_proxy_is_kept(
    monkeypatch: pytest.MonkeyPatch, no_proxy_environment: None, transport_calls: list
) -> None:
    """TC-1.2e: the ``all://`` mount does not hide ``HTTPS_PROXY``."""
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.invalid:3128")
    async with Probe(base_url="https://store.example") as probe:
        chosen = probe.client._transport_for_url(httpx.URL("https://store.example/x"))
    assert chosen not in retry_transports(transport_calls, 2), (
        "the request does not take the retrying mount"
    )
    assert type(chosen._pool).__name__ == "AsyncHTTPProxy", (
        "the request goes through the proxy transport"
    )


@pytest.mark.spec(
    "rp-aggregate-store", "An HTTP adapter tries a connection again", "an environment proxy is kept"
)
async def test_httpx_reads_its_environment_proxies_from_urllib_getproxies(
    monkeypatch: pytest.MonkeyPatch, no_proxy_environment: None
) -> None:
    """R-38b: ``_http`` reads ``urllib.request.getproxies`` on the assumption that httpx does too."""
    monkeypatch.setattr(httpx._utils, "getproxies", lambda: {"https": "http://proxy.invalid:3128"})
    async with httpx.AsyncClient() as client:
        chosen = client._transport_for_url(httpx.URL("https://example.invalid/x"))
    assert type(chosen._pool).__name__ == "AsyncHTTPProxy", "httpx took the proxy from getproxies"


@pytest.mark.spec("rp-aggregate-store", "An HTTP adapter tries a connection again")
async def test_a_no_proxy_host_without_a_proxy_is_retried(
    monkeypatch: pytest.MonkeyPatch, no_proxy_environment: None, transport_calls: list
) -> None:
    """TC-1.2g: ``NO_PROXY`` alone must not send a host to httpx's own transport, which does not retry."""
    monkeypatch.setenv("NO_PROXY", "store.example")
    async with Probe(base_url="https://store.example", http=HttpSettings(max_attempts=3)) as probe:
        built = retry_transports(transport_calls, 2)
        chosen = probe.client._transport_for_url(httpx.URL("https://store.example/x"))
    assert len(built) == 1, "one transport was built with retries of max_attempts - 1"
    assert chosen is built[0], "the NO_PROXY host goes through the retrying transport"


@pytest.mark.spec("rp-aggregate-store", "An HTTP adapter tries a connection again")
@pytest.mark.parametrize("name", ["ALL_PROXY", "all_proxy"])
async def test_an_all_proxy_is_not_replaced_by_the_retrying_mount(
    name: str, monkeypatch: pytest.MonkeyPatch, no_proxy_environment: None, transport_calls: list
) -> None:
    """TC-1.2f: with ``ALL_PROXY`` set, httpx's proxy keeps the ``all://`` key (no retry, as today)."""
    monkeypatch.setenv(name, "http://proxy.invalid:3128")
    async with Probe(base_url="http://store.example") as probe:
        chosen = probe.client._transport_for_url(httpx.URL("http://store.example/x"))
    assert not retry_transports(transport_calls, 2), "no retrying transport was built"
    assert type(chosen._pool).__name__ == "AsyncHTTPProxy", "the mount is httpx's proxy transport"


async def test_leaving_the_context_closes_the_client() -> None:
    async with probe_answering(lambda _r: httpx.Response(200)) as probe:
        pass
    assert probe.client.is_closed, "the client is closed on leaving the context"
