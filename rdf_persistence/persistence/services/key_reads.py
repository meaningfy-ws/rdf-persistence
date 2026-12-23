"""The session's reads of keys: the file keys the tenant still names and the key values held twice.

Split from ``AggregateReads`` by concern (fine-grained-access, the size limit); ``Session`` delegates to it.
"""

from collections.abc import Iterable

from rdflib import Literal

from rdf_persistence.core.domain.generated.rp_core import KeyDuplicate
from rdf_persistence.core.domain.sparql import fill, term, term_list
from rdf_persistence.persistence.services.session_scope import CommitRules, SessionScope
from rdf_persistence.persistence.services.unique_keys import duplicates, duplicates_query
from rdf_persistence.schema.services import vocabulary as v

READ_NAMED_KEYS = (
    "SELECT DISTINCT ?key WHERE { GRAPH ?g { ?s $p_file_key ?key } FILTER (?key IN ($keys)) }"
)


class KeyReads:
    """The key reads of one session, through its scope."""

    def __init__(self, scope: SessionScope, rules: CommitRules) -> None:
        self._scope = scope
        self._rules = rules

    async def named_file_keys(self, keys: Iterable[str]) -> set[str]:
        """The members of ``keys`` that some graph of the tenant database still names in ``rp:fileKey``."""
        wanted = [Literal(k) for k in keys]
        if not wanted:
            return set()
        text = fill(READ_NAMED_KEYS, p_file_key=term(v.FILE_KEY), keys=term_list(wanted))
        rows = await self._scope.rows(text)
        return {str(r.key) for r in rows}

    async def key_duplicates(self) -> list[KeyDuplicate]:
        """The key values two aggregates of the tenant or more hold now, for the keys of the session.

        Read-only (PD-11): an operator runs it after declaring a key and before deploying it. Ordered
        by key name, then values, then roots; a session without keys reports nothing and asks nothing.

        The session checks no access: every aggregate counts, whatever the principal may see; it is
        an operator's tool.

        Raises:
            DatabaseGone: The tenant database does not exist.
        """
        found: list[KeyDuplicate] = []
        for key in self._rules.keys:
            result = await self._scope.query(duplicates_query(key, self._scope.registry))
            found.extend(duplicates(key, result))
        return sorted(found, key=lambda d: (d.key_name, d.key_values, d.key_roots))
