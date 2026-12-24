"""Behaviour of the tenancy services that the other tenancy tests did not pin (assurance-retrofit 5.6)."""

import io
import tarfile
from collections.abc import Callable
from types import SimpleNamespace

import pytest
from linkml_runtime.utils.schemaview import SchemaView
from rdflib import Literal, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import GrantSet
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.core.domain.exceptions import InvalidBody, IriPolicyChanged
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.iris.domain.layout import policy_record_iri
from rdf_persistence.iris.services.generated.rp_iris_services import IriPolicy
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.served_structure import iri_types
from rdf_persistence.tenancy.services.iri_policy_guard import guard_iri_policy
from rdf_persistence.tenancy.services.tenancy import Tenancy
from rdf_persistence.tenancy.services.tenant_archive import END, _finish
from rdf_persistence.tenancy.services.tenant_roots import RECORD_DESCRIPTION, TenantRoots
from rdf_persistence.testkit import FakeFileStore, FakeStore
from tests.fixtures.library.domain.generated.library import Library
from tests.fixtures.library.domain.generated.library_access import LibraryAccess
from tests.fixtures.library.domain.generated.templates import Template
from tests.toy import (
    ADA,
    BOB,
    SETTINGS,
    TOY_SCHEMA,
    ban,
    library_slots,
    toy_mapper,
    toy_rules,
)

pytestmark = pytest.mark.spec("rp-tenancy", confidence="medium")

CREATOR = Principal(id=ADA)


class SpyTenancy(Tenancy):
    """A tenancy that records who each tenant session is opened for, and with which read predicate."""

    def __init__(self, *args, **kwargs) -> None:
        self.opened: list[tuple[Principal, object]] = []
        super().__init__(*args, **kwargs)

    def tenant_session(self, tenant, principal, *, may_read=None, guard=None):
        self.opened.append((principal, may_read))
        return super().tenant_session(tenant, principal, may_read=may_read, guard=guard)


async def make(cls: type[Tenancy] = Tenancy, settings=SETTINGS, **kwargs) -> SimpleNamespace:
    """A tenancy over the fakes with one tenant in it."""
    store = FakeStore()
    tenancy = cls(
        store,
        FakeFileStore(),
        settings,
        mapper=toy_mapper(),
        root_class=Library,
        access_class=LibraryAccess,
        rules=toy_rules(),
        **kwargs,
    )
    await tenancy.ensure_system_database()
    tenant = (await tenancy.create("Ghent", library_slots(), CREATOR)).id
    return SimpleNamespace(store=store, tenancy=tenancy, tenant=tenant)


async def test_a_rename_reads_and_writes_the_root_for_the_caller_with_its_read_predicate():
    world = await make(SpyTenancy)
    _, version = await world.tenancy.records.get(world.tenant)
    world.tenancy.opened.clear()

    def may_read(iri: str) -> bool:
        return True

    await world.tenancy.rename(world.tenant, "Bruges", version, CREATOR, may_read=may_read)

    assert world.tenancy.opened == [(CREATOR, may_read)], (
        "one session, the caller's, predicate kept"
    )


async def test_the_description_of_a_renamed_tenant_drops_only_the_trailing_full_stop():
    world = await make()
    _, version = await world.tenancy.records.get(world.tenant)

    await world.tenancy.rename(world.tenant, ".Unit X.", version, CREATOR)

    record, _ = await world.tenancy.records.get(world.tenant)
    assert record.description == RECORD_DESCRIPTION.format(label=".Unit X"), "one '.' less"


async def test_a_replacement_of_the_root_is_validated_for_the_caller():
    seen: list[tuple] = []
    world = await make(SpyTenancy, root_validators=[lambda *given: seen.append(given)])
    async with world.tenancy.tenant_session(world.tenant, CREATOR) as session:
        body, _, _ = await session.get_graph(world.tenant)
    seen.clear()
    world.tenancy.opened.clear()
    caller = Principal(id=BOB)

    await world.tenancy.vet_root(world.tenant, list(body), caller)

    [(_, _, who)] = seen
    assert who == caller, "the validator is told who replaces the root"
    assert world.tenancy.opened == [(caller, None)], "the stored root is read for the caller"


SECTIONS = """
id: https://example.org/ns/parts
name: parts
prefixes: {linkml: "https://w3id.org/linkml/", p: "https://example.org/ns/parts/"}
default_prefix: p
default_range: string
imports: [linkml:types]
classes:
  Root:
    attributes:
      sections: {range: Section, multivalued: true, inlined_as_list: true, annotations: {owned: true}}
      tag: {range: Tag, inlined: true, annotations: {owned: true}}
  Section:
    attributes:
      id: {identifier: true}
      note: {range: Note, inlined: true, annotations: {owned: true}}
  Note:
    attributes:
      id: {identifier: true}
  Tag:
    attributes:
      name: {key: true}
"""


