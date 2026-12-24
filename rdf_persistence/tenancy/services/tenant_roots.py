"""The root object of a tenant: building, vetting, relabelling and the consumer's validators on it (split-the-themes D-3)."""

import inspect
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import AbstractAsyncContextManager
from typing import Any

from linkml_runtime.linkml_model.meta import ClassDefinition
from pydantic import BaseModel, ValidationError
from rdflib import Graph, URIRef

from rdf_persistence.core.domain.exceptions import Conflict, InvalidBody
from rdf_persistence.core.domain.generated.rp_core import Principal
from rdf_persistence.core.domain.sparql import Triple
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.scope_guard import ScopeGuard
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.unit_of_work import UnitOfWork
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.schema_annotations import json_name
from rdf_persistence.schema.services.schema_roots import iri_type_of
from rdf_persistence.schema.services.schema_slots import holds_owned_part
from rdf_persistence.schema.services.schema_structure import LABEL
from rdf_persistence.schema.services.served_structure import (
    internal_predicates,
    refuse_internal,
    tenant_root_class,
)
from rdf_persistence.tenancy.services.access_records import RECORD_DESCRIPTION, AccessRecords

ID_SLOT = "id"  # the slot of a root object that holds its IRI


def plain(validators: Sequence[Callable[..., None]]) -> tuple[Callable[..., None], ...]:
    """``validators`` as a tuple, refusing a coroutine function: it would never be awaited, so it would always pass."""
    kept = tuple(validators)
    for validator in kept:
        if inspect.iscoroutinefunction(validator) or inspect.iscoroutinefunction(
            getattr(validator, "__call__", None)  # noqa: B004 -- a callable object's own method
        ):
            raise TypeError(f"a validator is a plain function, not async: {validator!r}")
    return kept


def run_validators(validators: Sequence[Callable[..., None]], old: Any, new: Any, who: Any) -> None:
    """Run ``validators`` in order on copies of ``old`` and ``new``; the first to refuse stops the write.

    Validators only refuse: what they do to their arguments is never written. ``InvalidBody`` and pydantic's
    ``ValidationError`` pass as they are (422). A validator that returns anything, or raises anything else (a
    toolkit error or an ``HTTPException`` included), is a bug in it: ``TypeError``, or ``RuntimeError`` chained to
    the error, both a 500.
    """
    for validator in validators:
        try:
            result: object = validator(
                None if old is None else old.model_copy(deep=True), new.model_copy(deep=True), who
            )
        except (InvalidBody, ValidationError):
            raise
        except Exception as error:
            raise RuntimeError(f"a validator raised {type(error).__name__}: {error}") from error
        if result is not None:
            if inspect.iscoroutine(result):
                result.close()  # never awaited: no warning
            raise TypeError(f"a validator returns None or raises, not {result!r}")


