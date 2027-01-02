"""A served application told to stop by a signal ends its open event streams (issue 125, h5).

uvicorn runs the application's shutdown only after every response has ended, so this needs the real
server (127.0.0.1 only; no container).
"""

import asyncio
import signal
import socket
from collections.abc import Iterator

import httpx
import pytest
import uvicorn

from tests.events_follow import listening
from tests.scene import Scene
from tests.toy_service import RITA, ToyService

pytestmark = pytest.mark.slow

STOP_SECONDS = 10.0


@pytest.fixture
def harmless_sigterm() -> Iterator[None]:
    """uvicorn raises the signal again once it has stopped: here that must not end the test run."""
    before = signal.signal(signal.SIGTERM, lambda *_: None)
    yield
    signal.signal(signal.SIGTERM, before)


@pytest.mark.spec("rp-events", "Server-sent events respect access")
async def test_sigterm_ends_an_open_stream_and_the_server_stops(harmless_sigterm: None) -> None:
    service = ToyService()
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(service.app, log_level="warning"))
    serving = asyncio.create_task(server.serve(sockets=[sock]))
    try:
        while not server.started:
            await asyncio.sleep(0.01)
        base = f"http://127.0.0.1:{sock.getsockname()[1]}"
        async with httpx.AsyncClient(base_url=base, timeout=STOP_SECONDS) as http:
            scene = await Scene.set_up(service, http)
            url = f"{scene.tenant}/rp-events"
            async with http.stream("GET", url, headers=scene.headers(RITA)) as stream:
                await listening(service.kit.hub, scene.tenant_iri)
                signal.raise_signal(signal.SIGTERM)
                async with asyncio.timeout(STOP_SECONDS):
                    async for _ in stream.aiter_bytes():
                        pass
        await asyncio.wait_for(asyncio.shield(serving), STOP_SECONDS)
    finally:
        server.force_exit = server.should_exit = True
        await serving
