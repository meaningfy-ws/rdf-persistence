"""Steps of ``uml_import.feature``: ``rp-uml2linkml`` run on a ``.qea`` built in ``tmp_path`` (IT-3).

Each scenario carries its spec-delta scenario in a ``# spec:`` comment. A Given builds a small Enterprise
Architect model with ``QeaBuilder``; the When calls ``cli.main`` as the command line does; the Thens read
the written YAML, the report and the standard error, and one hands the output to ``rp-generate``'s checks.
"""

import re
import shutil
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pytest
import yaml
from pytest_bdd import given, parsers, scenarios, then, when

from rdf_persistence.access.domain.generated.rp_access import PolicyDocument
from rdf_persistence.collaboration.domain.generated.rp_workflow import Workflow
from rdf_persistence_generation.config import read_targets
from rdf_persistence_generation.pipeline import generate
from rdf_persistence_generation.steps.order import BOUNDARY_STEP, LINT_STEP
from rdf_persistence_generation.uml.entrypoints.cli import main
from tests.generator import uml_library
from tests.generator.uml_library_stage2 import write_prefixes
from tests.generator.uml_qea import QeaBuilder

pytestmark = pytest.mark.spec(
    "rp-uml-import", "Aggregates are drawn as compositions", "refused compositions"
)
SPEC_SCENARIOS = {
    "A business identifier": pytest.mark.spec(
        "rp-uml-import", "The toolkit is reused, not redefined", "a business identifier"
    ),
    "A connector's direction": pytest.mark.spec(
        "rp-uml-import",
        "A UML class model converts to toolkit-conformant LinkML",
        "a connector's direction",
    ),
    "A drawn workflow": pytest.mark.spec(
        "rp-uml-import",
        "Workflows drawn as state machines convert to the schema's workflows",
        "a drawn workflow",
    ),
    "An attribute typed as a language string converts": pytest.mark.spec(
        "rp-uml-import",
        "A UML class model converts to toolkit-conformant LinkML",
        "a language string",
    ),
    "A package with a root and a part": pytest.mark.spec(
        "rp-uml-import",
        "A UML class model converts to toolkit-conformant LinkML",
        "a package with a root and a part",
    ),
    "A root that is an activity": pytest.mark.spec(
        "rp-uml-import", "The toolkit is reused, not redefined", "a root that is an activity"
    ),
    "A tagged value becomes an annotation": pytest.mark.spec(
        "rp-uml-import",
        "The toolkit is reused, not redefined",
        "a tagged value becomes an annotation",
    ),
    "A tagged value outside the allowed values": pytest.mark.spec(
        "rp-uml-import",
        "The toolkit is reused, not redefined",
        "a tagged value becomes an annotation",
    ),
    "An abstract class drawn with a stereotype": pytest.mark.spec(
        "rp-uml-import",
        "A UML class model converts to toolkit-conformant LinkML",
        "an abstract class drawn with a stereotype",
    ),
    "An element no rule maps": pytest.mark.spec(
        "rp-uml-import",
        "A UML class model converts to toolkit-conformant LinkML",
        "an element no rule maps",
    ),
    "An element without a note": pytest.mark.spec(
        "rp-uml-import",
        "A UML class model converts to toolkit-conformant LinkML",
        "an element without a note",
    ),
    "An enumeration with no literals": pytest.mark.spec(
        "rp-uml-import",
        "A UML class model converts to toolkit-conformant LinkML",
        "an enumeration with no literals",
    ),
    "An excluded package": pytest.mark.spec(
        "rp-uml-import", "The toolkit is reused, not redefined", "an excluded package"
    ),
    "An undefined role": pytest.mark.spec(
        "rp-uml-import",
        "Workflows drawn as state machines convert to the schema's workflows",
        "an undefined role",
    ),
    "An unknown level": pytest.mark.spec(
        "rp-uml-import",
        "Role definitions drawn in UML convert to the schema's policy",
        "an unknown level",
    ),
    "Multiplicity": pytest.mark.spec(
        "rp-uml-import", "A UML class model converts to toolkit-conformant LinkML", "multiplicity"
    ),
    "Packages that refer to each other": pytest.mark.spec(
        "rp-uml-import",
        "A UML class model converts to toolkit-conformant LinkML",
        "packages that refer to each other",
    ),
    "Stable output": pytest.mark.spec(
        "rp-uml-import", "A UML class model converts to toolkit-conformant LinkML", "stable output"
    ),
    "Three roles": pytest.mark.spec(
        "rp-uml-import",
        "Role definitions drawn in UML convert to the schema's policy",
        "three roles",
    ),
    "A book owns its chapters through a composition": pytest.mark.spec(
        "rp-uml-import", "Aggregates are drawn as compositions", "a part is owned and inlined"
    ),
    "A check writes nothing": pytest.mark.spec(
        "rp-uml-import", "The conventions check", "a check writes nothing"
    ),
    "A class that is not a root": pytest.mark.spec(
        "rp-uml-import", "Roots are derived from the compositions", "what is not a root"
    ),
    "A clean model passes the check": pytest.mark.spec(
        "rp-uml-import", "The conventions check", "a clean model"
    ),
    "A clearing transition on a workflow that is not assignable": pytest.mark.spec(
        "rp-uml-import",
        "A drawn workflow carries its assignee settings",
        "a clearing transition on a workflow that is not assignable",
    ),
    "A collection of collections": pytest.mark.spec(
        "rp-uml-import", "The toolkit is reused, not redefined", "a collection of collections"
    ),
    "A drawn «root» that disagrees with the compositions fails": pytest.mark.spec(
        "rp-uml-import", "Roots are derived from the compositions", "a «root» that disagrees"
    ),
    "A layout change never changes what is stored together": pytest.mark.spec(
        "rp-uml-import",
        "A UML class model converts to toolkit-conformant LinkML",
        "a boundary moved in a layout pass",
    ),
    "A model drawn the old way and with compositions converts the same": pytest.mark.spec(
        "rp-uml-import",
        "Roots are derived from the compositions",
        "«root» and compositions that agree",
    ),
    "A pointer must target a root": pytest.mark.spec(
        "rp-uml-import", "Pointers target roots", "a pointer into another aggregate's part"
    ),
    "A role object and its Realisation": pytest.mark.spec(
        "rp-uml-import",
        "Role definitions drawn in UML convert to the schema's policy",
        "a role object that realises its class",
    ),
    "A shelf count keeps its loaded reports in their own graphs": pytest.mark.spec(
        "rp-uml-import", "A part stored in its own graph", "loaded reports of a shelf count"
    ),
    "A state machine the converter cannot place": pytest.mark.spec(
        "rp-uml-import",
        "A drawn workflow carries its assignee settings",
        "a machine that owns no diagram",
    ),
    "A tenant root": pytest.mark.spec(
        "rp-uml-import", "The toolkit is reused, not redefined", "a tenant root"
    ),
    "A wrong tag is a convention problem": pytest.mark.spec(
        "rp-uml-import",
        "A drawn workflow carries its assignee settings",
        "a value that is not true or false",
    ),
    "An abstract root": pytest.mark.spec(
        "rp-uml-import", "The toolkit is reused, not redefined", "an abstract root"
    ),
    "An aggregates diagram that shows an association": pytest.mark.spec(
        "rp-uml-import", "The conventions check", "an aggregates diagram holding an association"
    ),
    "An association diagram that shows a composition": pytest.mark.spec(
        "rp-uml-import", "The conventions check", "a composition on an association diagram"
    ),
    "An attribute typed as a plain literal is refused": pytest.mark.spec(
        "rp-uml-import",
        "A UML class model converts to toolkit-conformant LinkML",
        "a plain literal",
    ),
    "Each convention fails the check": pytest.mark.spec(
        "rp-uml-import", "The conventions check", "each convention fails the check"
    ),
    "Parts nest three deep": pytest.mark.spec(
        "rp-uml-import", "Aggregates are drawn as compositions", "parts three deep"
    ),
    "Sections hold subsections, and a note sits under two wholes": pytest.mark.spec(
        "rp-uml-import", "Aggregates are drawn as compositions", "recursive and shared part classes"
    ),
    "States drawn as children of the machine": pytest.mark.spec(
        "rp-uml-import",
        "A drawn workflow carries its assignee settings",
        "states moved under the machine",
    ),
    "The direction a composition was drawn in does not matter": pytest.mark.spec(
        "rp-uml-import", "Aggregates are drawn as compositions", "the composition drawn either way"
    ),
    "The machine's and the transition's settings reach the workflow file": pytest.mark.spec(
        "rp-uml-import",
        "A drawn workflow carries its assignee settings",
        "an assignable workflow with a clearing transition",
    ),
    "The reference collection the conventions page prescribes passes the check": pytest.mark.spec(
        "rp-uml-import",
        "The conventions check",
        "the reference collection pattern passes the check",
    ),
    "The report lists every root with its parts": pytest.mark.spec(
        "rp-uml-import", "Roots are derived from the compositions", "the roots are reported"
    ),
    "Two owned roles and a reference to one part class": pytest.mark.spec(
        "rp-uml-import", "Aggregates are drawn as compositions", "two roles to one part class"
    ),
    "One role drawn to two classes": pytest.mark.spec(
        "rp-uml-import",
        "One role of a class ranges over one class",
        "one role drawn to two classes",
    ),
    "One association to an abstract parent": pytest.mark.spec(
        "rp-uml-import",
        "One role of a class ranges over one class",
        "one association to an abstract parent",
    ),
}

scenarios("uml_import.feature", "uml_langstring.feature")

