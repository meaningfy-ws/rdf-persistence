"""Task 2.1 (S6): the UML converter's output for six drawings, recorded before the structure moves (PD-10).

Each drawing is converted by ``uml_model.run`` and dumped as text: the problems, the report lines and
each schema as YAML, in the order the converter gives them (the order is part of what is recorded).
A later move of the converter's structure must leave the dumps as they are. The goldens are rewritten
only by ``RP_REFRESH_GOLDEN=1 uv run pytest tests/generator/unit/test_uml_characterisation.py``.
"""

import os
from collections.abc import Callable
from pathlib import Path

import pytest
from linkml_runtime.dumpers import yaml_dumper

from rdf_persistence_generation.generated.rp_generation import UmlModel, UmlPackage
from tests.generator.uml_model import (
    CATALOGUE_PKG,
    LIBRARY_PKG,
    MODEL_PKG,
    SHELVES_PKG,
    Converted,
    attribute,
    composition,
    enumeration,
    generalisation,
    klass,
    link,
    model,
    run,
    tag,
)

pytestmark = pytest.mark.spec(
    "rp-uml-import",
    "A UML class model converts to toolkit-conformant LinkML",
    "stable output",
    confidence="medium",
)

GOLDEN = Path(__file__).parents[1] / "fixtures" / "uml" / "characterisation"
REFRESH_VARIABLE = "RP_REFRESH_GOLDEN"
OWN_GRAPH = "own graph"
NOT_GENERATED = "loaded graph"
TECHNICAL_PKG, TECHNICAL_OBJECT = 5, 1005


def part(connector: int, whole: int, part_: int, role: str, card: str = "0..*") -> tuple:
    """A plain composition and the association that gives the whole its slot over the part."""
    return composition(connector, whole, part_), link(
        connector + 100, whole, part_, target_role=f"lib:{role}", target_card=card
    )


def composition_tree() -> UmlModel:
    """(1) An abstract top with two concrete subclasses, parts three levels deep."""
    work, book, periodical, chapter, page = 20, 21, 22, 23, 24
    pairs = [part(1, work, chapter, "hasChapter"), part(2, chapter, page, "hasPage")]
    return model(
        klass(work, "lib:Work", abstract=True),
        klass(book, "lib:Book", attributes=(attribute(2100, book, "title"),)),
        klass(periodical, "lib:Periodical"),
        klass(chapter, "lib:Chapter"),
        klass(page, "lib:Page"),
        links=(
            generalisation(3, book, work),
            generalisation(4, periodical, work),
            *(each[1] for each in pairs),
        ),
        compositions=tuple(each[0] for each in pairs),
    )


def own_graph_not_generated() -> UmlModel:
    """(2) An «own graph» part that is not generated, with classes inside a nested own graph."""
    count, report, shape, result = 30, 31, 32, 33
    return model(
        klass(count, "lib:ShelfCount"),
        klass(report, "lib:CountReport", stereotype=NOT_GENERATED),
        klass(shape, "lib:ShapeReport", stereotype=NOT_GENERATED),
        klass(result, "lib:ShapeResult"),
        links=(
            link(1, count, report, target_role="lib:countReport", target_card="1"),
            link(2, shape, result, target_role="lib:result", target_card="0..*"),
        ),
        compositions=(
            composition(3, count, report, own_graph=True, stereotype=OWN_GRAPH),
            composition(4, report, shape, own_graph=True, stereotype=OWN_GRAPH),
            composition(5, shape, result),
        ),
    )


def dependent_part() -> UmlModel:
    """(3) A dependent part: «own graph», its pointer on the whole's end and a role on the part's end."""
    audit, result = 40, 41
    return model(
        klass(audit, "lib:Audit"),
        klass(result, "lib:AuditResult"),
        links=(
            link(1, result, audit, target_role="lib:ofAudit", target_card="1"),
            link(2, audit, result, target_role="lib:results", target_card="0..*"),
        ),
        compositions=(composition(3, audit, result, own_graph=True, stereotype=OWN_GRAPH),),
    )