class TenantRoots:
    """Builds and vets the root object of a tenant, under the consumer's root validators."""

    def __init__(
        self,
        *,
        mapper: Mapper,
        root_class: type[BaseModel],
        iris: Iris,
        root_validators: Sequence[Callable[..., None]],
        tenant_session: Callable[..., AbstractAsyncContextManager[Session]],
        records: AccessRecords,
    ) -> None:
        """``tenant_session`` opens a session on a tenant's database; ``records`` reads and replaces its record."""
        self._mapper = mapper
        self._root_class = root_class
        self._iris = iris
        self._root_validators = plain(root_validators)
        self._internal = internal_predicates(mapper.view)
        self._tenant_session = tenant_session
        self._records = records

    def new_root(
        self, tenant: str, label: str, root_slots: Mapping[str, Any], creator: Principal
    ) -> BaseModel:
        """The root of the new tenant ``tenant``, built from ``root_slots`` and ``label`` and refused when a validator says so.

        Raises:
            InvalidBody: A part names its own ``id``, a slot is ``internal``, or a root validator refuses the root.
            ValueError: ``root_slots`` is not valid (pydantic's ``ValidationError``).
        """
        slots = self.with_part_iris(tenant_root_class(self._mapper.view).name, root_slots, tenant)
        root = self._root_class.model_validate({**slots, LABEL: label, ID_SLOT: tenant})
        refuse_internal(self._mapper.to_graph(root), self._internal)
        run_validators(self._root_validators, None, root, creator)
        return root

    def with_part_iris(
        self, class_name: str, slots: Mapping[str, Any], tenant: str
    ) -> dict[str, Any]:
        """``slots`` of a ``class_name`` in the tenant root's aggregate, each owned part, nested ones too, given an
        IRI by the part template, as an ordinary create mints one (#276).

        Raises:
            InvalidBody: A part names its own ``id``: the IRI policy assigns it.
        """
        view = self._mapper.view
        found = dict(slots)
        for slot in view.class_induced_slots(class_name):
            key = json_name(slot)
            if key not in found or not holds_owned_part(view, slot):
                continue
            # ponytail: the slot's range names the type; a part typed as a subclass needs the body's type
            part_class = view.get_class(str(slot.range))
            value = found[key]
            found[key] = (
                [self.part_with_iri(part_class, p, tenant) for p in value]
                if isinstance(value, list)
                else self.part_with_iri(part_class, value, tenant)
            )
        return found

    def part_with_iri(self, part_class: ClassDefinition, part: Any, tenant: str) -> Any:
        """``part`` of the tenant root's aggregate with its own parts given IRIs, and its IRI minted when its class
        has an identifier."""
        if not isinstance(part, Mapping):
            return part  # not an object: the root's validation refuses it
        if ID_SLOT in part:
            raise InvalidBody("the service assigns the IRI of a part of a new tenant's root")
        inner = self.with_part_iris(part_class.name, part, tenant)
        if self._mapper.view.get_identifier_slot(part_class.name, use_key=False) is None:
            return inner
        return {
            **inner,
            ID_SLOT: str(self._iris.mint_part(tenant, tenant, iri_type_of(part_class))),
        }

    def vet_restored_root(self, tenant: str, graph: Graph, restorer: Principal) -> str:
        """The label of the root of ``tenant`` in ``graph`` (its meta graph), once it decodes and the root validators
        accept it as a new root made by ``restorer``; the new tenant's label is this one (tenant-dump-restore PD-5).

        Raises:
            InvalidBody: The root does not decode, or a root validator refuses it.
        """
        try:
            root = self._mapper.from_graph(self._root_class, tenant, graph, self._iris.meta(tenant))
            run_validators(self._root_validators, None, root, restorer)
        except ValueError as error:  # pydantic's ValidationError is one; InvalidBody is not
            raise InvalidBody(f"the dump's root cannot be restored: {error}") from error
        return str(getattr(root, LABEL))

    async def rename(
        self,
        tenant: str,
        label: str,
        if_version: str,
        principal: Principal,
        *,
        may_read: Callable[[str], bool] | None = None,
        guard: ScopeGuard | None = None,
    ) -> str:
        """Give the tenant a new label, in its root and in its access record, whose description follows; answers the record's new version.

        ``may_read`` or ``guard`` (not both) is kept on the session that writes the root, for the
        aggregate validators of its class; a guard also checks that write.

        The record's version is checked and the label validated first, so a stale or invalid rename
        writes nothing. The root is written before the record: a failure between the two leaves the
        root renamed and the record not, and the same rename repeated writes both (PD-3).

        Raises:
            NotFound: The tenant has no access record.
            Conflict: The record is no longer at ``if_version``; the record is unchanged.
            ValueError: ``label`` is not valid (pydantic's ``ValidationError``).
        """
        record, version = await self._records.get(tenant)
        if version != if_version:
            raise Conflict(f"{tenant} was changed by someone else since it was read")
        record.label = label  # validates the label before anything is written
        record.description = RECORD_DESCRIPTION.format(label=label.rstrip("."))
        await self.relabel_root(tenant, label, principal, may_read, guard)
        return await self._records.replaced(tenant, principal, record, if_version)

    async def relabel_root(
        self,
        tenant: str,
        label: str,
        principal: Principal,
        may_read: Callable[[str], bool] | None,
        guard: ScopeGuard | None,
    ) -> None:
        """Store ``label`` in the tenant's root, under the root's own version."""
        async with self._tenant_session(
            tenant, principal, may_read=may_read, guard=guard
        ) as session:
            work = UnitOfWork(session, self._mapper)
            root = await work.get(self._root_class, tenant)
            old = root.model_copy(deep=True)
            setattr(root, LABEL, label)  # every root is Described and has a label
            run_validators(self._root_validators, old, root, principal)
            work.add(root)
            await work.commit()

    async def vet_root(self, tenant: str, triples: Iterable[Triple], principal: Principal) -> None:
        """Refuse a replacement body of the tenant's root that gives the tenant another label than its record has (PD-3), or that a root validator refuses.

        Raises:
            NotFound: The tenant has no access record.
            InvalidBody: The body's label is not the record's, or a root validator refuses the body.
        """
        record, _ = await self._records.get(tenant)
        graph = Graph()
        for triple in triples:
            graph.add(triple)
        refused = InvalidBody("the label of a tenant is changed through its label route")
        try:
            sent = self._mapper.from_graph(self._root_class, tenant, graph, graph_iri(tenant))
        except ValueError as error:  # no statement about the tenant, or no label to decode
            raise refused from error
        # the mapper reads one value of a single-valued slot: two labels would pass as the first
        labels = set(graph.objects(URIRef(tenant), v.predicate(LABEL)))
        if len(labels) != 1 or getattr(sent, LABEL) != record.label:
            raise refused
        if self._root_validators:
            async with self._tenant_session(tenant, principal) as session:
                stored = await UnitOfWork(session, self._mapper).get(self._root_class, tenant)
            # the replace keeps the stored root's internal slots (Aggregates.replace), so old and new compare like for like
            for statement in self._mapper.to_graph(stored):
                if statement[1] in self._internal:
                    graph.add(statement)
            sent = self._mapper.from_graph(self._root_class, tenant, graph, graph_iri(tenant))
            run_validators(self._root_validators, stored, sent, principal)