ROOT_NAME = "app"
LIBRARY_MODULE = f"{ROOT_NAME}_library"
PACKAGE = "uml_app"
PYPROJECT = f"""\
[tool.rp-generate]
schema = "{ROOT_NAME}.yaml"
package = "{PACKAGE}.domain.generated"
python = "{PACKAGE}/domain/generated"
migrations = "migrations"
"""
TOOLKIT_NAMESPACE = "https://meaningfy.ws/ns/rdf-persistence#"
COUNTS = {"no": 0, "one": 1}
GOLDEN = Path(__file__).parents[1] / "fixtures" / "uml" / "golden" / "stage1"
NONE = "none"
POLICY_TAG = (
    "rp_policy"  # the root schema's annotations that hold the roles and the workflows (D-8)
)
WORKFLOWS_TAG = "rp_workflows"


@dataclass
class LoanDrawing:
    """What the Givens of a workflow scenario say about the loan diagram, drawn once the Given is whole."""

    machine: bool = False  # a StateMachine owns the diagram
    machine_tags: list[tuple[str, str]] = field(default_factory=list)
    refusal_tags: list[tuple[str, str]] = field(default_factory=list)  # besides its roles
    children: bool = False  # the states are drawn as children of the machine
    stray: str | None = None  # the shape of a second, misdrawn machine


class World:
    """What one scenario has built and seen so far."""

    def __init__(self, folder: Path, capsys: pytest.CaptureFixture[str]) -> None:
        self.folder = folder
        self.builder = QeaBuilder(folder / "model.qea")
        self.model = self.builder.package("MODEL")
        self.library = self.builder.package("library", parent=self.model, note="The library.")
        self.ids: dict[str, int] = {}
        self.qea: Path | None = None
        self.code: int | None = None
        self.workflow: Workflow | None = None
        self.loan = LoanDrawing()
        self.capsys = capsys
        self.stderr: str | None = None
        self.stdout = ""  # what a check printed
        self.earlier: dict[str, bytes] = {}  # the output folder as a Given left it
        self.out = folder / "out"
        self.again = folder / "again"
        self.stereotypes: dict[
            str, str
        ] = {}  # a class name -> its stereotype, set by a later Given
        self.drawn: list[
            Callable[[], None]
        ] = []  # drawings that wait for the whole Given to be said
        self.subject = ""  # the class a scenario asks about
        self.reversed = False  # a composition is drawn from the part to the whole
        self.drawing: dict[str, str] = {}  # what a Given drew, for a Then that draws it again
        self.generated: list = []  # the problems lint and the boundary check found in the output

    def prefixes(self) -> Path:
        """The library's prefixes plus ``rp``, which a drawn toolkit class (``rp:RoleDefinition``) needs."""
        path = write_prefixes(self.folder)
        path.write_text(
            path.read_text(encoding="utf-8") + f"  rp: {TOOLKIT_NAMESPACE}\n", encoding="utf-8"
        )
        return path

    def finished(self) -> Path:
        """The ``.qea``, closed once the whole Given has been drawn."""
        if self.qea is None:
            for draw in self.drawn:
                draw()
            self.qea = self.builder.finish()
        return self.qea

    def check(self, *options: str) -> None:
        """Run ``--check`` (D-7: it writes nothing); read both streams so each Then sees them whole."""
        self.code = main(
            [
                str(self.finished()),
                "--package",
                "MODEL",
                "--prefixes",
                str(self.prefixes()),
                "--check",
                "--root-name",
                ROOT_NAME,
                *options,
            ]
        )
        captured = self.capsys.readouterr()
        self.stdout, self.stderr = captured.out, captured.err

    def convert(self, out: Path, *options: str) -> None:
        self.finished()
        self.code = main(
            [
                str(self.qea),
                "--package",
                "MODEL",
                "--prefixes",
                str(self.prefixes()),
                "--out",
                str(out),
                "--root-name",
                ROOT_NAME,
                *options,
            ]
        )

    def error(self) -> str:
        """The standard error of the run, read once so each Then sees the whole of it."""
        if self.stderr is None:
            self.stderr = self.capsys.readouterr().err
        return self.stderr

    def module(self, name: str = LIBRARY_MODULE) -> dict:
        return yaml.safe_load((self.out / f"{name}.yaml").read_text(encoding="utf-8"))

    def klass(self, name: str, module: str = LIBRARY_MODULE) -> dict:
        return self.module(module)["classes"][name]

    def slots(self) -> dict[str, dict]:
        """Every slot of every module written, by name."""
        found: dict[str, dict] = {}
        for file in sorted(self.out.glob("*.yaml")):
            found.update((yaml.safe_load(file.read_text(encoding="utf-8")) or {}).get("slots", {}))
        return found

    def roots(self) -> set[str]:
        """The classes that mix in ``AggregateRoot``."""
        return {
            name
            for name, each in self.classes().items()
            if "AggregateRoot" in each.get("mixins", [])
        }

    def classes(self) -> dict[str, dict]:
        """Every class of every module written, by name."""
        found: dict[str, dict] = {}
        for file in sorted(self.out.glob("*.yaml")):
            found.update(
                (yaml.safe_load(file.read_text(encoding="utf-8")) or {}).get("classes", {})
            )
        return found

    def report(self) -> list[list[str]]:
        text = (self.out / f"{ROOT_NAME}.uml-report.txt").read_text(encoding="utf-8")
        return [line.split("\t") for line in text.splitlines()]


