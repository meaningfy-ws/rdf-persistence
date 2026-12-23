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

class ChangeKind(str, _Enum):
    "What one commit does to one aggregate."
    CREATED = "created"
    "The aggregate is new."
    REPLACED = "replaced"
    "The aggregate\u0027s stored graph is replaced."
    REMOVED = "removed"
    "The aggregate is removed."
    CASCADED = "cascaded"
    "The aggregate is removed because the whole it depends on is; the whole\u0027s right covers it."


class ListProjection(str, _Enum):
    "What a page shows of each aggregate it lists."
    BODY = "body"
    "The aggregate\u0027s full body."
    SUMMARY = "summary"
    "The summary slots of the aggregate."
    IRI = "iri"
    "The IRI of the aggregate, nothing else."
    GRAPH = "graph"
    "The whole graph of the aggregate."


class LookupKind(str, _Enum):
    "What a slot a lookup reads is for."
    LABEL = "label"
    "A label slot; a match ranks by how the text meets the label."
    MARKED = "marked"
    "Another slot marked for lookup; a match ranks last."


class WriteMethod(str, _Enum):
    "The HTTP method of one write of a transaction."
    POST = "POST"
    "Create a new aggregate."
    PUT = "PUT"
    "Replace a stored aggregate."
    DELETE = "DELETE"
    "Delete a stored aggregate."



class PagePosition(ConfiguredBaseModel):
    "The position of one page in the whole listing, without its items."
    total: int = _Field(default=..., title="Total", description="The number of objects in the whole listing.", ge=0)
    limit: int = _Field(default=..., title="Limit", description="The most objects the page can hold.", ge=1, le=200)
    offset: int = _Field(default=..., title="Offset", description="The position of the page\u0027s first object in the whole listing.", ge=0, le=9007199254740991)
    next_cursor: _Optional[str] = _Field(default=None, title="Next cursor", description="The cursor of the page that follows; absent when no item follows.")


class Page(PagePosition):
    "One page of a listing, with the position of the page in the whole listing."
    items: list[_Any] = _Field(default=..., title="Items", description="The objects of the page; framed aggregates, aggregate summaries, or tenant summaries.")
    total: int = _Field(default=..., title="Total", description="The number of objects in the whole listing.", ge=0)
    limit: int = _Field(default=..., title="Limit", description="The most objects the page can hold.", ge=1, le=200)
    offset: int = _Field(default=..., title="Offset", description="The position of the page\u0027s first object in the whole listing.", ge=0, le=9007199254740991)
    next_cursor: _Optional[str] = _Field(default=None, title="Next cursor", description="The cursor of the page that follows; absent when no item follows.")


class Filter(ConfiguredBaseModel):
    "One filter of a listing, the name of a slot of the listed type and the value it must have, or whose text it must contain, as the text the caller sent."
    slot: str = _Field(default=..., title="Filter slot", description="The name of the slot the filter is on.")
    value: str = _Field(default=..., title="Filter value", description="The value the slot must have, as text.")
    contains: _Optional[bool] = _Field(default=False, title="Filter contains", description="Whether the filter matches a substring of the slot\u0027s text, ignoring case, rather than the value.")
    absent: _Optional[bool] = _Field(default=False, title="Filter absent", description="Whether the filter matches the aggregates that hold no value for the slot, rather than a value; the filter\u0027s value is then empty and unread.")
    any_of: _Optional[list[str]] = _Field(default=None, title="Filter any of", description="The values of the slot the filter accepts, as the text the caller sent; an aggregate matches when it holds any of them (listing-queries D-1).")


class Contains(ConfiguredBaseModel):
    "A value of `Session.find` that asks for a case-insensitive substring of a string slot rather than its value."
    text: str = _Field(default=..., title="Contains text", description="The text a string slot must hold, in any case.")


