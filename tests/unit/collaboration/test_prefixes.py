"""The prefix registry's core service (tenant-prefix-registry D-3; T2, T3; W1, W2; E1 to E3, E6, E9 to E11)."""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

import pytest
from rdflib import RDF, URIRef

from rdf_persistence.collaboration.services.prefixes import PrefixDeclarations
from rdf_persistence.core.domain.exceptions import (
    Conflict,
    InvalidPrefixDeclaration,
    NotFound,
    PrefixTaken,
    StoredDataInvalid,
)
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.served_structure import aggregate_keys
from rdf_persistence.testkit import FakeStore, fake_session
from tests.toy import TOY_SCHEMA, toy_mapper

pytestmark = pytest.mark.spec(
    "rp-prefix-registry", "A tenant holds prefix declarations", confidence="medium"
)

EPO = "http://data.europa.eu/a4g/ontology#"
M8G = "http://data.europa.eu/m8g/"
OTHER_TENANT = "https://example.org/libraries/other"
VIEW = load_schema(TOY_SCHEMA)
MAPPER = toy_mapper()
DECLARATION = URIRef(VIEW.get_uri("PrefixDeclaration", expand=True))


@asynccontextmanager
async def _open(
    store: FakeStore | None = None, *, keyed: bool = True, tenant: str | None = None
) -> AsyncIterator[tuple[Session, PrefixDeclarations]]:
    extra = {"tenant_iri": tenant} if tenant else {}
    async with fake_session(
        store,
        keys=aggregate_keys(VIEW) if keyed else (),
        listings=Listings(VIEW),
        **extra,
    ) as session:
        yield session, PrefixDeclarations(session, view=VIEW, iris=DEFAULT_IRIS, mapper=MAPPER)


@pytest.fixture
async def registry() -> AsyncIterator[PrefixDeclarations]:
    async with _open() as (_, declarations):
        yield declarations


@pytest.mark.spec(
    "rp-prefix-registry", "A tenant holds prefix declarations", "aliases are both kept"
)
async def test_aliases_of_one_namespace_and_a_tenant_apart() -> None:
    """W1: two prefixes of one namespace, sorted; another tenant's mapping is empty."""
    store = FakeStore()
    async with _open(store) as (_, t1):
        await t1.declare("epo-not", EPO)
        first = await t1.declare("epo", EPO)
        async with _open(store, tenant=OTHER_TENANT) as (_, t2):
            other = await t2.mapping()
        listed = await t1.entries()
        assert first.version, "an entry carries its version"
        assert [e.prefix_name for e in listed.entries] == ["epo", "epo-not"], "sorted by prefix"
        assert await t1.mapping() == {"epo": EPO, "epo-not": EPO}, "both aliases, one namespace"
        assert other == {}, "another tenant declares nothing"


@pytest.mark.spec("rp-prefix-registry", "A tenant holds prefix declarations")
async def test_rename_and_remove_follow_the_versions(registry: PrefixDeclarations) -> None:
    """W2: a rename onto a held prefix is taken, onto a free one a new version; a stale remove conflicts."""
    await registry.declare("epo", EPO)
    held = await registry.declare("epo-not", EPO)
    with pytest.raises(PrefixTaken) as taken:
        await registry.replace(held.prefix_id, "epo", EPO, held.version)
    assert await registry.version_of(held.prefix_id) == held.version, "the current version is read"
    renamed = await registry.replace(held.prefix_id, "epo-con", M8G, held.version)
    with pytest.raises(Conflict):
        await registry.remove(held.prefix_id, held.version)
    await registry.remove(held.prefix_id, renamed.version)
    assert taken.value.prefix_name == "epo", "the refusal names the prefix"
    assert renamed.version != held.version, "a rename is a new version"
    assert (renamed.prefix_name, renamed.namespace_iri) == ("epo-con", M8G), (
        "the entry is the new one"
    )
    assert await registry.mapping() == {"epo": EPO}, "the removed one is gone"


@pytest.mark.spec("rp-prefix-registry", "A declaration is checked on write")
async def test_prefixes_are_compared_as_sent_case_included(registry: PrefixDeclarations) -> None:
    """Prefixes are compared as sent: ``epo`` and ``EPO`` are two declarations."""
    await registry.declare("epo", EPO)
    await registry.declare("EPO", M8G)
    listed = (await registry.entries()).entries
    assert [e.prefix_name for e in listed] == ["EPO", "epo"], "both are kept, as sent"
    assert await registry.mapping() == {"epo": EPO, "EPO": M8G}, "each keeps its own namespace"


