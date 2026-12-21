"""The testkit serves an application on a loopback port (needs 127.0.0.1 only; no container)."""

import socket
import threading
import time

import httpx
import pytest
from fastapi import FastAPI

from rdf_persistence.testkit import LoopbackError, serve_on_loopback
from tests.toy_service import ToyService

pytestmark = pytest.mark.slow


def _refused(port: int) -> bool:
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", port)) != 0


@pytest.mark.spec(
    "rp-testkit",
    "The testkit serves an application on a loopback port",
    "an installed service over HTTP",
)
def test_an_installed_service_is_served_then_stopped() -> None:
    before = {t.name for t in threading.enumerate()}
    with serve_on_loopback(lambda: ToyService().app) as server:
        answer = httpx.get(f"{server.base_url}/openapi.json")
        port = int(server.base_url.rsplit(":", 1)[1])
        assert answer.status_code == 200, "the document is served"
        assert answer.json() == server.app.openapi(), "it is the application's document"
    assert _refused(port), "nothing listens on the port after the exit"
    assert {t.name for t in threading.enumerate()} <= before, "the server thread is gone"


@pytest.mark.spec(
    "rp-testkit",
    "The testkit serves an application on a loopback port",
    "an application that fails to build",
)
def test_a_build_that_raises_is_named() -> None:
    def build() -> object:
        raise ValueError("bad")

    with pytest.raises(LoopbackError, match="ValueError: bad"), serve_on_loopback(build):  # type: ignore[arg-type]
        pytest.fail("the body must not run")


@pytest.mark.spec(
    "rp-testkit",
    "The testkit serves an application on a loopback port",
    "a server that does not start in time",
)
def test_a_server_that_starts_late_names_the_port() -> None:
    def build() -> object:
        time.sleep(0.3)  # the spec's own delay: past the ceiling, short of twice it
        return FastAPI()

    with (
        pytest.raises(LoopbackError, match=r"127\.0\.0\.1:\d+"),
        serve_on_loopback(build, ceiling=0.2),
    ):  # type: ignore[arg-type]
        pytest.fail("the body must not run")