@pytest.fixture
def world(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> World:
    """The scenario's state; it asks for ``capsys`` here so the capture is on before the When runs."""
    return World(tmp_path, capsys)


def _book(world: World, *, stereotype: str | None = None, note: str | None = "A book.") -> int:
    book = world.builder.cls(world.library, "lib:Book", stereotype=stereotype, note=note)
    world.ids["book"] = book
    return book


def _chapter(world: World) -> int:
    world.ids["chapter"] = world.builder.cls(world.library, "lib:Chapter", note="A chapter.")
    return world.ids["chapter"]


def _chapters(world: World, card: str | None, **options: object) -> int:
    return world.builder.association(
        world.ids["book"],
        world.ids["chapter"],
        "lib:chapters",
        card,
        note="The chapters.",
        **options,
    )


def _named(world: World, name: str, **options: object) -> int:
    """The class ``lib:<name>``, drawn once; the stereotype a Given has set for it applies."""
    key = name.lower()
    if key not in world.ids:
        options.setdefault("stereotype", world.stereotypes.get(name))
        world.ids[key] = world.builder.cls(
            world.library, f"lib:{name}", note=f"A {name}.", **options
        )
    return world.ids[key]


def _associate(world: World, whole: str, part: str, role: str, card: str = "0..*") -> int:
    """A plain association from ``whole`` to ``part`` named ``role``."""
    return world.builder.association(
        _named(world, whole), _named(world, part), f"lib:{role}", card, note=f"The {role}."
    )


def _compose(world: World, whole: str, part: str, role: str, **options: object) -> int:
    """An association with a composition beside it: the part is owned by the whole."""
    _associate(world, whole, part, role)
    return world.builder.aggregation(_named(world, whole), _named(world, part), **options)


def _tree(world: World, *pairs: tuple[str, str, str]) -> None:
    for whole, part, role in pairs:
        _compose(world, whole, part, role)


def _roles_of(names: str) -> list[str]:
    """The quoted names of a step's list: ``"a", "b" and "c"``."""
    return re.findall(r'"([^"]+)"', names)


# --- Given ----------------------------------------------------------------------------------------------


@given("a shelf that holds books with chapters, and a reader that is no one's part")
def _shelf_and_reader(world: World) -> None:
    _tree(world, ("Shelf", "Book", "holds"), ("Book", "Chapter", "hasChapter"))
    _named(world, "Reader")


@given("a library package that draws «root» on the shelf")
def _drawn_shelf_root(world: World) -> None:
    world.stereotypes["Shelf"] = "root"
    _named(world, "Shelf")


@given("the reader is no one's part and not drawn «root»")
def _reader_not_drawn(world: World) -> None:
    _named(world, "Reader")


@given("the chapter, a part of the book, is drawn «root»")
def _chapter_drawn_root(world: World) -> None:
    world.stereotypes.update({"Book": "root", "Chapter": "root"})
    _tree(world, ("Book", "Chapter", "hasChapter"))


@given("the abstract publication is drawn «root»")
def _publication_drawn_root(world: World) -> None:
    _named(world, "Publication", abstract=True, stereotype="root")


@given("the library model drawn with «root» and a boundary, converted before compositions existed")
def _old_library(world: World) -> None:
    world.qea = uml_library.build_library(world.folder)


def _connectors(world: World, kind: str) -> list[tuple[int, int]]:
    with sqlite3.connect(world.qea) as db:
        rows = db.execute(
            "SELECT Start_Object_ID, End_Object_ID FROM t_connector WHERE Connector_Type = ?",
            (kind,),
        )
        return list(rows)


@given("each association its boundary owned is the only one between its two classes")
def _only_association(world: World) -> None:
    associations = _connectors(world, "Association")
    for whole, part in _connectors(world, "Aggregation"):
        between = [each for each in associations if each == (whole, part)]
        assert len(between) == 1, f"one association beside the composition {whole} -> {part}"


@given("the same model with a composition beside each owned association")
def _compositions_beside(world: World) -> None:
    golden = yaml.safe_load((GOLDEN / "library_catalogue.yaml").read_text(encoding="utf-8"))
    owned = [
        name for name, slot in golden["slots"].items() if "owned" in slot.get("annotations", {})
    ]
    assert len(_connectors(world, "Aggregation")) == len(owned), (
        "a composition for each slot the earlier conversion owned"
    )


@given(
    parsers.parse(
        'a shelf count with "own graph" compositions to a count report and a shape report'
    )
)
def _shelf_count_own_graphs(world: World) -> None:
    def draw() -> None:
        for part, role in (("CountReport", "countReport"), ("ShapeReport", "shapeReport")):
            _compose(world, "ShelfCount", part, role, stereotype="own graph")

    world.drawn.append(draw)


@given(parsers.parse('both reports are stereotyped "{stereotype}"'))
def _reports_stereotyped(world: World, stereotype: str) -> None:
    world.stereotypes.update({"CountReport": stereotype, "ShapeReport": stereotype})


@given("the shape report holds its shape results by a plain composition")
def _shape_results(world: World) -> None:
    world.drawn.append(lambda: _compose(world, "ShapeReport", "ShapeResult", "hasResult"))


@given(
    parsers.parse(
        'a shelf count with a plain composition to a count report stereotyped "{stereotype}"'
    )
)
def _plain_to_loaded_graph(world: World, stereotype: str) -> None:
    world.stereotypes["CountReport"] = stereotype
    _compose(world, "ShelfCount", "CountReport", "countReport")


@given("a shelf that holds books")
def _shelf_holds_books(world: World) -> None:
    _tree(world, ("Shelf", "Book", "holds"))


@given(parsers.parse('a reader whose association "{role}" points at {target}'))
def _reader_points(world: World, role: str, target: str) -> None:
    if target == "an access class":
        _access_package(world)
        target = "Clearance"
    _associate(world, "Reader", target.removeprefix("the ").capitalize(), role, "0..1")


@given(
    parsers.re(r'a role object "librarian" (?P<classifier>.+) and a Realisation to (?P<target>.+)')
)
def _role_object_realising(world: World, classifier: str, target: str) -> None:
    _realised_role(world, classifier, target)


BOUNDARY_BOX = (0, 0, 140, 60)  # (left, top, right, bottom): around the book and the chapter
BOOK_BOX = (10, 10, 60, 50)
CHAPTER_BOX = (80, 10, 130, 50)
MOVED_BOXES = {
    "shrunk so the chapter is outside": (0, 0, 70, 60),
    "slid off every class": (1000, 1000, 1140, 1060),
}


@given(
    parsers.parse(
        'the book has associations "{first}" and "{second}" to the section, each with a '
        "composition naming its role"
    )
)
def _two_owned_roles(world: World, first: str, second: str) -> None:
    for role in (first, second):
        _associate(world, "Book", "Section", role)
        world.builder.aggregation(
            world.ids["book"], world.ids["section"], role=f"lib:{role}", note=f"The {role}."
        )


@given(parsers.parse('an association "{role}" from the book to the section with no composition'))
def _reference_to_part(world: World, role: str) -> None:
    _associate(world, "Book", "Section", role, "0..1")


@given("compositions from the book to the section and from the section to the section")
def _sections(world: World) -> None:
    _tree(world, ("Book", "Section", "hasSection"), ("Section", "Section", "hasSubsection"))


@given("the note is a part of the book and of the chapter")
def _shared_note(world: World) -> None:
    _tree(
        world,
        ("Book", "Chapter", "hasChapter"),
        ("Book", "Note", "hasNote"),
        ("Chapter", "Note", "hasNote"),
    )


@given(
    "a library package where the book owns its chapters through an association with a composite end"
)
def _composite_association(world: World) -> None:
    """The old drawing: one association whose end at the book is composite (PD-3)."""
    connector = _associate(world, "Book", "Chapter", "hasChapter")
    world.qea = world.builder.finish()
    with sqlite3.connect(world.qea) as db:
        db.execute(
            "UPDATE t_connector SET SourceIsAggregate = 2 WHERE Connector_ID = ?", (connector,)
        )


def _no_association(world: World) -> None:
    world.builder.aggregation(_named(world, "Book"), _named(world, "Chapter"))


def _two_associations(world: World) -> None:
    _associate(world, "Book", "Chapter", "hasChapter")
    _associate(world, "Book", "Chapter", "firstChapter")
    world.builder.aggregation(world.ids["book"], world.ids["chapter"])


def _a_cycle(world: World) -> None:
    _tree(world, ("Chapter", "Page", "hasPage"), ("Page", "Chapter", "hasChapter"))


def _unreached_page(world: World) -> None:
    _named(world, "Container", abstract=True)
    _tree(world, ("Container", "Page", "hasPage"))


def _outside_part(world: World) -> None:
    elsewhere = world.builder.package("elsewhere", note="Another model.")
    stranger = world.builder.cls(elsewhere, "lib:Stranger", note="A class elsewhere.")
    world.builder.aggregation(_named(world, "Book"), stranger)


def _shared_aggregation(world: World) -> None:
    _associate(world, "Book", "Chapter", "hasChapter")
    world.builder.aggregation(world.ids["book"], world.ids["chapter"], shared=True)


def _a_part(world: World) -> None:
    world.subject = "Chapter"
    _tree(world, ("Book", "Chapter", "hasChapter"))


def _abstract_publication(world: World) -> None:
    world.subject = "Publication"
    _named(world, "Publication", abstract=True)
    _named(world, "Book")


def _authority(world: World) -> None:
    world.subject = "Authority"
    _named(world, "Authority", stereotype="loaded graph")
    _named(world, "Book")


def _toolkit_role_definition(world: World) -> None:
    world.subject = "RoleDefinition"
    world.builder.cls(world.library, "rp:RoleDefinition")
    _named(world, "Book")


def _tenant_root(world: World) -> None:
    world.subject = "Library"
    _named(world, "Library", stereotype="tenant root")
    _named(world, "Book")


def _access_class(world: World) -> None:
    world.subject = "Clearance"
    _access_package(world)
    _named(world, "Book")


def _access_package(world: World) -> int:
    """A class ``Clearance`` in a package tagged ``module_kind=access``; its id."""
    access = world.builder.package("access", parent=world.model, note="Who may do what.")
    world.builder.tag(world.builder.package_element(access), "module_kind", "access")
    clearance = world.builder.cls(access, "lib:Clearance", note="A clearance.")
    world.ids["clearance"] = clearance
    return clearance


DRAWINGS: dict[str, Callable[[World], None]] = {
    "a composition from the book to the chapter and no association": _no_association,
    "two associations beside one composition that names no role": _two_associations,
    "compositions from the chapter to the page and back, no root composing either": _a_cycle,
    "a page whose whole no root reaches": _unreached_page,
    "a composition to a class outside the converted package": _outside_part,
    "a shared aggregation from the book to the chapter": _shared_aggregation,
    "an association whose end at the book is composite": _composite_association,
    "a chapter that is the part of a book": _a_part,
    "an abstract publication with no root below it": _abstract_publication,
    'an authority stereotyped "loaded graph"': _authority,
    "a drawn toolkit role definition": _toolkit_role_definition,
    'the library stereotyped "tenant root"': _tenant_root,
    'a plain class in a package tagged "module_kind=access"': _access_class,
}


@given(parsers.parse("a library package with {drawing}"))
def _drawing(world: World, drawing: str) -> None:
    DRAWINGS[drawing](world)


@given("a converted library package with a boundary around the book and its chapters")
def _boundary_around(world: World) -> None:
    _compose(world, "Book", "Chapter", "hasChapter")
    world.builder.place(1, world.ids["book"], BOOK_BOX)
    world.builder.place(1, world.ids["chapter"], CHAPTER_BOX)
    world.ids["boundary"] = world.builder.boundary(diagram=1, package=world.library, name="Book")
    world.qea = world.builder.finish()
    _resize_boundary(world, BOUNDARY_BOX)
    world.convert(world.out)
    assert world.code == 0, f"the library with its boundary must convert first: {world.error()}"


def _resize_boundary(world: World, box: tuple[int, int, int, int]) -> None:
    left, top, right, bottom = box
    with sqlite3.connect(world.qea) as db:
        db.execute(
            "UPDATE t_diagramobjects SET RectLeft = ?, RectTop = ?, RectRight = ?, RectBottom = ? "
            "WHERE Object_ID = ?",
            (left, top, right, bottom, world.ids["boundary"]),
        )


def _move_boundary(world: World, moved: str) -> None:
    """Change the boundary's row in the finished file: resize it, slide it or delete it."""
    if moved in MOVED_BOXES:
        _resize_boundary(world, MOVED_BOXES[moved])
        return
    with sqlite3.connect(world.qea) as db:
        db.execute("DELETE FROM t_diagramobjects WHERE Object_ID = ?", (world.ids["boundary"],))
        db.execute("DELETE FROM t_object WHERE Object_ID = ?", (world.ids["boundary"],))


@given(
    parsers.parse('a library package where the book has an association "{role}" to its chapters')
)
def _book_with_association(world: World, role: str) -> None:
    _associate(world, "Book", "Chapter", role)


@given("a composition from the book to the chapter beside it")
def _composition_beside(world: World) -> None:
    world.builder.aggregation(world.ids["book"], world.ids["chapter"])


@given("the composition from the book to the chapter is drawn from the chapter to the book")
def _drawn_from_the_part(world: World) -> None:
    _associate(world, "Book", "Chapter", "hasChapter")
    world.reversed = True


@given("its diamond is at the book")
def _diamond_at_the_whole(world: World) -> None:
    world.builder.aggregation(world.ids["book"], world.ids["chapter"], part_to_whole=world.reversed)


@given(
    "compositions from the shelf to the book, from the book to the chapter and from the chapter "
    "to the page"
)
def _three_deep(world: World) -> None:
    _tree(
        world,
        ("Shelf", "Book", "holds"),
        ("Book", "Chapter", "hasChapter"),
        ("Chapter", "Page", "hasPage"),
    )


@given("a library package where the book owns its chapters through a composition")
def _root_with_part(world: World) -> None:
    book, chapter = _book(world), _chapter(world)
    world.builder.attribute(book, "dct:title", "xsd:string", "1", "1", note="The title.")
    _chapters(world, "2..5")
    world.builder.aggregation(book, chapter)  # the composition that owns the chapters (PD-1)
    resource = world.builder.cls(world.library, "lib:Resource", note="A resource.")
    world.builder.generalisation(book, resource)
    genre = world.builder.cls(
        world.library, "lib:Genre", object_type="Enumeration", note="The genres."
    )
    world.builder.attribute(genre, "lib:novel", note="A novel.")
    world.builder.dependency(book, genre, "lib:genre", note="Its genre.")


@given("an abstract class whose concrete subclasses are all roots, and a slot ranging over it")
def _abstract_root(world: World) -> None:
    builder = world.builder
    item = builder.cls(world.library, "lib:Item", abstract=True, note="An item.")
    for name in ("Book", "Magazine"):
        subclass = builder.cls(world.library, f"lib:{name}", stereotype="root", note=f"A {name}.")
        builder.generalisation(subclass, item)
    shelf = builder.cls(world.library, "lib:Shelf", stereotype="root", note="A shelf.")
    builder.association(shelf, item, "lib:items", "0..*", note="The items on it.")


@given("two packages whose classes refer to each other")
def _cycle(world: World) -> None:
    builder = world.builder
    books = builder.package("books", parent=world.model, note="The books.")
    shelves = builder.package("shelves", parent=world.model, note="The shelves.")
    book = builder.cls(books, "lib:Book", stereotype="root", note="A book on a shelf.")
    shelf = builder.cls(shelves, "lib:Shelf", stereotype="root", note="A shelf with a book.")
    builder.association(book, shelf, "lib:shelf", "0..1", note="Its shelf.")
    builder.association(shelf, book, "lib:featured", "0..1", note="The featured book.")


@given("a book class with no note")
def _book_without_note(world: World) -> None:
    _book(world, note=None)


@given(parsers.parse('a book with an association to chapters whose multiplicity is "{card}"'))
def _multiplicity(world: World, card: str) -> None:
    _book(world)
    _chapter(world)
    _chapters(world, None if card == NONE else card)


@given("a book that depends on an enumeration with no literals")
def _empty_enumeration(world: World) -> None:
    book = _book(world)
    language = world.builder.cls(
        world.library, "lib:Language", object_type="Enumeration", note="The languages."
    )
    world.builder.dependency(book, language, "lib:language", note="Its language.")


@given(parsers.parse('a model whose class has an attribute "{name}" typed {declared}'))
def _langstring_attribute(world: World, name: str, declared: str) -> None:
    book = _book(world)
    world.builder.attribute(book, f"lib:{name}", declared, "0", "1", note="Its title.")


@given(
    parsers.parse(
        'a book associated to chapters in the direction "{direction}" with a source role "{role}"'
    )
)
def _direction(world: World, direction: str, role: str) -> None:
    _book(world)
    _chapter(world)
    connector = _chapters(world, "0..*", direction=direction)
    world.qea = world.builder.finish()
    if role != NONE:
        with sqlite3.connect(world.qea) as db:
            db.execute(
                "UPDATE t_connector SET SourceRole = ? WHERE Connector_ID = ?",
                (f"lib:{role}", connector),
            )


@given(parsers.parse('a class "{name}" stereotyped "{stereotype}"'))
def _stereotyped(world: World, name: str, stereotype: str) -> None:
    world.builder.cls(world.library, f"lib:{name}", stereotype=stereotype, note=f"The {name}.")


@given("a book and a chapter joined by an association class")
def _association_class(world: World) -> None:
    _book(world)
    _chapter(world)
    _chapters(world, "0..*", sub_type="Class")


@given(
    parsers.parse(
        'a loan that is a root tagged "{mixins}" and "{path}" with a started time of 1..1'
    )
)
def _loan(world: World, mixins: str, path: str) -> None:
    loan = world.builder.cls(world.library, "lib:Loan", stereotype="root", note="A book lent.")
    for written in (mixins, path):
        name, value = written.split("=", 1)
        world.builder.tag(loan, name, value)
    world.builder.attribute(
        loan, "prov:startedAtTime", "xsd:dateTime", "1", "1", note="When it started."
    )


@given(parsers.parse('a book root tagged "{written}"'))
def _tagged_book(world: World, written: str) -> None:
    name, value = written.split("=", 1)
    world.builder.tag(_book(world, stereotype="root"), name, value)


@given(
    parsers.parse(
        'a book root with the attribute "{name}" of type "{declared}" and multiplicity 1..1'
    )
)
def _identified_book(world: World, name: str, declared: str) -> None:
    world.builder.attribute(
        _book(world, stereotype="root"), name, declared, "1", "1", note="Its catalogue number."
    )


@given('a book associated to a loan in the package "circulation"')
def _excluded_loan(world: World) -> None:
    book = _book(world)
    circulation = world.builder.package("circulation", parent=world.model, note="The loans.")
    loan = world.builder.cls(circulation, "lib:Loan", note="A loan.")
    world.builder.association(book, loan, "lib:loan", "0..1", note="Its loan.")


def _role_object(world: World, name: str, role: str, level: str, actions: str) -> int:
    """An Object classified by the drawn ``rp:RoleDefinition``, its run state holding role, level and actions."""
    if "role_definition" not in world.ids:
        _book(world)  # the package also draws a domain class, as a real model does
        world.ids["role_definition"] = world.builder.cls(world.library, "rp:RoleDefinition")
    return world.builder.object_(
        world.library,
        name,
        world.ids["role_definition"],
        run_state=_run_state(role, level, actions),
    )


def _run_state(role: str, level: str, actions: str) -> str:
    return "".join(
        f"@VAR;Variable={variable};Value={value};Op==;@ENDVAR;"
        for variable, value in (("role", role), ("level", level), ("actions", actions))
    )


def _realised_role(world: World, classifier: str, target: str, realise: bool = True) -> None:
    """The object ``librarian``, classified or not, with a Realisation to the role definition or the book."""
    world.drawing = {"classifier": classifier, "target": target}
    if "role_definition" not in world.ids:
        _book(world)
        world.ids["role_definition"] = world.builder.cls(world.library, "rp:RoleDefinition")
    classifier_id = world.ids["role_definition"] if classifier.startswith("classified") else None
    librarian = world.builder.object_(
        world.library,
        "librarian",
        classifier_id,
        run_state=_run_state("librarian", "tenant", "read"),
    )
    if realise:
        realised = world.ids["role_definition"] if target == "RoleDefinition" else world.ids["book"]
        world.builder.realisation(librarian, realised)


@given("three role definition objects with valid run-state values")
def _three_roles(world: World) -> None:
    _role_object(world, "librarian", "librarian", "tenant", "read,modify,delete,administer")
    _role_object(world, "member", "member", "tenant", "read,annotate")
    _role_object(world, "reader", "reader", "tenant", "read")


@given(parsers.parse('a role definition object "{name}" with the level "{level}"'))
def _role_with_level(world: World, name: str, level: str) -> None:
    _role_object(world, name, name, level, "read")


LOAN_TRANSITIONS = [
    # (from, to, tags): the five tagged transitions of the spec's scenario, besides the untagged initial flow
    ("requested", "approved", {"roles": "librarian"}),
    ("requested", "refused", {"roles": "librarian", "comment_required": "true"}),
    ("approved", "returned", {"roles": "librarian,reader"}),
    ("refused", "requested", {"roles": "reader"}),
    ("refused", "returned", {"roles": "librarian"}),
]


def _draw_loan(
    world: World, chart: str, transitions: list[tuple[str, str, dict[str, str]]]
) -> None:
    """Draw the Statechart ``chart``: an Initial node into ``requested``, the four states, the transitions."""
    _role_object(world, "librarian", "librarian", "tenant", "read,modify")
    _role_object(world, "reader", "reader", "tenant", "read")
    builder = world.builder
    nodes = {"initial": builder.state(world.library, "initial", ntype=3)}
    for name in ("requested", "approved", "refused", "returned"):
        nodes[name] = builder.state(world.library, name)
    builder.state_flow(nodes["initial"], nodes["requested"])
    for source, target, tags in transitions:
        builder.state_flow(nodes[source], nodes[target], tags)
    builder.statechart(chart, world.library, nodes.values())


@given(
    parsers.parse(
        'a Statechart diagram "{chart}" with an Initial node, four states and five tagged '
        'transitions, and a class tagged "{written}"'
    )
)
def _loan_workflow(world: World, chart: str, written: str) -> None:
    _draw_loan(world, chart, LOAN_TRANSITIONS)
    name, value = written.split("=", 1)
    world.builder.tag(world.ids["book"], name, value)


@given(
    parsers.parse(
        'a Statechart diagram "{chart}" whose transition from "{source}" to "{target}" is tagged '
        '"{written}", and no role definition "{role}"'
    )
)
def _loan_with_undefined_role(
    world: World, chart: str, source: str, target: str, written: str, role: str
) -> None:
    name, value = written.split("=", 1)
    assert value == role, "the scenario tags the transition with the role it leaves undefined"
    others = [each for each in LOAN_TRANSITIONS if (each[0], each[1]) != (source, target)]
    _draw_loan(world, chart, [(source, target, {name: value}), *others])


STRAY_MACHINE = "Stray"
SHAPES = (
    "owns no Statechart diagram",
    "owns two Statechart diagrams",
    "sits inside another element",
)


def _draw_assignee_loan(world: World) -> None:
    """The loan diagram as the scenario's Givens left ``world.loan``: its machine, its tags, its states."""
    loan, builder = world.loan, world.builder
    _role_object(world, "librarian", "librarian", "tenant", "read,modify")
    _role_object(world, "reader", "reader", "tenant", "read")
    owner = 0
    if loan.machine or loan.stray in SHAPES[1:]:
        owner = builder.state_machine(STRAY_MACHINE if loan.stray else "Loan", world.library)
    parent = owner if loan.children else 0
    nodes = {"initial": builder.state(world.library, "initial", ntype=3, parent=parent)}
    for name in ("requested", "approved", "refused"):
        nodes[name] = builder.state(world.library, name, parent=parent)
    if loan.stray == SHAPES[2]:
        owner = builder.state_machine(STRAY_MACHINE, world.library, parent=nodes["requested"])
    builder.state_flow(nodes["initial"], nodes["requested"])
    builder.state_flow(nodes["requested"], nodes["approved"], {"roles": "librarian"})
    refusal = builder.state_flow(nodes["requested"], nodes["refused"], {"roles": "librarian"})
    for name, value in loan.refusal_tags:
        builder.connector_tag(refusal, name, value)
    for name, value in loan.machine_tags:
        builder.tag(owner, name, value)
    builder.statechart("lib:loan", world.library, nodes.values(), parent=owner)
    if loan.stray == SHAPES[0]:
        builder.state_machine(STRAY_MACHINE, world.library)
    if loan.stray == SHAPES[1]:
        builder.statechart("lib:copy", world.library, nodes.values(), parent=owner)


@given("the loan workflow drawn as a Statechart diagram with the roles librarian and reader")
def _loan_drawn(world: World) -> None:
    world.drawn.append(lambda: _draw_assignee_loan(world))


@given(
    parsers.re(
        r"the (?P<element>diagram's state machine|diagram state machine|refusal transition) "
        r'tagged (?P<name>[a-z ]+?)(?: "(?P<value>[^"]*)"| (?P<twice>twice))$'
    )
)
def _tagged(world: World, element: str, name: str, value: str | None, twice: str | None) -> None:
    """A tag on the machine or on the refusal transition; an empty value is no tag, ``twice`` gives it twice."""
    tags = [(name.replace(" ", "_"), value)] if value else []
    if twice:
        tags = [(name.replace(" ", "_"), "true")] * 2
    if element.startswith("diagram"):
        world.loan.machine = True
        world.loan.machine_tags += tags
    else:
        world.loan.refusal_tags += tags


@given("the diagram owned by no state machine")
def _owned_by_none(world: World) -> None:
    world.loan.machine = False


@given("the diagram's states drawn as children of the state machine")
def _states_under_machine(world: World) -> None:
    world.loan.children = True


@given(parsers.parse("a state machine in the converted packages that {shape}"))
def _stray_machine(world: World, shape: str) -> None:
    assert shape in SHAPES, f"a shape the scenario knows: {shape}"
    world.loan.stray = shape


@given(parsers.parse('a shelf root tagged "{written}" whose only part role points at the shelf'))
def _shelf_of_shelves(world: World, written: str) -> None:
    name, value = written.split("=", 1)
    shelf = world.builder.cls(world.library, "lib:Shelf", stereotype="root", note="A shelf.")
    world.builder.tag(shelf, name, value)
    world.builder.association(shelf, shelf, "dct:hasPart", "0..*", note="The shelves it holds.")


# --- Given: the conventions check -----------------------------------------------------------------------


def _clean(world: World) -> None:
    """A library with a note on every class and association, a multiplicity on every role: no finding."""
    _tree(world, ("Shelf", "Book", "holds"), ("Book", "Chapter", "hasChapter"))


@given("a library model with no problem and no convention line")
def _clean_model(world: World) -> None:
    _clean(world)


@given("a library model with one problem")
def _model_with_a_problem(world: World) -> None:
    world.stereotypes.update({"Shelf": "root", "Book": "root"})
    _clean(world)  # the book is a part of the shelf, and drawn «root»


@given("an output folder holding an earlier conversion")
def _earlier_conversion(world: World) -> None:
    world.out.mkdir()
    (world.out / f"{ROOT_NAME}_library.yaml").write_text("earlier: conversion\n", encoding="utf-8")
    (world.out / f"{ROOT_NAME}.uml-report.txt").write_text("kept\n", encoding="utf-8")
    world.earlier = _files(world.out)


def _files(folder: Path) -> dict[str, bytes]:
    return {file.name: file.read_bytes() for file in sorted(folder.iterdir())}


def _no_prefix(world: World) -> None:
    world.subject = "Stray"
    _clean(world)
    world.builder.cls(world.library, "Stray", note="A stray.")


def _no_multiplicity(world: World) -> None:
    world.subject = "reads"
    _clean(world)
    world.builder.association(
        _named(world, "Shelf"), _named(world, "Reader"), "lib:reads", None, note="Reads."
    )


def _no_note(world: World) -> None:
    world.subject = "Stray"
    _clean(world)
    world.builder.cls(world.library, "lib:Stray")


def _part_drawn_root(world: World) -> None:
    world.subject = "Chapter"
    world.stereotypes.update({"Shelf": "root", "Chapter": "root"})
    _clean(world)


def _unused_enumeration(world: World) -> None:
    world.subject = "Genre"
    _clean(world)
    genre = world.builder.cls(world.library, "lib:Genre", object_type="Enumeration", note="Genres.")
    world.builder.attribute(genre, "lib:fiction", "", note="Made up.")


def _two_packages_one_module(world: World) -> None:
    world.subject = "rare_books"
    _clean(world)
    for package, name in (("rare-books", "Folio"), ("rare_books", "Quarto")):
        home = world.builder.package(package, parent=world.library, note="Rare books.")
        world.builder.cls(home, f"lib:{name}", note=f"A {name}.")


def _role_owned_and_pointing(world: World) -> None:
    world.subject = "holds"
    _clean(world)
    _associate(world, "Reader", "Shelf", "holds", "0..1")


def _pointer_into_a_part(world: World) -> None:
    world.subject = "Reader.borrows"
    _clean(world)
    _associate(world, "Reader", "Book", "borrows", "0..1")


def _drawn_toolkit_parent(world: World) -> None:
    world.subject = "Book"
    _clean(world)
    parent = world.builder.cls(world.library, "rp:Described")
    world.builder.generalisation(world.ids["book"], parent)


def _required_tenant_pointer(world: World) -> None:
    world.subject = "Library.tenancy"
    world.stereotypes["Library"] = "tenant root"
    _clean(world)
    _associate(world, "Library", "Shelf", "tenancy", "1")


def _boundary_for_a_part(world: World) -> None:
    world.subject = "Aggregate: Chapter"
    _clean(world)
    diagram = world.builder.diagram("library", world.library, "Logical", [])
    world.builder.boundary(diagram, package=world.library, name=world.subject)


BREACHES: dict[str, Callable[[World], None]] = {
    "a class without a prefix": _no_prefix,
    "an association with no multiplicity": _no_multiplicity,
    "a class without a note": _no_note,
    "a part drawn «root»": _part_drawn_root,
    "an enumeration no dependency uses": _unused_enumeration,
    "two packages that give one module name": _two_packages_one_module,
    "a role owned by the book and used as a pointer by the reader": _role_owned_and_pointing,
    "a pointer into another aggregate's part": _pointer_into_a_part,
    "a generalisation to a drawn toolkit class": _drawn_toolkit_parent,
    "a required pointer from the tenant root to a root": _required_tenant_pointer,
    "a boundary named for a class that is no root": _boundary_for_a_part,
}


@given(parsers.parse("a clean library model seeded with {breach}"))
def _seeded(world: World, breach: str) -> None:
    BREACHES[breach](world)


@given("a clean library model with an abstract collection whose part role stays the toolkit's")
def _abstract_collection(world: World) -> None:
    collection = _named(world, "Collection", abstract=True)
    resource = _named(world, "Resource", abstract=True)
    world.builder.association(collection, resource, "dct:hasPart", "0..*", note="The parts.")
    world.builder.tag(collection, "rp_mixins", "ReferenceCollection")


@given("a shelf that narrows it to books")
def _shelf_narrows(world: World) -> None:
    shelf, book = _named(world, "Shelf"), _named(world, "Book")
    world.builder.generalisation(shelf, world.ids["collection"])
    world.builder.generalisation(book, world.ids["resource"])
    world.builder.association(shelf, book, "dct:hasPart", "0..*", note="Its books.")


def _on_a_diagram(world: World, name: str, package: int, *classes: str) -> None:
    world.builder.diagram(name, package, "Logical", [world.ids[each.lower()] for each in classes])


@given(parsers.parse('a diagram "{name}" that shows the association "{role}"'))
def _diagram_shows_association(world: World, name: str, role: str) -> None:
    home = world.builder.package(
        name.removesuffix(" · aggregates"), parent=world.model, note="Home."
    )
    _compose(world, "Book", "Chapter", role)
    _on_a_diagram(world, name, home, "Book", "Chapter")
    world.drawing = {"diagram": name, "role": role}


@given(
    parsers.parse(
        'the class "{whole}" draws the role "{role}" once to "{first}" and once to "{second}"'
    )
)
def _role_to_two_classes(world: World, whole: str, role: str, first: str, second: str) -> None:
    for target in (first, second):
        _associate(world, whole, target, role, "0..*")


@given(
    parsers.parse(
        'the class "{whole}" draws the role "{role}" once to an abstract "{parent}", the parent of '
        '"{first}" and "{second}"'
    )
)
def _role_to_abstract_parent(
    world: World, whole: str, role: str, parent: str, first: str, second: str
) -> None:
    _named(world, parent, abstract=True)
    for child in (first, second):
        world.builder.generalisation(_named(world, child), world.ids[parent.lower()])
    _associate(world, whole, parent, role, "0..*")


@given(parsers.parse('a diagram "{name}" that shows the composition from the book to the chapter'))
def _diagram_shows_composition(world: World, name: str) -> None:
    _compose(world, "Book", "Chapter", "hasChapter")
    _on_a_diagram(world, name, world.library, "Book", "Chapter")


# --- When -----------------------------------------------------------------------------------------------


@when("the model is converted")
@when("the package is converted")
def _converted(world: World) -> None:
    world.convert(world.out)


@when("it is converted")
def _library_converted(world: World) -> None:
    world.code = main(
        [
            str(world.qea),
            "--package",
            uml_library.PACKAGE,
            "--prefixes",
            str(uml_library.write_prefixes(world.folder)),
            "--out",
            str(world.out),
            "--root-name",
            uml_library.ROOT_NAME,
        ]
    )


@when(parsers.parse("the boundary is {moved} and the package is converted again"))
def _boundary_moved(world: World, moved: str) -> None:
    _move_boundary(world, moved)
    world.convert(world.again)


@when("the model is converted and generated")
def _converted_and_generated(world: World) -> None:
    world.convert(world.out)
    assert world.code == 0, f"the model must convert before it is generated: {world.error()}"
    world.generated = _generated(world)


@when("the model is converted again")
def _converted_again(world: World) -> None:
    world.convert(world.again)


@when(parsers.parse('the model is converted leaving out the package "{package}"'))
def _converted_without(world: World, package: str) -> None:
    world.convert(world.out, "--exclude-package", package)


@when("the model is checked")
def _checked(world: World) -> None:
    """With an output folder when a Given made one: the check must leave it as it is."""
    world.check(*(["--out", str(world.out)] if world.earlier else []))


@when("the model is checked and then converted")
def _checked_then_converted(world: World) -> None:
    """The check's exit code is kept apart: the conversion that follows sets its own."""
    world.check()
    world.drawing["check_code"] = str(world.code)
    world.convert(world.out)


@when("the model is checked without an output folder")
def _checked_without_out(world: World) -> None:
    world.check()


# --- Then: the outcome ------------------------------------------------------------------------------------


@then("the conversion succeeds")
def _succeeds(world: World) -> None:
    assert world.code == 0, "the command must exit 0"


@then("the conversion fails")
def _fails(world: World) -> None:
    assert world.code == 1, "the command must exit 1, the model having problems"


@then(parsers.parse('the error names "{text}"'))
def _error_names(world: World, text: str) -> None:
    error = world.error()
    assert text in error, f"the problems must say {text}: {error}"


@then(parsers.parse('"{name}" ranges over the toolkit\'s language string'))
def _ranges_over_lang_string(world: World, name: str) -> None:
    assert world.slots()[name]["range"] == "lang_string", f"the slot {name} ranges over lang_string"


@then("the generation accepts it")
def _generation_accepts(world: World) -> None:
    assert world.generated == [], (
        f"the generator must accept the converted model: {world.generated}"
    )


@then(parsers.parse('the conversion fails naming "{name}" and the toolkit\'s language string'))
def _fails_naming_lang_string(world: World, name: str) -> None:
    assert world.code == 1, "the command must exit 1, the model having a problem"
    error = world.error()
    assert name in error, f"the problem names {name}: {error}"
    assert "lang_string" in error, f"the problem names the toolkit's lang_string: {error}"


@then("nothing is written")
def _nothing_written(world: World) -> None:
    assert not world.out.exists() or not list(world.out.iterdir()), "no file may be written"


@then("the second output is byte-identical to the first")
def _identical(world: World) -> None:
    first = {file.name: file.read_bytes() for file in sorted(world.out.iterdir())}
    second = {file.name: file.read_bytes() for file in sorted(world.again.iterdir())}
    assert second == first, "a second conversion of an unchanged model must write the same bytes"


# --- Then: the classes and slots -----------------------------------------------------------------------


@then("the book is an aggregate root")
def _root(world: World) -> None:
    assert "AggregateRoot" in world.klass("Book")["mixins"], "the book has the aggregate-root mixin"


@then(parsers.parse('the book\'s path is "{path}"'))
def _book_path(world: World, path: str) -> None:
    assert world.klass("Book")["annotations"]["rp_path"]["value"] == path, "the book has its path"


@then('the book specialises the class "Resource"')
def _specialises(world: World) -> None:
    assert world.klass("Book")["is_a"] == "Resource", "the generalisation is the book's is_a"


@then("the book's chapters slot is owned")
def _owned(world: World) -> None:
    slot = world.module()["slots"]["chapters"]
    assert slot["annotations"]["owned"]["value"] == "true", "the chapters are owned"


@then("the book's chapters slot is multivalued")
def _multivalued(world: World) -> None:
    assert world.module()["slots"]["chapters"]["multivalued"] is True, "there are many chapters"


@then(parsers.parse('the slot "{name}" has the IRI "{iri}"'))
def _slot_iri(world: World, name: str, iri: str) -> None:
    assert world.module()["slots"][name]["slot_uri"] == iri, f"the IRI of the slot {name}"


@then(parsers.parse('the book\'s slot "{name}" ranges over the enumeration "{enum}"'))
def _slot_enum(world: World, name: str, enum: str) -> None:
    assert world.module()["slots"][name]["range"] == enum, f"the slot {name} ranges over {enum}"


@then("the generator's lint and boundary checks accept the output")
def _accepted(world: World) -> None:
    problems = _generated(world)

    assert problems == [], "lint and the boundary check must accept the converted model"


def _generated(world: World) -> list:
    """Hand the converted output to ``rp-generate``'s lint and boundary steps; the problems they found."""
    project = world.folder / "project"
    shutil.copytree(world.out, project)
    (project / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    (project / PACKAGE / "domain").mkdir(parents=True)
    (project / PACKAGE / "__init__.py").write_text("", encoding="utf-8")
    (project / PACKAGE / "domain" / "__init__.py").write_text("", encoding="utf-8")

    return generate(
        read_targets(project / "pyproject.toml"), project, (LINT_STEP, BOUNDARY_STEP), check=True
    )


@then(
    parsers.parse(
        'the packages are written as the modules "{first}" and "{second}" that import each other'
    )
)
def _two_modules(world: World, first: str, second: str) -> None:
    written = sorted(file.name for file in world.out.glob(f"{ROOT_NAME}_*.yaml"))
    assert written == [f"{first}.yaml", f"{second}.yaml"], "each package is its own module"
    assert second in world.module(first)["imports"], f"{first} imports {second}"
    assert first in world.module(second)["imports"], f"{second} imports {first}"


@then("the report has no line about a cycle")
def _no_cycle_line(world: World) -> None:
    lines = [line for line in world.report() if "cycle" in line[0]]
    assert lines == [], f"a cycle between modules is not reported: {lines}"


@then("the book has no description")
def _no_description(world: World) -> None:
    assert "description" not in world.klass("Book"), "no placeholder description is written"


@then(parsers.parse('the chapters slot is required "{required}"'))
def _required(world: World, required: str) -> None:
    slot = world.module()["slots"]["chapters"]
    assert bool(slot.get("required")) is (required == "yes"), (
        "required follows a lower bound of one"
    )


@then(parsers.parse('the chapters slot is multivalued "{many}"'))
def _many(world: World, many: str) -> None:
    slot = world.module()["slots"]["chapters"]
    assert bool(slot.get("multivalued")) is (many == "yes"), (
        "multivalued follows an upper bound > 1"
    )


@then(parsers.parse('its minimum cardinality is "{minimum}"'))
def _minimum_cardinality(world: World, minimum: str) -> None:
    found = world.module()["slots"]["chapters"].get("minimum_cardinality")
    assert (None if minimum == NONE else int(minimum)) == found, "the minimum cardinality"


@then(parsers.parse('its maximum cardinality is "{maximum}"'))
def _maximum_cardinality(world: World, maximum: str) -> None:
    found = world.module()["slots"]["chapters"].get("maximum_cardinality")
    assert (None if maximum == NONE else int(maximum)) == found, "the maximum cardinality"


@then(parsers.parse('the slot to the enumeration ranges over "{range_}"'))
def _slot_range(world: World, range_: str) -> None:
    assert world.module()["slots"]["language"]["range"] == range_, "the slot ranges over a URI"


@then(parsers.parse('the class "{name}" is abstract'))
def _abstract(world: World, name: str) -> None:
    assert world.klass(name)["abstract"] is True, f"{name} is abstract"


@then("the loan is an activity")
def _activity(world: World) -> None:
    assert world.klass("Loan")["is_a"] == "Activity", "the loan is an Activity"


@then(parsers.parse('the loan is an aggregate root with the mixins "{first}" and "{second}"'))
def _activity_root(world: World, first: str, second: str) -> None:
    assert world.klass("Loan")["mixins"] == ["AggregateRoot", first, second], "the loan's mixins"


@then(parsers.parse('the loan\'s path is "{path}"'))
def _loan_path(world: World, path: str) -> None:
    assert world.klass("Loan")["annotations"]["rp_path"]["value"] == path, "the loan's path"


@then("the loan defines no slot of its own")
def _loan_defines_no_slot(world: World) -> None:
    assert not world.module().get("slots"), "no new slot is defined"


@then("the loan narrows no slot")
def _loan_narrows_no_slot(world: World) -> None:
    assert "slot_usage" not in world.klass("Loan"), "no toolkit slot is narrowed"


@then("the loan lists no slot")
def _loan_lists_no_slot(world: World) -> None:
    assert not world.klass("Loan").get("slots"), "the loan lists no slot"


@then(
    parsers.parse(
        'the class "{name}" carries the annotation "{annotation}" with the value "{value}"'
    )
)
def _annotated(world: World, name: str, annotation: str, value: str) -> None:
    found = world.klass(name)["annotations"][annotation]["value"]
    assert found == value, f"the annotation {annotation} of {name}"


@then(parsers.parse('the class "{name}" has no annotation "{annotation}"'))
def _not_annotated(world: World, name: str, annotation: str) -> None:
    assert annotation not in world.klass(name).get("annotations", {}), (
        f"{name} carries no {annotation}"
    )


@then(parsers.parse('the class "{name}" mixes in "{mixin}"'))
def _mixes_in(world: World, name: str, mixin: str) -> None:
    assert mixin in world.klass(name).get("mixins", []), f"{name} lists the mixin {mixin}"


@then(parsers.parse('the class "{name}" does not mix in "{mixin}"'))
def _does_not_mix_in(world: World, name: str, mixin: str) -> None:
    assert mixin not in world.klass(name).get("mixins", []), f"{name} lists no mixin {mixin}"


@then(parsers.parse('the slot "{name}" is a string'))
def _slot_is_a_string(world: World, name: str) -> None:
    assert world.module()["slots"][name]["range"] == "string", f"the slot {name} is a string"


@then(parsers.parse('the slot "{name}" is required'))
def _slot_is_required(world: World, name: str) -> None:
    assert world.module()["slots"][name]["required"] is True, f"the slot {name} is required"


@then(parsers.parse('the book has the slot "{name}"'))
def _book_has(world: World, name: str) -> None:
    assert name in world.klass("Book")["slots"], f"the book lists the slot {name}"


@then(parsers.parse('the library defines no slot "{name}"'))
def _no_slot(world: World, name: str) -> None:
    assert name not in world.module().get("slots", {}), f"no slot {name} is defined"


@then(parsers.parse('the book has no slot "{name}"'))
def _book_lacks(world: World, name: str) -> None:
    assert name not in world.klass("Book").get("slots", []), f"the book has no slot {name}"


# --- Then: compositions, roots and what a refused drawing says ---------------------------------------------

NAMED = {
    # what each "the run fails naming ..." of the features expects the problems to say
    "the book, the chapter and the missing association": [
        "Book -> Chapter",
        "needs an association",
    ],
    "both roles": ["lib:hasChapter", "lib:firstChapter"],
    "the cycle": ["cycle"],
    "the page": ["Page", "no root reaches it"],
    "the composition and the subtree": ["Book -> Stranger", "converted subtree"],
    "the connector and the composition to draw": ["shared aggregation", "composition"],
    "the slot and the two-connector form": ["Book.has_chapter", "Aggregation"],
    "the slot": ["Book.has_chapter"],
    "the reader as a root not drawn «root»": ["Reader", "not drawn «root»"],
    "the chapter and the book": ["Chapter", "Book"],
    "the publication": ["Publication", "abstract"],
    'the composition and "own graph"': ["ShelfCount -> CountReport", "own graph"],
    "the reader's slot, the book and the shelf": ["Reader.borrows", "Book", "Shelf"],
    "the object, RoleDefinition and Book": ["librarian", "RoleDefinition", "Book"],
    "the state machine": ["Stray"],
}


@then(parsers.parse("the run fails naming {named}"))
def _fails_naming(world: World, named: str) -> None:
    assert world.code == 1, "the command must exit 1, the model having problems"
    error = world.error()
    for text in NAMED[named]:
        assert text in error, f"the problems must say {text}: {error}"


@then("the message says to draw a composition beside a plain association")
def _says_what_to_draw(world: World) -> None:
    assert "beside a plain association" in world.error(), "the message names the form to draw"


@then("the conversion writes")
def _writes(world: World) -> None:
    assert world.code == 0, f"the command must exit 0: {world.error()}"
    assert list(world.out.glob("*.yaml")), "the schemas are written"


@then(parsers.parse('the slot "{name}" is owned and inlined as a list'))
def _owned_as_list(world: World, name: str) -> None:
    slot = world.slots()[name]
    assert slot["annotations"]["owned"]["value"] == "true", f"the slot {name} is owned"
    assert slot["inlined_as_list"] is True, f"the slot {name} is inlined as a list"


@then(parsers.re(r"the slots (?P<names>\"[^\"]+\"(?:, \"[^\"]+\")* and \"[^\"]+\") are owned"))
def _slots_owned(world: World, names: str) -> None:
    for name in _roles_of(names):
        owned = world.slots()[name].get("annotations", {}).get("owned", {}).get("value")
        assert owned == "true", f"the slot {name} is owned"


@then(parsers.parse('the slot "{name}" is a reference'))
def _slot_reference(world: World, name: str) -> None:
    slot = world.slots()[name]
    assert "owned" not in slot.get("annotations", {}), f"the slot {name} is not owned"
    assert not slot.get("inlined"), f"the slot {name} is not inlined"
    assert not slot.get("inlined_as_list"), f"the slot {name} is not inlined as a list"


@then("the book is an aggregate root and the chapter is its part")
def _book_root_chapter_part(world: World) -> None:
    assert world.roots() == {"Book"}, "the book alone is a root; the chapter is its part"


@then(parsers.parse("the {name} is the only root of the four"))
@then(parsers.parse("the {name} is the only root among them"))
def _only_root(world: World, name: str) -> None:
    assert world.roots() == {name.capitalize()}, f"the {name} alone is a root"


@then("that class is not an aggregate root")
def _not_a_root(world: World) -> None:
    assert world.code == 0, f"the package must convert: {world.error()}"
    found = world.classes().get(world.subject)
    assert found is None or "AggregateRoot" not in found.get("mixins", []), (
        f"{world.subject} is no aggregate root"
    )


def _schemas(folder: Path) -> dict[str, bytes]:
    return {file.name: file.read_bytes() for file in sorted(folder.glob("*.yaml"))}


@then("the schemas are byte-identical to the first conversion")
def _same_schemas(world: World) -> None:
    assert world.code == 0, f"the second conversion must succeed: {world.error()}"
    assert _schemas(world.again) == _schemas(world.out), "a layout pass changes no schema"


@then("the output is the same as when it is drawn from the book to the chapter")
def _same_either_way(world: World) -> None:
    assert world.code == 0, f"the reversed drawing must convert: {world.error()}"
    folder = world.folder / "forward"
    folder.mkdir()
    forward = World(folder, world.capsys)
    _compose(forward, "Book", "Chapter", "hasChapter")
    forward.convert(forward.out)
    assert forward.code == 0, "the forward drawing must convert"
    assert _schemas(forward.out) == _schemas(world.out), "the direction drawn changes no schema"


@then("the package converts")
def _package_converts(world: World) -> None:
    assert world.code == 0, f"the package must convert: {world.error()}"


@then("the package converts, the slot a reference as before")
def _converts_with_reference(world: World) -> None:
    _package_converts(world)
    slot = world.slots()["borrows"]
    assert "owned" not in slot.get("annotations", {}), "the slot borrows is a reference, not owned"


@then(
    parsers.re(
        r"the slots (?P<names>\"[^\"]+\"(?:, \"[^\"]+\")* and \"[^\"]+\") "
        r"range over URIs and are marked as loaded graphs"
    )
)
def _loaded_graph_slots(world: World, names: str) -> None:
    assert world.code == 0, f"the package must convert: {world.error()}"
    for name in _roles_of(names):
        slot = world.slots()[name]
        assert slot["range"] == "uri", f"the slot {name} ranges over URIs"
        marked = slot["annotations"]["rp_loaded_graph"]["value"]
        assert marked == "true", f"the slot {name} is marked as a loaded graph"


@then("neither slot is owned")
def _neither_owned(world: World) -> None:
    for name in ("count_report", "shape_report"):
        assert "owned" not in world.slots()[name].get("annotations", {}), f"{name} is not owned"


@then("the shape result is not generated and the report names it")
def _shape_result_left_out(world: World) -> None:
    assert "ShapeResult" not in world.classes(), "the shape result is no class"
    lines = [
        line for line in world.report() if line[0] == "not-generated" and "ShapeResult" in line[1]
    ]
    assert lines, f"the report names the shape result: {world.report()}"


@then("the shelf count is an aggregate root")
def _shelf_count_root(world: World) -> None:
    assert "ShelfCount" in world.roots(), "the shelf count is a root"


@then(parsers.parse("the report has a root line for the reader with no parts"))
def _reader_root_line(world: World) -> None:
    assert ["root", "Reader", "no parts"] in world.report(), (
        f"the reader's root line: {world.report()}"
    )


@then(parsers.parse('a root line for the shelf with the parts "{parts}"'))
def _shelf_root_line(world: World, parts: str) -> None:
    assert ["root", "Shelf", f"parts {parts}"] in world.report(), (
        f"the shelf's root line: {world.report()}"
    )


@then("the schema files are byte-identical to the earlier conversion")
def _same_as_earlier(world: World) -> None:
    assert world.code == 0, "the library must convert"
    earlier = {file.name: file.read_bytes() for file in sorted(GOLDEN.glob("*.yaml"))}
    assert _schemas(world.out) == earlier, "the compositions change no schema file"


@then("the report adds the root lines and one deprecated-root line")
def _report_gains_lines(world: World) -> None:
    lines = [
        line.split("\t")
        for line in (world.out / f"{uml_library.ROOT_NAME}.uml-report.txt")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    added = {"root", "deprecated-root"}
    assert [line for line in lines if line[0] == "deprecated-root"] != [], "a deprecated-root line"
    assert len([line for line in lines if line[0] == "deprecated-root"]) == 1, "only one"
    assert [line for line in lines if line[0] == "root"] != [], "the root lines"
    golden = (GOLDEN / f"{uml_library.ROOT_NAME}.uml-report.txt").read_text(encoding="utf-8")
    kept = [line for line in lines if line[0] not in added]
    earlier = [line.split("\t") for line in golden.splitlines() if line.split("\t")[0] not in added]
    assert kept == earlier, "no other line of the report changes"


@then("the roles file is the one written without the Realisation")
def _roles_unchanged(world: World) -> None:
    assert world.code == 0, f"the model must convert: {world.error()}"
    folder = world.folder / "without"
    folder.mkdir()
    bare = World(folder, world.capsys)
    _realised_role(bare, world.drawing["classifier"], world.drawing["target"], realise=False)
    bare.convert(bare.out)
    assert bare.code == 0, "the model without the Realisation must convert"
    assert _annotated(bare, POLICY_TAG) == _annotated(world, POLICY_TAG), (
        "the Realisation changes nothing in the root schema's rp_policy"
    )


def _annotated(world: World, tag: str) -> object:
    """The value of the root schema's annotation ``tag``, as written (D-8: the roles and workflows are annotations)."""
    written = yaml.safe_load((world.out / f"{ROOT_NAME}.yaml").read_text(encoding="utf-8"))
    return written["annotations"][tag]["value"]


@then("it is read as a role definition")
def _read_as_role(world: World) -> None:
    assert world.code == 0, f"the model must convert: {world.error()}"
    found = _annotated(world, POLICY_TAG)["roles"]
    assert [each["role"] for each in found] == ["librarian"], "the object is a role definition"


# --- Then: the roles in the root schema ----------------------------------------------------------------


@then(
    parsers.parse(
        'the root schema\'s policy holds the three roles "{first}", "{second}" and "{third}"'
    )
)
def _roles_file(world: World, first: str, second: str, third: str) -> None:
    found = _annotated(world, POLICY_TAG)["roles"]
    assert [each["role"] for each in found] == [first, second, third], "the three roles, sorted"


@then("the library's policy model reads the root schema's policy")
def _loader_reads(world: World) -> None:
    loaded = PolicyDocument.model_validate(_annotated(world, POLICY_TAG))
    assert len(loaded.roles or []) == 3, "the library's model accepts the policy and finds three"


# --- Then: the workflows in the root schema ------------------------------------------------------------


@then(parsers.parse("the library's workflow model reads the root schema's workflow \"{name}\""))
def _workflow_loaded(world: World, name: str) -> None:
    (found,) = [each for each in _annotated(world, WORKFLOWS_TAG) if each["workflow_name"] == name]
    world.workflow = Workflow.model_validate(found)


@then(parsers.parse('the workflow has the states "{a}", "{b}", "{c}" and "{d}"'))
def _workflow_states(world: World, a: str, b: str, c: str, d: str) -> None:
    assert world.workflow.workflow_states == [a, b, c, d], "the four states, sorted"


@then(parsers.parse('the workflow has the initial state "{initial}"'))
def _workflow_initial(world: World, initial: str) -> None:
    assert world.workflow.initial_state == initial, "the state the initial flow leads to"


@then("the workflow has the five transitions the diagram draws")
def _workflow_transitions(world: World) -> None:
    found = [
        (each.from_state, each.to_state, list(each.transition_roles), bool(each.comment_required))
        for each in world.workflow.workflow_transitions
    ]
    assert found == [
        ("approved", "returned", ["librarian", "reader"], False),
        ("refused", "requested", ["reader"], False),
        ("refused", "returned", ["librarian"], False),
        ("requested", "approved", ["librarian"], False),
        ("requested", "refused", ["librarian"], True),
    ], "the five transitions, sorted by (from, to), with their roles and comment flag"


@then(parsers.parse('the workflow\'s IRI is "{iri}"'))
def _workflow_iri(world: World, iri: str) -> None:
    assert world.workflow.id == iri, "the prefix of the diagram's name is expanded"


RULES = {"workflow definition": "workflow_definition", "workflow transition": "workflow_transition"}


def _loan_file(world: World) -> tuple[Workflow, str]:
    """The loan workflow the library reads from the root schema's ``rp_workflows``, and its text as written."""
    (found,) = [
        each for each in _annotated(world, WORKFLOWS_TAG) if each["workflow_name"] == "loan"
    ]
    return Workflow.model_validate(found), yaml.safe_dump(found, sort_keys=False)


@then(parsers.re(r"the workflow is (?P<kind>assignable|written without assignable)$"))
def _workflow_assignable(world: World, kind: str) -> None:
    workflow, text = _loan_file(world)
    keys = {line.strip() for line in text.splitlines()}
    if kind == "assignable":
        assert workflow.assignable is True, "the library reads the workflow as assignable"
        assert "assignable: true" in keys, f"the file holds assignable: true: {text}"
    else:
        assert not workflow.assignable, "the library reads the workflow as not assignable"
        assert not any(key.startswith("assignable:") for key in keys), f"no assignable key: {text}"


@then(
    parsers.re(
        r"the refusal transition (?P<kind>clears the assignees|keeps the assignees"
        r"|is written without clearing)$"
    )
)
def _refusal_clearing(world: World, kind: str) -> None:
    workflow, text = _loan_file(world)
    clearing = {
        (each.from_state, each.to_state)
        for each in workflow.workflow_transitions
        if each.clears_assignees
    }
    if kind == "clears the assignees":
        assert clearing == {("requested", "refused")}, f"only the refusal clears: {clearing}"
    else:
        assert clearing == set(), f"no transition clears the assignees: {clearing}"
    if kind == "is written without clearing":
        assert "clears_assignees" not in text, f"no clears_assignees key: {text}"


@then(
    parsers.re(
        r"the check reports a (?P<rule>workflow definition|workflow transition) problem "
        r"naming the (?P<named>diagram|transition)$"
    )
)
def _check_reports_naming(world: World, rule: str, named: str) -> None:
    lines = [line for line in world.stderr.splitlines() if f"[{RULES[rule]}]" in line]
    assert lines, f"a {rule} problem: {world.stdout} {world.stderr}"
    expected = "lib:loan" if named == "diagram" else "requested -> refused"
    assert any(expected in line for line in lines), f"the problem names {expected}: {lines}"


@then(
    "the check reports a workflow definition problem naming the diagram and the refusal transition"
)
def _check_reports_both(world: World) -> None:
    lines = [line for line in world.stderr.splitlines() if "[workflow_definition]" in line]
    assert lines, f"a workflow definition problem: {world.stdout} {world.stderr}"
    assert any("lib:loan" in line and "requested -> refused" in line for line in lines), (
        f"the problem names the diagram and the transition: {lines}"
    )


@then(parsers.parse('the shelf\'s member class is fixed to "{expected}"'))
def _member_class(world: World, expected: str) -> None:
    usage = world.klass("Shelf").get("slot_usage", {})
    fixed = usage.get("member_class", {}).get("equals_string")
    assert fixed == expected, f"the shelf's member_class: {usage}"


# --- Then: the report ----------------------------------------------------------------------------------


@then(parsers.re(r'the report has an? "(?P<kind>[a-z-]+)" line naming "(?P<name>[^"]+)"'))
def _report_names(world: World, kind: str, name: str) -> None:
    lines = [line for line in world.report() if line[0] == kind and name in line[1]]
    assert lines, f"the report must have a {kind} line naming {name}: {world.report()}"


@then(parsers.parse('the report has "{count}" "{kind}" lines'))
def _report_count(world: World, count: str, kind: str) -> None:
    found = [line for line in world.report() if line[0] == kind]
    assert len(found) == COUNTS[count], f"the number of {kind} lines: {found}"


@then(parsers.parse('the report names "{name}"'))
def _report_mentions(world: World, name: str) -> None:
    assert any(name in line[1] for line in world.report()), f"the report must name {name}"


# --- Then: the conventions check ------------------------------------------------------------------------


@then("the problem is printed")
def _problem_printed(world: World) -> None:
    assert "[root_class]" in world.stderr, f"the problem is printed on stderr: {world.stderr}"


@then("the check fails")
def _check_fails(world: World) -> None:
    assert world.code == 1, f"the check must exit 1: {world.stdout} {world.stderr}"


@then("the output folder is unchanged")
def _out_unchanged(world: World) -> None:
    assert _files(world.out) == world.earlier, "a check leaves the output folder as it was"


@then("the check passes and prints nothing")
def _check_passes_silently(world: World) -> None:
    assert world.code == 0, f"the check must exit 0: {world.stdout} {world.stderr}"
    assert (world.stdout, world.stderr) == ("", ""), "a clean model prints nothing"


@then("the check passes")
def _check_passes(world: World) -> None:
    assert world.code == 0, f"the check must exit 0: {world.stdout} {world.stderr}"


@then("the check found no problem")
def _check_found_none(world: World) -> None:
    assert world.drawing["check_code"] == "0", "the check, run before the conversion, must exit 0"


@then(parsers.parse('the slot "{name}" ranges over "{range_}"'))
def _named_slot_range(world: World, name: str, range_: str) -> None:
    assert world.slots()[name]["range"] == range_, f"the slot {name} ranges over {range_}"


@then(parsers.parse('no class narrows the slot "{name}"'))
def _no_class_narrows(world: World, name: str) -> None:
    narrowing = [
        each for each, body in world.classes().items() if name in (body.get("slot_usage") or {})
    ]
    assert narrowing == [], f"no class narrows the slot {name}: {narrowing}"


@then(
    parsers.re(
        r"the check fails with an? (?P<kind>[a-z_-]+) (?P<what>line|problem)"
        r"(?P<named> naming the element)?"
    )
)
def _check_fails_with(world: World, kind: str, what: str, named: str | None) -> None:
    """A convention line is on stdout (``kind<TAB>element<TAB>message``); a problem on stderr (``[kind] ...``)."""
    assert world.code == 1, f"the check must exit 1: {world.stdout} {world.stderr}"
    if what == "line":
        found = [line for line in world.stdout.splitlines() if line.startswith(f"{kind}\t")]
    else:
        found = [line for line in world.stderr.splitlines() if f"[{kind}]" in line]
    assert found, f"a {kind} {what}: {world.stdout} {world.stderr}"
    if named:
        assert any(world.subject in line for line in found), (
            f"the {kind} {what} names {world.subject}: {found}"
        )


@then("the report has an aggregates-diagram line naming the diagram and the association")
def _aggregates_diagram_line(world: World) -> None:
    lines = [line for line in world.report() if line[0] == "aggregates-diagram"]
    assert lines, f"the report has an aggregates-diagram line: {world.report()}"
    assert lines[0][1] == world.drawing["diagram"], f"it names the diagram: {lines}"
    assert world.drawing["role"] in lines[0][2], f"it names the association: {lines}"


@then("checking the model fails")
def _checking_fails(world: World) -> None:
    world.check()
    assert world.code == 1, "the same model fails the check"
    assert "aggregates-diagram\t" in world.stdout, f"on its aggregates-diagram line: {world.stdout}"
