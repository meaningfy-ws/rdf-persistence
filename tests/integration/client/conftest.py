"""The loopback server of the client lane: the toy over real HTTP on 127.0.0.1 (typed-ts-client D-7).

The service is built inside the server's thread, so its fakes and the server share one event loop.
Stage 2a serves two callers, ``owner`` and ``other`` (DD-10); the test-only roles, workflows and
restorer of stage 2b join with task 2.3.
"""

import asyncio
import socket
import threading
from collections.abc import Iterator
from dataclasses import dataclass, field

import pytest
import uvicorn

from tests.toy_service import ToyService

START_CEILING_SECONDS = 10.0
POLL_SECONDS = 0.01  # the server thread's own poll of `server.started`
CALLERS = ("owner", "other")


@dataclass
class RunningToy:
    """A started server: where it listens, the service behind it and each caller's bearer token."""

    base_url: str
    service: ToyService
    tokens: dict[str, str]
    stop: "threading.Event" = field(repr=False)
    thread: threading.Thread = field(repr=False)

    def shutdown(self) -> None:
        self.stop.set()
        self.thread.join(timeout=START_CEILING_SECONDS)


def token_of(service: ToyService, sub: str, *global_roles: str) -> str:
    """The bearer token of ``sub``: the toy's header without its ``Bearer `` prefix."""
    return service.bearer(sub, *global_roles)["Authorization"].removeprefix("Bearer ")


def start_toy(ceiling: float = START_CEILING_SECONDS) -> RunningToy:
    """Serve a fresh ``ToyService`` on a free loopback port; fail naming the port if it does not start."""
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    started = threading.Event()
    stop = threading.Event()
    built: list[ToyService] = []

    async def serve() -> None:
        service = ToyService()
        built.append(service)
        if stop.is_set():  # the caller gave up while the service was being built
            return
        server = uvicorn.Server(uvicorn.Config(service.app, log_level="warning"))
        task = asyncio.create_task(server.serve(sockets=[sock]))
        while not task.done() and not stop.is_set():
            if server.started:
                started.set()
            await asyncio.sleep(POLL_SECONDS)
        server.should_exit = True
        await task

    thread = threading.Thread(target=lambda: asyncio.run(serve()), daemon=True)
    thread.start()
    if not started.wait(ceiling):
        stop.set()
        thread.join(timeout=START_CEILING_SECONDS)  # it must be gone before the socket is closed
        sock.close()
        pytest.fail(f"the toy server did not start on 127.0.0.1:{port} within {ceiling} s")
    service = built[0]
    return RunningToy(
        base_url=f"http://127.0.0.1:{port}",
        service=service,
        tokens={caller: token_of(service, caller) for caller in CALLERS},
        stop=stop,
        thread=thread,
    )


@pytest.fixture(scope="module")
def toy_server() -> Iterator[RunningToy]:
    running = start_toy()
    yield running
    running.shutdown()