class ListRequest(ConfiguredBaseModel):
    "The query of a listing, as the caller sent it: the filters, the position and size of the page and the key to sort by."
    limit: int = _Field(default=50, title="Limit", description="The most objects the page can hold.", ge=1, le=200)
    offset: int = _Field(default=0, title="Offset", description="The position of the page\u0027s first object in the whole listing.", ge=0, le=9007199254740991)
    sort: _Optional[str] = _Field(default=None, title="Sort", description="The slot a listing is ordered by, ascending, or descending when its name starts with a minus sign; absent, the listing is ordered by IRI.")
    filters: _Optional[list[Filter]] = _Field(default=None, title="Filters", description="The filters of a listing; all of them must hold.")
    iris: _Optional[list[str]] = _Field(default=None, title="IRIs", description="The IRIs of the aggregates asked for; an aggregate is listed when its root is any of them, and the other filters hold. Absent: no restriction by IRI.")
    fields: _Optional[list[str]] = _Field(default=None, title="Fields", description="The slots a summary listing shows. Absent means full bodies; an empty list means the class\u0027s default summary.")
    cursor: _Optional[str] = _Field(default=None, title="Cursor", description="The opaque position a summary listing resumes after, as an earlier page gave it.")
    held_by: _Optional[str] = _Field(default=None, title="Held by", description="The IRI of the collection whose members a listing keeps, expanded; absent: no restriction (listing-queries D-3).")
    not_held_by: _Optional[str] = _Field(default=None, title="Not held by", description="The IRI of the collection whose members a listing leaves out, expanded; absent: no restriction (listing-queries D-3).")
    held_deep: _Optional[bool] = _Field(default=None, title="Held deep", description="Whether the membership filters also count the members of sub-collections; absent: not asked, read as false (listing-queries D-3).")
    match_text: _Optional[str] = _Field(default=None, title="Match text", description="The text a listing seeks, case-insensitively, in any of the slots of ``match_slots``; absent: no text match (search-in-list-screens D-1).")
    match_slots: _Optional[list[str]] = _Field(default=None, title="Match slots", description="The names of the string slots ``match_text`` is sought in (search-in-list-screens D-1).")


class Condition(ConfiguredBaseModel):
    "A filter of a listing resolved against the slots of the listed type: the aggregate has this statement, or a statement whose text contains the value. The value is an IRI when it is a reference, else a literal of the datatype."
    predicate: str = _Field(default=..., title="Condition predicate", description="The IRI of the predicate the aggregate must have a statement with.")
    value: str = _Field(default=..., title="Condition value", description="The value of the statement, an IRI or the lexical form of a literal.")
    datatype: _Optional[str] = _Field(default=None, title="Condition datatype", description="The IRI of the datatype of a literal value; absent for a plain string.")
    reference: _Optional[bool] = _Field(default=False, title="Condition reference", description="Whether the value is an IRI rather than a literal.")
    via: _Optional[list[str]] = _Field(default=None, title="Condition via", description="The IRIs of the predicates of the references the condition crosses, in order, from the listed aggregate to the one whose statement is tested; empty when the condition is on the listed aggregate itself. The predicate and value are those of the last aggregate.")
    contains: _Optional[bool] = _Field(default=False, title="Filter contains", description="Whether the filter matches a substring of the slot\u0027s text, ignoring case, rather than the value.")
    absent: _Optional[bool] = _Field(default=False, title="Filter absent", description="Whether the filter matches the aggregates that hold no value for the slot, rather than a value; the filter\u0027s value is then empty and unread.")
    any_of: _Optional[list[str]] = _Field(default=None, title="Condition any of", description="The lexical forms of the typed values the condition accepts; the aggregate holds any of them (listing-queries D-1).")


class MemberSource(ConfiguredBaseModel):
    "One collection a membership filter joins in the listing query: the collection and the named graph that holds it (listing-query-cost D-1)."
    source_collection: str = _Field(default=..., title="Source collection", description="The IRI of the collection a member source names (listing-query-cost D-1).")
    source_graph: str = _Field(default=..., title="Source graph", description="The IRI of the named graph that holds the source\u0027s collection (listing-query-cost D-1).")
    source_names: _Optional[bool] = _Field(default=None, title="Source names", description="Whether the caller sees the members the source\u0027s collection names (listing-query-cost D-2).")
    rule_targets: _Optional[list[str]] = _Field(default=None, title="Rule targets", description="The types a member by the collection\u0027s rule may have; absent with no rule (listing-query-cost D-2).")
    rule_conditions: _Optional[list[Condition]] = _Field(default=None, title="Rule conditions", description="The conditions of the collection\u0027s rule, all of which a member by the rule meets; absent with no rule (listing-query-cost D-2).")


