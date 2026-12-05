"""``ServiceKit.lookup``: the lookup across types by text, over the toy service (catalogue-port D-14, D-17, D-18)."""

from typing import Any

import pytest

from rdf_persistence import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action, Grant
from rdf_persistence.core.domain.exceptions import BadQuery, NotFound
from tests.scene import Scene, ban_reading
from tests.toy_service import DUNE_BODY, principal_of

pytestmark = pytest.mark.spec("rp-catalogue", "Lookup finds aggregates across types by text")


async def made(scene: Scene, rp_path: str, label: str, **more: Any) -> str:
    """The IRI of an aggregate of ``rp_path`` created with the label ``label`` and the slots ``more``."""
    body = {**(DUNE_BODY if rp_path == "books" else {"description": "d"}), "label": label, **more}
    created = await scene.http.post(
        f"{scene.tenant}/{rp_path}", json=body, headers=scene.headers("ada")
    )
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


async def term_named(scene: Scene, name: str, lang: str = "en", **more: Any) -> str:
    """A term whose label slot, the one the item shows, holds ``name`` in ``lang``."""
    return await made(
        scene, "terms", name, term_labels=[{"@value": name, "@language": lang}], **more
    )


async def looked_up(scene: Scene, text: str, *types: str, limit: int = 20):
    kit = scene.service.kit
    caller = await kit.gate.caller(scene.headers("ada")["Authorization"])
    return await kit.lookup(
        scene.tenant.rsplit("/", 1)[1], caller, text, list(types) or None, limit
    )


def shown(label: Any) -> str:
    """The text of an item's label: a plain value, or the values of a language string."""
    values = label if isinstance(label, list) else [label]
    return "|".join(v["@value"] if isinstance(v, dict) else str(v) for v in values)


def labels(page) -> list[str]:
    return [shown(item.label) for item in page.items]


@pytest.mark.spec(
    "rp-catalogue",
    "Lookup finds aggregates across types by text",
    "exact, then prefix, then the rest",
)
async def test_exact_then_prefix_then_the_rest_and_each_group_alphabetical(scene) -> None:
    for label in ("Children of Atlas", "Atlas Messiah", "Atlas Encyclopedia", "Atlas", "Emma"):
        await made(scene, "books", label)
    page = await looked_up(scene, "atlas", "books")
    assert labels(page) == ["Atlas", "Atlas Encyclopedia", "Atlas Messiah", "Children of Atlas"], (
        "equal, then starts with in order, then contains; no Emma"
    )


async def test_the_limit_stops_the_answer_after_the_best_ones(scene) -> None:
    for label in ("Atlas Messiah", "Atlas", "Children of Atlas"):
        await made(scene, "books", label)
    page = await looked_up(scene, "atlas", "books", limit=2)
    assert labels(page) == ["Atlas", "Atlas Messiah"], "the best two"


@pytest.mark.spec("rp-catalogue", "Lookup finds aggregates across types by text", "across types")
async def test_the_aggregates_of_every_type_are_answered_with_their_type_and_path(scene) -> None:
    book = await made(scene, "books", "Atlas")
    author = await made(scene, "authors", "Atlas Fan Club")
    page = await looked_up(scene, "atlas")
    assert [item.model_dump() for item in page.items] == [
        {"iri": i, "type": t, "rp_path": p, "id": i.rsplit("/", 1)[1], "label": label}
        for i, t, p, label in (
            (book, "Book", "books", "Atlas"),
            (author, "Author", "authors", "Atlas Fan Club"),
        )
    ], "the book (an equal label), then the author, each with its class and path"


@pytest.mark.spec(
    "rp-catalogue", "Lookup finds aggregates across types by text", "narrowed to a type"
)
async def test_a_lookup_narrowed_to_a_type_answers_that_type_only(scene) -> None:
    await made(scene, "books", "Atlas")
    await made(scene, "authors", "Atlas Fan Club")
    assert labels(await looked_up(scene, "atlas", "authors")) == ["Atlas Fan Club"], "authors only"


async def test_a_type_that_is_no_served_path_is_refused_naming_it(scene) -> None:
    with pytest.raises(BadQuery, match="gadgets"):
        await looked_up(scene, "atlas", "gadgets")


