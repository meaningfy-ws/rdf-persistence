"""The mapper between generated objects and the graph of an aggregate (PD-7, PD-7a, PD-8a, PD-10)."""

import json
from datetime import UTC, datetime
from functools import cache
from uuid import UUID

import pytest
import yaml
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from pydantic import BaseModel
from rdflib import RDF, BNode, Graph, Literal, URIRef

from rdf_persistence import generated_models
from rdf_persistence.access.domain.generated.rp_access import Action, Grant, Prohibition
from rdf_persistence.discussion.domain.generated.rp_discussion import Comment, Motivation
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.persistence.services.mapper import Mapper, new_part
from rdf_persistence.provenance.domain.generated.rp_provenance import (
    Activity,
    Generation,
    Invalidation,
    Replace,
)
from rdf_persistence.reference_collections.domain.generated.rp_collections import (
    MembershipRule,
    SlotEquality,
)
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.schema_annotations import is_bookkeeping, is_internal
from rdf_persistence.testkit import assert_isomorphic
from rdf_persistence.workflow.domain.generated.rp_workflow import Transition, Workflow
from rdf_persistence_generation.testkit.conformance import Conformance
from rdf_persistence_generation.testkit.strategies import aggregate
from tests.fixtures.library.domain.generated.books import Book, Chapter, Genre, Note, Shelf
from tests.fixtures.library.domain.generated.library import Library
from tests.fixtures.library.domain.generated.library_access import LibraryAccess
from tests.fixtures.library.domain.generated.scans import Scan
from tests.fixtures.library.domain.generated.templates import Template
from tests.toy import (
    ADA,
    MODULES,
    TENANT,
    TOY_SCHEMA,
    book_iri,
    dune,
    shelf,
    shelf_iri,
    template,
    toy_mapper,
    toy_mapper_limited,
)
from tests.toy import access as toy_access

pytestmark = pytest.mark.spec("rp-aggregate-store", confidence="medium")

SCHEMA = URIRef("http://schema.org/")
LIB = "https://example.org/ns/library#"
RP = "https://meaningfy.ws/ns/rdf-persistence#"
PROV = "http://www.w3.org/ns/prov#"
OA = "http://www.w3.org/ns/oa#"
ROOT_CLASSES = {"Book": Book, "Scan": Scan, "Library": Library, "LibraryAccess": LibraryAccess}


def storage_of(cls: type[BaseModel], iri: str) -> URIRef:
    """The named graph that holds the root: the meta graph for the tenant root, else its own graph."""
    return DEFAULT_IRIS.meta(iri) if cls is Library else graph_iri(iri)


# deterministic examples, no deadline: building the strategies is slow the first time
DRAWN = settings(
    max_examples=20, deadline=None, derandomize=True, suppress_health_check=list(HealthCheck)
)


@cache
def toy() -> Conformance:
    """Opened once, not a fixture, so that Hypothesis does not print it into a failure."""
    return Conformance.of(TOY_SCHEMA)


def tracking_names(cls: type[BaseModel]) -> list[str]:
    view = toy_mapper().view
    return [s.name for s in view.class_induced_slots(cls.__name__) if is_bookkeeping(s)]


def untracked(obj: BaseModel) -> BaseModel:
    """``obj`` without the tracking slots, which the mapper does not write."""
    return obj.model_copy(update={name: None for name in tracking_names(type(obj))})


def canonical(value: object) -> object:
    """JSON of an object with every list sorted: RDF keeps no order among the values of a slot."""
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="json", exclude_none=True)
    if isinstance(value, dict):
        return {k: canonical(item) for k, item in value.items()}
    if isinstance(value, list):
        return sorted(
            (canonical(item) for item in value), key=lambda i: json.dumps(i, sort_keys=True)
        )
    return value


def skolemised(graph: Graph, root: str) -> Graph:
    """What the session does to blank nodes before it writes (PD-8a)."""
    return graph.skolemize(
        authority="https://example.org", basepath=f"{root}/graph/.well-known/genid/"
    )


