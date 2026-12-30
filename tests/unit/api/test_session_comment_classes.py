"""Every session keeps the activity of a comment with the comment activities: the toolkit's own take the
comment classes from the schema, one that an application opens itself is given them."""

from pathlib import Path

import pytest
from rdflib import URIRef

from rdf_persistence.collaboration.services.schema_sessions import open_schema_session
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.discussion.services.comment_visibility import comment_test
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.comment_classes import comment_class_iris
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.tenancy.services import tenant_sessions
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.scene import Scene
from tests.toy import TENANT, TOY_SCHEMA
from tests.toy_service import ADA, ToyService, principal_of
from tests.unit.activity_helpers import PROVENANCE, stored_graph
from tests.unit.activity_records import COMMENTS
from tests.unit.api.test_comment_class_followed import REMARK_IRI, library_with_remark
from tests.unit.collaboration.collaboration_data import annotation

pytestmark = pytest.mark.spec(
    "rp-messages",
    "The record of a commit is kept across the provenance graph and the comment activity graph",
    "the class in the part decides",
)
REMARK = str(DEFAULT_IRIS.mint_aggregate(TENANT, "remark", "remarks"))
WHO = Principal(id=principal_of(ADA))
WHERE = {"database": FAKE_DATABASE, "tenant_iri": TENANT, "principal": WHO}


async def kept_apart(opener, *args, cls: URIRef, **keywords) -> bool:
    """Whether a session that ``opener`` opens keeps the activity of a new aggregate of ``cls`` apart."""
    store = FakeStore()
    await store.create_dataset(FAKE_DATABASE)
    async with opener(store, *args, **WHERE, **keywords) as session:
        await session.add_graph(REMARK, annotation(REMARK, types=(cls,)))
    kept, apart = [
        URIRef(REMARK) in set((await stored_graph(store, graph)).objects())
        for graph in (PROVENANCE, COMMENTS)
    ]
    assert kept is not apart, "in one of the two graphs"
    return apart


@pytest.mark.parametrize("cls", [v.ANNOTATION, REMARK_IRI])
async def test_a_session_opened_from_the_schema_takes_the_classes_from_it(tmp_path: Path, cls):
    view = load_schema(library_with_remark(tmp_path))
    assert await kept_apart(open_schema_session, view, cls=cls)


async def test_a_session_an_application_opens_itself_is_given_the_classes():
    assert await kept_apart(open_session, cls=REMARK_IRI, comment_classes=[REMARK_IRI])
    assert not await kept_apart(open_session, cls=REMARK_IRI), "a class it does not know"


@pytest.mark.parametrize("given", [{}, {"comment_classes": ()}, {"comment_classes": [REMARK_IRI]}])
async def test_an_annotation_is_a_comment_whatever_classes_are_given(given):
    assert await kept_apart(open_session, cls=v.ANNOTATION, **given)


async def test_the_sessions_of_the_kit_pass_the_classes_of_the_schema(tmp_path: Path, monkeypatch):
    seen: list[frozenset[URIRef]] = []
    real = tenant_sessions.open_session

    def recording(store, **keywords):
        seen.append(keywords["comment_classes"])
        return real(store, **keywords)

    toy = ToyService(schema=library_with_remark(tmp_path))
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        tenant = (await Scene.set_up(toy, http)).tenant_iri
        monkeypatch.setattr(tenant_sessions, "open_session", recording)
        async with toy.kit.session(tenant, principal_of(ADA)):
            pass
        async with toy.kit.application_session(principal_of(ADA)):
            pass
    assert len(seen) >= 2, "a session of the application and one of a tenant"
    assert all(classes >= {v.ANNOTATION, REMARK_IRI} for classes in seen)


def test_a_schema_with_no_comment_has_no_comment_class():
    assert comment_class_iris(load_schema(TOY_SCHEMA.parent / "partial.yaml")) == frozenset()


def test_an_own_class_named_comment_is_no_comment_though_it_shares_the_iri(tmp_path: Path):
    own = "\nclasses:\n  Comment:\n    class_uri: oa:Annotation\n"
    text = (TOY_SCHEMA.parent / "partial.yaml").read_text()
    path = tmp_path / "partial.yaml"
    path.write_text(
        text.replace("\nclasses:\n", own).replace(
            "\nprefixes:\n", "\nprefixes:\n  oa: http://www.w3.org/ns/oa#\n"
        )
    )
    view = load_schema(path)
    assert view.get_uri("Comment", expand=True) == str(v.ANNOTATION), "the premise"
    assert comment_class_iris(view) == frozenset()
    may_be = comment_test(view)
    assert not any(map(may_be, [str(v.ANNOTATION), str(REMARK_IRI), None]))
