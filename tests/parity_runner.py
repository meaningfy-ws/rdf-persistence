"""The runner of the parity world (graphql-read-write D-18): the two tenants, and what each surface did.

``tests.parity_world`` holds the steps.
"""

import asyncio
import itertools
import json
import re
from collections.abc import AsyncIterator, Callable, Coroutine, Iterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager, contextmanager, nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, quote

import httpx

from rdf_persistence import Store
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
from tests.parity_acts import SELECTED, Act
from tests.parity_data import Library, policy
from tests.scene import Scene, problem_of
from tests.toy import TOY_SCHEMA
from tests.toy_service import ADA, RITA, ToyService, drop_databases

_IRI = re.compile(
    r"https?://[^\s\"]*?([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})(?:/graph)?(?!/)"
)
_REFUSED = object()


@dataclass
class Outcome:
    """What a surface did with an act: the documents and what each page said of itself, or the problem."""

    pages: list[dict[str, Any]] = field(default_factory=list)
    items: list[dict[str, Any]] = field(default_factory=list)
    problem: dict[str, Any] | None = None


def bare(value: Any) -> Any:
    """``value`` as both surfaces can say it: no null, and a followed reference as the IRI it stands for.

    A list is sorted: no slot of the toy schema states an order, and the store gives none.
    """
    if isinstance(value, list):
        return sorted((bare(item) for item in value), key=lambda v: json.dumps(v, sort_keys=True))
    if not isinstance(value, dict):
        return value
    if list(value) == ["id"]:
        return value["id"]
    return {key: bare(item) for key, item in value.items() if item is not None}


def _closed(document: dict[str, Any], error: dict[str, Any], path: list[str | int]) -> None:
    """Write in ``document`` that a followed reference was refused: REST shows its IRI there, unfollowed."""
    assert error["extensions"]["problem"]["status"] == 403, error
    (slot,) = path
    assert slot not in document, error
    document[str(slot)] = _REFUSED


def same_but_closed(rest: dict[str, Any], graphql: dict[str, Any], closed: set[str]) -> None:
    """``graphql`` is ``rest``, but for the references to ``closed`` aggregates, which GraphQL refuses."""
    refused = {key for key, value in graphql.items() if value is _REFUSED}
    assert {rest[key] for key in refused} <= closed, f"{refused} is refused, and REST reads it"
    wrong = {
        key: {"REST": rest.get(key, "no key"), "GraphQL": graphql.get(key, "no key")}
        for key in (rest.keys() | graphql.keys()) - refused
        if rest.get(key, "no key") != graphql.get(key, "no key")
    }
    assert not wrong, wrong


