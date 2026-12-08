"""A service over real HTTP on 127.0.0.1, in a thread of the test (typed-ts-client D-7, react-layer D-10).

The service is built inside the server's thread, so its fakes and the server share one event loop.
The client lane (``tests/integration/client/``) and the ``ui`` lane (``tests/integration/ui/``) both
serve the toy this way; ``serve_on_loopback`` is the fixture body, ``start_on_loopback`` the handle
a caller that needs the built service (the client lane, for its tokens) keeps.
"""

import asyncio
import socket
import threading
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

import pytest
import uvicorn

from tests.toy_service import ToyService

START_CEILING_SECONDS = 10.0
POLL_SECONDS = 0.01  # the server thread's own poll of `server.started`


def describe(error: BaseException) -> str:
    return f"{type(error).__name__}: {error}"


def join_or_fail(thread: threading.Thread) -> None:
    """Wait for the server thread; a thread still alive afterwards is a failure naming it."""
    thread.join(timeout=START_CEILING_SECONDS)
    if thread.is_alive():
        pytest.fail(
            f"the toy server thread {thread.name!r} is still alive {START_CEILING_SECONDS} s after stop"
        )


@dataclass
class Loopback:
    """A started server: where it listens, the service behind it and what stops it."""

    base_url: str
    service: ToyService
    stop: "threading.Event" = field(repr=False)
    thread: threading.Thread = field(repr=False)
    errors: list[BaseException] = field(default_factory=list, repr=False)

    def shutdown(self) -> None:
        self.stop.set()
        join_or_fail(self.thread)
        if self.errors:
            pytest.fail(f"the toy server thread raised {describe(self.errors[0])}")


def start_on_loopback(
    build: Callable[[], ToyService] = ToyService, ceiling: float = START_CEILING_SECONDS
) -> Loopback:
    """Serve the service ``build`` makes on a free loopback port; fail naming the port if it does not start."""
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    started = threading.Event()
    stop = threading.Event()
    built: list[ToyService] = []

    async def serve() -> None:
        service = build()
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

    errors: list[BaseException] = []

    def run() -> None:
        try:
            asyncio.run(serve())
        except Exception as error:  # noqa: BLE001 - carried to the caller, who fails naming it
            errors.append(error)
            started.set()  # wake the caller at once

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    if not started.wait(ceiling) or errors:
        stop.set()
        join_or_fail(thread)  # it must be gone before the socket is closed; alive is a failure
        sock.close()
        if errors:
            pytest.fail(f"the toy server thread raised {describe(errors[0])}")
        pytest.fail(f"the toy server did not start on 127.0.0.1:{port} within {ceiling} s")
    return Loopback(
        base_url=f"http://127.0.0.1:{port}",
        service=built[0],
        stop=stop,
        thread=thread,
        errors=errors,
    )


def serve_on_loopback(build: Callable[[], ToyService] = ToyService) -> Iterator[str]:
    """A fixture body: serve the service ``build`` makes, yield its base URL, stop it afterwards."""
    server = start_on_loopback(build)
    try:
        yield server.base_url
    finally:
        server.shutdown()
