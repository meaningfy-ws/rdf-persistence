"""``TermMap`` restates pyld's IRI expansion for ``Documents`` (D-8, T10): same answer as pyld, no pyld call."""

import json
from pathlib import Path

import pytest

from rdf_persistence.persistence.services import jsonld as one_path
from rdf_persistence.persistence.services.jsonld import LOADER, TermMap, term_map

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
        prefixes = list(terms.prefixes)
        values = [
            *terms.terms,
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
    assert terms.prefixes, (
        "the domain context declares prefixes: the table checks nothing without them"
    )
    for value in values:
        expanded = one_path.expand({"@context": context, "@id": value, PROBE: "x"}, NO_BASE)
        pyld_id = expanded[0].get("@id") if expanded else None
        want_id = pyld_id if isinstance(pyld_id, str) else value
        assert terms.expand_id(value) == want_id, f"expand_id({value!r}) differs from pyld's"
        mapped = terms.terms.get(value) or ""
        # pyld raises on a term mapped to a keyword: D-8's rule, directly
        if mapped.startswith("@"):
            assert terms.expand_key(value) == terms.terms[value], (
                f"expand_key({value!r}) is its keyword"
            )
            continue
        node = one_path.expand({"@context": context, value: 0}, LOADER)
        keys = [key for member in node for key in member]
        assert terms.expand_key(value) == (keys[0] if keys else None), (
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
        ("@foo", None),  # any other @word is no predicate
        ("id", "@id"),  # a term mapped to a keyword
        ("nope", None),  # a term mapped to null
        ("ex:a", "http://ex.org/a"),  # a prefix
        ("_:b", "_:b"),  # a blank node label
        ("ex://a", "ex://a"),  # an absolute IRI whose suffix starts //
        ("urn:x", "urn:x"),  # an absolute IRI, no such prefix
        ("plain", None),  # no vocab
    ],
)
def test_the_keyword_and_edge_keys_follow_the_rule(
    terms: TermMap, key: str, want: str | None
) -> None:
    assert terms.expand_key(key) == want, f"expand_key({key!r})"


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
    assert terms.expand_id(text) == want, f"expand_id({text!r})"


def test_a_vocab_expands_a_bare_key() -> None:
    assert term_map({"@vocab": "http://v.org/"}).expand_key("plain") == "http://v.org/plain"