def refusals() -> UmlModel:
    """(4) Every refusal at once: cycle, lost part, inside generalisation, cross kind, pointers, multiplicity."""
    alpha, beta = 50, 51
    container, leaf = 52, 53
    count, count_report, shape, shape_result, other = 54, 55, 56, 57, 58
    shelf, log = 59, 60
    two, two_r, none, none_r, optional, optional_r = 61, 62, 63, 64, 65, 66
    packages = (
        *model().uml_packages,
        UmlPackage(
            package_id=TECHNICAL_PKG, name="tech", parent_id=MODEL_PKG, object_id=TECHNICAL_OBJECT
        ),
    )
    cycle = [part(1, alpha, beta, "hasBeta"), part(2, beta, alpha, "hasAlpha")]
    lost = part(3, container, leaf, "hasLeaf")
    cross = part(4, shelf, log, "hasLog")
    return model(
        klass(alpha, "lib:Alpha"),
        klass(beta, "lib:Beta"),
        klass(container, "lib:Container", abstract=True),
        klass(leaf, "lib:Leaf"),
        klass(count, "lib:ShelfCount"),
        klass(count_report, "lib:CountReport", stereotype=NOT_GENERATED),
        klass(shape, "lib:ShapeReport", stereotype=NOT_GENERATED),
        klass(shape_result, "lib:ShapeResult"),
        klass(other, "lib:Other"),
        klass(shelf, "lib:Shelf"),
        klass(log, "lib:Log", package=TECHNICAL_PKG),
        klass(two, "lib:TwoPointers"),
        klass(two_r, "lib:TwoPointersResult"),
        klass(none, "lib:NoPointer"),
        klass(none_r, "lib:NoPointerResult"),
        klass(optional, "lib:Optional"),
        klass(optional_r, "lib:OptionalResult"),
        links=(
            *(each[1] for each in cycle),
            lost[1],
            link(10, count, count_report, target_role="lib:countReport", target_card="1"),
            link(11, shape, shape_result, target_role="lib:result", target_card="0..*"),
            generalisation(12, shape_result, other),
            cross[1],
            link(13, two_r, two, target_role="lib:ofTwo", target_card="1"),
            link(14, two_r, two, target_role="lib:ofTwoToo", target_card="1"),
            link(15, optional_r, optional, target_role="lib:ofOptional", target_card="0..1"),
        ),
        compositions=(
            *(each[0] for each in cycle),
            lost[0],
            composition(20, count, count_report, own_graph=True, stereotype=OWN_GRAPH),
            composition(21, count_report, shape, own_graph=True, stereotype=OWN_GRAPH),
            composition(22, shape, shape_result),
            cross[0],
            composition(23, two, two_r, own_graph=True, stereotype=OWN_GRAPH),
            composition(24, none, none_r, own_graph=True, stereotype=OWN_GRAPH),
            composition(25, optional, optional_r, own_graph=True, stereotype=OWN_GRAPH),
        ),
        tags=(tag(TECHNICAL_OBJECT, "module_kind", "technical"),),
        packages=packages,
    )


def disagreeing_roots() -> UmlModel:
    """(5) «root» drawn on a part, on an abstract class and not on a derived root; one agreeing."""
    shelf, book, reader, work, genre = 70, 71, 72, 73, 74
    pair = part(1, shelf, book, "holds")
    return model(
        klass(shelf, "lib:Shelf", stereotype="root"),
        klass(book, "lib:Book", stereotype="root"),
        klass(reader, "lib:Reader"),
        klass(work, "lib:Work", stereotype="root", abstract=True),
        enumeration(genre, "lib:Genre", ("Fiction", "Poetry")),
        links=(pair[1],),
        compositions=(pair[0],),
    )


