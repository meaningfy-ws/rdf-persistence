from __future__ import annotations

import re
import sys
from datetime import (
    date,
    datetime,
    time
)
from decimal import Decimal as _Decimal
from enum import Enum as _Enum
from typing import (
    Any as _Any,
    ClassVar as _ClassVar,
    Literal as _Literal,
    Optional as _Optional,
    Union as _Union
)

from pydantic import (
    BaseModel as _BaseModel,
    ConfigDict as _ConfigDict,
    Field as _Field,
    RootModel as _RootModel,
    SerializationInfo as _SerializationInfo,
    SerializerFunctionWrapHandler as _SerializerFunctionWrapHandler,
    field_validator,
    model_serializer
)


metamodel_version = "1.12.0"
version = "None"


from rdf_persistence.core.domain.base import RpModel as ConfiguredBaseModel

linkml_meta = None

class RegistryKind(str, _Enum):
    "The kinds of graph a registry entry can name."
    AGGREGATE = "aggregate"
    "The graph of an aggregate root."
    LOADED_GRAPH = "loaded_graph"
    "A graph loaded for an aggregate, whose lifecycle belongs to it."


class RpAnnotation(str, _Enum):
    "The annotations the toolkit reads from a schema, one entry per tag; any other tag is left alone. Each description says which element carries the tag and which values it accepts."
    OWNED = "owned"
    "Slot annotation, `true` when the slot\u0027s values are part of the aggregate and live in its graph; any other slot ranging over a class refers to another aggregate root, by IRI."
    INTERNAL = "internal"
    "Slot annotation, `true` when the slot never appears in the API contract; the toolkit writes it."
    GRAPH = "graph"
    "Class annotation, `meta` (see GraphKind) for the tenant root object, which lives in the tenant\u0027s meta graph instead of a graph of its own."
    DATABASE = "database"
    "Class annotation, `tenant` (the default), `system` or `application` (see DatabaseKind): the database an aggregate lives in."
    MODULE_KIND = "module_kind"
    "Schema annotation, `domain`, `technical`, `access` or `value` (see ModuleKind): the kind of the module; a domain module may not import a technical or an access one, nor may a value module."
    RP_PATH = "rp_path"
    "Class annotation, required on every aggregate root: its path segment in the API. It follows the pattern of the url_segment slot."
    RP_IRI_TYPE = "rp_iri_type"
    "Class annotation, the `{type}` segment of the IRIs of the class\u0027s instances; default, the class name in kebab case. It follows the pattern of the url_segment slot and is unique in a schema."
    RP_UNLABELLED = "rp_unlabelled"
    "Class annotation, `true` on an owned value class whose instances need no label of their own."
    RP_WRITES = "rp_writes"
    "Class annotation (see WritesKind). `service` marks an aggregate root whose generic create, replace and delete are not served; the consumer writes it through a session. A root that mixes in StoredFile is service-written without it. `toolkit` marks a root the toolkit writes and reads itself, which no route serves."
    RP_ON_REFERENCED_DELETE = "rp_on_referenced_delete"
    "Class annotation (see OnReferencedDelete). `refuse` on an aggregate root class: deleting an instance that another aggregate still points at is refused, naming the referrers."
    RP_DEPENDENT_ON = "rp_dependent_on"
    "Class annotation on an aggregate root: the name of its pointer slot, a required single-valued slot that ranges over the root it depends on (its whole). The class is a dependent aggregate: stored in a graph of its own, written without touching its whole, and deleted with it. A subclass inherits it; mixins do not carry it."
    RP_DELETE_WITH_REFERENCED = "rp_delete_with_referenced"
    "Slot annotation, `true` on a reference slot of a dependent class (one that names `rp_dependent_on`): deleting the root the slot points at removes the dependents that name it, in the same transaction and under the caller\u0027s access. The slot is not the pointer slot, is not owned and ranges over a served root. A subclass inherits it."
    RP_DERIVED = "rp_derived"
    "Class annotation on a client-written aggregate root or an is_a ancestor of one: the names of the slots a write transformer fills on the generic writes, separated by one space. The create and replace bodies (the class\u0027s write form) leave them, and the identifier, optional. A subclass inherits them; mixins do not carry them. On a file class (a served root that is or derives from `StoredFile`, or an is_a ancestor of one) it names the filled slots: the slots a fill hook answers on an upload and a replacement of the bytes; a document may not name them."
    WORKFLOW = "workflow"
    "Class annotation on an aggregate root: the name of the workflow its instances follow, which follows the pattern of the url_segment slot; the root includes UnderWorkflow. A subclass inherits it."
    BOOKKEEPING = "bookkeeping"
    "Slot annotation, `true` when the session writes the slot about a graph (its version, who created or contributed to it, when); closed shapes ignore the statement."
    TOOLKIT_FILLED = "toolkit_filled"
    "Slot annotation, `true` when the toolkit sets the slot of an activity\u0027s record itself, and a caller\u0027s value is ignored."
    PAYLOAD = "payload"
    "Annotation of a `slot_usage` entry in a command class, `true` when the command carries the slot but the stored record does not; it is never required there."
    RP_UNIQUE_SCOPE = "rp_unique_scope"
    "Annotation of a `unique_keys` entry on an aggregate root (or an ancestor of roots), `tenant` (see UniqueScope): the key holds across the aggregates of a tenant, not inside one aggregate. A key without it keeps its in-aggregate meaning."
    RP_LOADED_GRAPH = "rp_loaded_graph"
    "Slot annotation, `true` when the slot\u0027s values are the IRIs of graphs loaded for the holder\u0027s aggregate and deleted with it; the converter writes it for an \"own graph\" composition."
    RP_SUMMARY = "rp_summary"
    "Slot annotation, `true` on a slot, or on its `slot_usage` in a class, that a summary of the class carries. A subclass inherits it. A class that marks none has as summary slots its identifier and its label slots. The slot must be one the class\u0027s listing takes."
    RP_LOOKUP = "rp_lookup"
    "Slot annotation, `true` on a text or language-string slot, or on its `slot_usage` in a class, that the class\u0027s lookup matches besides its label slots. A subclass inherits it. The identifier is always matched exactly and is never marked."
    RP_SEARCH = "rp_search"
    "Slot annotation, `true` on a text or language-string slot, or on its `slot_usage` in a class, that the class\u0027s search reads besides its lookup slots. A subclass inherits it."
    RP_MAX_FILE_BYTES = "rp_max_file_bytes"
    "Class annotation, a positive integer, on a class that is or derives from `StoredFile`: the most bytes a file of the class may have. The service reads it at start-up."
    RP_MEDIA_TYPE_FROM_EXTENSION = "rp_media_type_from_extension"
    "Class annotation, `true` or `false`, on a class that is or derives from `StoredFile`: an upload takes its media type from the file name\u0027s extension. The service reads it at start-up."
    RP_LOAD_AS_GRAPH = "rp_load_as_graph"
    "Class annotation, `true` or `false`, on a class that is or derives from `StoredFile`: an upload is also loaded as an RDF graph. The service reads it at start-up."
    RP_EXTENSIBLE = "rp_extensible"
    "Class annotation, `true` on a toolkit class: the toolkit builds a declared extension of this class where it would the class."
    RP_EXTENDS = "rp_extends"
    "Class annotation, the name of a toolkit class: this class is the declared extension of the toolkit class named."
    RP_GRAPHQL_NAME = "rp_graphql_name"
    "Class annotation, also a slot annotation: the name GraphQL serves the class or the slot under. It is a GraphQL name and does not start with two underscores."
    MEDIA_TYPE = "media_type"
    "Permissible value annotation: the IANA media type of a serialisation."


