"""The parts a session hands its transactions, and what a transaction builds from them (#914).

``SessionParts`` holds the session's scope, rules, reads, loaded graphs and log; a ``Transaction``
takes it whole instead of five arguments, and asks it for the ledger, the cascade and the commit
request, so it builds none of them itself. It is behaviour over services, not a LinkML model:
P-0007 covers data.
"""

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from rdf_persistence.persistence.services.aggregate_reads import AggregateReads
from rdf_persistence.persistence.services.cascade import Cascade
from rdf_persistence.persistence.services.commit_refusals import CommitRefusals
from rdf_persistence.persistence.services.commit_request import CommitRequest
from rdf_persistence.persistence.services.commit_state import Ledger
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.loaded_graphs import LoadedGraphs
from rdf_persistence.persistence.services.referrers import Readable, readable_by
from rdf_persistence.persistence.services.session_scope import CommitRules, SessionScope
from rdf_persistence.provenance.services.provenance import Served

if TYPE_CHECKING:
    from rdf_persistence.persistence.services.session import Session


@dataclass(frozen=True)
class SessionParts:
    """What a session gives each of its transactions; the session itself is passed per call."""

    scope: SessionScope
    rules: CommitRules
    reads: AggregateReads
    loaded: LoadedGraphs
    log: logging.Logger

    @classmethod
    def of(
        cls,
        scope: SessionScope,
        rules: CommitRules,
        listings: Listings | None,
        log: logging.Logger,
    ) -> "SessionParts":
        """The parts of a session on its ``scope`` and ``rules``, reading through ``listings``."""
        reads = AggregateReads(scope, rules, listings)
        return cls(scope, rules, reads, LoadedGraphs(scope, reads), log)

    def ledger(self, served: Served | None) -> Ledger:
        """The ledger of a new transaction; it reads the scope's clock."""
        return Ledger.of(self.scope, self.rules, served)

    def cascade(self) -> Cascade:
        """The cascade of a new transaction, over the session's dependence rules."""
        scope, rules = self.scope, self.rules
        return Cascade(
            rules.dependence,
            rules.max_roots,
            scope.registry,
            scope.may_read,
            graph_of=scope.graph,
            query=scope.rows,
            asked=scope.asked,
        )

    def request(
        self,
        ledger: Ledger,
        cascade: Cascade,
        session: "Session",
        readable: Readable | None,
        remove_read: Callable[[str, str, str | None], Awaitable[None]],
    ) -> CommitRequest:
        """The request that sends ``ledger``'s changes, built at commit time."""
        scope, rules = self.scope, self.rules
        # the diagnosis reads in system reach: a refused part the caller may not read still counts (DD-31)
        reads = AggregateReads(replace(scope, guard=None), rules, None)
        readable = readable or readable_by(scope.checking)  # L1-W4
        refusals = CommitRefusals(scope, rules, ledger, cascade, reads, readable)
        return CommitRequest(
            scope, rules, ledger, cascade, refusals, session, self.log, remove_read
        )
