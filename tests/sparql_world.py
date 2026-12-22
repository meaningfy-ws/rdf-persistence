"""The toy library of the gated SPARQL scenarios: three books, Ada their editor, the route switched on.

One toy service over a ``FakeStore`` (it evaluates the query text over the dataset sent) and one event loop
per scenario; the features of ``rp-sparql-surface`` share it. Books ``b1``, ``b2``, ``b3`` have the titles
Dune, Emma and Ulysses.
"""

import asyncio
import json

import httpx

from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    SparqlSettings,
    ToolkitSettings,
)
from rdf_persistence.testkit import FakeStore
from tests.scene import Scene
from tests.toy_service import ADA, DUNE_BODY, ToyService

TITLES = ("Dune", "Emma", "Ulysses")


class WaitingStore(FakeStore):
    """A ``FakeStore`` whose ``query_within`` waits for ``release`` once ``block`` is set."""

    def __init__(self) -> None:
        super().__init__()
        self.block = False
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def query_within(self, *args, **kwargs):
        if self.block:
            self.started.set()
            await self.release.wait()
        return await super().query_within(*args, **kwargs)


class World:
    """One toy library with three books, and the answers the scenario's callers got."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.answers: list[httpx.Response] = []
        self.serve(SparqlSettings(enabled=True))

    def serve(self, sparql: SparqlSettings, graphql: GraphqlSettings | None = None) -> None:
        """Serve a fresh library under ``sparql`` and ``graphql`` (on by default); the previous one, if any, is closed first."""
        if hasattr(self, "http"):
            self.close()
        self.store = WaitingStore()
        toolkit = ToolkitSettings(sparql=sparql, graphql=graphql or GraphqlSettings(enabled=True))
        self.service = ToyService(store=self.store, toolkit=toolkit)
        self.lifespan = self.service.app.router.lifespan_context(self.service.app)
        self.http = self.service.client()
        self.run(self.lifespan.__aenter__())
        self.scene = self.run(Scene.set_up(self.service, self.http))
        self.books = {"b1": self.scene.book_iri}
        self.run(self._add_books())

    async def _add_books(self) -> None:
        for name, title in zip(("b2", "b3"), TITLES[1:], strict=True):
            made = await self.http.post(
                f"{self.scene.tenant}/books",
                json={**DUNE_BODY, "label": title},
                headers=self.scene.headers(ADA),
            )
            self.books[name] = made.json()["id"]

    def run(self, coroutine):
        return self.loop.run_until_complete(coroutine)

    def close(self) -> None:
        self.run(self.http.aclose())
        self.run(self.lifespan.__aexit__(None, None, None))

    async def ask(self, text: str, headers: dict[str, str] | None = None) -> httpx.Response:
        """The route's answer to ``text``; Ada's bearer unless ``headers`` say otherwise."""
        path = f"{self.scene.tenant}/rp-sparql"
        sent = self.scene.headers(ADA) if headers is None else headers
        return await self.http.get(path, params={"query": text}, headers=sent)

    def ask_as(self, text: str, headers: dict[str, str] | None = None) -> None:
        self.answers.append(self.run(self.ask(text, headers)))

    def rows(self, answer: httpx.Response, name: str) -> set[str]:
        assert answer.status_code == 200, answer.text
        return {row[name]["value"] for row in json.loads(answer.text)["results"]["bindings"]}