class MemberJoin(ConfiguredBaseModel):
    "A membership filter the listing query resolves itself, from the collections it joins (listing-query-cost D-1)."
    join_sources: list[MemberSource] = _Field(default=..., title="Join sources", description="The collections a membership join reads (listing-query-cost D-1).")
    join_structure: _Optional[list[str]] = _Field(default=None, title="Join structure", description="The IRIs of the sub-collections a deep walk treats as structure, never as members (listing-query-cost D-2).")


class ListPlan(ConfiguredBaseModel):
    "A listing resolved against the slots of the listed type: the class, the typed conditions, the predicate to order by (none orders by IRI), the page, and the graphs of the aggregates the caller may not read."
    target: str = _Field(default=..., title="Plan class", description="The IRI of the class of the aggregates listed.")
    targets: _Optional[list[str]] = _Field(default=None, title="Plan family", description="The types an aggregate is listed by: a class and its descendants, or the types of the IRIs asked; sorted. An aggregate typed as any of them is listed. None lists the plan class\u0027s aggregates only.")
    conditions: _Optional[list[Condition]] = _Field(default=None, title="Conditions", description="The conditions of a listing; all of them must hold.")
    sort_by: _Optional[str] = _Field(default=None, title="Plan sort", description="The IRI of the predicate a listing is ordered by; absent, it is ordered by IRI.")
    descending: _Optional[bool] = _Field(default=False, title="Descending", description="Whether the order is reversed.")
    limit: int = _Field(default=..., title="Limit", description="The most objects the page can hold.", ge=1, le=200)
    offset: int = _Field(default=..., title="Offset", description="The position of the page\u0027s first object in the whole listing.", ge=0, le=9007199254740991)
    hidden_graphs: _Optional[list[str]] = _Field(default=None, title="Hidden graphs", description="The IRIs of the graphs of the aggregates a listing leaves out.")
    iris: _Optional[list[str]] = _Field(default=None, title="IRIs", description="The IRIs of the aggregates asked for; an aggregate is listed when its root is any of them, and the other filters hold. Absent: no restriction by IRI.")
    projection: _Optional[ListProjection] = _Field(default=ListProjection("body"), title="Plan projection", description="What a page shows of each aggregate it lists.")
    summary_predicates: _Optional[list[str]] = _Field(default=None, title="Plan summary", description="The IRIs of the predicates a summary projection reads.")
    after: _Optional[KeysetPosition] = _Field(default=None, title="Plan after", description="The position a keyset page starts after; none for the first page.")
    sort_on_graph: _Optional[bool] = _Field(default=None, title="Plan sort on graph", description="Whether the listing is ordered by a stamp of the aggregate\u0027s graph rather than by a slot (listing-queries D-2).")
    summary_stamps: _Optional[list[str]] = _Field(default=None, title="Plan summary stamps", description="The IRIs of the stamp predicates a summary projection reads from the aggregate\u0027s graph (listing-queries D-2).")
    any_of: _Optional[list[Condition]] = _Field(default=None, title="Plan any of", description="The any-of conditions of an HTTP listing, each matching an aggregate that holds any of its values; rendered apart from the conditions, so a rule, a find and the commit guard never read them (listing-queries D-7).")
    match_any: _Optional[list[Condition]] = _Field(default=None, title="Plan match any", description="The text match of an HTTP listing: one contains condition per slot, the same text, any of which holds; rendered apart from the conditions, so a rule, a find and the commit guard never read it (search-in-list-screens D-1).")
    held_by: _Optional[str] = _Field(default=None, title="Plan held by", description="The collection a listing keeps the members of, as the request gave it; fingerprinted (listing-queries D-3).")
    not_held_by: _Optional[str] = _Field(default=None, title="Plan not held by", description="The collection a listing leaves the members of out, as the request gave it; fingerprinted (listing-queries D-3).")
    held_deep: _Optional[bool] = _Field(default=None, title="Plan held deep", description="Whether the membership filters count sub-collections, as the request gave it; fingerprinted (listing-queries D-3).")
    held_iris: _Optional[list[str]] = _Field(default=None, title="Held IRIs", description="The IRIs of the aggregates the collection of held_by holds for the caller; set by the API entrypoint, never fingerprinted (listing-queries D-3).")
    excluded_iris: _Optional[list[str]] = _Field(default=None, title="Excluded IRIs", description="The IRIs of the aggregates the collection of not_held_by holds for the caller; set by the API entrypoint, never fingerprinted (listing-queries D-3).")
    held_join: _Optional[MemberJoin] = _Field(default=None, title="Held join", description="The collections whose members a listing keeps, joined in the query; set by the API entrypoint, never fingerprinted (listing-query-cost D-1).")
    excluded_join: _Optional[MemberJoin] = _Field(default=None, title="Excluded join", description="The collections whose members a listing leaves out, joined in the query; set by the API entrypoint, never fingerprinted (listing-query-cost D-1).")


