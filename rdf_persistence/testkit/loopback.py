"""Serve an ASGI application over real HTTP on 127.0.0.1, in a thread of the test.

The application is built inside the server's thread, so its fakes and the server share one event
loop. Needs the extra ``rdf-persistence[testkit]`` (uvicorn); the testkit root does not import this
module until a name of it is used.
"""

import asyncio
import socket
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import uvicorn

from rdf_persistence.testkit.exceptions import LoopbackError

JOIN_FLOOR_SECONDS = 10.0  # the join after stop never waits less, whatever start ceiling is given
POLL_SECONDS = 0.01  # the server thread's own poll of `server.started`


class Loopback:
    """A started server: where it listens and the application it serves (read-only).

    A plain class, not a model: ``app`` is an arbitrary object, which LinkML cannot express.
    """

    __slots__ = ("app", "base_url")

    base_url: str
    app: Any

    def __init__(self, base_url: str, app: Any) -> None:
        object.__setattr__(self, "base_url", base_url)
        object.__setattr__(self, "app", app)

    def __setattr__(self, name: str, value: Any) -> None:
        raise AttributeError(f"Loopback is read-only; cannot set {name!r}")

    def __repr__(self) -> str:
        return f"Loopback(base_url={self.base_url!r}, app={self.app!r})"


def _describe(error: BaseException) -> str:
    return f"{type(error).__name__}: {error}"


def _join(thread: threading.Thread, ceiling: float) -> None:
    """Wait for the server thread; one still alive afterwards is an error naming it."""
    wait = max(ceiling, JOIN_FLOOR_SECONDS)
    thread.join(timeout=wait)
    if thread.is_alive():
        raise LoopbackError(f"the server thread {thread.name!r} is still alive {wait} s after stop")


@contextmanager
def serve_on_loopback(build: Callable[[], Any], ceiling: float = 10.0) -> Iterator[Loopback]:
    """Serve the ASGI application ``build`` makes on a free loopback port; stop and join on exit."""
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    started = threading.Event()
    stop = threading.Event()
    built: list[Any] = []
    errors: list[BaseException] = []

    async def serve() -> None:
        app = build()
        built.append(app)
        if stop.is_set():  # the caller gave up while the application was being built
            return
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
        task = asyncio.create_task(server.serve(sockets=[sock]))
        while not task.done() and not stop.is_set():
            if server.started:
                started.set()
            await asyncio.sleep(POLL_SECONDS)
        server.should_exit = True
        await task

    def run() -> None:
        try:
            asyncio.run(serve())
        except Exception as error:  # noqa: BLE001 -- carried to the caller, who raises naming it
            errors.append(error)
            started.set()  # wake the caller at once

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    if not started.wait(ceiling) or errors:
        stop.set()
        try:
            _join(thread, ceiling)  # it must be gone before the socket is closed
        finally:
            sock.close()
        if errors:
            raise LoopbackError(f"the server thread raised {_describe(errors[0])}")
        raise LoopbackError(f"the server did not start on 127.0.0.1:{port} within {ceiling} s")
    try:
        yield Loopback(base_url=f"http://127.0.0.1:{port}", app=built[0])
    finally:
        stop.set()
        _join(thread, ceiling)
        if errors:
            raise LoopbackError(f"the server thread raised {_describe(errors[0])}")
