"""Builders for the converter's tests: a ``UmlModel`` written down directly, the reader left out.

The generic library model: packages ``model`` (the subtree root), ``library``, ``catalogue`` and
``shelves``; ids of classes are the constants below, so a row reads the same as the diagram it stands for.
"""

from dataclasses import dataclass
from typing import Any

from jsonasobj2 import JsonObj, as_dict  # type: ignore[import-untyped]
from linkml_runtime.linkml_model import (
    ClassDefinition,
    EnumDefinition,
    SchemaDefinition,
    SlotDefinition,
)

from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    ReportLine,
    UmlAttribute,
    UmlBoundary,
    UmlClass,
    UmlComposition,
    UmlLink,
    UmlLinkKind,
    UmlModel,
    UmlObject,
    UmlPackage,
    UmlPrefix,
    UmlRunValue,
    UmlSettings,
    UmlStatechart,
    UmlStateFlow,
    UmlStateNode,
    UmlStateNodeKind,
    UmlTaggedValue,
)
from rdf_persistence_generation.uml.adapters.toolkit import load_toolkit
from rdf_persistence_generation.uml.services.convert import convert

NS = "https://example.org/ns/library#"
BASE = "https://example.org/ns/library/"
PREFIXES = {
    "lib": NS,
    "dct": "http://purl.org/dc/terms/",
    "bibo": "http://purl.org/ontology/bibo/",
    "prov": "http://www.w3.org/ns/prov#",
    "rp": "https://meaningfy.ws/ns/rdf-persistence#",
}

DIRECTED = "Source -> Destination"
BIDIRECTIONAL = "Bi-Directional"

MODEL_PKG, LIBRARY_PKG, CATALOGUE_PKG, SHELVES_PKG = 1, 2, 3, 4
EXTERNAL_PKG = 8  # a package outside the subtree, as the reader reports it in uml_outside_packages
BOOK, CHAPTER, SHELF, GENRE, SERIES = 10, 11, 12, 13, 14

PACKAGES = (
    UmlPackage(package_id=MODEL_PKG, name="model"),
    UmlPackage(package_id=LIBRARY_PKG, name="library", parent_id=MODEL_PKG),
    UmlPackage(package_id=CATALOGUE_PKG, name="catalogue", parent_id=MODEL_PKG),
    UmlPackage(package_id=SHELVES_PKG, name="shelves", parent_id=MODEL_PKG),
)


def attribute(
    attribute_id: int,
    owner: int,
    name: str,
    declared_type: str = "xsd:string",
    *,
    lower: str | None = "1",
    upper: str | None = "1",
    note: str | None = "An attribute.",
    position: int = 0,
    stereotype: str | None = None,
    classifier: int | None = None,
) -> UmlAttribute:
    return UmlAttribute(
        attribute_id=attribute_id,
        owner_id=owner,
        name=name,
        note=note,
        declared_type=declared_type,
        classifier_id=classifier,
        lower_bound=lower,
        upper_bound=upper,
        position=position,
        uml_stereotype=stereotype,
    )


def klass(
    object_id: int,
    name: str,
    package: int = LIBRARY_PKG,
    *,
    note: str | None = "A class.",
    stereotype: str | None = None,
    abstract: bool = False,
    attributes: tuple[UmlAttribute, ...] = (),
    object_type: str = "Class",
    alias: str | None = None,
) -> UmlClass:
    return UmlClass(
        object_id=object_id,
        name=name,
        object_type=object_type,
        uml_alias=alias,
        note=note,
        package_id=package,
        uml_stereotype=stereotype,
        is_abstract=abstract,
        uml_attributes=list(attributes),
    )


def enumeration(
    object_id: int, name: str, literals: tuple[str, ...], package: int = LIBRARY_PKG
) -> UmlClass:
    return klass(
        object_id,
        name,
        package,
        object_type="Enumeration",
        attributes=tuple(
            attribute(
                object_id * 100 + n, object_id, literal, "", note=f"The {literal}.", position=n
            )
            for n, literal in enumerate(literals)
        ),
    )