@pytest.mark.parametrize("name", list(ROOT_CLASSES))
@DRAWN
@given(data=st.data())
def test_an_aggregate_survives_the_graph_unchanged(name: str, data: st.DataObject) -> None:
    obj = data.draw(aggregate(toy(), name))
    mapper = toy_mapper()
    graph = mapper.to_graph(obj)
    back = mapper.from_graph(
        ROOT_CLASSES[name], obj.id, graph, storage_of(ROOT_CLASSES[name], obj.id)
    )
    assert canonical(back) == canonical(untracked(obj)), "an object differs after the graph"


@DRAWN
@given(data=st.data())
def test_a_graph_with_skolemised_blank_nodes_gives_the_same_object(data: st.DataObject) -> None:
    obj = data.draw(aggregate(toy(), "LibraryAccess"))
    mapper = toy_mapper()
    graph = skolemised(mapper.to_graph(obj), obj.id)
    back = mapper.from_graph(LibraryAccess, obj.id, graph, graph_iri(obj.id))
    assert canonical(back) == canonical(untracked(obj)), "skolem IRIs nest back as owned parts"


@pytest.mark.parametrize("name", list(ROOT_CLASSES))
@DRAWN
@given(data=st.data())
def test_the_graph_is_the_one_the_generated_context_gives(name: str, data: st.DataObject) -> None:
    """Mapper and context agree on predicates, types, enum meanings and references."""
    obj = data.draw(aggregate(toy(), name))
    view = toy_mapper().view
    internal = {
        URIRef(view.get_uri(s, expand=True))
        for c in view.all_classes()
        for s in view.class_induced_slots(c)
        if is_internal(s)
    }
    by_context = toy().graph_of(obj, name)
    expected = Graph()
    for s, p, o in by_context:
        if p not in v.BOOKKEEPING_PREDICATES:
            expected.add((s, p, o))
    actual = Graph()
    for s, p, o in toy_mapper().to_graph(obj):
        if p not in internal:
            actual.add((s, p, o))
    assert_isomorphic(actual, expected)


def test_owned_parts_are_nested_and_typed():
    iri = book_iri(1)
    graph = toy_mapper().to_graph(dune(iri))
    chapters = list(graph.objects(URIRef(iri), URIRef("https://example.org/ns/library#chapter")))
    assert len(chapters) == 2, "each chapter hangs from the root"
    assert all(
        (c, RDF.type, URIRef("http://purl.org/ontology/bibo/Chapter")) in graph for c in chapters
    ), "every chapter is stored typed"
    assert all(str(c).startswith(f"{iri}/parts/") for c in chapters), "minted under the root"
    note = next(graph.objects(chapters[0], URIRef("https://example.org/ns/library#note")))
    assert (note, URIRef("http://schema.org/text"), Literal("a note")) in graph, "notes nest too"


@pytest.mark.spec(
    "rp-tenancy", "The application keeps its own aggregates outside any tenant", confidence="medium"
)
def test_an_application_class_round_trips_through_the_mapper():
    """TC-14: the generated ``Template`` has a label and survives the graph."""
    iri = "https://example.org/app/templates/" + str(UUID(int=1))
    obj = template(iri)
    assert "label" in Template.model_fields, "the generated Template has a label"
    mapper = toy_mapper()
    graph = mapper.to_graph(obj)
    assert (URIRef(iri), RDF.type, URIRef("https://example.org/ns/library#Template")) in graph, (
        "the graph types the root with the Template class"
    )
    back = mapper.from_graph(Template, iri, graph, graph_iri(iri))
    assert canonical(back) == canonical(untracked(obj)), "the template differs after the graph"


@pytest.mark.spec(
    "rp-generation",
    "A slot named by a Python keyword keeps its schema name on the wire",
    "A part's `class` slot is written and read",
)
def test_a_slot_named_after_a_python_keyword_is_written_and_read_under_its_own_name():
    """DEC-1: the note's ``class`` slot is the field ``class_``; the graph says ``lib:class`` (T2)."""
    iri = book_iri(3)
    kinds = ["https://example.org/kinds/a", "https://example.org/kinds/b"]
    chapter = new_part(Chapter, iri, number=1, notes=[new_part(Note, iri, label="n", class_=kinds)])
    book = dune(iri, chapters=0).model_copy(update={"chapters": [chapter]})
    mapper = toy_mapper()
    graph = mapper.to_graph(book)
    written = {str(o) for o in graph.objects(None, URIRef(f"{LIB}class"))}
    assert written == set(kinds), "the graph holds each class under lib:class"
    back = mapper.from_graph(Book, iri, graph, graph_iri(iri))
    assert canonical(back) == canonical(untracked(book)), "the book differs after the graph"


