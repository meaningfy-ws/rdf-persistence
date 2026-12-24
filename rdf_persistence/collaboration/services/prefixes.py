"""The prefix registry of a tenant: the core service, with no access check (tenant-prefix-registry D-3).

A prefix declaration is an aggregate root of its own, written by the toolkit (``rp_writes: toolkit``).
``PrefixDeclarations`` holds one ``Session``; the face that checks who may read or write is
``collaboration.PrefixRegistry``. The rules of form hold on the generated model; the one-prefix-
per-tenant rule is the schema's unique key ``prefix_key``, which the session enforces at commit.
"""

from linkml_runtime.utils.schemaview import SchemaView
from pydantic import ValidationError
from rdflib import RDF, URIRef

from rdf_persistence.access.adapters.generated.callers.rp_access_callers import (
    CallerAccess,
    VerifiedCaller,
)
from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.collaboration.domain.generated.rp_prefixes import PrefixDeclaration
from rdf_persistence.collaboration.services.generated.rp_collaboration_services import (
    PrefixEntry,
    PrefixList,
)
from rdf_persistence.core.domain.exceptions import (
    InvalidPrefixDeclaration,
    KeyConflict,
    NotFound,
    PrefixTaken,
    StoredDataInvalid,
)
from rdf_persistence.core.domain.generated.rp_core import RpAnnotation
from rdf_persistence.iris.services.iris import Iris
from rdf_persistence.persistence.services.mapper import Mapper
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.persistence.services.toolkit_writes import mint_iri
from rdf_persistence.persistence.services.typed_decoding import decode_typed
from rdf_persistence.schema.services.schema_annotations import annotation_text
from rdf_persistence.schema.services.schema_roots import iri_type_of

DECLARATION = "PrefixDeclaration"
PREFIX_KEY = "prefix_key"
PREFIX_NAME = "prefix_name"
NAMESPACE_IRI = "namespace_iri"
MODULE_MISSING = "the schema does not import rdf_persistence/model/rp_prefixes"

# the detail of a refusal by field (plan-detail §2): the value sent, then its rule (D-4)
DETAILS = {
    PREFIX_NAME: (
        "the prefix '{sent}' must be a Turtle PN_PREFIX: a letter first, then letters, digits, "
        "'_', '-' or '.', not ending in '.'"
    ),
    NAMESPACE_IRI: "the namespace '{sent}' must be an absolute IRI ending in '#' or '/'",
}


class PrefixDeclarations:
    """The prefix declarations of one tenant: read, declare, rename and remove."""

    def __init__(self, session: Session, *, view: SchemaView, iris: Iris, mapper: Mapper) -> None:
        self._session = session
        self._view = view
        self._iris = iris
        self._mapper = mapper
        cls = view.get_class(DECLARATION)
        if cls is None:
            raise LookupError(MODULE_MISSING)
        self._class = cls
        self._type = URIRef(view.get_uri(cls, expand=True))
        path = annotation_text(cls, RpAnnotation.RP_PATH)
        if path is None:  # the same refusal as ``mint_iri``
            raise LookupError(f"the class {cls.name} has no rp_path")
        self._iri_type = iri_type_of(cls)
        self._path = path

    async def entries(self) -> PrefixList:
        """The declarations of the tenant, ordered by prefix.

        The heads are read before the content, so a write in between leaves an older version than
        the content: a client's ``If-Match`` with it is refused, never overwriting unseen content.
        A removal in between leaves a head with no graph, and a create a graph with no head: both
        are dropped.

        Raises:
            StoredDataInvalid: A stored declaration does not decode, or one prefix is stored twice
                (a session opened without the schema's keys).
            DatabaseGone: The tenant database does not exist.
        """
        # DD-5: a toolkit-written root is not listable (``find``), so the IRIs come from a first read
        # and the heads are taken before the content is read again
        found = await self._session.graphs_with(RDF.type, self._type)
        versions = {h.head_iri: h.head_version for h in await self._session.heads(list(found))}
        graphs = await self._session.graphs_with(RDF.type, self._type)
        held: dict[str, str] = {}
        entries: list[PrefixEntry] = []
        for iri in sorted(versions.keys() & graphs.keys()):
            model = decode_typed(self._mapper, PrefixDeclaration, self._type, iri, graphs[iri])
            if model is None:
                raise StoredDataInvalid(f"the stored prefix declaration {iri} does not decode")
            if model.prefix_name in held:
                raise StoredDataInvalid(
                    f"the prefix '{model.prefix_name}' is stored twice: {held[model.prefix_name]} and {iri}"
                )
            held[model.prefix_name] = iri
            entries.append(self._entry(model, versions[iri]))
        return PrefixList(entries=sorted(entries, key=lambda e: e.prefix_name))

    async def mapping(self) -> dict[str, str]:
        """The namespace of each prefix of the tenant (a boundary for a consumer that expands names)."""
        return {e.prefix_name: e.namespace_iri for e in (await self.entries()).entries}

    async def declare(self, prefix_name: str, namespace_iri: str) -> PrefixEntry:
        """Declare a prefix; returns the entry at its first version.

        Raises:
            InvalidPrefixDeclaration: The prefix or the namespace breaks its rule of form.
            PrefixTaken: The tenant already declares the prefix.
        """
        minted = mint_iri(self._class, self._iris, self._session.tenant)
        model = _declaration(minted, prefix_name, namespace_iri)
        try:
            version = await self._session.add_graph(minted, self._mapper.to_triples(model))
        except KeyConflict as conflict:
            raise _taken(conflict, prefix_name) from conflict
        return self._entry(model, version)

    async def replace(
        self, object_id: str, prefix_name: str, namespace_iri: str, if_version: str
    ) -> PrefixEntry:
        """Replace a declaration if it still has ``if_version``; returns the entry at its new version.

        Raises:
            NotFound: ``object_id`` names no declaration.
            InvalidPrefixDeclaration: The prefix or the namespace breaks its rule of form.
            PrefixTaken: Another declaration holds the prefix.
            Conflict: The declaration is not at ``if_version``.
        """
        iri = await self._resolve(object_id)
        model = _declaration(iri, prefix_name, namespace_iri)
        try:
            version = await self._session.replace_graph(
                iri, self._mapper.to_triples(model), if_version
            )
        except KeyConflict as conflict:
            raise _taken(conflict, prefix_name) from conflict
        return self._entry(model, version)

    async def remove(self, object_id: str, if_version: str) -> None:
        """Remove a declaration if it still has ``if_version``.

        Raises:
            NotFound: ``object_id`` names no declaration.
            Conflict: The declaration is not at ``if_version``.
        """
        await self._session.remove(await self._resolve(object_id), if_version)

    async def version_of(self, object_id: str) -> str:
        """The current version of a declaration, for an ``If-Match`` that names ``*`` or several tags.

        Raises:
            NotFound: ``object_id`` names no declaration.
        """
        iri = await self._resolve(object_id)
        heads = await self._session.heads([iri])
        if not heads:  # removed since the resolve
            raise NotFound(f"no prefix declaration {object_id!r}")
        return heads[0].head_version

    async def _resolve(self, object_id: str) -> str:
        """The IRI of the declaration whose id in its path is ``object_id``.

        Raises:
            NotFound: The id cannot be minted, nothing is stored there, or it is another class.
        """
        iri = str(self._iris.aggregate(self._session.tenant, self._iri_type, self._path, object_id))
        heads = await self._session.heads([iri])
        if not heads or str(self._type) not in heads[0].head_types:
            raise NotFound(f"no prefix declaration {object_id!r}")
        return iri

    def _entry(self, model: PrefixDeclaration, version: str) -> PrefixEntry:
        """The entry of a declaration; its ``prefix_id`` is the id the IRI policy puts in the path."""
        prefix_id = self._iris.aggregate_id_of(model.id)
        if prefix_id is None:
            raise StoredDataInvalid(f"the prefix declaration {model.id} has no aggregate id")
        return PrefixEntry(
            id=model.id,
            prefix_id=prefix_id,
            prefix_name=model.prefix_name,
            namespace_iri=model.namespace_iri,
            version=version,
        )


