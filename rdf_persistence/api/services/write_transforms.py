"""The write transformers of a class applied to a body, inside the session of its write (PD-7)."""

import json
from collections.abc import Callable
from typing import Any

from linkml_runtime.linkml_model.meta import ClassDefinition
from pydantic import BaseModel

from rdf_persistence.api.services.documents import Documents
from rdf_persistence.collaboration.services.write_transformers import (
    WriteTransformers,
    run_write_transformers,
)
from rdf_persistence.core.domain.media import JSON, JSON_LD
from rdf_persistence.persistence.services.aggregate_reads import Stored
from rdf_persistence.persistence.services.session import Session


class WriteTransforms:
    """Runs the consumer's write transformers on a body."""

    def __init__(
        self,
        documents: Documents,
        transformers: WriteTransformers | None,
        require_class: Callable[[Stored, str, ClassDefinition], None],
    ) -> None:
        self._documents = documents
        self._transformers = transformers
        self._require_class = require_class

    def transforms(self, cls: ClassDefinition) -> bool:
        """Whether a write transformer applies to an aggregate of ``cls`` (the class, an ancestor or a descendant)."""
        return self._transformers is not None and self._transformers.applies_to(cls.name)

    async def transformed(
        self,
        session: Session,
        cls: ClassDefinition,
        iri: str,
        data: bytes,
        media_type: str,
        *,
        creating: bool,
        stored: Stored | None = None,
    ) -> tuple[bytes, str]:
        """The body and its media type after the write transformers of ``cls`` (PD-7, DEC-5 to DEC-7).

        Runs in the write's ``session``, which it does not open. A class without a transformer is
        left as it is: nothing is read. Else the body is the plain JSON (a JSON-LD one framed first)
        and the answer is that body with the derived slots set, as JSON. ``stored`` is the aggregate
        ``iri`` as the caller already read it; the transformers' ``old`` is then decoded from it, not
        read again, once it is checked to be of ``cls``.
        """
        transformers = self._transformers
        if transformers is None or not self.transforms(cls):
            return data, media_type
        body = await self._plain(session.tenant, cls, iri, data, media_type, creating=creating)
        named = self._documents.body_class(body, cls)
        rules = transformers.select(named.name)
        if not rules:
            return data, media_type
        if creating:
            old = None
        elif stored is not None:
            self._require_class(stored, iri, cls)  # a lone class is not checked before (D-4)
            old = transformers.decode_stored(iri, stored)
        else:
            old = await self._stored_model(transformers, session, cls, iri)
        body = await run_write_transformers(
            rules,
            old,
            body,
            session.principal,
            transformers.reader(session, iri),
            fields=self._documents.field_names(named) - {"id", "type"},
        )
        return json.dumps(body).encode(), JSON

    async def _plain(
        self,
        tenant: str,
        cls: ClassDefinition,
        iri: str,
        data: bytes,
        media_type: str,
        *,
        creating: bool,
    ) -> dict[str, Any]:
        """The plain JSON body of a write: JSON as sent, JSON-LD framed as a read gives it (DEC-7)."""
        if media_type == JSON_LD:
            return await self._documents.framed_body(
                data, cls, iri, creating=creating, tenant=tenant
            )
        return self._documents.plain_body(data)

    async def _stored_model(
        self, transformers: WriteTransformers, session: Session, cls: ClassDefinition, iri: str
    ) -> BaseModel:
        """The stored aggregate ``iri`` as its class, for a transformer's ``old``.

        Raises:
            NotFound: The aggregate has no graph, or is not of ``cls``.
        """
        stored = await session.stored_graph(iri)
        self._require_class(stored, iri, cls)
        return transformers.decode_stored(iri, stored)
