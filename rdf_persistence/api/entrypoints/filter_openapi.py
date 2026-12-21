"""The query parameters of an aggregate listing's filters: the equality one and the contains one (PD-4, PD-8)."""

from fastapi.openapi.models import Parameter, ParameterInType, Schema
from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.api.entrypoints.route_doc_constants import CURIE_NOTE
from rdf_persistence.api.entrypoints.route_docs import query, ref
from rdf_persistence.core.services.artifacts import PROPERTIES
from rdf_persistence.persistence.services.list_request import MAX_HOPS, PATH
from rdf_persistence.schema.services.schema import AGGREGATE_ROOT
from rdf_persistence.schema.services.schema_annotations import is_tenant_root
from rdf_persistence.schema.services.schema_families import family_listable_slots, listable_slots
from rdf_persistence.schema.services.schema_roots import database_of
from rdf_persistence.schema.services.schema_slots import holds_text
from rdf_persistence.schema.services.served_structure import DESCRIPTION, holds_iri_value


def filter_parameter(
    view: SchemaView, cls: ClassDefinition, rp_path: str, name: str, slot: SlotDefinition
) -> Parameter:
    """A query parameter for a slot, typed by the slot's property in the component schema.

    The parameter is repeatable, an array of the slot's item type: an aggregate holding any of the
    values matches (listing-queries DEC-1). The description of a filter on an IRI says a compact
    IRI is read as the full one (PD-4). ``name`` may be a path of references (``a.b.slot``): the
    parameter is then named by it and ``cls``, the class the path reaches, types its last slot.
    """
    pointer = f"{PROPERTIES}{name.rsplit('.', 1)[-1]}" + ("/items" if slot.multivalued else "")
    note = " May be repeated: an aggregate holding any of the values matches."
    if holds_iri_value(view, slot):
        note += f" {CURIE_NOTE}"
    return Parameter.model_validate(
        {
            "name": name,
            "in": ParameterInType.query,
            "required": False,
            "style": "form",
            "explode": True,
            DESCRIPTION: f"Only the {rp_path} whose {name} is this value.{note}",
            "schema": Schema(type="array", items=ref(cls.name, pointer)),
        }
    )


def path_filters(view: SchemaView, cls: ClassDefinition, rp_path: str) -> list[Parameter]:
    """A filter per slot reachable from ``cls`` through up to ``MAX_HOPS`` references, as the listing accepts them (D-4).

    A hop is a slot of a listable class, here a root of the listing's own database that is not the
    tenant root (``Listing._hop``); the first hop is a slot of the listed family, the next ones of
    the class reached alone.
    """
    found: list[Parameter] = []
    database = database_of(view, cls)
    classes = view.all_classes()

    def walk(slots: dict[str, SlotDefinition], through: str) -> None:
        for name, slot in sorted(slots.items()):
            target = classes.get(str(slot.range))
            if (
                target is None
                or target.abstract  # shortcut: an abstract root may have no component schema, so its paths are not declared (the route still accepts them)
                or AGGREGATE_ROOT not in view.class_ancestors(target.name)
                or is_tenant_root(target)
                or database_of(view, target) != database
            ):
                continue
            reached = listable_slots(view, target)
            for leaf, leaf_slot in sorted(reached.items()):
                path = f"{through}{name}.{leaf}"
                found.append(filter_parameter(view, target, rp_path, path, leaf_slot))
                if holds_text(view, leaf_slot):
                    found.append(contains_parameter(rp_path, path))
            if through.count(PATH) + 1 < MAX_HOPS:
                walk(reached, f"{through}{name}.")

    walk(family_listable_slots(view, cls), "")
    return found


def contains_parameter(rp_path: str, name: str) -> Parameter:
    """The ``<name>~`` query parameter of a text slot: a case-insensitive contains filter (PD-8)."""
    return query(
        f"{name}~",
        Schema(type="string", minLength=1),
        f"Only the {rp_path} whose {name} contains this text, ignoring case. "
        "May be repeated: each must hold.",
    )
