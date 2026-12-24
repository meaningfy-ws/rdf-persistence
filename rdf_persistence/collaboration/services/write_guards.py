"""Write guards: what a transaction checks before it collects an add or a replace (PD-6).

``WriteGuards.prepare`` returns the triples to write or raises. The one rule so far is the
collection's: a root typed with a class that has ``ReferenceCollection`` among its ancestors names
a member class that is served, and members that exist, are minted for the tenant and are of that
class; its rule names slots and values a listing of that class accepts. Whoever may modify a
collection thus learns whether an IRI it names is a registered aggregate of the member class, and so,
by trying member classes, the class of a hidden aggregate whose IRI it holds, never its content
(RISK-8, accepted). What a collection is lives in ``collection_shape``, its checks in
``collection_guard`` and the walk over nesting collections in ``nesting_walk``.
"""

from pydantic import BaseModel
from rdflib import RDF, Graph, URIRef

from rdf_persistence.collaboration.services.aggregate_reader import root_types
from rdf_persistence.collaboration.services.aggregate_validators import (
    AggregateValidators,
    DeleteValidators,
)
from rdf_persistence.collaboration.services.rule_runs import (
    run_aggregate_validators,
    run_delete_validators,
)
from rdf_persistence.core.domain.exceptions import Conflict, InvalidBody, StoredDataInvalid
from rdf_persistence.core.domain.generated.rp_annotations import Tracked
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.persistence.services.guard_port import GuardContext
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.mapper import GeneratedModels, Mapper
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.toolkit_writes import in_system_reach
from rdf_persistence.persistence.services.write_request import changed_text
from rdf_persistence.reference_collections.services.collection_check import CollectionCheck
from rdf_persistence.reference_collections.services.collection_guard import CollectionGuard
from rdf_persistence.reference_collections.services.collection_shape import (
    collection_class,
    collection_classes,
)
from rdf_persistence.reference_collections.services.nesting_walk import NestingWalk
from rdf_persistence.workflow.services.workflows import Workflows