def test_an_enum_is_stored_as_its_meaning_iri_and_read_back_as_its_value():
    iri = book_iri(2)
    mapper = toy_mapper()
    graph = mapper.to_graph(dune(iri))
    assert (URIRef(iri), URIRef(f"{SCHEMA}genre"), URIRef(f"{SCHEMA}Fiction")) in graph, (
        "the enum is stored as its meaning IRI"
    )
    assert mapper.from_graph(Book, iri, graph, graph_iri(iri)).genre == Genre.FICTION.value, (
        "the enum reads back as its value"
    )


def test_a_reference_to_another_aggregate_is_an_iri_not_a_node_description():
    scan = Scan(
        id=f"{TENANT}/scans/{UUID(int=1)}", label="Scan", description="d", scan_of=book_iri(3)
    )
    mapper = toy_mapper()
    graph = mapper.to_graph(scan)
    target = URIRef(book_iri(3))
    assert (URIRef(scan.id), URIRef(f"{SCHEMA}exampleOfWork"), target) in graph, (
        "the reference is stored as an IRI"
    )
    assert (target, RDF.type, None) not in graph, "the referenced book is not described here"
    assert mapper.from_graph(Scan, scan.id, graph, graph_iri(scan.id)).scan_of == book_iri(3), (
        "the reference reads back as the other aggregate's IRI"
    )


def test_a_book_keeps_its_shelf_and_its_prequel_as_plain_references():
    on, prequel = shelf(shelf_iri(1)).id, book_iri(1)
    book = dune(book_iri(2)).model_copy(update={"shelf": on, "sequel_of": prequel})
    mapper = toy_mapper()
    graph = mapper.to_graph(book)
    assert (URIRef(book.id), URIRef(f"{LIB}shelf"), URIRef(on)) in graph, (
        "the shelf is a plain link"
    )
    assert (URIRef(on), RDF.type, None) not in graph, "the shelf is not described here"
    back = mapper.from_graph(Book, book.id, graph, graph_iri(book.id))
    assert (back.shelf, back.sequel_of) == (on, prequel), "the same IRIs come back"
    path = mapper.view.get_class(Shelf.__name__).annotations["rp_path"].value
    assert path == "shelves", "the shelf is a root with its own collection path"


@pytest.mark.spec(
    "rp-reference-collections", "Membership can be given by a stored rule", confidence="medium"
)
def test_a_shelf_with_members_and_a_rule_round_trips_and_is_typed_by_its_own_class_only():
    """TC-14: the rule is an owned part with no identifier; the mixin's class is not written."""
    rule = MembershipRule(
        rule_equalities=[SlotEquality(equals_slot="genre", equals_value="poetry")]
    )
    iri = shelf_iri(1)
    on = shelf(iri).model_copy(
        update={"member_class": "Book", "has_part": [book_iri(1)], "membership_rule": rule}
    )
    mapper = toy_mapper()
    graph = mapper.to_graph(on)
    rules = list(graph.objects(URIRef(iri), URIRef(f"{RP}membershipRule")))
    assert len(rules) == 1, "the shelf has one rule"
    assert isinstance(rules[0], BNode), "and the rule is a part of the shelf, with no IRI yet"
    skolem = skolemised(graph, iri)
    assert (URIRef(iri), RDF.type, URIRef(f"{LIB}Shelf")) in skolem, "the shelf's own class"
    assert (URIRef(iri), RDF.type, URIRef(f"{PROV}Collection")) not in skolem, "a mixin: no type"
    assert str(next(skolem.objects(URIRef(iri), URIRef(f"{RP}membershipRule")))).startswith(
        f"{iri}/graph/.well-known/genid/"
    ), "the rule is a skolem node in the shelf's graph"
    back = mapper.from_graph(Shelf, iri, skolem, graph_iri(iri))
    assert untracked(back) == untracked(on), "the same shelf comes back"


