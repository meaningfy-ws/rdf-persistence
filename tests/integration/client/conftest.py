"""The fixture of the client lane: the loopback toy of ``loopback.py``, one per module (typed-ts-client D-7)."""

from collections.abc import Iterator

import pytest

from tests.integration.client.loopback import RunningToy, client_toy, start_toy


@pytest.fixture(scope="module")
def toy_server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[RunningToy]:
    folder = tmp_path_factory.mktemp("client-toy")
    running = start_toy(build=lambda: client_toy(folder))
    yield running
    running.shutdown()
