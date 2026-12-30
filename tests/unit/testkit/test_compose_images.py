"""Every image of the test compose file is pinned by digest (D-8, DEC-9)."""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

import rdf_persistence.testkit.containers as containers_package

pytestmark = pytest.mark.spec("rp-developer-checks", "The checks give the same answer on every run")

_COMPOSE = Path(containers_package.__file__).parent / "compose.yaml"
_DIGEST_REFERENCE = r"^[^@\s]+@sha256:[0-9a-f]{64}$"
_DIGEST = "a" * 64


def unpinned_services(compose: dict[str, Any]) -> list[str]:
    """Names of the services whose image is not a digest reference.

    A service with a ``build:`` section is exempt, and so is a service that reuses the image
    such a service builds (``fuseki-b``): a locally built image has no digest.
    """
    services = compose["services"]
    built = {s.get("image") for s in services.values() if "build" in s}
    return sorted(
        name
        for name, service in services.items()
        if "build" not in service
        and service.get("image") not in built
        and not re.fullmatch(_DIGEST_REFERENCE, str(service.get("image", "")))
    )


_ANCHORED = yaml.safe_load(
    f"""
services:
  a:
    image: &postgres_image postgres@sha256:{_DIGEST}
  b:
    image: *postgres_image
"""
)


@pytest.mark.spec(
    "rp-developer-checks", "The checks give the same answer on every run", confidence="medium"
)
@pytest.mark.parametrize(
    ("compose", "expected"),
    [
        pytest.param(
            {"services": {"redis": {"image": "redis:8"}}}, ["redis"], id="tag-only-is-red"
        ),
        pytest.param(_ANCHORED, [], id="resolved-anchor-passes"),
        pytest.param(
            {"services": {"x": {"image": "x@sha256:abc"}}}, ["x"], id="short-digest-is-red"
        ),
        pytest.param(
            {"services": {"fuseki": {"image": "local/fuseki:5.6.0", "build": {"context": "."}}}},
            [],
            id="locally-built-service-is-exempt",
        ),
        pytest.param(
            {
                "services": {
                    "a": {"image": "local/f:1", "build": {"context": "."}},
                    "b": {"image": "local/f:1"},
                }
            },
            [],
            id="service-reusing-a-built-image-is-exempt",
        ),
    ],
)
def test_unpinned_services(compose: dict[str, Any], expected: list[str]) -> None:
    assert unpinned_services(compose) == expected, (
        "the checker names exactly the services without a digest"
    )


def test_compose_file_images_are_pinned_by_digest() -> None:
    compose = yaml.safe_load(_COMPOSE.read_text(encoding="utf-8"))
    assert unpinned_services(compose) == [], (
        "every image is pinned by digest (a service that builds its image, or reuses one built here, "
        "is exempt: a locally built image cannot carry a digest)"
    )


def test_postgres_health_check_asks_over_tcp() -> None:
    compose = yaml.safe_load(_COMPOSE.read_text(encoding="utf-8"))
    command = compose["services"]["postgres"]["healthcheck"]["test"][-1]
    assert re.search(r"\bpg_isready\b.* -h 127\.0\.0\.1(\s|$)", command), (
        "the check names a TCP host: over the Unix socket it passes on the temporary server of "
        "the first start, which Zitadel cannot reach"
    )
