"""Write transformers through the service wiring (generic-write-contract PD-6, DEC-9)."""

from typing import Any

import pytest

from tests.toy_service import ToyService


def derive(old: Any, new: Any, who: Any, reader: Any) -> None:
    return None


@pytest.mark.parametrize(
    ("key", "refused"),
    [
        ("Library", True),  # the tenant root: no generic route writes it
        ("Scan", True),  # a class the consumer writes through a session
        ("Book", False),  # a class a generic route writes
    ],
)
def test_a_key_no_generic_route_writes_stops_the_start_up_naming_it(
    key: str, refused: bool
) -> None:
    if refused:
        with pytest.raises(ValueError, match=key):
            ToyService(write_transformers={key: [derive]})
    else:
        ToyService(write_transformers={key: [derive]})