class Parity:
    """The two tenants, and an act on either surface of either; ``run`` runs a coroutine to its end."""

    def __init__(self, service: ToyService, http: httpx.AsyncClient, libraries: list[Library]):
        self.service, self.http = service, http
        self.first, self.second = libraries
        self.run: Callable[[Coroutine[Any, Any, Any]], Any] = asyncio.run
        self.names = {
            iri.rsplit("/", 1)[-1]: name for lib in libraries for name, iri in lib.iris.items()
        }
        self.names |= {lib.scene.tenant_iri.rsplit("/", 1)[-1]: "tenant" for lib in libraries}
        self.cursors: dict[str, str] = {}

    async def give_cursors(self) -> None:
        """One cursor of each tenant, of its books by title."""
        for library in (self.first, self.second):
            page = await self.get(library, RITA, "books", "sort=label&limit=1")
            self.cursors[library.scene.tenant] = page.json()["next_cursor"]

    def filled(self, library: Library, text: str) -> str:
        """``text`` with each ``<name>`` as the IRI it has in ``library``."""
        other = self.second if library is self.first else self.first
        known = {
            **library.iris,
            **{f"other {name}": iri for name, iri in other.iris.items()},
            "missing": f"{library.iris['dune'][:-1]}f",
            "cursor": self.cursors.get(library.scene.tenant, ""),
        }
        return re.sub(r"<([a-z ]+)>", lambda m: known.get(m[1], m[0]), text)

    def named(self, value: Any) -> Any:
        """``value`` with each IRI as the name of its aggregate, the same in both tenants."""
        text = _IRI.sub(lambda m: self.names.get(m[1], "another"), json.dumps(value))
        return json.loads(text)

    async def get(self, library: Library, who: str, path: str, query: str = "") -> httpx.Response:
        scene = library.scene
        return await self.http.get(
            f"{scene.tenant}/{path}",
            params=parse_qsl(query, keep_blank_values=True),
            headers=scene.headers(who),
        )

    async def post(self, library: Library, who: str, query: str) -> dict[str, Any]:
        scene = library.scene
        answer = await self.http.post(
            f"{scene.tenant}/rp-graphql",
            json={"query": self.filled(library, query)},
            headers=scene.headers(who),
        )
        assert "data" in answer.json(), f"the query itself is wrong: {answer.text}"
        return answer.json()

    def _refusal(self, problem: dict[str, Any]) -> Outcome:
        said = {key: value for key, value in problem.items() if key != "instance"}
        return Outcome(problem=self.named(said))

    async def rest(self, act: Act, who: str, library: Library) -> Outcome:
        if act.query is None:
            iri = self.filled(library, f"<{act.asked}>")
            answer = await self.get(library, who, f"{act.collection}/{iri.rsplit('/', 1)[-1]}")
            if answer.status_code != 200:
                return self._refusal(problem_of(answer).model_dump(exclude_none=True))
            return Outcome(items=[bare(self.named(answer.json()))])
        found, more, query = Outcome(), "", self.filled(library, act.query)
        while True:
            answer = await self.get(library, who, act.collection, query + more)
            if answer.status_code != 200:
                return self._refusal(problem_of(answer).model_dump(exclude_none=True))
            cursor = self._page(found, answer.json())
            if not (act.walk and cursor):
                return found
            more = f"&cursor={quote(cursor)}"

    def _page(self, found: Outcome, page: dict[str, Any]) -> str | None:
        """Add ``page`` to ``found``; its cursor, which is opaque: only whether there is one is compared."""
        found.items += [bare(item) for item in self.named(page["items"])]
        cursor = page.get("next_cursor")
        said = {key: page[key] for key in ("total", "limit", "offset")}
        found.pages.append({**said, "more": cursor is not None, "size": len(page["items"])})
        return cursor

    async def graphql(self, act: Act, who: str, library: Library) -> Outcome:
        name, selection = SELECTED[act.collection]
        if act.query is None:
            answer = await self.post(
                library, who, f'{{ {name}(id: "<{act.asked}>") {{ {selection} }} }}'
            )
            if answer["data"][name] is None:
                return self._refused(answer, name)
            found = Outcome(items=[bare(self.named(answer["data"][name]))])
            for error in answer.get("errors", []):
                _closed(found.items[0], error, error["path"][1:])
            return found
        found, more, name = Outcome(), "", f"{name}Page"
        while True:
            answer = await self.post(
                library,
                who,
                f"{{ {name}({act.asked}{more})"
                f" {{ total limit offset next_cursor items {{ {selection} }} }} }}",
            )
            page = answer["data"][name]
            if page is None:
                return self._refused(answer, name)
            cursor = self._page(found, page)
            start = len(found.items) - len(page["items"])
            for error in answer.get("errors", []):
                _, _, index, *path = error["path"]
                _closed(found.items[start + index], error, path)
            if not (act.walk and cursor):
                return found
            more = f", cursor: {json.dumps(cursor)}"

    def _refused(self, answer: dict[str, Any], name: str) -> Outcome:
        (error,) = answer["errors"]
        assert error["path"] == [name], error
        return self._refusal(error["extensions"]["problem"])

    async def both(self, act: Act, who: str) -> tuple[Outcome, Outcome]:
        """The act over the HTTP API in the first tenant, and over GraphQL in the second."""
        return await self.rest(act, who, self.first), await self.graphql(act, who, self.second)

    async def titles(self) -> list[Any]:
        """The books of both tenants, as ada reads them."""
        pages = [await self.get(library, ADA, "books") for library in (self.first, self.second)]
        return [page.json()["items"] for page in pages]


@asynccontextmanager
async def _served(
    opened: AbstractAsyncContextManager[Store | None], prefix: str | None, schema: Path
) -> AsyncIterator[Parity]:
    ids = itertools.count(1)
    async with opened as store:
        service = ToyService(
            store,
            schema=schema,
            prefix=prefix,
            # deep enough for a page of books with the notes of their chapters
            toolkit=ToolkitSettings(
                graphql=GraphqlSettings(
                    enabled=True, max_depth=10, allow_writes=True, allow_deletes=True
                )
            ),
            rules=policy(),
            # IRIs that rise as they are minted, so a listing by IRI has one order in both tenants
            id_source=lambda _: f"00000000-0000-4000-8000-{next(ids):011d}0",
        )
        async with service.app.router.lifespan_context(service.app), service.client() as http:
            libraries = []
            for _ in range(2):
                scene = await Scene.set_up(service, http)
                libraries.append(Library(scene, {"dune": scene.book_iri}))
                await libraries[-1].fill()
                await libraries[-1].grant()
            parity = Parity(service, http, libraries)
            await parity.give_cursors()
            yield parity
        if store is not None and prefix is not None:
            await drop_databases(store, prefix)


@contextmanager
def parity_of(
    opened: AbstractAsyncContextManager[Store | None] | None = None,
    prefix: str | None = None,
    library: Path = TOY_SCHEMA,
) -> Iterator[Parity]:
    """The two tenants on the store ``opened`` gives (the fake without one); its databases have ``prefix``.

    ``library`` is the schema the service runs on, the fixture's or a patched copy of it.
    """
    with asyncio.Runner() as runner:
        served = _served(opened or nullcontext(), prefix, library)
        parity = runner.run(served.__aenter__())
        parity.run = runner.run
        try:
            yield parity
        finally:
            runner.run(served.__aexit__(None, None, None))
