"""What the OpenAPI document says about the routes of one aggregate type, over the schema (PD-13).

For each aggregate type: the listing with a query parameter per filterable slot, the request and
response bodies, the version headers, and the problem responses the error matrix gives the route.
"""

from collections.abc import Iterable
from http import HTTPStatus

from fastapi.openapi.models import Parameter, Reference, Schema
from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.api.entrypoints import problems
from rdf_persistence.api.entrypoints import route_doc_constants as notes
from rdf_persistence.api.entrypoints.catalogue_openapi import (
    LISTING_ANSWER,
    held_parameters,
    parameter_ref,
    stream_media,
    summary_page_name,
)
from rdf_persistence.api.entrypoints.create_body import create_body
from rdf_persistence.api.entrypoints.filter_openapi import contains_parameter, filter_parameter
from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    CollectionPage,
    ReferrerPage,
    TransitionPage,
    TransitionRequest,
)
from rdf_persistence.api.entrypoints.need import Need
from rdf_persistence.api.entrypoints.route_doc_constants import (
    AUTHENTICATED,
    BODY,
    CASCADE,
    CASCADE_NOTE,
    DEEP,
    IN_A_TENANT,
    MEMBERS,
    PATH_FILTER_DESCRIPTION,
    READS,
    WRITES,
)
from rdf_persistence.api.entrypoints.route_docs import (
    EXPECTED_VERSION,
    PAGING,
    RouteDocs,
    body,
    document_media,
    media,
    member_page_of,
    page_of,
    query,
    ref,
    route_options,
    success,
    with_caller_headers,
)
from rdf_persistence.api.entrypoints.text_match_openapi import text_match_parameters
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.persistence.services.list_parameters import CURSOR, FIELDS, ID
from rdf_persistence.persistence.services.list_request import DESCENDING, MAX_HOPS, PATH, sort_keys
from rdf_persistence.schema.services.schema import AGGREGATE_ROOT
from rdf_persistence.schema.services.schema_annotations import is_tenant_root, refuses_deletion
from rdf_persistence.schema.services.schema_families import (
    ABSENT,
    SORT,
    family_kinds,
    family_listable_slots,
    listable_slots,
    write_form,
)
from rdf_persistence.schema.services.schema_roots import database_of
from rdf_persistence.schema.services.schema_slots import holds_text
from rdf_persistence.schema.services.served_structure import refusing_classes