class ModuleKind(str, _Enum):
    "The kinds of schema module, the values of the module_kind annotation."
    DOMAIN = "domain"
    "A module of the application\u0027s domain; it imports no technical or access module."
    TECHNICAL = "technical"
    "A module of technical concerns, such as files or provenance."
    ACCESS = "access"
    "A module of access control, such as grants and tenancy."
    VALUE = "value"
    "A module of domain values that are never stored, such as a status, a finding or a report. It is generated into the domain layer; a domain or technical module may import it, and it imports only domain, value and toolkit modules."


class DatabaseKind(str, _Enum):
    "The databases an aggregate can live in, the values of the database annotation."
    TENANT = "tenant"
    "The tenant\u0027s own database, the default."
    SYSTEM = "system"
    "The system database, shared by all tenants."
    APPLICATION = "application"
    "The application database, one per deployment, outside every tenant."


class WritesKind(str, _Enum):
    "How an aggregate root is written, the values of the rp_writes annotation."
    SERVICE = "service"
    "The consumer writes the root through a session; the API serves no generic create, replace or delete."
    TOOLKIT = "toolkit"
    "The toolkit writes and reads the root itself; no route serves it, and the consumer does not write it."


class OnReferencedDelete(str, _Enum):
    "What a delete does with an instance that is still referenced, the values of the rp_on_referenced_delete annotation."
    REFUSE = "refuse"
    "The delete is refused while another aggregate points at the instance."


class GraphKind(str, _Enum):
    "The special graphs a class can live in, the values of the graph annotation."
    META = "meta"
    "The tenant\u0027s meta graph, which holds the tenant root object."


class UniqueScope(str, _Enum):
    "The scopes of a key across aggregates, the values of the rp_unique_scope annotation."
    TENANT = "tenant"
    "The key holds across all the aggregate roots of one class in a tenant\u0027s database."



