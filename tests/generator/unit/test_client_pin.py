"""The version the generated client names is the version the client's tests ran with (typed-ts-client D-3, D-7)."""

import json
from pathlib import Path

import pytest

from rdf_persistence_generation.extensions.typescript.files import OPENAPI_FETCH_PIN

LOCK = Path(__file__).parents[3] / "tests" / "client" / "package-lock.json"


@pytest.mark.spec(
    "rp-typescript-client", "A typed client calls every JSON operation the service serves"
)
def test_the_pin_in_the_generated_header_is_the_version_in_the_lock() -> None:
    locked = json.loads(LOCK.read_text(encoding="utf-8"))["packages"]["node_modules/openapi-fetch"][
        "version"
    ]
    assert locked == OPENAPI_FETCH_PIN, (
        f"OPENAPI_FETCH_PIN is {OPENAPI_FETCH_PIN} but {LOCK.name} locks openapi-fetch {locked}"
    )
