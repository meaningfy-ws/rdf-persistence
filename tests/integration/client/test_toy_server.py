"""The client lane's server fixture: it gives up, naming the port, when the server never starts."""

import asyncio
import re
import time

import pytest
import uvicorn

from tests.integration.client.conftest import START_CEILING_SECONDS, start_toy

CEILING = 0.3  # seconds, a short ceiling so the test itself is quick


@pytest.mark.spec(none="tooling")
def test_a_server_that_raises_fails_at_once_naming_the_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def raises(self: uvicorn.Server, sockets: object = None) -> None:
        raise RuntimeError("the toy's own failure")

    # uvicorn is not toolkit code: this tests our fixture's error path
    monkeypatch.setattr(uvicorn.Server, "serve", raises)
    began = time.monotonic()
    with pytest.raises(pytest.fail.Exception, match="the toy's own failure"):
        start_toy(ceiling=5.0)
    assert time.monotonic() - began < 5.0, "the failure comes at once, not after the ceiling"


@pytest.mark.spec(none="tooling")
def test_a_server_that_never_starts_fails_naming_the_port(monkeypatch: pytest.MonkeyPatch) -> None:
    async def never_starts(self: uvicorn.Server, sockets: object = None) -> None:
        while not self.should_exit:  # a server that is up to nothing until it is told to stop
            await asyncio.sleep(0.01)

    # uvicorn is not toolkit code: this tests our fixture's give-up path
    monkeypatch.setattr(uvicorn.Server, "serve", never_starts)
    began = time.monotonic()
    with pytest.raises(pytest.fail.Exception, match=r"127\.0\.0\.1:\d+") as failure:
        start_toy(ceiling=CEILING)
    assert re.search(r"127\.0\.0\.1:\d{4,5}", str(failure.value)), "the failure names the port"
    assert time.monotonic() - began < START_CEILING_SECONDS, "it fails within the 10 s ceiling"