def roots_of_sections() -> TenantRoots:
    settings = SETTINGS.model_copy(
        update={"iri_policy": IriPolicy(part_template="{root}/{type}/{tenant}/{id}")}
    )
    view = SchemaView(SECTIONS)
    return TenantRoots(
        mapper=SimpleNamespace(view=view),
        root_class=Library,
        iris=Iris(settings, frozenset(), frozenset({"section", "note"})),
        root_validators=[],
        tenant_session=None,
        records=None,
    )


def test_every_owned_part_of_a_new_root_that_has_an_identifier_gets_an_iri_nested_ones_too():
    tenant = "https://example.org/library/libraries/t"

    slots = roots_of_sections().with_part_iris(
        "Root", {"sections": [{"note": {}}], "tag": {"name": "n"}}, tenant
    )

    section = slots["sections"][0]
    assert section["id"].startswith(f"{tenant}/section/{tenant}/"), "root, type and tenant"
    assert section["note"]["id"].startswith(f"{tenant}/note/{tenant}/"), "a part of a part too"
    assert slots["tag"] == {"name": "n"}, "a key is no identifier: nothing is minted"


@pytest.mark.parametrize(
    ("part", "expected"),
    [("not an object", None), ({"id": "https://example.org/mine"}, InvalidBody)],
    ids=["left to the root's validation", "names its own id"],
)
def test_a_part_that_cannot_be_given_an_iri(part, expected: type[Exception] | None):
    roots = roots_of_sections()
    if expected is None:
        assert roots.with_part_iris("Root", {"sections": part}, "t") == {"sections": part}, "kept"
        return
    with pytest.raises(expected):
        roots.with_part_iris("Root", {"sections": [part]}, "t")


async def test_a_grant_validator_is_given_the_old_prohibitions():
    old: list[GrantSet] = []
    world = await make(grant_validators=[lambda before, new, who: old.append(before)])
    record, version = await world.tenancy.records.get(world.tenant)
    barred = [ban(Action.DELETE, world.tenant, BOB)]
    kept = GrantSet(grants=record.grants, prohibitions=barred)
    version = await world.tenancy.records.set_grants(world.tenant, kept, version, CREATOR)

    await world.tenancy.records.set_grants(world.tenant, kept, version, CREATOR)

    assert old[-1].prohibitions == barred, "what the record prohibited before the change"


async def test_the_access_check_is_told_the_prohibitions_of_the_record():
    world = await make()
    record, _ = await world.tenancy.records.get(world.tenant)
    record.prohibitions = [ban(Action.DELETE, world.tenant)]

    seen = world.tenancy.records.caller_access(record)

    assert seen.prohibitions == record.prohibitions, "a prohibition is never dropped"


async def test_an_application_iri_is_minted_for_the_type_of_its_class():
    policy = IriPolicy(aggregate_template="{tenant}/{type}/{rp_path}/{id}")
    settings = SETTINGS.model_copy(update={"iri_policy": policy})
    iris = Iris(settings, *iri_types(load_schema(TOY_SCHEMA)))
    world = await make(settings=settings, iris=iris)

    minted = world.tenancy.application_iri(Template)

    assert "/template/templates/" in minted, "the type of the class, then its path"


async def test_two_recorded_iri_policies_are_refused_with_their_number():
    world = await make()
    graph = policy_record_iri(SETTINGS.base)
    for text in ("{}", '{"meta_template": "{tenant}/m"}'):
        await world.store.update(
            world.tenancy.system_database,
            f"INSERT DATA {{ GRAPH <{graph}> {{ <{graph}> <{URIRef(v.IRI_POLICY)}> "
            f"{Literal(text).n3()} }} }}",
        )

    with pytest.raises(IriPolicyChanged, match="2 records"):
        await guard_iri_policy(world.store, world.tenancy, SETTINGS)


class Tail(io.BytesIO):
    """What follows the ``end`` member of an archive, noting how much each read asks for."""

    def __init__(self, data: bytes) -> None:
        super().__init__(data)
        self.asked: list[int | None] = []

    def read(self, size: int | None = None) -> bytes:
        self.asked.append(size)
        return super().read(size)


def finish(tail: Tail) -> Callable[[], None]:
    """``_finish`` of an archive with no budget left, whose stream still holds ``tail``."""
    budget = SimpleNamespace(left=0, charge=lambda cost: None)
    return lambda: _finish(iter(()), tail, tarfile.TarInfo(END), budget)


def test_one_record_of_padding_after_the_end_is_read_in_bounded_chunks():
    tail = Tail(bytes(tarfile.RECORDSIZE))

    finish(tail)()

    assert all(isinstance(size, int) and size > 0 for size in tail.asked), "never all at once"


def test_more_than_one_record_of_padding_after_the_end_is_refused():
    with pytest.raises(InvalidBody, match=END):
        finish(Tail(bytes(tarfile.RECORDSIZE + 1)))()


def test_a_member_after_the_end_is_refused_by_name():
    budget = SimpleNamespace(left=0, charge=lambda cost: None)
    after = iter([tarfile.TarInfo("stowaway")])

    with pytest.raises(InvalidBody, match="stowaway"):
        _finish(after, Tail(b""), tarfile.TarInfo(END), budget)