def associations() -> UmlModel:
    """(6) Associations of every direction the converter takes, with ends, cardinalities and an enum."""
    book, shelf, author, genre = 80, 81, 82, 83
    return model(
        klass(book, "lib:Book"),
        klass(shelf, "lib:Shelf"),
        klass(author, "lib:Author"),
        enumeration(genre, "lib:Genre", ("Fiction", "Poetry")),
        links=(
            link(1, book, author, target_role="lib:writtenBy", target_card="1..*"),
            link(
                2,
                book,
                shelf,
                source_role="lib:onShelf",
                source_card="0..1",
                target_role="lib:holds",
                target_card="0..*",
            ),
            link(3, shelf, book, source_role="lib:inLibrary", source_card="1"),
            link(4, book, genre, target_role="lib:genre", target_card="0..1"),
            link(5, author, author, target_role="lib:mentor", target_card="0..1"),
            link(6, shelf, shelf, source_role="lib:neighbours", target_role="lib:next"),
            link(7, author, book, target_role="lib:wrote", target_card="*", source_aggregate=1),
            link(8, book, book, target_role="lib:related", target_card="*", note=None),
        ),
    )


RARE_PKG, VAULT_PKG, EXTERN_PKG, LIBRARY_TAG, SHELVES_TAG = 5, 6, 7, 2002, 2004


def packages_drawing() -> UmlModel:
    """(7) Nested paths, an excluded package's class and an outside class reached by links, two kinds."""
    book, folio, index, vaulted, foreign = 90, 91, 92, 93, 94
    return model(
        klass(book, "lib:Book"),
        klass(folio, "lib:Folio", RARE_PKG),
        klass(index, "lib:Index", CATALOGUE_PKG),
        links=(
            link(1, book, folio, target_role="lib:hasFolio", target_card="0..*"),
            link(2, book, index, target_role="lib:indexedIn", target_card="0..1"),
            link(3, book, vaulted, target_role="lib:keptIn", target_card="0..1"),
            link(4, book, foreign, target_role="lib:citedBy", target_card="0..*"),
        ),
        tags=(tag(LIBRARY_TAG, "module_kind", "access"), tag(SHELVES_TAG, "module_kind", "domain")),
        packages=(
            UmlPackage(package_id=MODEL_PKG, name="model"),
            UmlPackage(
                package_id=LIBRARY_PKG, name="library", parent_id=MODEL_PKG, object_id=LIBRARY_TAG
            ),
            UmlPackage(package_id=CATALOGUE_PKG, name="catalogue", parent_id=MODEL_PKG),
            UmlPackage(
                package_id=SHELVES_PKG, name="shelves", parent_id=MODEL_PKG, object_id=SHELVES_TAG
            ),
            UmlPackage(package_id=RARE_PKG, name="rare-books", parent_id=LIBRARY_PKG),
        ),
        outside=(
            klass(vaulted, "lib:Vaulted", VAULT_PKG),
            klass(foreign, "lib:Foreign", EXTERN_PKG),
        ),
        outside_packages=(
            UmlPackage(package_id=VAULT_PKG, name="vault", parent_id=MODEL_PKG),
            UmlPackage(package_id=EXTERN_PKG, name="extern"),
        ),
    )


def module_clash() -> UmlModel:
    """(8) Two paths with one module name, two sibling packages of one name, a module of two kinds."""
    a_x, a_upper_x, first, second = 100, 101, 102, 103
    low, up, twin_a, twin_b, kind_a, kind_b = 10, 11, 12, 13, 14, 15
    group_a, group_b = 3001, 3002
    return model(
        klass(a_x, "lib:Lower", low + 10),
        klass(a_upper_x, "lib:Upper", up + 10),
        klass(first, "lib:Twin", twin_a),
        klass(second, "lib:Sibling", twin_b),
        klass(104, "lib:Kinded", kind_a),
        klass(105, "lib:Kindly", kind_b),
        tags=(tag(group_a, "module_kind", "access"), tag(group_b, "module_kind", "domain")),
        packages=(
            UmlPackage(package_id=MODEL_PKG, name="model"),
            UmlPackage(package_id=low, name="a", parent_id=MODEL_PKG),
            UmlPackage(package_id=up, name="A", parent_id=MODEL_PKG),
            UmlPackage(package_id=low + 10, name="x", parent_id=low),
            UmlPackage(package_id=up + 10, name="x", parent_id=up),
            UmlPackage(package_id=twin_a, name="twin", parent_id=MODEL_PKG),
            UmlPackage(
                package_id=twin_b, name="twin", parent_id=MODEL_PKG, note="The second twin."
            ),
            UmlPackage(package_id=kind_a, name="kinded", parent_id=MODEL_PKG, object_id=group_a),
            UmlPackage(package_id=kind_b, name="kinded", parent_id=MODEL_PKG, object_id=group_b),
        ),
    )


