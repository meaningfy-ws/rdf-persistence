"""Attacks on ``Aggregates.update`` (graphql-read-write 2.5: INV-4, INV-5, RISK-2)."""

from functools import partial
from pathlib import Path
from uuid import UUID

import pytest
from hypothesis import given, settings
from rdflib import Graph, Literal, URIRef

from rdf_persistence.api.services.documents import Documents
from rdf_persistence.core.domain.exceptions import Conflict, Forbidden, InvalidBody, NotFound
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import assert_isomorphic
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.measures import generate_measures
from tests.toy import GENERATED, TENANT, TOY_SCHEMA, author_iri, book_iri, library, toy_mapper
from tests.unit.api.update_attack_scene import (
    AUTHOR,
    B1,
    DOCS,
    NAMED,
    PUBLISHED,
    World,
    assert_all_stays,
    books,
    chaptered,
    names,
    policy,
    refusal,
    transformers,
)

SPEC = partial(pytest.mark.spec, "rp-graphql-surface", "An update changes only what it names")
pytestmark = SPEC("only the title changes", confidence="medium")

NOTE = URIRef("https://example.org/ns/library#note")
MEASURE = f"{TENANT}/measures/{UUID(int=1)}"


@settings(max_examples=10, deadline=None, derandomize=True)
@pytest.mark.parametrize("transformed", [False, True], ids=["no transformer", "transformer"])
@given(body=books, other=books, chosen=names)
async def test_an_update_is_the_replace_of_the_edited_read(
    transformed: bool, body: dict, other: dict, chosen: set[str]
) -> None:
    """Names nothing: all stays. Names some: as REST's PUT of the edited read."""
    patch = {name: other.get(name) for name in chosen}
    rules = transformers() if transformed else None
    ours, rest, idle = (World(transformers=rules) for _ in range(3))
    graph = await ours.graph_of(body)
    versions = [await world.seed(graph) for world in (ours, rest, idle)]
    before = (await ours.stored())[0]

    await ours.update(patch, versions[0])
    await rest.put_edited_read(patch, versions[1])
    await idle.update({}, versions[2])

    assert_isomorphic(await ours.content(before), await rest.content(before))
    assert_isomorphic(await idle.content(before), idle.content_of(before, before))


@pytest.fixture(scope="module")
def measures(tmp_path_factory: pytest.TempPathFactory) -> Documents:
    schema, generated = generate_measures(tmp_path_factory.mktemp("measures"))
    return Documents(load_schema(schema), generated)


@pytest.mark.parametrize(
    "values",
    [
        {"dec": "1.50", "flt": 1.5, "dbl": 2},
        {"dec": "-100000000000000000000.000000000001", "flt": "1e400", "dbl": -0.0},
        {"dbl": 1e300},
        {"dbl": "INF"},
        {"dbl": "-INF"},
        {"dbl": "NaN"},
        {"dbl": "0.30000000000000004"},
    ],
    ids=str,
)
async def test_numbers_not_named_stay(measures: Documents, values: dict) -> None:
    world = World(measures, measures.aggregates["measures"], MEASURE)

    await assert_all_stays(world, {**NAMED, **values})


async def test_language_strings_of_every_language_stay() -> None:
    both = [{"@value": "one", "@language": "en"}, {"@value": "un", "@language": "fr"}]
    world = World(cls=DOCS.aggregates["terms"], iri=f"{TENANT}/terms/{UUID(int=1)}")

    await assert_all_stays(world, {**NAMED, "term_labels": both, "definition": both[0]})


@pytest.mark.parametrize("transformed", [False, True], ids=["no transformer", "transformer"])
async def test_a_tag_on_a_plain_text_slot_is_lost_only_with_a_transformer(
    transformed: bool,
) -> None:
    """RISK-2: the plain JSON path drops the tag; without it the shape refuses the unnamed slot."""
    world = World(transformers=transformers() if transformed else None)
    graph = await world.graph_of(NAMED)
    [(subject, predicate, _)] = graph.triples((None, None, Literal("d")))
    graph.set((subject, predicate, Literal("d", lang="fr")))  # no shape lets REST store it
    version = await world.seed(graph)

    refused = await refusal(world, {"label": "new"}, version)

    assert (refused or (None,))[0] is (None if transformed else InvalidBody), refused
    kept = (await world.stored())[0].value(URIRef(B1), predicate)
    assert kept == Literal("d", lang=None if transformed else "fr"), "the text, and its tag"