@pytest.mark.spec(
    "rp-catalogue",
    "Lookup finds aggregates across types by text",
    "an IRI in another case does not match exactly",
)
@pytest.mark.parametrize(
    ("form", "answered"),
    [
        ("iri", True),
        ("id", True),
        ("iri-with-the-id-in-upper-case", False),
        ("tenant-base-iri", False),
        ("half-of-the-id", False),
    ],
)
async def test_the_iri_matches_exactly_in_full_or_as_a_path_id_and_never_in_part(
    scene, form, answered
) -> None:
    iri = await made(scene, "books", "Emma")
    ident = iri.rsplit("/", 1)[1]
    text = {
        "iri": iri,
        "id": ident,
        "iri-with-the-id-in-upper-case": iri.replace(ident, ident.upper()),
        "tenant-base-iri": iri.rsplit("/books/", 1)[0],
        "half-of-the-id": ident[: len(ident) // 2],
    }[form]
    page = await looked_up(scene, text)
    assert ([item.iri for item in page.items] == [iri]) is answered, f"{form}: {text}"


@pytest.mark.spec("rp-catalogue", "Lookup finds aggregates across types by text", "the IRI first")
async def test_the_iri_comes_before_a_label_that_holds_the_id(scene) -> None:
    iri = await made(scene, "books", "Emma")
    ident = iri.rsplit("/", 1)[1]
    await made(scene, "books", f"{ident} notes")
    page = await looked_up(scene, ident)
    assert [item.iri for item in page.items][0] == iri, "the IRI is first"
    assert len(page.items) == 2, "the book labelled with the id follows"


@pytest.mark.spec(
    "rp-catalogue", "Lookup finds aggregates across types by text", "the IRI in full or compact"
)
async def test_a_compact_iri_is_expanded_into_the_candidates(scene) -> None:
    lookups = scene.service.kit.lookups
    candidates = lookups.candidates(scene.tenant_iri, "lib:Atlas", lookups.scope(None))
    assert "https://example.org/ns/library#Atlas" in candidates, "the full IRI the context gives"


@pytest.mark.spec(
    "rp-catalogue",
    "Lookup finds aggregates across types by text",
    "an exact IRI outside the types asked",
)
async def test_the_iri_of_an_aggregate_outside_the_types_asked_is_not_answered(scene) -> None:
    author = await made(scene, "authors", "Emma")
    assert (await looked_up(scene, author, "books")).items == [], "an author, asked in books"
    assert labels(await looked_up(scene, author, "authors")) == ["Emma"], "in its own type"


@pytest.mark.spec(
    "rp-catalogue",
    "Lookup finds aggregates across types by text",
    "the IRI of a comment is not answered",
)
async def test_the_iri_of_a_comment_is_not_answered(scene) -> None:
    kit = scene.service.kit
    held = GrantSet.model_validate(
        (await scene.http.get(f"{scene.tenant}/grants", headers=scene.headers("ada"))).json()
    )
    annotate = Grant(assignee=principal_of("ada"), target=scene.tenant_iri, action=Action.ANNOTATE)
    scene.access_etag = await scene.set_grants(GrantSet(grants=[*(held.grants or []), annotate]))
    authorised = await kit.require(
        scene.headers("ada")["Authorization"], scene.tenant.rsplit("/", 1)[1], Action.READ
    )
    async with kit.collaboration(authorised) as collaboration:
        comment = await collaboration.comment(scene.book_iri, "see chapter 3")
    assert (await looked_up(scene, comment)).items == [], (
        "a comment is no aggregate of a served type"
    )


@pytest.mark.spec(
    "rp-catalogue", "Lookup finds aggregates across types by text", "every label value in the item"
)
async def test_a_label_in_two_languages_is_shown_whole_and_found_in_either(scene) -> None:
    await made(
        scene,
        "terms",
        "Term A",
        term_labels=[
            {"@value": "Library", "@language": "en"},
            {"@value": "Bibliothèque", "@language": "fr"},
        ],
    )
    for text in ("lib", "BIBLIO"):
        (item,) = (await looked_up(scene, text, "terms")).items
        assert sorted(item.label, key=lambda value: value["@language"]) == [
            {"@value": "Library", "@language": "en"},
            {"@value": "Bibliothèque", "@language": "fr"},
        ], f"every value of the label, tags included, found by {text!r}"


@pytest.mark.spec(
    "rp-catalogue", "Lookup finds aggregates across types by text", "a marked lookup slot"
)
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("reading room", ["Notice"]),
        ("reading", ["Reading list", "Notice"]),
        ("grain", ["Sand"]),
        ("herbert", []),
        ("atlas", ["Children of Atlas", "Aardvark"]),
    ],
    ids=[
        "marked-slot",
        "a-mark-adds-to-the-label",
        "marked-in-a-language",
        "unmarked-slot",
        "label-first",
    ],
)
async def test_a_marked_slot_adds_to_the_labels_and_an_unmarked_one_is_not_read(
    scene, text, expected
) -> None:
    await made(scene, "pamphlets", "Notice", description="Opening hours of the reading room")
    await made(scene, "pamphlets", "Reading list")
    await term_named(scene, "Sand", definition={"@value": "Grain de dune", "@language": "fr"})
    await term_named(scene, "Aardvark", definition={"@value": "An atlas animal", "@language": "en"})
    await term_named(scene, "Children of Atlas")
    page = await looked_up(scene, text, "pamphlets", "terms", "books")
    assert labels(page) == expected, (
        "the scene's own book holds `herbert` in `authors`, no lookup slot"
    )