@pytest.mark.spec("rp-discussion", "A comment can be posted on any aggregate")
def test_a_comment_with_every_slot_round_trips_typed_as_a_web_annotation():
    """The motivation is stored as the enum's IRI, the type is oa:Annotation (PD-10)."""
    iri = f"{TENANT}/rp-comments/{UUID(int=1)}"
    comment = Comment(
        id=iri,
        has_target=book_iri(1),
        body_value="Check the second chapter.",
        motivated_by=Motivation.REPLYING,
        comment_audience=["librarian", "reader"],
        comment_references=[book_iri(2)],
        replies_to=f"{TENANT}/rp-comments/{UUID(int=2)}",
    )
    mapper = toy_mapper()
    graph = mapper.to_graph(comment)
    assert (URIRef(iri), RDF.type, URIRef(f"{OA}Annotation")) in graph, "the stored type"
    assert (URIRef(iri), URIRef(f"{OA}motivatedBy"), URIRef(f"{OA}replying")) in graph, "an IRI"
    assert (URIRef(iri), URIRef(f"{OA}hasTarget"), URIRef(book_iri(1))) in graph, (
        "the comment is stored as a target"
    )
    assert (URIRef(iri), URIRef(f"{RP}repliesTo"), URIRef(comment.replies_to)) in graph, (
        "the comment is stored with its reply link"
    )
    assert len(list(graph.objects(URIRef(iri), URIRef(f"{RP}audience")))) == 2, (
        "the comment keeps both audiences"
    )
    back = mapper.from_graph(Comment, iri, graph, graph_iri(iri))
    assert untracked(back) == untracked(comment), "the same comment comes back"


REVIEW = "https://example.org/ns/library/workflows/review"


@pytest.mark.spec("rp-discussion", "A transition with a comment posts it into the thread")
def test_a_comment_names_the_states_of_the_transition_that_posted_it():
    """PD-16: the two state slots are optional slots of the comment, stored as IRIs."""
    iri = f"{TENANT}/rp-comments/{UUID(int=3)}"
    comment = Comment(
        id=iri,
        has_target=book_iri(1),
        body_value="Not ready.",
        motivated_by=Motivation.COMMENTING,
        from_state_iri=f"{REVIEW}/in_review",
        to_state_iri=f"{REVIEW}/draft",
    )
    mapper = toy_mapper()
    graph = mapper.to_graph(comment)
    assert (URIRef(iri), URIRef(f"{RP}fromState"), URIRef(f"{REVIEW}/in_review")) in graph, (
        "the state the comment is made in"
    )
    assert (URIRef(iri), URIRef(f"{RP}toState"), URIRef(f"{REVIEW}/draft")) in graph, (
        "the state it is made towards"
    )
    back = mapper.from_graph(Comment, iri, graph, graph_iri(iri))
    assert untracked(back) == untracked(comment), "the same comment comes back"


@pytest.mark.spec("rp-workflow", "Every transition is recorded as provenance", confidence="medium")
def test_a_transition_with_every_stored_slot_round_trips_typed_rp_transition():
    """The stored type is rp:Transition; prov:Activity is in the generated OWL and shapes only."""
    iri = f"urn:uuid:{UUID(int=1)}"
    record = Transition(
        id=iri,
        used_resource=book_iri(1),
        from_state_iri=f"{REVIEW}/draft",
        to_state_iri=f"{REVIEW}/in_review",
        started_at_time=datetime(2026, 11, 14, 9, 30, tzinfo=UTC),
        transition_comment=f"{TENANT}/rp-comments/{UUID(int=2)}",
        was_associated_with=[ADA],
    )
    mapper = toy_mapper()
    graph = mapper.to_graph(record)
    assert (URIRef(iri), RDF.type, URIRef(f"{RP}Transition")) in graph, "the stored type"
    assert (URIRef(iri), RDF.type, URIRef(f"{PROV}Activity")) not in graph, "not the superclass"
    assert (URIRef(iri), URIRef(f"{PROV}used"), URIRef(book_iri(1))) in graph, "the aggregate"
    assert (URIRef(iri), URIRef(f"{PROV}wasAssociatedWith"), URIRef(ADA)) in graph, "the agent"
    assert (
        URIRef(iri),
        URIRef(f"{RP}transitionComment"),
        URIRef(record.transition_comment),
    ) in graph, "the comment"
    assert (URIRef(iri), URIRef(f"{RP}fromState"), URIRef(f"{REVIEW}/draft")) in graph, "from"
    assert (URIRef(iri), URIRef(f"{RP}toState"), URIRef(f"{REVIEW}/in_review")) in graph, "to"
    assert (URIRef(iri), URIRef(f"{PROV}startedAtTime"), None) in graph, "the time"
    back = mapper.from_graph(Transition, iri, graph, graph_iri(iri))
    assert untracked(back) == untracked(record), "the same record comes back"