def module_twins() -> UmlModel:
    """(8b) Two sibling packages of one name, the first with no note, the second with one, no problem."""
    first, second = 150, 151
    return model(
        klass(first, "lib:Book", 10),
        klass(second, "lib:Shelf", 11),
        packages=(
            UmlPackage(package_id=MODEL_PKG, name="model"),
            UmlPackage(package_id=10, name="twin", parent_id=MODEL_PKG),
            UmlPackage(package_id=11, name="twin", parent_id=MODEL_PKG, note="The second twin."),
        ),
    )


def shared_slots() -> UmlModel:
    """(9) One slot name on classes of three packages: a home is chosen, the imports grow once."""
    book, chapter, shelf, genre = 110, 111, 112, 113
    return model(
        klass(
            book,
            "lib:Book",
            CATALOGUE_PKG,
            attributes=(attribute(1, book, "lib:hasParent", lower="0", upper="1"),),
        ),
        klass(
            chapter,
            "lib:Chapter",
            LIBRARY_PKG,
            attributes=(attribute(2, chapter, "lib:hasParent", lower="1", upper="1"),),
        ),
        klass(
            shelf,
            "lib:Shelf",
            SHELVES_PKG,
            attributes=(attribute(3, shelf, "lib:hasParent", lower="0", upper="*"),),
        ),
        klass(genre, "lib:Genre", SHELVES_PKG),
        links=(
            link(1, genre, book, target_role="lib:of", target_card="1"),
            link(2, chapter, genre, target_role="lib:inGenre", target_card="0..1"),
        ),
    )


def toolkit_slots() -> UmlModel:
    """(10) A toolkit slot IRI on an attribute, a collection's has_part role, a lone self role, a narrowed parent."""
    shelf, book, resource, collection, chapter, folder = 120, 121, 122, 123, 124, 125
    return model(
        klass(shelf, "lib:Shelf", stereotype="root"),
        klass(
            book,
            "lib:Book",
            stereotype="root",
            attributes=(
                attribute(1, book, "dct:title", lower="0", upper="1"),
                attribute(2, book, "dct:description", lower="0", upper="1"),
            ),
        ),
        klass(folder, "lib:Folder", stereotype="root"),
        klass(resource, "lib:Resource", abstract=True),
        klass(collection, "lib:Collection", abstract=True),
        klass(chapter, "lib:Chapter", stereotype="root"),
        links=(
            link(1, shelf, book, target_role="dct:hasPart", target_card="0..*"),
            link(2, collection, resource, target_role="dct:hasPart", target_card="0..*"),
            generalisation(3, shelf, collection),
            generalisation(4, book, resource),
            link(5, chapter, chapter, target_role="dct:hasPart", target_card="0..*"),
            link(6, folder, folder, target_role="dct:hasPart", target_card="0..*"),
        ),
        tags=(
            tag(collection, "rp_mixins", "ReferenceCollection"),
            tag(folder, "rp_mixins", "ReferenceCollection"),
        ),
    )


ACCEPTED_TYPES = (
    ("lib:title", "xsd:string", "0", "1"),
    ("lib:pages", "xsd:integer", "1", "*"),
    ("lib:published", "xsd:dateTime", "3", "3"),
    ("lib:price", "xsd:decimal", None, None),
    ("lib:genre", "lib:Genre", "0", "1"),
    ("lib:nothing", "lib:Empty", "0", "1"),
    ("lib:loaded", "lib:Loaded", "0", "1"),
)
REFUSED_TYPES = (
    ("lib:flag", "xsd:boolean", "x", "y"),
    ("lib:blurb", "rdf:PlainLiteral", "0", "1"),
    ("lib:unknown", "xsd:madeUp", "0", "1"),
)