@SPEC("naming a hidden slot")
async def test_every_naming_of_a_hidden_slot_is_refused_with_one_message(tmp_path: Path) -> None:
    said = set()
    for stored in ({"published": "2020-01-01"}, {}):
        for value in ("2001-01-01", "2020-01-01", "nonsense", 5, [], None):
            world = World(policy=policy(tmp_path, PUBLISHED))
            version = await world.seed({**NAMED, **stored})
            said.add(await refusal(world, {"published": value}, version))

    assert said == {(Forbidden, "modify is not permitted")}, "one refusal for all"


PART = {"number": 1, "description": "c"}


CHAPTERS = {**NAMED, "chapters": [{**PART, "notes": [{**NAMED, "text": "t"}]}]}
BARE = {**NAMED, "chapters": [PART]}


@pytest.mark.parametrize("chapters", [[], [PART]], ids=["dropped", "re-minted"])
async def test_a_part_holding_a_hidden_statement_is_not_dropped(
    tmp_path: Path, chapters: list
) -> None:
    world, version, _ = await chaptered(tmp_path, CHAPTERS)

    refused = await refusal(world, {"chapters": chapters}, version)

    assert refused == (Forbidden, "modify is not permitted"), "the hidden note would be lost"


@SPEC("a hidden value is kept")
async def test_a_part_kept_by_its_id_keeps_its_hidden_statements(tmp_path: Path) -> None:
    world, version, part = await chaptered(tmp_path, CHAPTERS)
    before = (await world.stored())[0]

    await world.update({"chapters": [{**PART, "id": part}]}, version)

    assert_isomorphic(await world.content(before), world.content_of(before, before))


@SPEC("naming a hidden slot")
@pytest.mark.parametrize(
    "value", [[{**NAMED, "text": "new"}], [], None], ids=["a value", "empty", "null"]
)
async def test_a_hidden_slot_named_inside_a_part_tells_nothing(
    tmp_path: Path, value: list | None
) -> None:
    said = []
    for body in (CHAPTERS, BARE):
        world, version, part = await chaptered(tmp_path, body)
        patch = {"chapters": [{**PART, "id": part, "notes": value}]}
        said.append(await refusal(world, patch, version))

    assert said[0] == said[1], "the answer is the same whether or not a value is stored"


async def test_a_hidden_part_id_cannot_be_taken(tmp_path: Path) -> None:
    world, version, part = await chaptered(tmp_path, CHAPTERS)
    [hidden] = (await world.stored())[0].objects(URIRef(part), NOTE)
    patch = {"chapters": [{**PART, "id": part}, {**PART, "id": str(hidden)}]}

    refused = await refusal(world, patch, version)

    assert refused == (InvalidBody, f"{hidden} is not a part of the aggregate {B1}")


DEAD_AUTHOR, DEAD_BOOK = author_iri(9), book_iri(9)
PRINTED = {"type": "PrintFormat", "description": "p", "printed_by": DEAD_AUTHOR}
ABOUT = {**PART, "notes": [{**NAMED, "text": "t", "about": DEAD_BOOK}]}


@pytest.mark.parametrize(
    ("held_in", "patch"),
    [
        ({"written_by": DEAD_AUTHOR}, {"written_by": None, "formats": [PRINTED]}),
        ({"sequel_of": DEAD_BOOK}, {"sequel_of": None, "chapters": [ABOUT]}),
    ],
    ids=["author to a format", "sequel to a note"],
)
async def test_a_dead_reference_moved_to_another_slot_is_checked(
    held_in: dict, patch: dict
) -> None:
    world = World()
    version = await world.seed({**NAMED, **held_in})

    refused = await refusal(world, patch, version)

    assert (refused or (None,))[0] is InvalidBody, f"a new reference: {refused}"