@pytest.mark.spec(
    "rp-catalogue",
    "What the caller may not read is neither listed nor counted",
    "a hidden book in the lookup",
)
async def test_a_book_a_prohibition_hides_is_not_answered_and_nothing_is_counted(scene) -> None:
    await made(scene, "books", "Atlas")
    hidden = await made(scene, "books", "Atlas Messiah")
    await ban_reading(scene, hidden)
    page = await looked_up(scene, "atlas", "books")
    assert labels(page) == ["Atlas"], "the hidden book is left out"
    assert set(page.model_dump()) == {"items"}, "no count of what was left out"


class Interleaved:
    """The Catalogue of a session, that does ``between`` once the first read has answered."""

    def __init__(self, inner, between) -> None:
        self._inner, self._between = inner, between

    async def lookup(self, plan):
        roots = await self._inner.lookup(plan)
        await self._between()
        return roots

    async def page(self, plan):
        return await self._inner.page(plan)


async def test_a_hit_deleted_between_the_reads_is_dropped_and_a_relabelled_one_shows_its_new_label(
    scene,
) -> None:
    kit = scene.service.kit
    gone, renamed = await made(scene, "books", "Atlas A"), await made(scene, "books", "Atlas B")
    await made(scene, "books", "Atlas C")

    async def between() -> None:
        headers = scene.headers("ada")
        for iri in (gone, renamed):
            url = f"{scene.tenant}/books/{iri.rsplit('/', 1)[1]}"
            etag = (await scene.http.get(url, headers=headers)).headers["etag"]
            if iri == gone:
                done = await scene.http.delete(url, headers={**headers, "If-Match": etag})
            else:
                body = {**DUNE_BODY, "id": iri, "label": "Zeta"}
                done = await scene.http.put(url, json=body, headers={**headers, "If-Match": etag})
            assert done.status_code in (200, 204), done.text

    caller = await kit.gate.caller(scene.headers("ada")["Authorization"])
    access = await kit.gate.tenant_access(caller, scene.tenant.rsplit("/", 1)[1], Action.READ)
    async with kit.session(access.tenant, caller.principal) as session:
        items = await kit.lookups.find(
            Interleaved(session.catalogue, between), caller, access, "atlas", ["books"], 20
        )
    assert [shown(item["label"]) for item in items] == ["Zeta", "Atlas C"], (
        "A is dropped, B is where the first read put it, with the label it has now"
    )


@pytest.mark.spec(
    "rp-catalogue", "Lookup finds aggregates across types by text", confidence="medium"
)
@pytest.mark.parametrize(
    ("text", "limit"),
    [("", 20), ("x" * 201, 20), ("atlas", 0), ("atlas", 201)],
    ids=["empty-text", "text-too-long", "limit-below", "limit-above"],
)
async def test_a_text_or_limit_out_of_bounds_is_refused(scene, text, limit) -> None:
    with pytest.raises(BadQuery):
        await looked_up(scene, text, limit=limit)


async def test_a_caller_with_no_read_on_the_tenant_is_refused(scene) -> None:
    kit = scene.service.kit
    caller = await kit.gate.caller(scene.headers("omar")["Authorization"])
    with pytest.raises(NotFound):
        await kit.lookup(scene.tenant.rsplit("/", 1)[1], caller, "atlas", None, 20)