class AggregateOpenApi:
    """What the document says about the routes of one aggregate type, served at ``rp_path`` (PD-13)."""

    def __init__(
        self,
        view: SchemaView,
        cls: ClassDefinition,
        rp_path: str,
        *,
        cascades: bool,
        wholes: frozenset[str],
        write_set: Iterable[str],
        collections: bool = False,
    ) -> None:
        """``cascades`` is true for a collection class: its delete takes ``cascade`` (PD-8).

        ``collections`` is true when some served class is a collection: the listing then takes
        ``held_by``, ``not_held_by`` and ``deep``.

        ``wholes`` holds the IRIs of the classes another class depends on (PD-4); ``write_set``
        the classes that have a write form, the body of a create or replace (D-8).
        """
        self._view, self._cls, self._tag = view, cls, rp_path
        self._cascades = cascades
        self._collections = collections
        self._wholes = wholes
        self._kinds = family_kinds(view, cls)
        self._schema = (
            ref(cls.name)
            if len(self._kinds) == 1
            else Schema(anyOf=[ref(kind.name) for kind in self._kinds])
        )
        written = set(write_set)
        forms = [ref(write_form(k.name) if k.name in written else k.name) for k in self._kinds]
        self._write = forms[0] if len(forms) == 1 else Schema(anyOf=forms)
        self._create = create_body(view, cls, self._kinds, written)

    def _filters(self, name: str, slot: SlotDefinition) -> list[Parameter]:
        """The equality parameter of a slot, then its ``<name>~`` contains one when it holds text.

        The equality parameter is typed by the slot of the first class of the family that has it.
        """
        kind = next((k for k in self._kinds if name in listable_slots(self._view, k)), self._cls)
        filters = [filter_parameter(self._view, kind, self._tag, name, slot)]
        if holds_text(self._view, slot):
            filters.append(contains_parameter(self._tag, name))
        return filters

    def _path_filters(self) -> list[Parameter]:
        """A filter per slot reachable through up to ``MAX_HOPS`` references, as the listing accepts them (D-4).

        A hop is a slot of a listable class, here a root of the listing's own database that is not
        the tenant root (``Listing._hop``); the first hop is a slot of the listed family, the next
        ones of the class reached alone.
        """
        found: list[Parameter] = []
        database = database_of(self._view, self._cls)
        classes = self._view.all_classes()

        def walk(slots: dict[str, SlotDefinition], through: str) -> None:
            for name, slot in sorted(slots.items()):
                target = classes.get(str(slot.range))
                if (
                    target is None
                    or AGGREGATE_ROOT not in self._view.class_ancestors(target.name)
                    or is_tenant_root(target)
                    or database_of(self._view, target) != database
                ):
                    continue
                reached = listable_slots(self._view, target)
                for leaf, leaf_slot in sorted(reached.items()):
                    path = f"{through}{name}.{leaf}"
                    found.append(filter_parameter(self._view, target, self._tag, path, leaf_slot))
                    if holds_text(self._view, leaf_slot):
                        found.append(contains_parameter(self._tag, path))
                if through.count(PATH) + 1 < MAX_HOPS:
                    walk(reached, f"{through}{name}.")

        walk(family_listable_slots(self._view, self._cls), "")
        return found

    def _query_parameters(self) -> list[Parameter | Reference]:
        slots = family_listable_slots(self._view, self._cls)
        order = (
            f"The key to order by; a {DESCENDING} sign before it orders descending. "
            "By IRI if absent."
        )
        return [
            *(p for name, slot in sorted(slots.items()) for p in self._filters(name, slot)),
            *self._path_filters(),
            *text_match_parameters(self._view, self._tag, slots),
            *PAGING,
            parameter_ref(ID),
            parameter_ref(FIELDS),
            parameter_ref(CURSOR),
            *(held_parameters() if self._collections else []),
            query(SORT, Schema(type="string", enum=sort_keys(self._view, self._cls)), order),
            query(
                ABSENT,
                Schema(type="array", items=Schema(type="string", enum=sorted(slots))),
                "Only the aggregates with no value for this slot. May be repeated: each must hold.",
            ),
        ]

    def listing(self, need: Need) -> RouteDocs:
        # the page of full bodies as it was, or the summary page when ``fields`` is given (D-8)
        body_page = page_of(self._schema)
        summary_page = ref(summary_page_name(self._cls))
        pages = document_media(Schema(anyOf=[body_page, summary_page]), rdf=False)
        page = success({**pages, **stream_media(self._cls)}, description=LISTING_ANSWER)
        return route_options(
            f"List the {self._tag}",
            self._tag,
            (HTTPStatus.OK, page),
            (*READS, problems.BAD_QUERY),
            need=need,
            parameters=self._query_parameters(),
            description=PATH_FILTER_DESCRIPTION,
        )

    def create(self, need: Need) -> RouteDocs:
        created = success(document_media(self._schema), versioned=True, located=True)
        return route_options(
            f"Create a {self._cls.name}",
            self._tag,
            (HTTPStatus.CREATED, created),
            (*AUTHENTICATED, *IN_A_TENANT, problems.KEY_CONFLICT, problems.NOT_ACCEPTABLE, *BODY),
            need=need,
            request=body(self._create, documents=True),
        )

    def read(self, need: Need) -> RouteDocs:
        read = with_caller_headers(success(document_media(self._schema), versioned=True))
        return route_options(
            f"Read a {self._cls.name}", self._tag, (HTTPStatus.OK, read), READS, need=need
        )

    def members(self, need: Need) -> RouteDocs:
        """``GET …/{aggregate_id}/members``: a page of the members of a collection (PD-7)."""
        item = Schema(type="object", properties={"id": Schema(type="string")}, required=["id"])
        page = success(document_media(member_page_of(item), rdf=False))
        deep = query(
            DEEP,
            Schema(type="boolean"),
            "Also the members of the collections it holds, each collection once; "
            "for a collection that nests, its sub-collections are entered and not listed.",
        )
        return route_options(
            f"List the members of a {self._cls.name}",
            self._tag,
            (HTTPStatus.OK, page),
            (*READS, problems.BAD_QUERY),
            need=need,
            parameters=[deep, *PAGING],
            description=notes.SERVED_ON_COLLECTIONS,
        )

    def referrers(self, need: Need) -> RouteDocs:
        """``GET …/{aggregate_id}/referrers``: a page of what refers to the aggregate (PD-8)."""
        page = success(media(ref(ReferrerPage.__name__), JSON))
        return route_options(
            f"List what refers to a {self._cls.name}",
            self._tag,
            (HTTPStatus.OK, page),
            (*READS, problems.BAD_QUERY),
            need=need,
            description=notes.REFERRERS_DESCRIPTION,
            parameters=[
                query("with", Schema(type="string", enum=["label"]), notes.REFERRER_LABEL),
                *PAGING,
            ],
        )

    def collections(self, need: Need) -> RouteDocs:
        """``GET …/{aggregate_id}/collections``: a page of the collections that hold the aggregate."""
        page = success(media(ref(CollectionPage.__name__), JSON))
        return route_options(
            f"List the collections that hold a {self._cls.name}",
            self._tag,
            (HTTPStatus.OK, page),
            (*READS, problems.BAD_QUERY),
            need=need,
            parameters=PAGING,
            description=notes.COLLECTIONS_DESCRIPTION,
        )

    def transitions(self, need: Need) -> RouteDocs:
        """``GET …/{aggregate_id}/transitions``: a page of the moves of the aggregate, oldest first."""
        page = success(media(ref(TransitionPage.__name__), JSON))
        return route_options(
            f"The moves of a {self._cls.name}",
            self._tag,
            (HTTPStatus.OK, page),
            (*READS, problems.BAD_QUERY),
            need=need,
            parameters=PAGING,
            description=notes.TRANSITIONS_DESCRIPTION,
        )

    def replace(self, need: Need) -> RouteDocs:
        replaced = success(document_media(self._schema), versioned=True)
        kinds = (
            *WRITES,
            problems.KEY_CONFLICT,
            problems.NOT_ACCEPTABLE,
            *BODY,
            problems.PRECONDITION_REQUIRED,
        )
        return route_options(
            f"Replace a {self._cls.name}",
            self._tag,
            (HTTPStatus.OK, replaced),
            kinds,
            need=need,
            parameters=[EXPECTED_VERSION],
            request=body(self._write, documents=True),
        )

    def transition(self, need: Need) -> RouteDocs:
        """``POST …/{aggregate_id}/transitions``: move the aggregate along its workflow."""
        moved = success(document_media(self._schema), versioned=True)
        kinds = (*WRITES, problems.NOT_ACCEPTABLE, *BODY, problems.PRECONDITION_REQUIRED)
        return route_options(
            f"Move a {self._cls.name} along its workflow",
            self._tag,
            (HTTPStatus.OK, moved),
            kinds,
            need=need,
            parameters=[EXPECTED_VERSION],
            request=body(ref(TransitionRequest.__name__)),
            description=notes.TRANSITION_DESCRIPTION,
        )

    def remove(self, need: Need) -> RouteDocs:
        deleted = (HTTPStatus.NO_CONTENT, success(description="Deleted"))
        kinds = [*WRITES]
        if refuses_deletion(self._view, self._cls.name):
            kinds.append(problems.IN_USE)
        # a whole's delete removes its dependent parts, and a cascade above max_roots is refused
        if self._view.get_uri(self._cls.name, expand=True) in self._wholes:
            kinds.append(problems.PAYLOAD_TOO_LARGE)
        parameters = [EXPECTED_VERSION]
        if self._cascades:
            parameters.append(query(CASCADE, Schema(type="string", enum=[MEMBERS]), CASCADE_NOTE))
            # the cascade may be refused for a member too, or name too many roots (PD-8)
            wanted = [problems.BAD_QUERY, problems.PAYLOAD_TOO_LARGE]
            if refusing_classes(self._view):
                wanted.append(problems.IN_USE)
            kinds.extend(kind for kind in wanted if kind not in kinds)
        return route_options(
            f"Delete a {self._cls.name}",
            self._tag,
            deleted,
            (*kinds, problems.PRECONDITION_REQUIRED),
            need=need,
            parameters=parameters,
            description=notes.CASCADE_DESCRIPTION if self._cascades else None,
        )
