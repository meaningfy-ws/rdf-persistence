"""The bound of a document the query surfaces write: the largest body REST accepts for it (#1324)."""

import json
from typing import Any

from linkml_runtime.linkml_model.meta import ClassDefinition
from rdflib import RDF, URIRef

from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.router import body_too_large
from rdf_persistence.api.services.document_scope import PLAIN_ID, TYPE_KEYS
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.persistence.services.aggregate_reads import Stored

STALE = ""  # no aggregate's version
# what a ``GET`` answers at the root and a ``PUT`` need not name: the write knows the IRI and the class
ROOT_KEYS = frozenset({PLAIN_ID, *TYPE_KEYS})


def compact(document: dict[str, Any]) -> bytes:
    """``document`` as compact as a client may send it, so that nothing REST accepts is refused."""
    return json.dumps(document, ensure_ascii=False, separators=(",", ":")).encode()


def require_sendable(kit: ServiceKit, data: bytes) -> None:
    """Refuse a document REST would not take as a body.

    Raises:
        PayloadTooLarge: ``data`` is over ``max_body_bytes``.
    """
    if len(data) > kit.max_body_bytes:
        raise body_too_large(kit.max_body_bytes)


async def changed_document(  # noqa: PLR0913 -- plain arguments (graphql-read-write D-7)
    kit: ServiceKit,
    iri: str,
    cls: ClassDefinition,
    found: Stored,
    body: dict[str, Any],
    not_sent: frozenset[str] = ROOT_KEYS,
) -> bytes:
    """The compact JSON a REST client sends to replace ``found``, as it reads it, with the slots of ``body`` changed.

    A ``null`` removes its slot. ``not_sent`` are the keys of the read a ``PUT`` may not name, or need not.
    """
    stored, graph, _ = found
    kind = kit.documents.rendered_class(map(str, stored.objects(URIRef(iri), RDF.type)), cls)
    seen = json.loads(await kit.documents.render(stored, graph, kind, JSON))
    kept = {key: value for key, value in seen.items() if key not in not_sent}
    return compact({key: value for key, value in {**kept, **body}.items() if value is not None})