def link(
    connector_id: int,
    source: int,
    target: int,
    *,
    kind: UmlLinkKind = UmlLinkKind.ASSOCIATION,
    source_role: str | None = None,
    source_card: str | None = None,
    target_role: str | None = None,
    target_card: str | None = None,
    source_aggregate: int = 0,
    target_aggregate: int = 0,
    note: str | None = "A connector.",
    stereotype: str | None = None,
    direction: str | None = None,
) -> UmlLink:
    """A connector; with no ``direction`` given, a source role makes it bi-directional, else directed."""
    if direction is None:
        direction = BIDIRECTIONAL if source_role else DIRECTED
    return UmlLink(
        connector_id=connector_id,
        link_kind=kind,
        uml_stereotype=stereotype,
        note=note,
        direction=direction,
        source_id=source,
        target_id=target,
        source_role=source_role,
        source_card=source_card,
        source_aggregate=source_aggregate,
        target_role=target_role,
        target_card=target_card,
        target_aggregate=target_aggregate,
    )


def generalisation(connector_id: int, child: int, parent: int) -> UmlLink:
    return link(connector_id, child, parent, kind=UmlLinkKind.GENERALISATION, note=None)


def tag(owner: int, name: str, value: str) -> UmlTaggedValue:
    return UmlTaggedValue(owner_id=owner, name=name, tag_value=value)


def boundary(object_id: int, name: str = "Aggregate", *, package: int | None = None) -> UmlBoundary:
    """A boundary as the reader gives it (PD-7): a name and a package, no membership."""
    extra = {"package_id": package} if package is not None else {}
    return UmlBoundary(object_id=object_id, name=name, diagram_id=1, **extra)


def composition(
    composition_id: int,
    whole: int,
    part: int,
    *,
    own_graph: bool = False,
    stereotype: str | None = None,
    role: str | None = None,
) -> UmlComposition:
    """A composition as the reader gives it (PD-1): the whole and the part, whichever way it was drawn."""
    return UmlComposition(
        composition_id=composition_id,
        whole_id=whole,
        part_id=part,
        own_graph=own_graph,
        uml_stereotype=stereotype,
        role=role,
    )


def object_(
    object_id: int,
    name: str,
    classifier: int | None,
    *values: tuple[str, str] | tuple[str, str, str],
    rest: str | None = None,
    package: str = "model/library",
) -> UmlObject:
    """An Object with its ``RunState`` values as ``(variable, value[, operator])``; ``Op`` is ``=`` by default."""
    extra = {"run_state_rest": rest} if rest is not None else {}
    return UmlObject(
        object_id=object_id,
        uml_name=name,
        classifier_id=classifier,
        package_path=package,
        run_values=[
            UmlRunValue(variable=each[0], value=each[1], operator=each[2] if len(each) > 2 else "=")
            for each in values
        ],
        **extra,
    )


def state(object_id: int, name: str) -> UmlStateNode:
    """A State of a state machine, as the reader gives it (D-5: no ``node_type``)."""
    return UmlStateNode(object_id=object_id, uml_name=name, node_kind=UmlStateNodeKind.STATE)


def initial(object_id: int, name: str = "initial") -> UmlStateNode:
    """The Initial node (``NType`` 3)."""
    return UmlStateNode(
        object_id=object_id, uml_name=name, node_kind=UmlStateNodeKind.INITIAL, node_type=3
    )


def other_node(object_id: int, name: str, node_type: int) -> UmlStateNode:
    """A StateNode that is not Initial (a final node is 4): no ``node_kind``, the raw ``node_type`` (D-5)."""
    return UmlStateNode(object_id=object_id, uml_name=name, node_type=node_type)


def state_flow(connector_id: int, source: int, target: int, **tags: str) -> UmlStateFlow:
    """A StateFlow between two state nodes, its tags as written (a tag name may be passed with ``**{...}``)."""
    return UmlStateFlow(
        connector_id=connector_id,
        source_id=source,
        target_id=target,
        uml_tagged_values=[tag(connector_id, name, value) for name, value in tags.items()],
    )


