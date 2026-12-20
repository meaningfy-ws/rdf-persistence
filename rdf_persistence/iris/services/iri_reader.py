"""``IriReader``: what an IRI is, read back by the templates of a policy (split-the-themes D-4)."""

import re
from functools import cached_property
from urllib.parse import unquote

from rdflib import URIRef

from rdf_persistence.core.domain.exceptions import InvalidIri, NotFound
from rdf_persistence.iris.domain.layout import (
    APPLICATION_ID,
    GRAPH_SUFFIX,
    is_canonical_uuid,
)
from rdf_persistence.iris.services.generated.templates.rp_iris_templates import IriParts
from rdf_persistence.iris.services.iri_policy import PROVISIONAL_PREFIX, parts
from rdf_persistence.iris.services.iri_templates import IriTemplates


class IriReader:
    """Tells the kind of an IRI and reads its ids, by the patterns of ``templates``."""

    def __init__(self, templates: IriTemplates) -> None:
        self._templates = templates

    @cached_property
    def _principal_re(self) -> re.Pattern[str]:
        return self._templates.pattern(self._templates.template("principal_template"))

    def account_of(self, principal: str) -> str | None:
        """The ``sub`` (unquoted) of a principal the ``principal_template`` matches, of any issuer; else ``None``.

        The inverse of ``principal``. Whether the issuer is a trusted one is not asked here.
        """
        found = self._principal_re.fullmatch(str(principal))
        return unquote(found["sub"]) if found else None

    def _reads_reserved(self, found: IriParts) -> bool:
        """True when a matched ``id`` is a reserved word, or a matched ``tenant_id`` is one other than ``app``."""
        reserved = self._templates.reserved
        return found.id in reserved or (
            found.tenant_id in reserved and found.tenant_id != APPLICATION_ID
        )

    def belongs(self, found: IriParts, tenant: str | None) -> bool:
        """True when the match reads no reserved word as an id, and its tenant is ``tenant`` (``None``: not checked)."""
        if self._reads_reserved(found):
            return False
        if tenant is None:
            return True
        if found.tenant is not None and found.tenant != tenant:
            return False
        return found.tenant_id is None or found.tenant_id == self._templates.id_of(tenant)

    def is_activity(self, tenant: str | None, iri: str) -> bool:
        """True when ``iri`` is what the activity template mints for ``tenant`` (``None``: for any tenant).

        The default template reads ``urn:uuid:`` and a canonical UUID, whatever the tenant.
        """
        tenant = None if tenant is None else str(tenant)
        found = self._templates.activity_re.fullmatch(str(iri))
        return found is not None and self.belongs(parts(found), tenant)

    def activity_uuid(self, iri: str) -> str:
        """The UUID of a ``urn:uuid:`` activity id, or of an IRI ``is_activity`` accepts for some tenant.

        Under a ``{tenant}`` template the tenant reads any text: a caller that holds a tenant checks
        ``is_activity(tenant, iri)`` first.

        Raises:
            ValueError: ``iri`` is neither.
        """
        text = str(iri)
        provisional = text.removeprefix(PROVISIONAL_PREFIX)
        if provisional != text and is_canonical_uuid(provisional):
            return provisional
        found = self._templates.activity_re.fullmatch(text)
        if found is not None and self.belongs(parts(found), None):
            return str(parts(found).id)
        raise ValueError(f"not an activity id of this policy: {text!r}")

    def is_aggregate(self, tenant: str, iri: str) -> bool:
        """True for what the toolkit mints as an aggregate of ``tenant``, or its root or access record.

        The application has no root object and no access record: for it, only an aggregate.
        Anything else could alias another graph, and an activity IRI is never an aggregate.
        """
        tenant, iri = str(tenant), str(iri)  # a URIRef never equals the str of the same text
        if self.is_activity(tenant, iri):
            return False
        if tenant != str(self._templates.application) and iri in (
            tenant,
            str(self._templates.access(tenant)),
        ):
            return True
        found = self._templates.aggregate_re.fullmatch(iri)
        return found is not None and self.belongs(parts(found), tenant)

    def aggregate_id_of(self, iri: str) -> str | None:
        """The id an aggregate IRI ends in, or ``None`` for any other IRI (a tenant root, a foreign IRI).

        It does not check the tenant: the IRI comes from the tenant's own read of its referrers.
        """
        if self.is_activity(None, iri):
            return None
        found = self._templates.aggregate_re.fullmatch(str(iri))
        return None if found is None else parts(found).id

    def is_loaded_graph(self, tenant: str | None, iri: str, root: str | None = None) -> bool:
        """True when ``iri`` is what the toolkit mints as a loaded graph of ``tenant`` (and of ``root``, when given)."""
        tenant = None if tenant is None else str(tenant)
        root = None if root is None else str(root)
        found = self._templates.loaded_re.fullmatch(str(iri))
        if found is None or self.is_activity(tenant, iri):
            return False
        read = parts(found)
        if not self.belongs(read, tenant):
            return False
        named = read.root
        if root is not None and named is not None:
            return named == root
        return tenant is None or named is None or self.is_aggregate(tenant, named)

    def is_aggregate_graph(self, tenant: str, iri: str) -> bool:
        """True when ``iri`` is the ``graph_iri`` of an aggregate of ``tenant`` (never of the tenant root)."""
        tenant, iri = str(tenant), str(iri)
        root = iri.removesuffix(GRAPH_SUFFIX)
        not_a_graph_root = (iri, tenant, str(self._templates.access(tenant)))
        return root not in not_a_graph_root and self.is_aggregate(tenant, root)

    def tenant_of_access(self, access_record_iri: str) -> URIRef:
        """The tenant an access record belongs to; the inverse of ``access`` (PD-10).

        Raises:
            InvalidIri: ``access_record_iri`` is not what the access template mints.
        """
        found = self._templates.access_re.fullmatch(str(access_record_iri))
        if found is None:
            raise InvalidIri(f"not an access record IRI: {access_record_iri!r}")
        read = parts(found)
        try:
            tenant = (
                URIRef(read.tenant)
                if read.tenant is not None
                else self._templates.tenant(str(read.tenant_id))
            )
        except NotFound as error:  # a reserved word where the tenant id stands
            raise InvalidIri(f"not an access record IRI: {access_record_iri!r}") from error
        if self._templates.access(tenant) != URIRef(
            str(access_record_iri)
        ) or not self._templates.tenant_re.fullmatch(str(tenant)):
            raise InvalidIri(f"not an access record IRI: {access_record_iri!r}")
        return tenant