@pytest.mark.spec(
    "rp-prefix-registry", "A declaration is checked on write", "a prefix of the wrong form"
)
@pytest.mark.parametrize(
    ("prefix", "namespace", "field"),
    [
        ("1a", EPO, "prefix_name"),
        ("epo", "data.europa.eu/m8g/", "namespace_iri"),
        ("1a", "http://ex.org/a", "prefix_name"),
    ],
    ids=["prefix", "namespace", "both-name-the-prefix"],
)
async def test_a_declaration_that_breaks_its_form_is_refused(
    registry: PrefixDeclarations, prefix: str, namespace: str, field: str
) -> None:
    """E1, E2: the field is named, the prefix first; nothing is stored."""
    with pytest.raises(InvalidPrefixDeclaration) as refused:
        await registry.declare(prefix, namespace)
    assert refused.value.field == field, "the offending field is named"
    sent = prefix if field == "prefix_name" else namespace
    assert f"'{sent}'" in str(refused.value), "the detail names the value sent"
    assert (await registry.entries()).entries == [], "nothing was stored"


@pytest.mark.spec(
    "rp-prefix-registry", "A declaration is checked on write", "a prefix the tenant already holds"
)
async def test_a_prefix_held_is_taken_on_create(registry: PrefixDeclarations) -> None:
    """E3: a second declaration of a prefix is refused."""
    await registry.declare("epo", EPO)
    with pytest.raises(PrefixTaken):
        await registry.declare("epo", M8G)
    assert await registry.mapping() == {"epo": EPO}, "the first declaration stands"


@pytest.mark.parametrize("which", ["bad id", "missing", "other-class"])
async def test_an_id_that_is_no_declaration_is_not_found(
    registry: PrefixDeclarations, which: str
) -> None:
    """E6: an id that cannot be minted, nothing stored there, a stored aggregate of another class."""
    session = registry._session  # the port under the service, to plant a foreign aggregate
    tenant = session.tenant
    foreign = str(DEFAULT_IRIS.mint_aggregate(tenant, "rp-prefix", "rp-prefixes"))
    await session.add_graph(foreign, [(URIRef(foreign), RDF.type, URIRef(EPO + "Other"))])
    absent = str(DEFAULT_IRIS.mint_aggregate(tenant, "rp-prefix", "rp-prefixes"))
    object_id = {
        "bad id": "bad id",
        "missing": absent.rsplit("/", 1)[-1],
        "other-class": foreign.rsplit("/", 1)[-1],
    }[which]
    with pytest.raises(NotFound):
        await registry.replace(object_id, "epo", EPO, "v1")
    with pytest.raises(NotFound):
        await registry.remove(object_id, "v1")
    with pytest.raises(NotFound):
        await registry.version_of(object_id)


async def test_a_stored_declaration_that_does_not_decode_fails_loud(
    registry: PrefixDeclarations,
) -> None:
    """E9: the IRI of the graph that does not decode is named."""
    session = registry._session
    planted = str(DEFAULT_IRIS.mint_aggregate(session.tenant, "rp-prefix", "rp-prefixes"))
    await session.add_graph(planted, [(URIRef(planted), RDF.type, DECLARATION)])
    with pytest.raises(StoredDataInvalid, match=planted):
        await registry.entries()


async def test_one_prefix_stored_twice_fails_loud_naming_both() -> None:
    """E10: a session without the schema's keys stores a prefix twice; the read names both IRIs."""
    async with _open(keyed=False) as (_, registry):
        one = await registry.declare("epo", EPO)
        two = await registry.declare("epo", M8G)
        with pytest.raises(StoredDataInvalid) as twice:
            await registry.entries()
        assert one.id in str(twice.value), "the first IRI is named"
        assert two.id in str(twice.value), "the second IRI is named"


class RacingSession:
    """A session whose second ``graphs_with`` (the content, after the heads) first runs a write."""

    def __init__(self, real: Session) -> None:
        self._real = real
        self.between: Callable[[], Awaitable[None]] | None = None
        self._reads = 0

    def __getattr__(self, name: str):
        return getattr(self._real, name)

    async def graphs_with(self, *args, **kwargs):
        self._reads += 1
        if self.between is not None and self._reads == 2:
            await self.between()
        return await self._real.graphs_with(*args, **kwargs)


async def test_a_write_between_the_reads_keeps_the_older_version_and_drops_the_removed() -> None:
    """E11: heads first; a replace after them leaves the older version, a removal drops the entry."""
    async with _open() as (session, registry):
        kept = await registry.declare("epo", EPO)
        gone = await registry.declare("dct", M8G)
        racing = RacingSession(session)

        async def write() -> None:
            await registry.replace(kept.prefix_id, "epo", M8G, kept.version)
            await registry.remove(gone.prefix_id, gone.version)

        racing.between = write
        reader = PrefixDeclarations(racing, view=VIEW, iris=DEFAULT_IRIS, mapper=MAPPER)  # type: ignore[arg-type]
        listed = (await reader.entries()).entries
        assert [(e.prefix_name, e.version) for e in listed] == [("epo", kept.version)], (
            "the replaced entry keeps the version read with the heads; the removed one is dropped"
        )
