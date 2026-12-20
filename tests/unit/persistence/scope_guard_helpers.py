"""What ``test_scope_guard`` and ``test_commit_triples`` share: the recording guard and the books they store.

Not a test file: a test module is never imported by another (``test_no_cross_test_imports``).
"""

from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager

from rdflib import Graph

from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from rdf_persistence.persistence.services.generated.rp_persistence_services import CommitChange
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.testkit import FakeStore
from tests.toy import TOY_SCHEMA, book_iri, dune, toy_mapper
from tests.unit.persistence.dependent_helpers import opened

B1, B2, B3, B4 = (book_iri(n) for n in range(1, 5))


class RecordingGuard:
    """A ``ScopeGuard`` that records what it is asked, answers from fixed sets and calls no store (RISK-4)."""

    def __init__(
        self,
        *,
        unreadable: Sequence[str] = (),
        hides: Sequence[str] = (),
        refuses_commit: bool = False,
        lists: bool = True,
        updates_seen: Callable[[], int] = lambda: 0,
    ) -> None:
        self.unreadable = set(unreadable)
        self.hides = frozenset(hides)
        self.lists = lists
        self.refuses_commit = refuses_commit
        self.updates_seen = updates_seen
        self.agent = None
        self.calls: list[tuple] = []
        self._depth = 0

    def require_read(self, iri: str) -> None:
        self.calls.append(("require_read", iri))
        if iri in self.unreadable:
            raise NotFound(f"no aggregate {iri}")

    def may_read(self, iri: str) -> bool:
        self.calls.append(("may_read", iri))
        return iri not in self.unreadable

    def hidden(self) -> frozenset[str]:
        self.calls.append(("hidden",))
        return self.hides

    def visible(self, root: str, graph: Graph) -> Graph:
        return graph

    def visible_in_listing(self, roots: Iterable[str], graph: Graph) -> Graph:
        return graph

    def refuses_predicate(self, class_iris: Iterable[str], predicate: str) -> bool:
        return False

    def refused_slot(self, predicate: str, class_iris: Iterable[str] | None = None) -> str | None:
        return None

    def protects(self, predicate: str) -> bool:
        return False

    def require_listing(self) -> None:
        self.calls.append(("require_listing",))
        if not self.lists:
            raise Forbidden("read is not permitted")

    async def require_commit(self, changes: Sequence[CommitChange]) -> None:
        self.calls.append(("require_commit", list(changes), self.updates_seen()))
        if self.refuses_commit:
            raise Forbidden("the commit is refused")

    @contextmanager
    def trusted(self, verb: str) -> Iterator[None]:
        self._depth += 1
        try:
            yield
        finally:
            self._depth -= 1

    @property
    def is_trusted(self) -> bool:
        return self._depth > 0

    def commits(self) -> list[tuple]:
        return [c for c in self.calls if c[0] == "require_commit"]


def open_books(store: FakeStore, **options):
    return opened(store, listings=Listings(load_schema(TOY_SCHEMA)), **options)


async def put(session: Session, iri: str) -> str:
    return await session.add_graph(iri, toy_mapper().to_triples(dune(iri, chapters=1)))


async def stored(store: FakeStore, *iris: str) -> dict[str, str]:
    """The versions of ``iris``, stored by a session with no guard (system reach)."""
    async with open_books(store) as session:
        return {iri: await put(session, iri) for iri in iris}
