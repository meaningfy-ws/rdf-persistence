"""``TermMap`` restates pyld's IRI expansion for ``Documents`` (D-8, T10): same answer as pyld, no pyld call."""

import json
from pathlib import Path

import pytest

from rdf_persistence.persistence.services import jsonld as one_path
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import TermMap
from rdf_persistence.persistence.services.jsonld import LOADER, expand_id, expand_key, term_map

pytestmark = pytest.mark.spec(
    "rp-service-api", "Concurrent requests never fail on the JSON-LD processor"
)

PROBE = "urn:rdf-persistence:probe"  # a property no context maps: it keeps the probe node from being dropped
NO_BASE = {**LOADER, "base": None}
ROOT = Path(__file__).parents[3]
CONTEXTS = [
    ROOT / "tests/fixtures/library/domain/generated/context.jsonld",
    ROOT / "rdf_persistence/core/domain/generated/context.jsonld",
]


def _cases() -> list:
    """One case per context: its map, its context and every value the table checks."""
    cases = []
    for path in CONTEXTS:
        context = json.loads(path.read_text(encoding="utf-8"))["@context"]
        terms = term_map(context)
        prefixes = [name for name, d in terms.term_definitions.items() if d.usable_as_prefix]
        values = [
            *terms.term_definitions,
            *(f"{prefix}:x" for prefix in prefixes),
            *(f"{prefix}://x" for prefix in prefixes[:2]),
            "zz:x",
            "_:b0",
            "http://x.org/a",
            "plain",
        ]
        cases.append(pytest.param(context, terms, values, id=path.parent.parent.parent.name))
    return cases


@pytest.mark.parametrize(("context", "terms", "values"), _cases())
def test_the_term_map_answers_as_pyld_does(
    context: dict, terms: TermMap, values: list[str]
) -> None:
    assert any(d.usable_as_prefix for d in terms.term_definitions.values()), (
        "the domain context declares prefixes: the table checks nothing without them"
    )
    for value in values:
        expanded = one_path.expand({"@context": context, "@id": value, PROBE: "x"}, NO_BASE)
        pyld_id = expanded[0].get("@id") if expanded else None
        want_id = pyld_id if isinstance(pyld_id, str) else value
        assert expand_id(terms, value) == want_id, f"expand_id({value!r}) differs from pyld's"
        definition = terms.term_definitions.get(value)
        mapped = (definition.iri if definition else None) or ""
        # pyld raises on a term mapped to a keyword: D-8's rule, directly
        if mapped.startswith("@"):
            assert expand_key(terms, value) == mapped, f"expand_key({value!r}) is its keyword"
            continue
        node = one_path.expand({"@context": context, value: 0}, LOADER)
        keys = [key for member in node for key in member]
        assert expand_key(terms, value) == (keys[0] if keys else None), (
            f"expand_key({value!r}) differs from pyld's"
        )


@pytest.fixture
def terms() -> TermMap:
    return term_map({"ex": "http://ex.org/", "id": "@id", "nope": None})


@pytest.mark.parametrize(
    ("key", "want"),
    [
        ("@id", "@id"),  # a keyword is itself
        ("@type", "@type"),
        ("@default", "@default"),  # a keyword of pyld's own list (W1)
        ("@prefix", None),  # a context keyword that is not in pyld's list (W1)
        ("@foo", None),  # any other @word is no predicate
        ("id", "@id"),  # a term mapped to a keyword
        ("nope", None),  # a term mapped to null
        ("ex:a", "http://ex.org/a"),  # a prefix
        ("_:b", "_:b"),  # a blank node label
        ("ex://a", "ex://a"),  # an absolute IRI whose suffix starts //
        ("urn:x", "urn:x"),  # an absolute IRI, no such prefix
        ("a,b:x", "a,b:x"),  # pyld's scheme class `+-.` is a range that holds `,` (W2)
        ("plain", None),  # no vocab
    ],
)
def test_the_keyword_and_edge_keys_follow_the_rule(
    terms: TermMap, key: str, want: str | None
) -> None:
    assert expand_key(terms, key) == want, f"expand_key({key!r})"


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("ex:a", "http://ex.org/a"),
        ("_:b0", "_:b0"),
        ("ex://a", "ex://a"),
        ("zz:x", "zz:x"),
        ("@id", "@id"),
        ("id", "id"),
        (":a", ":a"),  # the colon is the first character: no prefix
    ],
)
def test_expand_id_leaves_what_no_prefix_expands(terms: TermMap, text: str, want: str) -> None:
    assert expand_id(terms, text) == want, f"expand_id({text!r})"


@pytest.mark.parametrize("vocab", ["http://v.org/", ""])  # pyld resolves an empty vocab (W3)
def test_a_vocab_expands_a_bare_key(vocab: str) -> None:
    context = {"@vocab": vocab}
    (node,) = one_path.expand({"@context": context, "plain": 0}, LOADER)
    assert expand_key(term_map(context), "plain") == next(iter(node)), f"@vocab {vocab!r}"