class PrefixRegistry:
    """The prefix declarations of a tenant for one caller: the core, behind the access check.

    A read needs ``read`` on the tenant, a write ``modify``; the core does the work.

    Raises:
        Forbidden: The caller may see the tenant but not take the action.
        NotFound: The caller can see nothing of the tenant.
    """

    def __init__(
        self,
        core: PrefixDeclarations,
        *,
        policy: AccessPolicy,
        caller: VerifiedCaller,
        access: CallerAccess,
    ) -> None:
        self._core = core
        self._policy = policy
        self._caller = caller
        self._access = access

    def _require(self, action: Action) -> None:
        self._policy.decide(self._caller, self._access, self._access.tenant, action)

    async def entries(self) -> PrefixList:
        """The declarations of the tenant, ordered by prefix (``PrefixDeclarations.entries``)."""
        self._require(Action.READ)
        return await self._core.entries()

    async def mapping(self) -> dict[str, str]:
        """The namespace of each prefix of the tenant (``PrefixDeclarations.mapping``)."""
        self._require(Action.READ)
        return await self._core.mapping()

    async def declare(self, prefix_name: str, namespace_iri: str) -> PrefixEntry:
        """Declare a prefix (``PrefixDeclarations.declare``)."""
        self._require(Action.MODIFY)
        return await self._core.declare(prefix_name, namespace_iri)

    async def replace(
        self, object_id: str, prefix_name: str, namespace_iri: str, if_version: str
    ) -> PrefixEntry:
        """Replace a declaration if it still has ``if_version`` (``PrefixDeclarations.replace``)."""
        self._require(Action.MODIFY)
        return await self._core.replace(object_id, prefix_name, namespace_iri, if_version)

    async def version_of(self, object_id: str) -> str:
        """The current version of a declaration (``PrefixDeclarations.version_of``)."""
        self._require(Action.MODIFY)
        return await self._core.version_of(object_id)

    async def remove(self, object_id: str, if_version: str) -> None:
        """Remove a declaration if it still has ``if_version`` (``PrefixDeclarations.remove``)."""
        self._require(Action.MODIFY)
        await self._core.remove(object_id, if_version)


def _declaration(iri: str, prefix_name: str, namespace_iri: str) -> PrefixDeclaration:
    """The model, or the refusal of its rules of form; the prefix is named when both fail."""
    try:
        return PrefixDeclaration(id=iri, prefix_name=prefix_name, namespace_iri=namespace_iri)
    except ValidationError as refused:
        fields = {str(e["loc"][0]) for e in refused.errors() if e["loc"]}
        field = PREFIX_NAME if PREFIX_NAME in fields else NAMESPACE_IRI
        sent = prefix_name if field == PREFIX_NAME else namespace_iri
        raise InvalidPrefixDeclaration(DETAILS[field].format(sent=sent), field=field) from refused


def _taken(conflict: KeyConflict, prefix_name: str) -> KeyConflict:
    """``PrefixTaken`` for a clash on the prefix key; any other key conflict as it came."""
    if PREFIX_KEY in conflict.keys:
        return PrefixTaken(prefix_name, iris=conflict.iris, keys=conflict.keys)
    return conflict