@pytest.mark.spec(
    "rp-workflow",
    "The toolkit owns the current state of an aggregate under a workflow",
    confidence="medium",
)
def test_a_book_under_a_workflow_keeps_its_state_as_an_adms_status_iri():
    iri = book_iri(1)
    book = dune(iri, workflow_status=f"{REVIEW}/draft")
    mapper = toy_mapper()
    graph = mapper.to_graph(book)
    status = URIRef("http://www.w3.org/ns/adms#status")
    assert (URIRef(iri), status, URIRef(f"{REVIEW}/draft")) in graph, "an IRI, not a literal"
    back = mapper.from_graph(Book, iri, graph, graph_iri(iri))
    assert canonical(back) == canonical(untracked(book)), "the same book comes back"


@pytest.mark.spec("rp-workflow", "A workflow is defined in a file and validated")
def test_the_workflow_file_of_the_toy_validates_into_the_generated_model():
    """PD-17: the file is the model's own shape; the loader is tested apart."""
    text = (
        TOY_SCHEMA.parent / "domain" / "generated" / "workflows" / "review.workflow.yaml"
    ).read_text(encoding="utf-8")
    workflow = Workflow.model_validate(yaml.safe_load(text))
    assert workflow.id == REVIEW, "the identifier"
    assert workflow.workflow_name == "review", "the name"
    assert workflow.workflow_states == ["draft", "in_review", "accepted"], "the states"
    assert workflow.initial_state == "draft", "the initial state"
    assert len(workflow.workflow_transitions) == 3, "the transitions"
    back = workflow.workflow_transitions[2]
    assert (back.from_state, back.to_state, back.transition_roles) == (
        "in_review",
        "draft",
        ["librarian", "reviewer"],
    ), "the last one goes back to draft for a librarian or a reviewer (DD-9)"
    assert back.comment_required is True, "and needs a comment"
    assert workflow.workflow_transitions[0].comment_required is False, "the first does not"


@pytest.mark.spec("rp-metamodel", "Access is modelled with an ODRL subset", confidence="medium")
def test_a_grant_assignee_that_is_an_iri_string_is_written_and_read_as_an_iri():
    """linkml's rdflib_dumper fails on this: the slot ranges over Principal but holds an IRI."""
    access = toy_access(
        grants=[Grant(assignee=ADA, target=TENANT, role="librarian")],
        prohibitions=[Prohibition(assignee=ADA, target=book_iri(1), action=Action.DELETE)],
    )
    mapper = toy_mapper()
    graph = mapper.to_graph(access)
    odrl = "http://www.w3.org/ns/odrl/2/"
    assert (None, URIRef(f"{odrl}assignee"), URIRef(ADA)) in graph, "the assignee is an IRI"
    assert (None, URIRef(f"{odrl}action"), URIRef(f"{odrl}delete")) in graph, (
        "the action is a meaning IRI"
    )
    back = mapper.from_graph(
        LibraryAccess, access.id, skolemised(graph, access.id), graph_iri(access.id)
    )
    assert canonical(back) == canonical(access), "the grant round-trips to the same access"


