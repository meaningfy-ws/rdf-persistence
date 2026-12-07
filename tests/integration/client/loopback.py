"""The loopback server of the client lane: the toy over real HTTP on 127.0.0.1 (typed-ts-client D-7).

The service is built inside the server's thread, so its fakes and the server share one event loop.
``client_toy`` is the service the run tests need (DD-3): the toy with test-only configuration, its
schema unchanged. ``conftest.py`` holds the fixture; the helpers live here, so tests import them.
"""

import asyncio
import socket
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pytest
import uvicorn

from tests.toy_service import ToyService, principal_of
from tests.unit.collaboration.assignees_world import write_world

START_CEILING_SECONDS = 10.0
POLL_SECONDS = 0.01  # the server thread's own poll of `server.started`
# each caller and its global roles: `owner` creates the tenants, `other` holds a role only once a
# test grants it one, `restorer` restores a tenant (B6 stage 5)
CALLERS: dict[str, tuple[str, ...]] = {"owner": (), "other": (), "restorer": ("restorer",)}
COMMENTER_ROLE = "- {role: commenter, level: tenant, actions: [read, annotate]}\n"


@dataclass
class RunningToy:
    """A started server: where it listens, the service behind it and each caller's bearer token."""

    base_url: str
    service: ToyService
    tokens: dict[str, str]
    stop: "threading.Event" = field(repr=False)
    thread: threading.Thread = field(repr=False)
    principals: dict[str, str] = field(default_factory=dict)
    errors: list[BaseException] = field(default_factory=list, repr=False)

    def shutdown(self) -> None:
        self.stop.set()
        join_or_fail(self.thread)
        if self.errors:
            pytest.fail(f"the toy server thread raised {describe(self.errors[0])}")


def describe(error: BaseException) -> str:
    return f"{type(error).__name__}: {error}"


def join_or_fail(thread: threading.Thread) -> None:
    """Wait for the server thread; a thread still alive afterwards is a failure naming it."""
    thread.join(timeout=START_CEILING_SECONDS)
    if thread.is_alive():
        pytest.fail(
            f"the toy server thread {thread.name!r} is still alive {START_CEILING_SECONDS} s after stop"
        )


def token_of(service: ToyService, sub: str, *global_roles: str) -> str:
    """The bearer token of ``sub``: the toy's header without its ``Bearer `` prefix."""
    return service.bearer(sub, *global_roles)["Authorization"].removeprefix("Bearer ")


def client_toy(folder: Path) -> ToyService:
    """The toy with a tenant-level ``commenter`` (``read``, ``annotate``), its review workflow assignable
    and the global role ``restorer`` allowed to restore a tenant.

    The assignable review and its ``reviewer`` role are ``assignees_world``'s, written into ``folder``.
    ``ToyService`` takes no restorer keyword, so the setting is set after construction, as B6's tests do.
    """
    world = write_world(folder)
    roles = world.roles_file.read_text(encoding="utf-8") + COMMENTER_ROLE
    world.roles_file.write_text(roles, encoding="utf-8")
    toy = ToyService(rules=world.roles_file, workflows=[world.workflow_file])
    toy.kit.settings.tenant_restorer_roles = ["restorer"]
    return toy


def start_toy(
    ceiling: float = START_CEILING_SECONDS, build: Callable[[], ToyService] = ToyService
) -> RunningToy:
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
    service = built[0]
    return RunningToy(
        base_url=f"http://127.0.0.1:{port}",
        service=service,
        tokens={caller: token_of(service, caller, *roles) for caller, roles in CALLERS.items()},
        stop=stop,
        thread=thread,
        principals={caller: principal_of(caller) for caller in CALLERS},
        errors=errors,
    )
