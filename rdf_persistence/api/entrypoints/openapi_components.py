"""The component schemas of the OpenAPI document, and the refusal problems it lists (PD-4, PD-13).

``component_roots`` names the classes the routes mention; the generator wrote their schemas at
generation time and ``install_openapi`` adds them when the document is first built. The rest keeps
the document valid: the refusal problems a rule registers become components and widen the answers
they can take, and a pointer into a property is replaced by a copy of what it points at.
"""

import copy
from collections.abc import Iterable, Iterator
from http import HTTPMethod
from typing import Any, cast

from fastapi.openapi.models import OpenAPI
from pydantic import BaseModel

from rdf_persistence.api.entrypoints.generated.rp_api_entrypoints import (
    AssignablePage,
    AssignablePrincipal,
    AssigneesRequest,
    AssignmentPage,
    CollectionPage,
    CommentRequest,
    InUseProblem,
    MemberPage,
    PersonName,
    Problem,
    ReferrerPage,
    ServedWorkflows,
    ThreadPage,
    TransitionPage,
    TransitionRequest,
)
from rdf_persistence.api.entrypoints.kit import ServiceKit
from rdf_persistence.api.entrypoints.route_doc_constants import PREFIX_BODIES, TOOLKIT_BODIES
from rdf_persistence.api.services.components import JsonSchema
from rdf_persistence.collaboration.services.collection_shape import collection_classes
from rdf_persistence.collaboration.services.discussion import COMMENT
from rdf_persistence.collaboration.services.prefixes import DECLARATION
from rdf_persistence.core.domain.media import PROBLEM_JSON
from rdf_persistence.core.services.artifacts import COMPONENT_REFERENCES, PROPERTIES, REF
from rdf_persistence.schema.services.schema_families import extension_of, family_kinds, write_form
from rdf_persistence.schema.services.served_structure import DESCRIPTION, refusing_classes


def _class_names(kit: ServiceKit) -> list[str]:
    """The names of the aggregate types' classes and of the tenant root."""
    classes = [
        *(
            kind
            for cls in kit.documents.aggregates.values()
            for kind in family_kinds(kit.view, cls)
        ),
        kit.documents.tenant_root,
    ]
    return [cls.name for cls in classes]


def _has_workflow(kit: ServiceKit) -> bool:
    """Whether any aggregate type has a workflow."""
    return any(
        kit.workflows.for_class(cls.name) is not None for cls in kit.documents.aggregates.values()
    )


def has_assignable_workflow(kit: ServiceKit) -> bool:
    """Whether a served aggregate type follows an assignable workflow: the assignees may be put and listed."""
    return any(
        (workflow := kit.workflows.for_class(cls.name)) is not None and workflow.assignable
        for cls in kit.documents.aggregates.values()
    )


def component_roots(kit: ServiceKit, publish_behaviour: bool = True) -> list[str]:
    """The classes the routes mention: the aggregate types, the tenant root and the toolkit's bodies.

    The workflows body is one of them only when the behaviour routes are mounted.
    """
    refusing = [InUseProblem.__name__] if refusing_classes(kit.view) else []
    collecting = (
        [MemberPage.__name__, CollectionPage.__name__] if collection_classes(kit.view) else []
    )
    moving = [TransitionRequest.__name__, TransitionPage.__name__] if _has_workflow(kit) else []
    assigning = [AssigneesRequest.__name__, AssignmentPage.__name__] if _has_workflow(kit) else []
    listing = (
        [AssignablePage.__name__, AssignablePrincipal.__name__, PersonName.__name__]
        if has_assignable_workflow(kit)
        else []
    )
    prefixes = PREFIX_BODIES if kit.view.get_class(DECLARATION) is not None else ()
    discussing = (
        [CommentRequest.__name__, ThreadPage.__name__, extension_of(kit.view, COMMENT)]
        if kit.view.get_class(COMMENT)
        else []
    )
    return [
        *_class_names(kit),
        *(write_form(name) for name in kit.write_set),
        *TOOLKIT_BODIES,
        *prefixes,
        *refusing,
        *collecting,
        *moving,
        *discussing,
        *assigning,
        *listing,
        ReferrerPage.__name__,
        *([ServedWorkflows.__name__] if publish_behaviour else []),
    ]


def comment_request_fields(kit: ServiceKit, raw: dict[str, JsonSchema]) -> None:
    """Describe, in place, the ``fields`` of ``CommentRequest`` in ``raw``: the schema's extension of ``Comment``, else none.

    Without an extension the library refuses any ``fields``, so the property is not documented.
    """
    request = raw.get(CommentRequest.__name__)
    if request is None:
        return
    extension = extension_of(kit.view, COMMENT)
    properties = request["properties"]
    if extension == COMMENT:
        del properties["fields"]
    else:
        properties["fields"] = {
            REF: f"{COMPONENT_REFERENCES}{extension}",
            DESCRIPTION: properties["fields"][DESCRIPTION],
        }


def _target_in(raw: dict[str, JsonSchema], pointer: str) -> JsonSchema:
    """A copy of what ``#/components/schemas/<C>/properties/<p>[/items]`` points at, without its description."""
    name, *path = pointer.removeprefix(COMPONENT_REFERENCES).split("/")
    target = raw[name]
    for step in path:
        target = target[step]
    return {k: copy.deepcopy(v) for k, v in target.items() if k != DESCRIPTION}


