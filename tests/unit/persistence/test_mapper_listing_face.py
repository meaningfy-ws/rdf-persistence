"""The face test of the mapper and the listings (#862, as split-the-session D-8): their public face,
as literals, taken on ``develop`` before the split.

The classes are imported from the package root, which the split does not move, so this file needs
no edit when a class changes module. ``face_of`` and ``differences`` are the shared face helpers.
"""

import pytest

from rdf_persistence import Listings, Mapper, UnitOfWork
from tests.face_helpers import REQ, SELF, K, P, differences, face_of

pytestmark = pytest.mark.spec(
    "rp-package-boundaries",
    "A session's concerns live in their own modules behind one face",
    "the face keeps its members",
)

MAPPER_FACE = {
    "__init__": (
        "method",
        (
            SELF,
            ("view", P, REQ),
            ("models", P, REQ),
            ("limits", K, "None"),
            ("expand_iri", K, "None"),
        ),
    ),
    "expanded": ("method", (SELF, ("obj", P, REQ))),
    "max_roots": ("property", ()),
    "is_root": ("method", (SELF, ("cls", P, REQ))),
    "to_triples": ("method", (SELF, ("obj", P, REQ))),
    "to_graph": ("method", (SELF, ("obj", P, REQ))),
    "served": ("method", (SELF, ("command", P, REQ))),
    "value_to_graph": ("method", (SELF, ("obj", P, REQ), ("root", P, REQ))),
    "from_graph": (
        "method",
        (SELF, ("cls", P, REQ), ("iri", P, REQ), ("graph", P, REQ), ("graph_iri", P, REQ)),
    ),
    "value_from_graph": ("method", (SELF, ("cls", P, REQ), ("graph", P, REQ), ("root", P, REQ))),
}

UNIT_OF_WORK_FACE = {
    "__init__": ("method", (SELF, ("session", P, REQ), ("mapper", P, REQ), ("served", K, "None"))),
    "get": ("async method", (SELF, ("cls", P, REQ), ("iri", P, REQ))),
    "add": ("method", (SELF, ("obj", P, REQ))),
    "remove": ("method", (SELF, ("obj", P, REQ))),
    "discard": ("method", (SELF, ("iri", P, REQ))),
    "version": ("method", (SELF, ("iri", P, REQ))),
    "commit": ("async method", (SELF, ("batches", K, "False"), ("also", K, "None"))),
}

LISTINGS_FACE = {
    "__init__": (
        "method",
        (SELF, ("view", P, REQ), ("database", P, "<DatabaseKind.TENANT: 'tenant'>")),
    ),
    "served_root": ("method", (SELF, ("name", P, REQ))),
    "plan": (
        "method",
        (
            SELF,
            ("cls", P, REQ),
            ("request", P, REQ),
            ("hidden", P, "()"),
            ("expand_iri", K, "None"),
        ),
    ),
}


@pytest.mark.parametrize(
    ("subject", "expected"),
    [
        pytest.param(Mapper, MAPPER_FACE, id="Mapper"),
        pytest.param(UnitOfWork, UNIT_OF_WORK_FACE, id="UnitOfWork"),
        pytest.param(Listings, LISTINGS_FACE, id="Listings"),
    ],
)
def test_the_mapper_and_listing_faces_are_the_recorded_literals(subject, expected):
    assert not differences(face_of(subject), expected), differences(face_of(subject), expected)