class WriteGuards:
    """The checks of the writes of one schema, built once and shared by every session."""

    def __init__(  # noqa: PLR0913 -- the schema's parts and the two registries of rules
        self,
        mapper: Mapper,
        models: GeneratedModels,
        listings: Listings,
        workflows: Workflows | None = None,
        *,
        validators: AggregateValidators | None = None,
        delete_validators: DeleteValidators | None = None,
    ) -> None:
        self._validators = validators
        self._delete_validators = delete_validators
        self._mapper = mapper
        self._models = models
        self._listings = listings
        self._collections = collection_classes(mapper.view)
        self._workflows = workflows
        self._walk = NestingWalk(mapper, models, self._collections)
        self._guard = CollectionGuard(mapper, listings, self._walk)

    @in_system_reach
    async def prepare(  # noqa: PLR0913 -- the WriteGuard port's signature (nested-collections PD-5)
        self,
        session: Session,
        iri: str,
        triples: list[Triple],
        stored: Tracked | None,
        allowed_state: str | None,
        *,
        allowed_assignees: frozenset[str] | None = None,
        context: GuardContext,
    ) -> list[Triple]:
        """The triples to write for the root ``iri`` (``stored`` is ``None`` for an add).

        ``allowed_state`` is the state the transaction allows the root to take, and
        ``allowed_assignees`` the exact set of assignees it allows the root to hold; only the
        workflow rule uses them.

        Raises:
            InvalidBody: The triples of a collection do not decode, or it names a member class that
                is not served, a member that is not a stored aggregate of the class, or a rule a
                listing refuses.
            InvalidIri: A member is not an aggregate IRI of the tenant.
            Forbidden: The triples of an aggregate under a workflow change its state.
        """
        graph = self._walk.graph_of(triples)
        name = collection_class(self._mapper.view, self._collections, iri, graph)
        if name is not None:
            decoded = self._walk.decoded(name, iri, graph)
            await self._guard.check_collection(
                CollectionCheck(session, iri, name, decoded, context, adding=stored is None)
            )
        if self._workflows is not None:
            triples = await self._workflows.keep_state(
                session, iri, triples, stored, allowed_state, allowed_assignees=allowed_assignees
            )
        await self._run_aggregate_validators(session, iri, triples, stored, context)
        return triples

    @in_system_reach
    async def prepare_remove(
        self, session: Session, iri: str, if_version: str, *, context: GuardContext
    ) -> None:
        """Run the consumer's delete rules on the root ``iri`` before its removal is collected (D-5).

        Nothing is read when no delete rule is registered (G-4, E15).

        Raises:
            Conflict: ``if_version`` is not the stored version: it wins over a refusal, as for a
                replace (E17).
            Refused: (a ``Conflict``) A rule refuses.
            RuntimeError: A rule is buggy, or the stored root does not decode or has types on two
                lines that a rule applies to.
            TypeError: A rule returns a value.
        """
        deletes = self._delete_validators
        if deletes is None or not deletes.has_rules:
            return
        graph, tracked_in, stored_version = await session.get_graph(iri)
        try:
            selected = deletes.select(iri, (str(t) for t in graph.objects(URIRef(iri), RDF.type)))
        except (
            InvalidBody
        ) as error:  # stored data the client cannot fix, and a delete has no body (D-13)
            raise RuntimeError(f"the stored {iri} is invalid: {error}") from error
        if selected is None:
            return
        name, rules = selected
        try:
            old = self._mapper.from_graph(self._models.named(name), iri, graph, tracked_in)
        except ValueError as error:
            raise RuntimeError(f"the stored {iri} does not decode: {error}") from error
        reader = deletes.reader(session, context, self._decode, iri)
        try:
            await run_delete_validators(rules, old, session.principal, reader)
        except Conflict as refusal:
            if (
                stored_version != if_version
            ):  # the client read an older state: not the rule's refusal
                raise Conflict(changed_text(iri, stored_version), iris=(iri,)) from refusal
            raise

    async def _run_aggregate_validators(
        self,
        session: Session,
        iri: str,
        triples: list[Triple],
        stored: Tracked | None,
        context: GuardContext,
    ) -> None:
        """Run the consumer's rules on the root as it is about to be written (aggregate-validators PD-6).

        Nothing is decoded or read when no rule applies (G-4).
        """
        validators = self._validators
        if validators is None or not validators.has_rules:
            return
        selected = validators.select(iri, root_types(iri, triples))
        if selected is None:
            return
        name, rules = selected
        new = self._decoded_new(name, iri, triples)
        old = None if stored is None else await self._decoded_stored(session, iri, validators)
        reader = validators.reader(session, context, self._decode, iri)
        await run_aggregate_validators(rules, old, new, session.principal, reader)

    def _decode(self, name: str, iri: str, graph: Graph, tracked_in: URIRef | None) -> BaseModel:
        """The root ``iri`` of class ``name`` as its model, for the reader a rule gets."""
        return self._mapper.from_graph(self._models.named(name), iri, graph, tracked_in)

    def _decoded_new(self, name: str, iri: str, triples: list[Triple]) -> BaseModel:
        """The root as written: no tracking slots, the session adds them after the guard."""
        try:
            return self._mapper.from_graph(
                self._models.named(name), iri, self._walk.graph_of(triples), None
            )
        except (ValueError, StoredDataInvalid) as error:
            raise InvalidBody(f"the triples of {iri} are not those of a {name}") from error

    async def _decoded_stored(
        self, session: Session, iri: str, validators: AggregateValidators
    ) -> BaseModel:
        """The root as stored, tracking included; a 500 if it does not decode, the client cannot fix it."""
        graph, tracked_in, _ = await session.get_graph(iri)
        name = validators.model_class(str(t) for t in graph.objects(URIRef(iri), RDF.type))
        try:
            if name is None:
                raise ValueError("it has no single root class")
            return self._mapper.from_graph(self._models.named(name), iri, graph, tracked_in)
        except ValueError as error:
            raise RuntimeError(f"the stored {iri} does not decode: {error}") from error
