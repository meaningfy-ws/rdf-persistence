"""``file_content``: an aggregate validator reads a stored file through its reader (file-routes-per-class D-9)."""

import json
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID

import httpx
import pytest
from pydantic import BaseModel
from rdflib import Graph, URIRef

from rdf_persistence import NotFound, PayloadTooLarge, Principal, generated_models
from rdf_persistence.collaboration.services.aggregate_validators import (
    AggregateValidators,
    DeleteValidators,
    aggregate_rules,
)
from rdf_persistence.collaboration.services.file_reads import FileReads
from rdf_persistence.collaboration.services.rule_types import AggregateReader
from rdf_persistence.collaboration.services.write_transformers import WriteTransformers
from rdf_persistence.persistence.services.guard_port import GuardContext
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.session_open import open_session
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeFileStore, FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.fixtures.library.domain.generated.books import Book
from tests.fixtures.library.domain.generated.scans import CatalogueFile, Scan
from tests.scene import Scene
from tests.toy import ADA, MODULES, TENANT, TOY_SCHEMA, book_iri, dune, toy_mapper
from tests.toy_service import DUNE_BODY
from tests.unit.api.file_scene import CSV, CSV_ISBN, document, header_has_isbn, send, served

REQUIREMENT = "An aggregate validator reads a stored file"
CHECKED = "a validator checks a write against a stored file"
HIDDEN = "a file the writer may not read"
SCAN = f"{TENANT}/scans/{UUID(int=1)}"
CATALOGUE = f"{TENANT}/catalogue-files/{UUID(int=2)}"
HIDDEN_SCAN = f"{TENANT}/scans/{UUID(int=3)}"
SIZELESS = f"{TENANT}/scans/{UUID(int=4)}"
LIMIT = 100


# --- through the service ---


async def book_write(scene: Scene) -> httpx.Response:
    return await scene.http.put(
        scene.book,
        json=DUNE_BODY,
        headers=scene.headers("ada", **{"If-Match": scene.book_etag}),
    )


@pytest.mark.spec("rp-file-store", REQUIREMENT, CHECKED)
@pytest.mark.parametrize(
    ("header", "status"), [(CSV, 422), (CSV_ISBN, 200)], ids=["column-lacking", "column-present"]
)
async def test_tc_2_6ab_a_write_is_checked_against_the_header_of_a_stored_file(
    header: bytes, status: int
) -> None:
    async with served(aggregate_validators=dict([aggregate_rules(Book, header_has_isbn)])) as scene:
        made = await send(scene, data=header, name="s.csv")
        assert made.status_code == 201, made.text
        answer = await book_write(scene)
        assert answer.status_code == status, answer.text
        if status == 422:
            current = await scene.http.get(scene.book, headers=scene.headers("ada"))
            assert current.headers["etag"] == scene.book_etag, "nothing was written"


@pytest.mark.spec("rp-file-store", REQUIREMENT, CHECKED)
async def test_tc_2_6d_a_file_changed_before_the_commit_makes_the_commit_a_conflict() -> None:
    races: list[Callable[[], Awaitable[None]]] = []

    async def read_then_race(
        old: BaseModel | None, new: Book, principal: Principal, reader: AggregateReader
    ) -> None:
        for iri in await reader.find(Scan, scan_of=new.id):
            assert await reader.file_content(iri) == CSV_ISBN, "the rule read the file"
            await races[0]()  # another writer changes the file's aggregate meanwhile

    async with served(aggregate_validators=dict([aggregate_rules(Book, read_then_race)])) as scene:
        made = await send(scene, data=CSV_ISBN, name="s.csv")
        url = made.headers["location"]

        async def change_scan() -> None:
            changed = await scene.http.put(
                url,
                content=json.dumps(document(scene, label="Changed")).encode(),
                headers=scene.headers(
                    "ada", **{"Content-Type": "application/json", "If-Match": made.headers["etag"]}
                ),
            )
            assert changed.status_code == 200, changed.text

        races.append(change_scan)
        answer = await book_write(scene)
        assert answer.status_code == 409, answer.text


# --- the reader over a session ---


def seeded(iri: str, cls: type[BaseModel], **slots: object) -> BaseModel:
    return cls(id=iri, label="a file", **slots)


@asynccontextmanager
async def session_over(files: FakeFileStore) -> AsyncIterator[Session]:
    store = FakeStore()
    await store.create_dataset(FAKE_DATABASE)
    async with open_session(
        store,
        database=FAKE_DATABASE,
        tenant_iri=TENANT,
        principal=Principal(id=ADA),
        listings=Listings(load_schema(TOY_SCHEMA)),
        may_read=lambda iri: iri != HIDDEN_SCAN,
    ) as session:
        for model in (
            seeded(SCAN, Scan, file_key="k1", byte_size=len(CSV)),
            seeded(HIDDEN_SCAN, Scan, file_key="k1", byte_size=len(CSV)),
            seeded(CATALOGUE, CatalogueFile, file_key="k2", byte_size=LIMIT + 1),
            dune(book_iri(1), chapters=0),
        ):
            await session.add_graph(model.id, toy_mapper().to_triples(model))  # type: ignore[attr-defined]
        await files.create_bucket(FAKE_DATABASE)
        await files.put(FAKE_DATABASE, "k1", CSV)
        yield session