def test_parts_without_an_identifier_are_blank_nodes_that_nest_back_when_skolemised():
    access = toy_access(grants=[Grant(assignee=ADA, target=TENANT, role="librarian")])
    mapper = toy_mapper()
    graph = mapper.to_graph(access)
    grant = next(
        graph.objects(URIRef(access.id), URIRef("https://meaningfy.ws/ns/rdf-persistence#grant"))
    )
    assert isinstance(grant, BNode), "a grant has no identity of its own"
    skolem = skolemised(graph, access.id)
    assert all(not isinstance(n, BNode) for t in skolem for n in t), "nothing is left blank"
    assert (
        mapper.from_graph(LibraryAccess, access.id, skolem, graph_iri(access.id)).grants
        == access.grants
    ), "the skolemised grants nest back as the original grants"


@pytest.mark.spec("rp-metamodel", "Write tracking is stated about the graph")
def test_tracking_is_read_from_the_statements_about_the_graph_iri_not_the_root():
    iri = book_iri(4)
    mapper = toy_mapper()
    graph = mapper.to_graph(dune(iri))
    root, about = URIRef(iri), graph_iri(iri)
    graph.add(
        (
            about,
            v.CREATED,
            Literal(
                "2026-11-05T09:00:00+00:00",
                datatype=URIRef("http://www.w3.org/2001/XMLSchema#dateTime"),
            ),
        )
    )
    graph.add((about, v.CREATOR, URIRef(ADA)))
    graph.add((about, v.CONTRIBUTOR, URIRef(f"{ADA}2")))
    graph.add((about, v.VERSION, Literal("v1")))
    graph.add((root, v.CREATOR, URIRef("https://example.org/people/impostor")))
    back = mapper.from_graph(Book, iri, graph, about)
    assert back.creator == ADA, "the creator is the one the graph IRI names"
    assert back.contributor == [f"{ADA}2"], "contributors come from the graph IRI too"
    assert back.created is not None, "created is a date-time"
    assert back.created.year == 2026, "created is a date-time"


@pytest.mark.spec("rp-metamodel", "Write tracking is stated about the graph")
def test_the_tenant_root_reads_its_tracking_from_the_meta_graph():
    mapper = toy_mapper()
    library = Library(id=TENANT, label="City library", description="d", city="Brussels")
    graph = mapper.to_graph(library)
    graph.add((DEFAULT_IRIS.meta(TENANT), v.CREATOR, URIRef(ADA)))
    assert mapper.from_graph(Library, TENANT, graph, DEFAULT_IRIS.meta(TENANT)).creator == ADA, (
        "the tenant root reads its creator from the meta graph"
    )


@pytest.mark.spec("rp-metamodel", "Write tracking is stated about the graph")
def test_tracking_is_not_written_by_the_mapper():
    iri = book_iri(5)
    book = dune(iri).model_copy(update={"creator": ADA, "contributor": [ADA]})
    graph = mapper_graph = toy_mapper().to_graph(book)
    assert not [p for _, p, _ in mapper_graph if p in v.BOOKKEEPING_PREDICATES], str(graph)


def test_a_graph_without_the_root_is_refused():
    with pytest.raises(ValueError, match="no statements"):
        toy_mapper().from_graph(Book, book_iri(6), Graph(), graph_iri(book_iri(6)))


@pytest.mark.spec("rp-iri-policy", "Without a policy, IRIs are today's", confidence="medium")
def test_new_part_mints_an_iri_under_the_root_and_keeps_the_fields():
    root = book_iri(7)
    one, two = new_part(Chapter, root, number=1), new_part(Chapter, root, number=1)
    assert one.id.startswith(f"{root}/parts/"), "minted under the root"
    assert one.id != two.id, "each part is fresh"
    assert one.number == 1, "the new part keeps its number"


def test_a_part_that_arrives_without_an_identifier_cannot_be_built_so_the_helper_is_the_way():
    with pytest.raises(ValueError, match="id"):
        Chapter(number=1)


CHAPTER = URIRef("https://example.org/ns/library#chapter")
NOTE = URIRef("https://example.org/ns/library#note")


@pytest.mark.parametrize(
    ("owner", "predicate"),
    [("root", CHAPTER), ("chapter", NOTE)],
    ids=["on the root", "on a chapter"],
)
def test_a_stored_graph_whose_owned_parts_loop_is_refused_and_not_a_recursion_error(
    owner, predicate
):
    iri = book_iri(7)
    graph = toy_mapper().to_graph(dune(iri))
    first_chapter = next(graph.objects(URIRef(iri), CHAPTER))
    node = URIRef(iri) if owner == "root" else first_chapter
    graph.add((node, predicate, node))
    with pytest.raises(ValueError, match="cycle"):
        toy_mapper().from_graph(Book, iri, graph, graph_iri(iri))