class AggregateRoot(ConfiguredBaseModel):
    "A mixin for classes whose instances are aggregate roots. Each instance is one named graph, whose IRI is derived from the root\u0027s IRI; it is versioned, loaded and saved as a whole."
    pass


class Principal(ConfiguredBaseModel):
    "A reference to a user account in the identity provider, by IRI only."
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")


class RegistryEntry(ConfiguredBaseModel):
    "An entry of a tenant\u0027s registry graph, naming a graph that belongs to an aggregate. It is written by the session, never by the application."
    graph: str = _Field(default=..., title="Graph", description="The IRI of a named graph.")
    kind: RegistryKind = _Field(default=..., title="Kind", description="The kind of graph a registry entry names.")
    owned_by: str = _Field(default=..., title="Owned by", description="The IRI of the aggregate root that owns the graph.")


class PendingLoad(ConfiguredBaseModel):
    "The registry marker of a load not yet committed: one triple saying when the graph was put. It names no registry entry, so deleting it never deletes an entry."
    id: str = _Field(default=..., title="Identifier", description="The IRI of the graph the load put; the marker\u0027s subject, so no rp:graph triple.")
    loaded_at: datetime  = _Field(default=..., title="Loaded at", description="The time a graph was put to the store by a load.")


class CommitMarker(ConfiguredBaseModel):
    "The registry marker of one transaction\u0027s commit: a fresh IRI per transaction, written first in the single request, so the writes that follow apply only if it was written."
    id: str = _Field(default=..., title="Identifier", description="A fresh urn:uuid IRI, never shared by two transactions.")
    started_at: datetime  = _Field(default=..., title="Started at", description="The time a transaction started.")


class AggregateKey(ConfiguredBaseModel):
    "A key across aggregates, as the runtime reads it from the schema: no two aggregate roots of one class in a tenant\u0027s database hold the same values for its predicates."
    key_name: str = _Field(default=..., title="Key name", description="The name of a key across aggregates, as declared in `unique_keys`.")
    root_class: str = _Field(default=..., title="Root class", description="The IRI of the class of the aggregate roots the key governs; a root of a subclass is its own scope.")
    key_predicates: list[str] = _Field(default=..., title="Key predicates", description="The predicates of the key\u0027s slots, in the order of the key.")
    key_counts_absent: _Optional[bool] = _Field(default=False, title="Key counts absent", description="Whether an absent value of a slot of the key counts as a value: two roots that both lack a value then hold the same values, and the key refuses them. False when the key declares nulls as unequal or does not say.")


class KeyDuplicate(ConfiguredBaseModel):
    "A set of aggregate roots of one class that hold the same values for a key across aggregates, found in a tenant\u0027s database by the duplicates report."
    key_name: str = _Field(default=..., title="Key name", description="The name of a key across aggregates, as declared in `unique_keys`.")
    root_class: str = _Field(default=..., title="Root class", description="The IRI of the class of the roots.")
    key_values: list[str] = _Field(default=..., title="Key values", description="The lexical forms of the shared values, in the order of the key.")
    key_roots: list[str] = _Field(default=..., title="Key roots", description="The IRIs of the roots that hold the values, sorted.")


class DependenceLink(ConfiguredBaseModel):
    "One link of dependence read from the schema: the class of a dependent aggregate (its part) and the classes of the aggregate it points to (its whole), with the predicate of the pointer. Each side lists the class and its concrete subclasses."
    part_classes: list[str] = _Field(default=..., title="Part classes", description="The IRIs of the dependent class and of its concrete subclasses.")
    pointer: str = _Field(default=..., title="Pointer", description="The IRI of the predicate of the pointer slot, from the part to its whole.")
    pointer_optional: _Optional[bool] = _Field(default=False, title="Pointer optional", description="Whether the pointer slot is optional: a part stored with no pointer value stands alone, with no whole and out of every cascade.")
    whole_classes: list[str] = _Field(default=..., title="Whole classes", description="The IRIs of the class the pointer ranges over and of its concrete subclasses.")
    swept_pointers: _Optional[list[str]] = _Field(default=None, title="Swept pointers", description="The IRIs of the predicates of the part\u0027s slots marked `rp_delete_with_referenced`: a delete of the root such a slot points at removes the part. Empty when no slot is marked.")
    swept_classes: _Optional[list[str]] = _Field(default=None, title="Swept classes", description="The IRIs of the classes the marked slots range over and of their concrete subclasses: the roots whose delete removes marked parts. Empty when no slot is marked.")


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
AggregateRoot.model_rebuild()
Principal.model_rebuild()
RegistryEntry.model_rebuild()
PendingLoad.model_rebuild()
CommitMarker.model_rebuild()
AggregateKey.model_rebuild()
KeyDuplicate.model_rebuild()
DependenceLink.model_rebuild()