def typed_attributes() -> UmlModel:
    """(11) The refused types and multiplicity beside the accepted ones: any problem stops the schemas."""
    return typed(ACCEPTED_TYPES + REFUSED_TYPES)


def typed_accepted() -> UmlModel:
    """(11b) The accepted types and multiplicities alone, so that the schemas are written and recorded."""
    return typed(ACCEPTED_TYPES)


def typed(kinds: tuple[tuple[str, str, str | None, str | None], ...]) -> UmlModel:
    """XSD types, a plain literal, an empty and a not-generated enumeration, every multiplicity."""
    book, genre, empty, loaded = 130, 131, 132, 133
    classifiers = {"lib:genre": genre, "lib:nothing": empty, "lib:loaded": loaded}
    return model(
        klass(
            book,
            "lib:Book",
            attributes=tuple(
                attribute(
                    n,
                    book,
                    name,
                    declared,
                    lower=lower,
                    upper=upper,
                    position=n,
                    classifier=classifiers.get(name),
                )
                for n, (name, declared, lower, upper) in enumerate(kinds, start=1)
            ),
        ),
        enumeration(genre, "lib:Genre", ("Fiction", "Poetry")),
        enumeration(empty, "lib:Empty", ()),
        klass(loaded, "lib:Loaded", object_type="Enumeration", stereotype=NOT_GENERATED),
    )


def association_class() -> UmlModel:
    """(12) A link with sub_type Class and no association_class, whose end a composition would own."""
    shelf, book = 140, 141
    pair = part(1, shelf, book, "holds")
    return model(
        klass(shelf, "lib:Shelf"),
        klass(book, "lib:Book"),
        links=(
            pair[1],
            link(2, shelf, book, target_role="lib:loans", target_card="0..*").model_copy(
                update={"sub_type": "Class"}
            ),
        ),
        compositions=(pair[0],),
    )


DRAWINGS: dict[str, Callable[[], UmlModel]] = {
    "composition_tree": composition_tree,
    "own_graph_not_generated": own_graph_not_generated,
    "dependent_part": dependent_part,
    "refusals": refusals,
    "disagreeing_roots": disagreeing_roots,
    "associations": associations,
    "packages": packages_drawing,
    "module_clash": module_clash,
    "shared_slots": shared_slots,
    "toolkit_slots": toolkit_slots,
    "typed_attributes": typed_attributes,
    "typed_accepted": typed_accepted,
    "module_twins": module_twins,
    "association_class": association_class,
}
SETTINGS: dict[str, dict[str, object]] = {"packages": {"exclude_packages": ["vault"]}}


def dump(out: Converted) -> str:
    """The converter's answer as text: problems, report lines, then each schema as YAML, in order."""
    lines = ["# problems", *out.problem_texts()]
    lines += [
        "# report",
        *(f"{each.report_kind} | {each.element}: {each.message}" for each in out.report),
    ]
    for name, schema in out.schemas.items():
        lines += [f"# schema {name}", yaml_dumper.dumps(schema).rstrip()]
    lines += ["# files", *sorted(out.files)]
    return "\n".join(lines) + "\n"


@pytest.mark.parametrize("name", DRAWINGS)
def test_the_converter_gives_the_recorded_output(name: str) -> None:
    produced = dump(run(DRAWINGS[name](), **SETTINGS.get(name, {})))
    golden = GOLDEN / f"{name}.txt"
    if os.environ.get(REFRESH_VARIABLE):
        golden.parent.mkdir(parents=True, exist_ok=True)
        golden.write_text(produced, encoding="utf-8")
    assert golden.exists(), f"{golden} is missing: record it with {REFRESH_VARIABLE}=1"
    assert produced == golden.read_text(encoding="utf-8"), (
        f"{name}: the converter's output changed; review the diff, then refresh if intended"
    )
