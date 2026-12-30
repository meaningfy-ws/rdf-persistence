"""The loopback toy of the client lane: the toy over real HTTP on 127.0.0.1 (typed-ts-client D-7).

The server itself is ``tests/loopback.py``'s (shared with the ``ui`` lane, react-layer D-10).
``client_toy`` is the service the run tests need (DD-3): the toy with test-only configuration, its
schema unchanged. ``conftest.py`` holds the fixture; the helpers live here, so tests import them.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from tests.loopback import START_CEILING_SECONDS, Loopback, start_on_loopback
from tests.toy_service import ToyService, principal_of
from tests.unit.collaboration.assignees_world import write_world

__all__ = ["START_CEILING_SECONDS", "RunningToy", "client_toy", "start_toy", "token_of"]

# each caller and its global roles: `owner` creates the tenants, `other` holds a role only once a
# test grants it one, `restorer` restores a tenant (B6 stage 5), `lister` reads only its own tenants
CALLERS: dict[str, tuple[str, ...]] = {
    "owner": (),
    "other": (),
    "restorer": ("restorer",),
    "lister": (),
}
COMMENTER_ROLE = "- {role: commenter, level: tenant, actions: [read, annotate]}\n"


@dataclass
class RunningToy:
    """A started server: where it listens, the service behind it and each caller's bearer token."""

    base_url: str
    service: ToyService
    tokens: dict[str, str]
    server: Loopback = field(repr=False)
    principals: dict[str, str] = field(default_factory=dict)

    def shutdown(self) -> None:
        self.server.shutdown()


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
    """Serve the service ``build`` makes on a free loopback port, with a token for each caller."""
    server = start_on_loopback(build, ceiling)
    return RunningToy(
        base_url=server.base_url,
        service=server.service,
        tokens={
            caller: token_of(server.service, caller, *roles) for caller, roles in CALLERS.items()
        },
        server=server,
        principals={caller: principal_of(caller) for caller in CALLERS},
    )
