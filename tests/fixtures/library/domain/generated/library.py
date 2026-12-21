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
from rdf_persistence import (
    Action,
    Activity,
    Add,
    AgentCeiling,
    AggregateKey,
    AggregateRoot,
    Anchor,
    Assignment,
    BlobEntry,
    Comment,
    CommitMarker,
    DatabaseKind,
    DeleteFile,
    DependenceLink,
    Described,
    Generation,
    Grant,
    GraphKind,
    Invalidation,
    KeyDuplicate,
    MembershipRule,
    ModuleKind,
    Motivation,
    OnReferencedDelete,
    PendingLoad,
    Policy,
    PolicyDocument,
    PostComment,
    PostReply,
    PrefixDeclaration,
    Principal,
    Prohibition,
    Provenanced,
    RdfFormat,
    ReferenceCollection,
    RegistryEntry,
    RegistryKind,
    RelationCondition,
    Remove,
    Replace,
    RoleDefinition,
    RoleLevel,
    RpAnnotation,
    Rule,
    Selector,
    SlotEquality,
    SlotRule,
    StoredFile,
    TenantAccess,
    TenantLabelled,
    TenantState,
    TenantSweepReport,
    TextPositionSelector,
    TextQuoteSelector,
    Tracked,
    Transition,
    UnderWorkflow,
    UniqueScope,
    Workflow,
    WorkflowTransition,
    WritesKind
)

from .audits import (
    Audit,
    AuditFinding,
    AuditResult,
    Auditor
)
from .books import (
    Author,
    Book,
    BookCollection,
    Chapter,
    Checksum,
    DigitalFormat,
    Display,
    Format,
    Genre,
    LendingItem,
    Loan,
    Magazine,
    MarginNote,
    Note,
    Pamphlet,
    PrintFormat,
    Shelf,
    SpecialIssue,
    SpecialShelf,
    StudyShelf,
    Term
)
from .books_activities import (
    ApproveBook,
    Review,
    ShelveBooks
)
from .library_access import LibraryAccess
from .library_tenant import (
    Charter,
    Library
)
from .scans import (
    CatalogueFile,
    Scan
)
from .templates import Template


metamodel_version = "1.12.0"
version = "1"


from rdf_persistence import RpModel as ConfiguredBaseModel

linkml_meta = None

class Severity(str, _Enum):
    "How serious a review remark is."
    MINOR = "minor"
    "A remark that may wait."
    MAJOR = "major"
    "A remark to settle before acceptance."



class ReviewComment(Comment):
    "A comment with a severity; the toy\u0027s declared extension of the toolkit\u0027s Comment (model-extension D-9)."
    severity: _Optional[Severity] = _Field(default=None, title="Severity", description="How serious the remark is; optional.")
    id: str = _Field(default=..., title="Identifier", description="The IRI that identifies the object.")
    has_target: str = _Field(default=..., title="Has target", description="The IRI of the aggregate the comment is about.")
    body_value: str = _Field(default=..., title="Body value", description="The text of the comment.")
    motivated_by: Motivation = _Field(default=..., title="Motivated by", description="Why the comment was made, a remark or a reply.")
    comment_audience: _Optional[list[str]] = _Field(default=None, title="Comment audience", description="The names of the roles that may see the comment; none means everyone who may read the aggregate.")
    comment_references: _Optional[list[str]] = _Field(default=None, title="Comment references", description="The IRIs of other aggregates the comment points to.")
    replies_to: _Optional[str] = _Field(default=None, title="Replies to", description="The IRI of the comment this one answers.")
    from_state_iri: _Optional[str] = _Field(default=None, title="From state IRI", description="The IRI of the state an aggregate left, on the comment a transition posted and on the transition\u0027s record. Defined here, so that the workflow module, which imports this one, uses it too. A state name in a workflow file is another thing: it has no IRI.")
    to_state_iri: _Optional[str] = _Field(default=None, title="To state IRI", description="The IRI of the state an aggregate entered, on the comment a transition posted and on the transition\u0027s record. Defined here beside from_state_iri.")
    anchor: _Optional[Anchor] = _Field(default=None, title="Anchor", description="The part of the target the comment is about; none means the target as a whole.")
    created: _Optional[datetime ] = _Field(default=None, title="Created", description="The time the graph was first committed.")
    modified: _Optional[datetime ] = _Field(default=None, title="Modified", description="The time the graph was last committed.")
    creator: _Optional[str] = _Field(default=None, title="Creator", description="The principal that first committed the graph.")
    contributor: _Optional[list[str]] = _Field(default=None, title="Contributor", description="A principal that committed a later version of the graph.")


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
ReviewComment.model_rebuild()