class LookupRow(ConfiguredBaseModel):
    "One slot a lookup reads: the class IRI it belongs to, the predicate that holds its value, and whether it is a label slot or another marked one."
    class_iri: str = _Field(default=..., title="Row class", description="The IRI of the class the slot belongs to.")
    row_predicate: str = _Field(default=..., title="Row predicate", description="The IRI of the predicate that holds the slot\u0027s value.")
    row_kind: LookupKind = _Field(default=..., title="Row kind", description="Whether the slot is a label slot or another slot a lookup reads.")


class LookupPlan(ConfiguredBaseModel):
    "A lookup of aggregates across types by text: the text, the IRIs the text may stand for, the slots to read in each served class in scope, the graphs the caller may not read, and the page size."
    lookup_text: str = _Field(default=..., title="Lookup text", description="The text a lookup finds, as the caller sent it.")
    types: _Optional[list[str]] = _Field(default=None, title="Lookup types", description="The concrete served classes in scope, by class IRI: an aggregate is answered only when it is typed as one of them, however the text matched it.")
    candidates: _Optional[list[str]] = _Field(default=None, title="Lookup candidates", description="The IRIs the text may stand for, matched exactly (rank 0).")
    rows: _Optional[list[LookupRow]] = _Field(default=None, title="Lookup rows", description="The slots to read, one row for each slot of each served class in scope.")
    hidden_graphs: _Optional[list[str]] = _Field(default=None, title="Hidden graphs", description="The IRIs of the graphs of the aggregates a listing leaves out.")
    limit: int = _Field(default=..., title="Limit", description="The most objects the page can hold.", ge=1, le=200)


class SearchPlan(ConfiguredBaseModel):
    "A search of aggregates across types by the words of a text: the words, the IRIs of the classes in scope, the slots to read in each, the language the values must match, the graphs the caller may not read, and the page window."
    search_words: list[str] = _Field(default=..., title="Search words", description="The distinct words of a search text, each of which a hit must hold.")
    types: _Optional[list[str]] = _Field(default=None, title="Lookup types", description="The concrete served classes in scope, by class IRI: an aggregate is answered only when it is typed as one of them, however the text matched it.")
    rows: _Optional[list[LookupRow]] = _Field(default=None, title="Lookup rows", description="The slots to read, one row for each slot of each served class in scope.")
    search_language: _Optional[str] = _Field(default=None, title="Search language", description="The language tag the values must match, or none to match every value.")
    hidden_graphs: _Optional[list[str]] = _Field(default=None, title="Hidden graphs", description="The IRIs of the graphs of the aggregates a listing leaves out.")
    limit: int = _Field(default=..., title="Limit", description="The most objects the page can hold.", ge=1, le=200)
    offset: int = _Field(default=..., title="Offset", description="The position of the page\u0027s first object in the whole listing.", ge=0, le=9007199254740991)