# -- a served command (message-bus PD-8, TC-20 to TC-21a) ---------------------------------------

ACTIVITY_ID = "urn:uuid:5c0f5f4a-8d0a-4c1e-9d55-0e5bb1b6c001"
STARTED = datetime(2026, 11, 14, 10, 0, tzinfo=UTC)
SESSION_SLOT_VALUES = {
    "started_at_time": STARTED,
    "ended_at_time": STARTED,
    "was_associated_with": [ADA],
    "service_agent": "https://toy.example/agents/mcp",
    "generations": [
        Generation(activity=ACTIVITY_ID, at_time=STARTED, entity=book_iri(1), entity_version="v")
    ],
    "invalidations": [
        Invalidation(activity=ACTIVITY_ID, at_time=STARTED, entity=book_iri(1), entity_version="v")
    ],
}


@pytest.mark.spec(
    "rp-messages", "A command's record carries only its own statements", confidence="medium"
)
def test_tc20_a_served_command_names_its_types_and_leaves_its_own_triples_empty():
    served = toy_mapper().served(Replace(id=ACTIVITY_ID))
    assert served.types == [URIRef(f"{RP}Replace"), URIRef(f"{PROV}Activity")], (
        "own class, ancestor"
    )
    assert list(served.triples) == [], "a bare command has no statement but its types"
    assert served.activity.id == ACTIVITY_ID, "the command's id is the activity's"


@pytest.mark.spec(
    "rp-messages", "A command's record carries only its own statements", confidence="medium"
)
def test_tc20_a_served_command_of_the_bare_activity_has_the_one_type():
    served = toy_mapper().served(Activity(id=ACTIVITY_ID))
    assert served.types == [URIRef(f"{PROV}Activity")], "no ancestor beyond prov:Activity"


@pytest.mark.spec("rp-messages", "A command's record carries only its own statements")
@pytest.mark.parametrize("slot", sorted(v.SESSION_FILLED))
def test_tc21_a_served_command_keeps_no_statement_of_a_slot_the_session_fills(slot):
    served = toy_mapper().served(Replace(id=ACTIVITY_ID, **{slot: SESSION_SLOT_VALUES[slot]}))
    assert list(served.triples) == [], f"{slot} is the session's to write"


# Classes: not a urn:uuid IRI (https and urn:isbn are the same), the bare prefix
@pytest.mark.spec("rp-messages", "A command's record carries only its own statements")
@pytest.mark.parametrize("bad", ["https://example.org/x", "urn:uuid"])
def test_tc21a_a_command_whose_id_is_not_a_uuid_urn_is_refused_naming_the_id(bad):
    with pytest.raises(ValueError, match=bad):
        toy_mapper().served(Replace(id=bad))


@pytest.mark.spec("rp-messages", "A command's record carries only its own statements")
def test_a_served_command_serves_one_commit_and_a_second_claim_is_refused():
    served = toy_mapper().served(Replace(id=ACTIVITY_ID))
    served.claim()
    with pytest.raises(RuntimeError, match=ACTIVITY_ID):
        served.claim()


@pytest.mark.spec(
    "rp-aggregate-store",
    "A commit has a size limit and an explicit batch mode",
    confidence="medium",
)
def test_a_mapper_holds_its_root_limit() -> None:  # TC-26b
    assert toy_mapper().max_roots == LimitSettings().max_roots == 500, "the default group"
    assert toy_mapper_limited(7).max_roots == 7, "the one its limits group gave"


@pytest.mark.spec("rp-settings", "Deployment values are generated settings with today's defaults")
def test_a_mapper_no_longer_takes_the_roots_limit_as_a_keyword() -> None:  # TC-26b, DEC-5
    with pytest.raises(TypeError, match="max_roots"):
        Mapper(load_schema(TOY_SCHEMA), generated_models(*MODULES), max_roots=7)  # type: ignore[call-arg]
