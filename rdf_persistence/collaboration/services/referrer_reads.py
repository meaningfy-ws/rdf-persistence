"""Who refers to a resource, behind the caller's access: the referrers and which of them the caller may read (PD-1, PD-3, PD-9)."""

from collections.abc import Callable, Sequence
from functools import partial

from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.services.discussion import Discussion
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import ReferrerList
from rdf_persistence.collaboration.services.referrer_naming import located, named, referrer_item
from rdf_persistence.core.domain.exceptions import BadQuery, InvalidIri
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.generated.rows.rp_persistence_rows import ReferrerRow
from rdf_persistence.persistence.services.session import Session


class ReferrerReads:
    """The referrers of an aggregate that one caller may read."""

    def __init__(  # noqa: PLR0913 -- the collaborators of one tenant's session, wired by Collaboration
        self,
        session: Session,
        *,
        view: SchemaView,
        policy: AccessPolicy,
        iris: Iris,
        caller: VerifiedCaller,
        access: CallerAccess,
        discussion: Discussion,
    ) -> None:
        self._session = session
        self._view = view
        self._policy = policy
        self._iris = iris
        self._caller = caller
        self._access = access
        self._discussion = discussion

    async def referrers(
        self, iri: str, *, class_name: str | None = None, slot: str | None = None
    ) -> ReferrerList:
        """The aggregates of the tenant that refer to ``iri`` and that the caller may read, one item per
        referrer and slot, sorted by IRI and slot; ``hidden_count`` is the number of other referring
        aggregates, each counted once and never named.

        ``class_name`` and ``slot`` keep only the listed referrers of that schema class and the links
        by that slot. The hidden count ignores them: it counts every referrer the caller may not
        read, so narrowing cannot show the class or slot of one. The links of a comment to what it
        was made on do not count.

        Raises:
            InvalidIri: ``iri`` is not an aggregate IRI the policy mints for the tenant.
            NotFound: The caller can see nothing of ``iri``.
            Forbidden: The caller may see ``iri`` but not read it.
            BadQuery: ``class_name`` or ``slot`` is not a name of the schema.
            DatabaseGone: The tenant database does not exist.
        """
        self.require_readable(iri)
        self.require_names(class_name, slot)
        rows = await self._session.referrer_rows(iri)
        readable = await self.readable_referrers(iri, rows)
        return self.listed(
            named(self._view, rows),
            class_name,
            slot,
            readable,
            partial(located, self._view, self._iris),
        )

    async def readable_referrers(self, iri: str, rows: Sequence[ReferrerRow]) -> set[str]:
        """Of the referrers of ``iri`` in ``rows``, the IRIs the caller may read (PD-9, DEC-3).

        A comment is readable when its thread shows it to the caller and by no other right; any
        other referrer, when the caller may read it (PD-3, PD-30). It checks nothing of ``iri``.
        """
        judged = await self._discussion.judged(iri, rows)
        return {
            referrer
            for referrer in {row.referrer for row in rows}
            if (
                judged[referrer]
                if referrer in judged
                else self._policy.may(self._caller, self._access, referrer, Action.READ)
            )
        }

    def require_readable(self, iri: str) -> None:
        if not self._iris.is_aggregate(self._access.tenant, iri):
            raise InvalidIri(f"{iri} is not an aggregate of the tenant")
        self._policy.decide(self._caller, self._access, iri, Action.READ)

    def require_names(self, class_name: str | None, slot: str | None) -> None:
        if class_name is not None and self._view.get_class(class_name) is None:
            raise BadQuery(f"the schema has no class {class_name!r}")
        if slot is not None and self._view.get_slot(slot) is None:
            raise BadQuery(f"the schema has no slot {slot!r}")

    @staticmethod
    def listed(
        named: set[tuple[str, str, str]],
        class_name: str | None,
        slot: str | None,
        readable: set[str],
        locate: Callable[[str, str], tuple[str, str] | None],
    ) -> ReferrerList:
        """The items of the ``readable`` referrers, narrowed and sorted, and the number of other referrers (PD-26).

        ``locate(class name, IRI)`` gives the ``(rp_path, id)`` a referrer is served at, or ``None``:
        both fields of an item are set from it, or neither.
        """
        referrers = {referrer for referrer, _, _ in named}
        items = [
            referrer_item(r, c, s, locate(c, r))
            for r, c, s in sorted(named)
            if r in readable and class_name in (None, c) and slot in (None, s)
        ]
        return ReferrerList(referrers=items or None, hidden_count=len(referrers - readable))