def _parameters_of(path: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """The parameters of each operation of a path item, in the order of the methods."""
    for method in HTTPMethod:
        yield from path.get(method.lower(), {}).get("parameters", [])


def inline_property_refs(document: OpenAPI, raw: dict[str, JsonSchema]) -> None:
    """Replace each parameter schema that points into a property by a copy of its target in ``raw`` (PD-4).

    openapi-typescript renders such a pointer as an indexed access on an optional property, which
    ``tsc --strict`` rejects. FastAPI's model keeps the path items of the routes as plain mappings
    (``paths`` is typed ``PathItem | Any``); a path item it did validate has no such parameters.
    """
    paths: list[object] = list((document.paths or {}).values())
    for path in (p for p in paths if isinstance(p, dict)):
        for parameter in _parameters_of(path):
            schema = parameter.get("schema", {})  # a shared parameter has no schema here
            pointer = schema.get(REF, "")
            if PROPERTIES in pointer:
                parameter["schema"] = _target_in(raw, pointer)
            items = schema.get(
                "items", {}
            )  # a repeatable filter: an array of the property's values
            if PROPERTIES in items.get(REF, ""):
                schema["items"] = _target_in(raw, items[REF])


def without_item_schemas(document: dict[str, object]) -> dict[str, object]:
    """``document`` less the ``itemSchema`` FastAPI puts on a stream: it is OpenAPI 3.2's, this document is 3.1.

    The routes declare their stream as a ``schema`` of their own, which stays.
    """
    for operations in cast(
        dict[str, dict[str, dict[str, Any]]], document.get("paths", {})
    ).values():
        for operation in operations.values():
            for response in operation.get("responses", {}).values():
                for media in response.get("content", {}).values():
                    media.pop("itemSchema", None)
    return document


NULL = {"type": "null"}


def absent_not_null(schemas: dict[str, JsonSchema]) -> None:
    """Describe each optional property of ``schemas`` as absent, not null, in place (#987).

    The routes dump with ``exclude_none``, so the wire never sends a ``null`` for an optional
    field: a Pydantic ``X | None = None`` is written ``X``, like the LinkML TypeScript writes
    it. A required property keeps its ``null``, since the wire may send it.
    """
    for schema in schemas.values():
        required = set(schema.get("required", []))
        for name, prop in schema.get("properties", {}).items():
            if name not in required:
                _without_null(prop)


def _without_null(prop: JsonSchema) -> None:
    """Drop ``null`` from an ``anyOf`` property, and its ``None`` default with it."""
    if NULL not in prop.get("anyOf", ()):
        return
    rest = [member for member in prop.pop("anyOf") if member != NULL]
    if prop.get("default", ...) is None:
        del prop["default"]
    if len(rest) == 1:
        prop.update(rest[0])
    else:
        prop["anyOf"] = rest


def listed_refusals(registered: Iterable[type[BaseModel]]) -> list[type[BaseModel]]:
    """The registered refusal problems the document lists: each class once, ``Problem`` itself left out."""
    return list(dict.fromkeys(c for c in registered if c is not Problem))


# The two component names FastAPI writes itself.
FASTAPI_COMPONENTS = ("HTTPValidationError", "ValidationError")


def refusal_components(
    listed: list[type[BaseModel]], taken: dict[str, JsonSchema]
) -> dict[str, JsonSchema]:
    """The component schema of each listed class, its ``$defs`` beside it.

    A definition several classes bring is listed once when its bodies are equal.

    Raises:
        ValueError: A class has the name of a component already there, of another listed class
            or of one FastAPI names; or a definition it brings is one FastAPI names, or has
            the name of a component already there with another body.
    """
    found: dict[str, JsonSchema] = {}
    for cls in listed:
        schema = cls.model_json_schema(ref_template=f"{COMPONENT_REFERENCES}{{model}}")
        defs = schema.pop("$defs", {})
        name = cls.__name__
        if name in taken or name in found or name in FASTAPI_COMPONENTS:
            raise ValueError(f"refusal problem {name} is already a component schema")
        found[name] = schema
        _bring_definitions(name, defs, taken, found)
    return found


def _bring_definitions(
    name: str,
    defs: dict[str, JsonSchema],
    taken: dict[str, JsonSchema],
    found: dict[str, JsonSchema],
) -> None:
    """Add the definitions class ``name`` brings to ``found``, each once; ``refusal_components`` raises on a clash."""
    for entry, body in defs.items():
        if entry in FASTAPI_COMPONENTS:
            raise ValueError(f"refusal problem {name} brings {entry}, a component FastAPI names")
        held = taken.get(entry, found.get(entry))
        if held is None:
            found[entry] = body
        elif held != body:
            raise ValueError(
                f"refusal problem {name} brings {entry}, already a component schema with another body"
            )


def _widen(responses: dict[str, Any], status: str, refs: list[dict[str, str]]) -> None:
    """Make the problem schema of the ``status`` answer, if it has one, ``anyOf`` itself and ``refs``."""
    media = responses.get(status, {}).get("content", {}).get(PROBLEM_JSON)
    if media is not None and media.get("schema") is not None:
        media["schema"] = {"anyOf": [media["schema"], *refs]}


def accepting_refusals(
    document: dict[str, object], tags: set[str], refs: list[dict[str, str]]
) -> None:
    """Widen, in the dumped ``document``, the answers a rule's refusal can take, to also accept ``refs``.

    That is the ``409`` and ``422`` of a create or replace under an aggregate tag, and the
    ``default`` of every operation: each problem schema becomes ``{"anyOf": [former, *refs]}``.
    An answer with no problem schema (a consumer's own route) stays as it is.
    """

    for item in cast(dict[str, dict[str, Any]], document.get("paths", {})).values():
        for method, operation in item.items():
            responses = operation.get("responses") if isinstance(operation, dict) else None
            if responses is None:
                continue
            operation_tags = operation.get("tags") or [None]
            if method in ("post", "put") and operation_tags[0] in tags:
                _widen(responses, "409", refs)
                _widen(responses, "422", refs)
            _widen(responses, "default", refs)