def statechart(
    diagram_id: int,
    name: str,
    *node_ids: int,
    package: str = "model/library",
    machine: str | None = None,
    machine_id: int = 80,
    machine_tags: tuple[tuple[str, str], ...] = (),
) -> UmlStatechart:
    """A Statechart diagram with the state nodes placed on it, and the machine that owns it, if any.

    ``machine_tags`` are the machine's tagged values as ``(name, value)``, in the order written.
    """
    return UmlStatechart(
        diagram_id=diagram_id,
        uml_name=name,
        package_path=package,
        node_ids=list(node_ids),
        machine_name=machine,
        uml_tagged_values=[tag(machine_id, key, value) for key, value in machine_tags],
    )


def model(
    *classes: UmlClass,
    objects: tuple[UmlObject, ...] = (),
    state_nodes: tuple[UmlStateNode, ...] = (),
    state_flows: tuple[UmlStateFlow, ...] = (),
    statecharts: tuple[UmlStatechart, ...] = (),
    links: tuple[UmlLink, ...] = (),
    compositions: tuple[UmlComposition, ...] = (),
    tags: tuple[UmlTaggedValue, ...] = (),
    boundaries: tuple[UmlBoundary, ...] = (),
    packages: tuple[UmlPackage, ...] = PACKAGES,
    outside: tuple[UmlClass, ...] = (),
    outside_packages: tuple[UmlPackage, ...] = (),
) -> UmlModel:
    """A model; ``outside`` are the classes at a link's far end the reader did not convert (D-17)."""
    return UmlModel(
        uml_packages=list(packages),
        uml_outside_packages=list(outside_packages),
        uml_outside_classes=list(outside),
        uml_classes=list(classes),
        uml_objects=list(objects),
        uml_state_nodes=list(state_nodes),
        uml_state_flows=list(state_flows),
        uml_statecharts=list(statecharts),
        uml_links=list(links),
        uml_compositions=list(compositions),
        uml_tagged_values=list(tags),
        uml_boundaries=list(boundaries),
    )


def settings(**overrides: object) -> UmlSettings:
    values: dict[str, object] = {
        "schema_base": BASE,
        "default_prefix": "lib",
        "schema_version": "1",
        "prefixes": [UmlPrefix(prefix_name=p, namespace=ns) for p, ns in PREFIXES.items()],
        "subtree_package": "model",
        "root_name": "app",
        "not_generated_stereotypes": ["loaded graph"],
    }
    values.update(overrides)
    return UmlSettings(**values)


def _plain(value: Any) -> Any:
    """``value`` with each ``JsonObj`` (LinkML's form of an annotation's mapping) made a ``dict``, recursively."""
    if isinstance(value, JsonObj):
        return {key: _plain(item) for key, item in as_dict(value).items()}
    if isinstance(value, list):
        return [_plain(item) for item in value]
    return value


@dataclass(frozen=True)
class Converted:
    """What one conversion returned, with the accessors the rows read."""

    schemas: dict[str, SchemaDefinition]
    report: list[ReportLine]
    problems: list[CheckProblem]
    files: dict[str, str]

    def annotation_value(self, tag: str) -> Any:
        """The value of the root schema's annotation ``tag`` as plain data; the root is the first schema (D-8)."""
        return _plain(next(iter(self.schemas.values())).annotations[tag].value)

    def klass(self, module: str, name: str) -> ClassDefinition:
        return self.schemas[module].classes[name]

    def slot(self, module: str, name: str) -> SlotDefinition:
        return self.schemas[module].slots[name]

    def enum(self, module: str, name: str) -> EnumDefinition:
        return self.schemas[module].enums[name]

    def report_lines(self, kind: str) -> list[str]:
        return [
            f"{line.element}: {line.message}" for line in self.report if line.report_kind == kind
        ]

    def problem_texts(self) -> list[str]:
        return [f"[{p.rule}] {p.element}: {p.message}" for p in self.problems]


def run(uml: UmlModel, **overrides: object) -> Converted:
    schemas, report, problems, files = convert(uml, settings(**overrides), load_toolkit())
    return Converted({schema.name: schema for schema in schemas}, report, problems, files)
