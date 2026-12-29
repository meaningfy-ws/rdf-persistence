"""The writes of a stored file's document the query surfaces share (graphql-rest-coverage D-6): change and delete.

Each makes the access check REST's file route makes, then its class check, then the kit call that
route makes, with the caller's guard. The bytes come and go over REST only.

``expected`` is as in ``surface_writes``; ``declined`` are the file classes the consumer serves itself.
"""

import json
from typing import Any

from linkml_runtime.linkml_model.meta import ClassDefinition
from rdflib import RDF, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import VerifiedCaller
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.auth import Gate
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.router import HeadReader, body_too_large
from rdf_persistence.api.entrypoints.surface_writes import Written, _served_class
from rdf_persistence.api.services.document_scope import PLAIN_ID, TYPE_KEYS
from rdf_persistence.api.services.multipart_upload import SERVICE_SLOTS
from rdf_persistence.core.domain.exceptions import BadQuery
from rdf_persistence.core.domain.media import JSON

_STALE = ""  # no aggregate's version
# what a ``GET`` answers and a ``PUT`` may not name, or need not: the write knows the IRI and the class
_NOT_SENT = frozenset({PLAIN_ID, *TYPE_KEYS, *SERVICE_SLOTS})


async def _file_class(
    kit: ServiceKit,
    session: HeadReader,
    iri: str,
    expected: ClassDefinition,
    declined: frozenset[str],
) -> ClassDefinition:
    """The served class of the file at ``iri``, once it is an ``expected`` whose file routes REST mounts.

    Raises:
        NotFound: Nothing served is at ``iri``, or it is not an ``expected``.
        BadQuery: The consumer declined the file routes of its class.
    """
    cls = await _served_class(kit, session, iri, expected)
    if cls.name in declined:
        raise BadQuery(f"the service writes the files of {cls.name} by its own routes")
    return cls


async def change_file_document(  # noqa: PLR0913 -- plain arguments (graphql-read-write D-7)
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    version: str,
    body: dict[str, Any],
    expected: ClassDefinition,
    declined: frozenset[str] = frozenset(),
) -> Written:
    """Change the slots ``body`` names of the file at ``iri`` if it is still at ``version``, as a ``GET`` and a ``PUT`` do; a ``null`` removes its slot.

    Raises:
        NotFound: The tenant or the aggregate is not visible to the caller, or is no ``expected``.
        Forbidden: The caller, or its agent, may not modify the aggregate, or a slot the change drops.
        BadQuery: The consumer declined the file routes of its class.
        Conflict: The aggregate is no longer at ``version``.
        PayloadTooLarge: The changed document is over ``max_body_bytes``, so a ``PUT`` could not send it.
        InvalidBody: The document breaks the class's shapes, or names a slot the service sets.
    """
    access = await kit.gate.check(caller, kit.tenant_iri(tenant), iri, Action.MODIFY)
    async with kit.checked_session(caller, access) as session:
        cls = await _file_class(kit, session, iri, expected, declined)
        stored, graph, read = await session.get_graph(iri)
    types = map(str, stored.objects(URIRef(iri), RDF.type))
    kind = kit.documents.rendered_class(types, cls)
    seen = json.loads(await kit.documents.render(stored, graph, kind, JSON))
    kept = {key: value for key, value in seen.items() if key not in _NOT_SENT}
    changed = {key: value for key, value in {**kept, **body}.items() if value is not None}
    # as compact as a client may send it, so that nothing REST accepts is refused
    document = json.dumps(changed, ensure_ascii=False, separators=(",", ":")).encode()
    # a stale version is a conflict, whatever the size of a document its caller has not read
    if version == read and len(document) > kit.max_body_bytes:
        raise body_too_large(kit.max_body_bytes)
    left = await kit.change_document(
        access.tenant,
        caller.principal,
        cls,
        iri,
        document,
        # a version newer than the document read must not write that document back
        version if version == read else _STALE,
        guard=kit.guard(caller, access),
    )
    return Written(iri, left, cls, access)


async def remove_file(  # noqa: PLR0913 -- plain arguments (graphql-read-write D-7)
    kit: ServiceKit,
    caller: VerifiedCaller,
    tenant: str,
    iri: str,
    version: str,
    expected: ClassDefinition,
    declined: frozenset[str] = frozenset(),
) -> str:
    """Delete the file at ``iri``, its document and the bytes only it names, if it is still at ``version``, as ``DELETE`` does.

    Raises:
        NotFound: The tenant or the aggregate is not visible to the caller, or is no ``expected``.
        Forbidden: The caller, or its agent, may not delete the aggregate.
        BadQuery: The consumer declined the file routes of its class.
        Conflict: The aggregate is no longer at ``version``.
        InUse: The class refuses deletion while referred to; the referrers the caller may not read are counted.
    """
    access = await kit.gate.check(caller, kit.tenant_iri(tenant), iri, Action.DELETE)
    async with kit.collaboration(Gate.authorised(caller, access, iri)) as collaboration:
        await _file_class(kit, collaboration.session, iri, expected, declined)
        await kit.remove_with_files(
            access.tenant,
            caller.principal,
            iri,
            version,
            readable=collaboration.readable_referrers,
            guard=kit.guard(caller, access),
        )
    return iri