def reads(files: FakeFileStore) -> FileReads:
    return FileReads(files, lambda name: LIMIT if name == "CatalogueFile" else 10 * LIMIT)


def decode(name: str, iri: str, graph: Graph, tracked_in: URIRef | None) -> BaseModel:
    return toy_mapper().from_graph(generated_models(*MODULES).named(name), iri, graph, tracked_in)


def aggregate_reader(
    session: Session,
    files: FileReads | None,
    *,
    collected: dict | None = None,
    removed: frozenset[str] = frozenset(),
) -> AggregateReader:
    registry = AggregateValidators(
        load_schema(TOY_SCHEMA), {}, Path(TOY_SCHEMA).parent, files=files
    )
    context = GuardContext(collected=collected or {}, rely_on=lambda *_: None, removed=removed)
    return registry.reader(session, context, decode)


@pytest.mark.spec("rp-file-store", REQUIREMENT, HIDDEN)
@pytest.mark.parametrize(
    "iri",
    [HIDDEN_SCAN, f"{TENANT}/scans/{UUID(int=9)}", book_iri(1)],
    ids=["hidden", "none", "book"],
)
async def test_tc_2_6c_no_readable_aggregate_or_no_file_gives_none(iri: str) -> None:
    files = FakeFileStore()
    async with session_over(files) as session:
        assert await aggregate_reader(session, reads(files)).file_content(iri) is None


@pytest.mark.spec("rp-file-store", REQUIREMENT, CHECKED)
async def test_tc_2_6e_a_stored_size_over_the_class_limit_is_refused_unread() -> None:
    files = FakeFileStore()
    async with session_over(files) as session:
        with pytest.raises(PayloadTooLarge, match=CATALOGUE):
            await aggregate_reader(session, reads(files)).file_content(CATALOGUE)
        assert files.sent("get") == [], "no blob was read"


@pytest.mark.spec("rp-file-store", REQUIREMENT, CHECKED)
async def test_tc_2_6g_a_file_without_a_known_size_is_refused_unread() -> None:
    files = FakeFileStore()
    async with session_over(files) as session:
        await session.add_graph(
            SIZELESS, toy_mapper().to_triples(seeded(SIZELESS, Scan, file_key="k1"))
        )
        with pytest.raises(PayloadTooLarge, match="no known class or size"):
            await aggregate_reader(session, reads(files)).file_content(SIZELESS)
        assert files.sent("get") == [], "no blob was read"


@pytest.mark.spec("rp-file-store", REQUIREMENT, CHECKED)
async def test_tc_2_6h_a_removed_aggregate_gives_none() -> None:
    files = FakeFileStore()
    async with session_over(files) as session:
        reader = aggregate_reader(session, reads(files), removed=frozenset({SCAN}))
        assert await reader.file_content(SCAN) is None, "a file this transaction removed is gone"


@pytest.mark.spec("rp-file-store", REQUIREMENT, CHECKED)
async def test_tc_2_6i_a_collected_aggregate_is_read_from_the_transaction_not_the_store() -> None:
    files = FakeFileStore()
    async with session_over(files) as session:
        triples = tuple(
            toy_mapper().to_triples(seeded(SCAN, Scan, file_key="k3", byte_size=len(CSV_ISBN)))
        )
        await files.put(FAKE_DATABASE, "k3", CSV_ISBN)
        reader = aggregate_reader(session, reads(files), collected={SCAN: triples})
        assert await reader.file_content(SCAN) == CSV_ISBN, "the collected key names the blob"


@pytest.mark.spec("rp-file-store", REQUIREMENT, CHECKED)
async def test_tc_2_6j_a_blob_the_store_lacks_is_not_found() -> None:
    files = FakeFileStore()
    async with session_over(files) as session:
        await files.delete(FAKE_DATABASE, "k1")
        with pytest.raises(NotFound, match="is missing"):
            await aggregate_reader(session, reads(files)).file_content(SCAN)


def delete_reader(session: Session, files: FileReads | None) -> AggregateReader:
    registry = DeleteValidators(load_schema(TOY_SCHEMA), {}, Path(TOY_SCHEMA).parent, files=files)
    context = GuardContext(collected={}, rely_on=lambda *_: None, removed=frozenset())
    return registry.reader(session, context, decode)


def transformer_reader(session: Session, files: FileReads | None) -> AggregateReader:
    registry = WriteTransformers(
        load_schema(TOY_SCHEMA),
        {},
        Path(TOY_SCHEMA).parent,
        decode=decode,
        written=[],
        tenant_root="Library",
        files=files,
    )
    return registry.reader(session)


READERS: dict[str, Callable[[Session, FileReads | None], AggregateReader]] = {
    "aggregate": aggregate_reader,
    "delete": delete_reader,
    "transformer": transformer_reader,
}


@pytest.mark.spec("rp-file-store", REQUIREMENT, CHECKED)
@pytest.mark.parametrize("kind", READERS)
async def test_tc_2_6f_a_reader_built_without_files_refuses_and_with_files_reads(kind: str) -> None:
    files = FakeFileStore()
    async with session_over(files) as session:
        with pytest.raises(RuntimeError, match="no file store"):
            await READERS[kind](session, None).file_content(SCAN)
        assert await READERS[kind](session, reads(files)).file_content(SCAN) == CSV
