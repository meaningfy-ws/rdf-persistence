"""Attacks on the guard's filtered read (fine-grained-access D-4, DD-2, DD-3, DD-12, DD-13): ``visible``.

Graphs are built by hand so a part can be reached twice, sit in a cycle, be blank or be typed oddly.
"""

import pytest
from rdflib import RDF, BNode, Graph, Literal, Namespace, URIRef
from rdflib.compare import isomorphic

from rdf_persistence import Action
from rdf_persistence.access.domain.generated.rp_access import AgentCeiling, SlotRule
from rdf_persistence.access.services.guard import CallerGuard
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_policy
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.schema.services.vocabulary import VERSION
from tests.toy import BIBO, book_iri, caller, held, role
from tests.unit.access.test_guard_visible import DOCUMENT, FIXTURES, NOTES, PUBLISHED, VIEW

pytestmark = pytest.mark.spec("rp-access", "Protected slots are hidden from callers without access")

LIB = Namespace("https://example.org/ns/library#")
TEXT = URIRef("http://schema.org/text")
ABOUT = LIB["about"]
SEE = URIRef("https://example.org/ns/attack#see")
B1 = book_iri(1)
B2 = book_iri(2)
ROOT = URIRef(B1)
CHAPTER = URIRef(BIBO + "Chapter")
BOOK = URIRef(BIBO + "Book")
NOTE = LIB["Note"]
MARGIN = LIB["MarginNote"]
C1 = URIRef(B1 + "/parts/c1")
N1 = URIRef(B1 + "/parts/n1")
N2 = URIRef(B1 + "/parts/n2")
POLICY = AccessPolicy.from_document(DOCUMENT).with_slot_rules(VIEW)
READER = held(role("reader"))
LIBRARIAN = held(role("librarian"))
AGENT = "https://example.org/agents/a"


def guard(access=READER, policy: AccessPolicy = POLICY, who=None) -> CallerGuard:
    return CallerGuard(policy, who or caller(), access)


def base() -> Graph:
    """b1 with one chapter c1 owning note n1, and a tracked version."""
    g = Graph(identifier=graph_iri(B1))
    g.add((ROOT, RDF.type, BOOK))
    g.add((ROOT, URIRef("https://ex/chapters"), C1))
    g.add((C1, RDF.type, CHAPTER))
    g.add((C1, NOTES, N1))
    g.add((N1, RDF.type, NOTE))
    g.add((N1, TEXT, Literal("secret")))
    g.add((graph_iri(B1), VERSION, Literal("v1")))
    return g


def terms(g: Graph) -> set:
    return {t for triple in g for t in triple}


def test_a_part_reachable_through_an_open_slot_too_stays() -> None:
    """probe of DD-3: n1 is owned by a hidden slot and also linked from an open one: it is not lost."""
    g = base()
    g.add((ROOT, SEE, N1))
    seen = guard().visible(B1, g)
    assert (C1, NOTES, N1) not in seen, "the hidden link is dropped"
    assert (N1, TEXT, Literal("secret")) in seen, "the part is still reached by the open link"


def test_a_cycle_among_hidden_parts_vanishes_whole() -> None:
    """probe of DD-3: n1 and n2 point at each other and back to c1 and the root; none stays."""
    g = base()
    for a, b in ((N1, N2), (N2, N1), (N2, C1), (N1, ROOT)):
        g.add((a, SEE, b))
    g.add((N2, RDF.type, NOTE))
    g.add((N2, TEXT, Literal("second")))
    seen = guard().visible(B1, g)
    assert not terms(seen) & {N1, N2}, "no trace of a cycle's parts"
    assert (ROOT, RDF.type, BOOK) in seen, "the root stays"


def test_blank_node_parts_vanish_with_their_blank_children() -> None:
    """probe of DD-3: a blank note owning a blank part, both only reached by the hidden slot."""
    g = base()
    g.remove((C1, NOTES, N1))
    note, child = BNode(), BNode()
    g.add((C1, NOTES, note))
    g.add((note, RDF.type, NOTE))
    g.add((note, SEE, child))
    g.add((child, TEXT, Literal("deep secret")))
    seen = guard().visible(B1, g)
    assert Literal("deep secret") not in terms(seen), "the blank child's value is gone"
    assert note not in terms(seen), "no hidden blank note left"
    assert child not in terms(seen), "no hidden blank child left"


def test_a_reference_to_another_aggregate_leaves_no_trace_in_the_hidden_slot() -> None:
    """probe of D-4: a note's IRI link (``about``) is not an owned part; the hidden link and the note go."""
    g = base()
    g.add((N1, ABOUT, URIRef(B2)))
    seen = guard().visible(B1, g)
    assert URIRef(B2) not in terms(seen), "the other aggregate's IRI is not revealed"


def test_a_subject_typed_with_a_second_class_is_still_hidden() -> None:
    """probe of DD-3: c1 is a chapter and also another class: its notes link goes."""
    g = base()
    g.add((C1, RDF.type, LIB["Display"]))
    seen = guard().visible(B1, g)
    assert N1 not in terms(seen), "the note stays hidden"


def test_the_root_pointing_at_itself_through_a_hidden_predicate() -> None:
    """probe of D-4: a hidden slot of the root whose value is the root: dropped, root stays."""
    g = base()
    g.add((ROOT, PUBLISHED, ROOT))
    seen = guard().visible(B1, g)
    assert (ROOT, PUBLISHED, ROOT) not in seen, "the self link is hidden"
    assert (ROOT, RDF.type, BOOK) in seen, "the root stays"


