"""A service over real HTTP on 127.0.0.1, in a thread of the test (typed-ts-client D-7, react-layer D-10).

The service is built inside the server's thread, so its fakes and the server share one event loop.
The client lane (``tests/integration/client/``) and the ``ui`` lane (``tests/integration/ui/``) both
serve the toy this way; ``serve_on_loopback`` is the fixture body, ``start_on_loopback`` the handle
a caller that needs the built service (the client lane, for its tokens) keeps. Both delegate to
``rdf_persistence.testkit.serve_on_loopback`` and turn its ``LoopbackError`` into a test failure.
"""

from collections.abc import Callable, Iterator
from contextlib import ExitStack
from dataclasses import dataclass, field

import pytest

from rdf_persistence.testkit import LoopbackError
from rdf_persistence.testkit import serve_on_loopback as serve_app
from tests.toy_service import ToyService

START_CEILING_SECONDS = 10.0


@dataclass
class Loopback:
    """A started server: where it listens, the service behind it and what stops it."""

    base_url: str
    service: ToyService
    stack: ExitStack = field(repr=False)

    def shutdown(self) -> None:
        try:
            self.stack.close()
        except LoopbackError as error:
            pytest.fail(str(error))


def start_on_loopback(
    build: Callable[[], ToyService] = ToyService, ceiling: float = START_CEILING_SECONDS
) -> Loopback:
    """Serve the service ``build`` makes on a free loopback port; fail naming the port if it does not start."""
    built: list[ToyService] = []

    def app():  # the service stays here for the caller, who needs its tokens
        built.append(build())
        return built[0].app

    stack = ExitStack()
    try:
        server = stack.enter_context(serve_app(app, ceiling))
    except LoopbackError as error:
        pytest.fail(str(error))
    return Loopback(base_url=server.base_url, service=built[0], stack=stack)


def serve_on_loopback(build: Callable[[], ToyService] = ToyService) -> Iterator[str]:
    """A fixture body: serve the service ``build`` makes, yield its base URL, stop it afterwards."""
    server = start_on_loopback(build)
    try:
        yield server.base_url
    finally:
        server.shutdown()