async def test_a_dead_reference_named_again_in_its_slot_is_kept() -> None:
    world = World()
    version = await world.seed({**NAMED, "written_by": DEAD_AUTHOR})

    assert await refusal(world, {"written_by": DEAD_AUTHOR}, version) is None


@SPEC("a version newer than the one merged")
@pytest.mark.parametrize("protected", [False, True], ids=["no guard", "a slot rule"])
@pytest.mark.parametrize("deletes", [False, True], ids=["another write", "a delete"])
async def test_a_write_between_the_read_and_the_commit_wins(
    tmp_path: Path, protected: bool, deletes: bool
) -> None:
    world = World(policy=policy(tmp_path, PUBLISHED) if protected else None)
    version = await world.seed(NAMED)
    session = world.open(world.guard())
    read = session.stored_graph
    after: set = set()

    async def read_then_lose(iri: str) -> Stored:
        found = await read(iri)
        if not after:
            if deletes:
                await world.open().remove(iri, version)
            else:
                theirs = await world.graph_of({**NAMED, "label": "Theirs"})
                await world.open().replace_graph(iri, list(theirs), version)
            after.update(await world.quads())
        return found

    session.stored_graph = read_then_lose  # type: ignore[method-assign]

    with pytest.raises((Conflict, NotFound)):
        await world.update({"label": "Mine"}, version, session)

    assert await world.quads() == after, "nothing written, no activity"


@pytest.mark.parametrize("patch", [{}, {"city": "Bruges"}], ids=["nothing", "the city"])
async def test_the_tenant_root_is_updated_in_its_meta_graph(patch: dict) -> None:
    world = World(cls=DOCS.tenant_root, iri=TENANT)
    await world.store.create_dataset(FAKE_DATABASE)
    await world.open().add_graph(TENANT, toy_mapper().to_triples(library()))
    before, graph_iri, version = await world.stored()

    await world.update(patch, version)

    after, again, _ = await world.stored()
    city = after.value(URIRef(TENANT), URIRef("http://schema.org/addressLocality"))
    assert again == graph_iri, "the same graph"
    assert str(city) == patch.get("city", "Ghent"), "the city"
    assert set(before.predicates()) <= set(after.predicates()), "nothing is lost"


async def test_another_classes_iri_is_not_found() -> None:
    world = World(iri=AUTHOR)
    await world.store.create_dataset(FAKE_DATABASE)
    graph: Graph = await world.graph_of(NAMED, AUTHOR, DOCS.aggregates["authors"])
    await world.open().add_graph(AUTHOR, list(graph))

    with pytest.raises(NotFound):
        await world.update({}, (await world.stored())[2])


async def test_a_null_identifier_is_refused_as_rest_refuses_it() -> None:
    world = World()
    version = await world.seed(NAMED)

    with pytest.raises(InvalidBody) as rest:
        await world.replace({**NAMED, "id": None}, version)

    assert await refusal(world, {"id": None}, version) == (InvalidBody, str(rest.value))


@pytest.mark.parametrize("patch", [{}, {"label": "new"}], ids=["names nothing", "names the label"])
async def test_a_document_rest_accepts_can_be_updated(patch: dict) -> None:
    """The bound counts what a client sends, not the context the service adds."""
    limits = LimitSettings(max_document_nodes=20)
    documents = Documents(load_schema(TOY_SCHEMA), GENERATED, limits=limits)
    world = World(documents, documents.aggregates["books"])
    await world.store.create_dataset(FAKE_DATABASE)
    graph = await world.graph_of({**NAMED, "authors": ["a", "b"]})
    await world.open().add_graph(B1, list(graph))
    await world.put_edited_read(patch, (await world.stored())[2])  # REST accepts it

    refused = await refusal(world, patch, (await world.stored())[2])

    assert refused is None, "REST's PUT of the same edit passed"