class SearchHits(ConfiguredBaseModel):
    "The roots a search found, best first, and whether another follows them."
    hit_roots: list[str] = _Field(default=..., title="Hit roots", description="The IRIs of the roots a search found, best first.")
    has_more: bool = _Field(default=..., title="Has more", description="Whether another hit follows the last one answered.")


class KeysetPosition(ConfiguredBaseModel):
    "The position a keyset walk resumes after: the sort key of the last item read, as an N-Triples term, or none when that item holds no value for the sort slot, and its root."
    after_key: _Optional[str] = _Field(default=None, title="After key", description="The sort key of the last item read, as an N-Triples term; absent when it has none.")
    after_key_absent: _Optional[bool] = _Field(default=False, title="After key absent", description="Whether the last item read holds no value for the sort slot.")
    after_root: str = _Field(default=..., title="After root", description="The IRI of the root of the last item read.")


class ListCursor(ConfiguredBaseModel):
    "The opaque position of a summary listing, as a page gives it to resume after: the cursor\u0027s version, the fingerprint of the listing that gave it and the position after its last item."
    version: int = _Field(default=..., title="Cursor version", description="The version of the cursor\u0027s layout; the only one is 1.")
    fingerprint: str = _Field(default=..., title="Cursor fingerprint", description="The first 16 hex digits of the SHA-256 of the canonical listing the cursor belongs to.")
    position: KeysetPosition = _Field(default=..., title="Cursor position", description="The position after the last item of the page that gave the cursor.")


class AggregateHead(ConfiguredBaseModel):
    "The IRI, the types and the version token of one stored aggregate, without its content."
    head_iri: str = _Field(default=..., title="Head IRI", description="The IRI of the stored aggregate.")
    head_types: list[str] = _Field(default=..., title="Head types", description="The class IRIs the stored aggregate is typed with.")
    head_version: str = _Field(default=..., title="Head version", description="The version token of the stored aggregate\u0027s graph.")


class CommitChange(ConfiguredBaseModel):
    "What one commit does to one aggregate, as the session\u0027s guard is asked about it before the commit is sent; held for one call, not stored."
    root: str = _Field(default=..., title="Change root", description="The IRI of the aggregate the commit changes.")
    kind: ChangeKind = _Field(default=..., title="Change kind", description="What the commit does to the aggregate.")
    triples: _Optional[_Any] = _Field(default=None, title="Change triples", description="The triples the commit writes for the root, an rdflib graph; none for a removal or a cascaded record, which write none.")


class PlannedWrite(ConfiguredBaseModel):
    "One write of a transaction the service applies: a create, a replace or a delete of one aggregate, with the version it replaces and the body it writes."
    planned_method: WriteMethod = _Field(default=..., title="Planned method", description="Whether the write creates, replaces or deletes the aggregate.")
    planned_rp_path: str = _Field(default=..., title="Planned path", description="The path the service serves the aggregate\u0027s class at.")
    planned_iri: _Optional[str] = _Field(default=None, title="Planned IRI", description="The IRI of the aggregate; none for a create until the service mints it.")
    planned_version: _Optional[str] = _Field(default=None, title="Planned version", description="The version the write replaces or deletes; once the transaction is written, the new version, none for a delete.")
    planned_body: _Optional[str] = _Field(default=None, title="Planned body", description="The JSON text of the aggregate the write stores; none for a delete.")
    planned_media_type: _Optional[str] = _Field(default=None, title="Planned media type", description="The media type of the planned body; none for a delete.")


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
PagePosition.model_rebuild()
Page.model_rebuild()
Filter.model_rebuild()
Contains.model_rebuild()
ListRequest.model_rebuild()
Condition.model_rebuild()
MemberSource.model_rebuild()
MemberJoin.model_rebuild()
ListPlan.model_rebuild()
LookupRow.model_rebuild()
LookupPlan.model_rebuild()
SearchPlan.model_rebuild()
SearchHits.model_rebuild()
KeysetPosition.model_rebuild()
ListCursor.model_rebuild()
AggregateHead.model_rebuild()
CommitChange.model_rebuild()
PlannedWrite.model_rebuild()