def test_the_filter_keeps_namespaces_and_graph_identifier_and_spares_its_input() -> None:
    """probe of DD-12: the copy is the same graph minus the hidden; the input graph is not changed."""
    g = base()
    g.bind("zz", "https://example.org/zz#")
    before = set(g)
    seen = guard().visible(B1, g)
    assert seen.identifier == g.identifier, "the graph identifier"
    assert ("zz", URIRef("https://example.org/zz#")) in set(seen.namespaces()), "the namespaces"
    assert set(g) == before, "the stored graph is not mutated"
    assert isomorphic(guard(LIBRARIAN).visible(B1, g), g), "a reader of the slot sees all"


def test_an_agent_not_named_by_the_policy_sees_no_protected_slot_even_as_librarian() -> None:
    """probe of DD-13: the ceiling counts in the filtered read."""
    ceiling = AccessPolicy.from_document(
        DOCUMENT.model_copy(update={"agents": [AgentCeiling(agent=AGENT, actions=[Action.READ])]})
    ).with_slot_rules(VIEW)
    stranger = caller().model_copy(update={"agent": "https://example.org/agents/z"})
    named = caller().model_copy(update={"agent": AGENT})
    g = base()
    g.add((ROOT, PUBLISHED, Literal("2020")))
    assert not list(
        guard(LIBRARIAN, ceiling, stranger).visible(B1, g).triples((None, PUBLISHED, None))
    ), "unnamed agent"
    assert list(guard(LIBRARIAN, ceiling, named).visible(B1, g).triples((None, PUBLISHED, None))), (
        "named agent reads"
    )


def test_nested_trusted_blocks_end_with_the_outer_one() -> None:
    """probe of DD-2: the inner block's exit does not end trust; the outer's exit, even by error, does."""
    g = base()
    reader = guard()
    with pytest.raises(RuntimeError), reader.trusted("outer"):
        with reader.trusted("inner"):
            pass
        assert reader.visible(B1, g) is g, "still trusted after the inner block"
        raise RuntimeError
    assert reader.visible(B1, g) is not g, "filtered again after the outer block failed"


def test_an_aggregate_level_role_on_this_root_only_lifts_the_hiding_here() -> None:
    """probe of D-3: a cataloguer grant on b1 reads b1's published, not b2's."""
    access = held(role("reader"), role("cataloguer", target=str(graph_iri(B1))))
    for iri, sees in ((B1, True), (B2, False)):
        g = Graph(identifier=graph_iri(iri))
        g.add((URIRef(iri), RDF.type, BOOK))
        g.add((URIRef(iri), PUBLISHED, Literal("2020")))
        seen = guard(access).visible(iri, g)
        assert bool(list(seen.triples((None, PUBLISHED, None)))) is sees, f"published of {iri}"


def test_a_part_cut_from_the_root_does_not_leak_its_hidden_notes() -> None:
    """found ORPHAN-LEAK: a typed chapter not reached from the root keeps the notes' values, the link only is dropped."""
    g = base()
    orphan, hidden_note = URIRef(B1 + "/parts/c9"), URIRef(B1 + "/parts/n9")
    g.add((orphan, RDF.type, CHAPTER))
    g.add((orphan, NOTES, hidden_note))
    g.add((hidden_note, TEXT, Literal("orphan secret")))
    seen = guard().visible(B1, g)
    assert Literal("orphan secret") not in terms(seen), "the hidden note's value"


NOTE_TEXT = AccessPolicy.from_document(
    load_policy(FIXTURES / "library.slots.policy.yaml").model_copy(
        update={
            "slots": [SlotRule(class_name="Note", slot_name="text", modifier_roles=["librarian"])]
        }
    )
).with_slot_rules(VIEW)


@pytest.mark.parametrize(
    ("note_class", "access", "hidden"),
    [(NOTE, READER, True), (MARGIN, READER, True), (MARGIN, LIBRARIAN, False)],
    ids=["note", "subclass margin note", "subclass, librarian"],
)
def test_a_rule_on_a_class_binds_its_subclass_instances(note_class, access, hidden) -> None:
    """probe of D-2/D-4: a MarginNote is a Note; its text is hidden from a reader."""
    g = base()
    g.remove((N1, RDF.type, NOTE))
    g.add((N1, RDF.type, note_class))
    seen = guard(access, NOTE_TEXT).visible(B1, g)
    assert (not list(seen.triples((N1, TEXT, None)))) is hidden, "the text triple"
    assert (N1, RDF.type, note_class) in seen, "the note itself stays"


def test_refuses_predicate_covers_a_subclass_and_an_unknown_class() -> None:
    """probe of D-4: the filter/sort refusal follows the rule down the hierarchy; an unknown class refuses nothing."""
    assert guard(READER, NOTE_TEXT).refuses_predicate([str(MARGIN)], str(TEXT)), "subclass"
    assert not guard(READER, NOTE_TEXT).refuses_predicate(["https://ex/Unknown"], str(TEXT)), (
        "unknown"
    )
    assert CallerGuard.application(NOTE_TEXT, caller()).refuses_predicate([str(NOTE)], str(TEXT)), (
        "application"
    )
