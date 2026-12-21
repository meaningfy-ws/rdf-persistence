"""The class reference (DEC-2 to DEC-12): one AsciiDoc fragment per module of a target, from the schemas.

The step and the writer do not exist yet, so they are imported inside the tests (``docs_step``):
each test then reports its own missing name, not one collection error for the file.
"""

import re
import shutil
from pathlib import Path

import pytest
import yaml

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence_generation.generated.rp_generation import GenerationTarget
from rdf_persistence_generation.model_behaviour import behaviour_problems
from rdf_persistence_generation.pipeline import Run, Step

from .golden import TOY, TOY_TARGET, assert_matches_toy, run_toy

pytestmark = pytest.mark.spec(
    "rp-generation", "A module's class reference is generated as an includable AsciiDoc fragment"
)

DOCS_FOLDER = "domain/generated/docs"
DOCS_TARGET = TOY_TARGET.model_copy(update={"docs": DOCS_FOLDER})
NEXT_SECTION = re.compile(r"\n(?=\[#)")

ROLES_TABLE = """\
[#lib_roles]
== Roles

[cols="2,1,3,4",options="header"]
|===
|Role |Level |Actions |Transitions
|`admin` |system |`read` |none
|`librarian` |tenant |`read`, `modify`, `delete`, `administer`, `annotate` |`draft` to `in_review` (`review`), `in_review` to `accepted` (`review`), `in_review` to `draft` (`review`)
|`reader` |tenant |`read` |none
|`reviewer` |tenant |`annotate` |`in_review` to `accepted` (`review`), `in_review` to `draft` (`review`)
|`app-editor` |system |`read`, `modify` |none
|===
"""
BOOK_SLOTS = [
    "isbn",
    "titles",
    "authors",
    "published",
    "genre",
    "chapters",
    "shelf",
    "sequel_of",
    "written_by",
    "formats",
    "description",  # through the slot_usage that marks it `rp_search`
]


def docs_step() -> Step:
    from rdf_persistence_generation.steps.order import DOCS_STEP

    return DOCS_STEP


@pytest.fixture(scope="module")
def rendered(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return run_toy(docs_step(), tmp_path_factory.mktemp("docs"), DOCS_TARGET)


@pytest.fixture(scope="module")
def staged(rendered: Path) -> Path:
    return rendered / DOCS_FOLDER


def page(staged: Path, module: str) -> str:
    return (staged / f"{module}.adoc").read_text(encoding="utf-8")


def section(staged: Path, module: str, name: str, prefix: str = "lib") -> str:
    """The text of the ``[#<prefix>_<name>]`` section of a page, up to the next anchor."""
    text = page(staged, module)
    start = text.index(f"[#{prefix}_{name}]\n")
    return NEXT_SECTION.split(text[start:], maxsplit=1)[0]


def line_with(text: str, start: str) -> str:
    """The first line of ``text`` that begins with ``start``."""
    found = [line for line in text.splitlines() if line.startswith(start)]
    assert found, f"no line begins with {start!r} in:\n{text}"
    return found[0]


def role_of(staged: Path, module: str, name: str, prefix: str = "lib") -> str:
    return line_with(section(staged, module, name, prefix), "Aggregate role::")


def row_of(text: str, slot: str) -> str:
    return line_with(text, f"|`{slot}` |")


# --- small schemas -------------------------------------------------------------------------------

HEADER = """\
id: https://example.org/ns/{name}
name: {name}
title: {name} module
version: "1"
description: A module for the tests.
prefixes:
  tst: https://example.org/ns/m#
  linkml: https://w3id.org/linkml/
  rp: https://meaningfy.ws/ns/rdf-persistence#
default_prefix: tst
default_range: string
imports:
  - linkml:types
  - rdf_persistence/model/rp_core
  - rdf_persistence/model/rp_annotations
  - rdf_persistence/model/rp_workflow
{imports}annotations:
  module_kind: {kind}
{behaviour}"""
THING = """\
classes:
  Thing:
    title: Thing
    description: A thing.
    class_uri: tst:Thing
    mixins: [AggregateRoot]
    annotations:
      rp_path: things
"""
SMALL = """\
classes:
  Thing:
    title: Thing
    description: A thing with {type} in its text.
    class_uri: tst:Thing
    mixins: [AggregateRoot, Tagged, UnderWorkflow]
    slots: [label, colour, partner, principal_of]
    annotations:
      rp_path: things
      workflow: missing
  Tagged:
    title: Tagged
    description: A mixin.
    class_uri: tst:Tagged
    mixin: true
  Other:
    title: Other
    description: Another root.
    class_uri: tst:Other
    mixins: [AggregateRoot]
    annotations:
      rp_path: others
enums:
  Colour:
    description: The colours.
    permissible_values:
      red:
        description: Red.
      blue:
        description: Blue.
slots:
  label:
    title: Label
    description: Either a | b.
    slot_uri: tst:label
  colour:
    title: Colour
    description: Uses {type} too.
    slot_uri: tst:colour
    range: Colour
  partner:
    title: Partner
    description: A loaded partner.
    slot_uri: tst:partner
    range: Other
    annotations:
      rp_loaded_graph: true
  principal_of:
    title: Principal of
    description: A toolkit range.
    slot_uri: tst:principalOf
    range: Principal
"""
VALUES = """\
classes:
  Money:
    title: Money
    description: An amount.
    class_uri: tst:Money
"""
# the roles as the root schema's annotation (generator-boundary D-5)
ROLES_ANNOTATION = (
    "  rp_policy:\n"
    "    tag: rp_policy\n"
    "    value:\n"
    "      roles:\n"
    "        - {role: editor, level: tenant, actions: [read, modify]}\n"
)


def write(folder: Path, name: str, text: str) -> None:
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def module_text(
    name: str,
    body: str,
    kind: str = "domain",
    imports: tuple[str, ...] = (),
    behaviour: str = "",
) -> str:
    """A module's text; ``behaviour`` is annotation lines (``ROLES_ANNOTATION``, ...) for its header."""
    listed = "".join(f"  - {m}\n" for m in imports)
    return HEADER.format(name=name, kind=kind, imports=listed, behaviour=behaviour) + body


def small_target() -> GenerationTarget:
    return GenerationTarget(schema_file="m.yaml", package="app.domain.generated", docs="docs")


def run_small(folder: Path, staging: Path) -> Path:
    """Run the docs step over ``folder/m.yaml``; returns ``staging`` (the docs are in ``staging/docs``)."""
    target = small_target()
    run = Run(target, folder, staging, load_schema(folder / "m.yaml"), targets=(target,))
    docs_step().run(run)
    return staging


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    (tmp_path / "project").mkdir()
    return tmp_path / "project"


@pytest.fixture
def staging(tmp_path: Path) -> Path:
    (tmp_path / "staging").mkdir()
    return tmp_path / "staging"


# --- the toy library -----------------------------------------------------------------------------


@pytest.mark.spec(
    "rp-generation",
    "A module's class reference is generated as an includable AsciiDoc fragment",
    "the toy library's reference is the golden file",
)
def test_t1_the_output_equals_the_committed_tree(rendered: Path) -> None:
    assert_matches_toy(rendered, f"{DOCS_FOLDER}/*.adoc")


def test_t2_one_page_per_module_that_defines_a_class_or_an_enum(staged: Path) -> None:
    names = sorted(p.name for p in staged.iterdir())
    assert names == [
        "audits.adoc",
        "books.adoc",
        "books_activities.adoc",
        "library.adoc",  # the root schema now defines the toy's ReviewComment extension
        "library_access.adoc",
        "library_tenant.adoc",
        "scans.adoc",
        "templates.adoc",
    ], "the modules that define classes, and not the metamodel's"


def test_t2_a_module_with_neither_a_class_nor_an_enum_has_no_page(
    folder: Path, staging: Path
) -> None:
    write(folder, "m.yaml", module_text("m", THING, imports=("empty",)))
    write(folder, "empty.yaml", module_text("empty", "slots:\n  note:\n    description: A note.\n"))
    names = sorted(p.name for p in (run_small(folder, staging) / "docs").iterdir())
    assert names == ["m.adoc"], "a module with no class and no enum gets no page"


@pytest.mark.spec(
    "rp-generation",
    "A module's class reference is generated as an includable AsciiDoc fragment",
    confidence="medium",
)
def test_pages_start_with_the_header_and_end_with_one_newline(staged: Path) -> None:
    text = page(staged, "books")
    assert text.startswith("// Generated by rp-generate from books.yaml; do not edit.\n"), (
        "the header names the schema file only"
    )
    assert text.endswith("\n"), "the page ends with a newline"
    assert not text.endswith("\n\n"), "and with one only"


def test_t3_book_shows_its_identity_role_keys_and_slots(staged: Path) -> None:
    book = section(staged, "books", "Book")
    assert book.startswith("[#lib_Book]\n== Book\n"), "anchor and heading"
    assert "IRI:: `bibo:Book`" in book, "the IRI is a CURIE in code text"
    assert "Mixins:: `AggregateRoot`, `Described`, `Tracked`, `UnderWorkflow`" in book, "mixins"
    assert role_of(staged, "books", "Book") == "Aggregate role:: root; path `books`", "role"
    assert "Keys:: `isbn_key` (`isbn`), across the tenant" in book, "keys with their scope"
    slot_table = book.split("\n.Workflow", maxsplit=1)[0]  # the workflow's rows begin the same way
    names = re.findall(r"^\|`(\w+)` \|", slot_table, flags=re.MULTILINE)
    assert names == [n for n in BOOK_SLOTS if n in names], "slots in declaration order"
    assert {"isbn", "genre", "chapters"} <= set(names), "the slots the example shows"
    assert "|<<lib_Chapter,Chapter>>, owned |" in row_of(book, "chapters"), "owned part is linked"
    assert "|<<lib_Genre,Genre>> |0..1 |" in row_of(book, "genre"), "an enum range is linked"
    assert "|`string` |0..1 |" in row_of(book, "isbn"), "a datatype range is code text"


@pytest.mark.spec(
    "rp-generation",
    "A module's class reference is generated as an includable AsciiDoc fragment",
    "an aggregate root and its part",
)
@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Chapter", "Aggregate role:: part; part of <<lib_Book,Book>> through `chapters`"),
        ("Note", "Aggregate role:: part; part of <<lib_Chapter,Chapter>> through `notes`"),
    ],
)
def test_t4_a_part_names_its_whole_and_the_slot(staged: Path, name: str, expected: str) -> None:
    assert role_of(staged, "books", name) == expected, f"{name} is a part"


@pytest.mark.spec(
    "rp-generation",
    "A module's class reference is generated as an includable AsciiDoc fragment",
    "a dependent aggregate",
)
@pytest.mark.parametrize(
    ("name", "whole", "pointer"),
    [("AuditResult", "Audit", "lib:ofAudit"), ("AuditFinding", "AuditResult", "lib:ofResult")],
)
def test_t5_a_dependent_root_names_its_whole_and_pointer(
    staged: Path, name: str, whole: str, pointer: str
) -> None:
    role = role_of(staged, "audits", name)
    assert role.startswith("Aggregate role:: dependent root"), f"{name} is a dependent root"
    assert f"dependent on <<lib_{whole},{whole}>>" in role, "the whole"
    assert f"through `{pointer}`" in role, "the pointer"


@pytest.mark.spec(
    "rp-generation",
    "A module's class reference is generated as an includable AsciiDoc fragment",
    confidence="medium",
)
@pytest.mark.parametrize(
    ("whole", "dependent"), [("Audit", "AuditResult"), ("AuditResult", "AuditFinding")]
)
def test_t5_a_whole_lists_its_dependents(staged: Path, whole: str, dependent: str) -> None:
    text = section(staged, "audits", whole)
    assert re.search(rf"dependents:[^\n]*<<lib_{dependent},{dependent}>>", text), (
        f"{whole} lists {dependent}"
    )


@pytest.mark.parametrize(
    ("module", "name", "starts"),
    [
        ("library_tenant", "Library", "Aggregate role:: tenant root"),
        ("books", "LendingItem", "Aggregate role:: abstract root"),
        ("books", "Magazine", "Aggregate role:: root; path `magazines`"),
        ("books", "Author", "Aggregate role:: root; path `authors`"),
        ("audits", "AuditFinding", "Aggregate role:: dependent root"),
        ("books", "Chapter", "Aggregate role:: part"),
    ],
)
def test_t6_the_role_of_a_class(staged: Path, module: str, name: str, starts: str) -> None:
    assert role_of(staged, module, name).startswith(starts), f"{name}: {starts}"


@pytest.mark.spec(
    "rp-generation",
    "A module's class reference is generated as an includable AsciiDoc fragment",
    confidence="medium",
)
def test_t6_a_root_that_refuses_deletion_says_so(staged: Path) -> None:
    assert "deletion refused while referenced" in role_of(staged, "books", "Author"), "Author"
    assert "deletion refused" not in role_of(staged, "books", "Magazine"), "Magazine does not"


def test_t6_an_abstract_root_says_its_subclasses_are_roots(staged: Path) -> None:
    assert "its concrete subclasses are roots" in section(staged, "books", "LendingItem"), (
        "abstract root"
    )


@pytest.mark.spec(
    "rp-generation",
    "The reference shows a class's workflow and the roles from the model",
    "a class under a workflow",
)
def test_t7_the_workflow_of_book(staged: Path) -> None:
    book = section(staged, "books", "Book")
    assert "Workflow:: `review` (`https://example.org/ns/library/workflows/review`)" in book, "IRI"
    assert "States: `draft` (initial), `in_review`, `accepted`." in book, "states, initial marked"
    assert "|`draft` |`in_review` |`librarian` |no |no" in book, "first transition"
    assert "|`in_review` |`accepted` |`librarian`, `reviewer` |no |no" in book, "second transition"
    assert "|`in_review` |`draft` |`librarian`, `reviewer` |yes |no" in book, "comment required"


@pytest.mark.spec(
    "rp-generation",
    "The reference shows a class's workflow and the roles from the model",
    "the roles of the toy library",
)
def test_t14_the_access_page_ends_with_the_roles_table_in_file_order(staged: Path) -> None:
    assert page(staged, "library_access").endswith(f"\n{ROLES_TABLE}"), "roles table ends the page"


@pytest.mark.spec(
    "rp-generation",
    "The reference shows a class's workflow and the roles from the model",
    "the roles of the toy library",
    part=True,
)
@pytest.mark.parametrize(
    "module", ["audits", "books", "books_activities", "library_tenant", "scans", "templates"]
)
def test_t14_no_other_page_has_the_roles_table(staged: Path, module: str) -> None:
    assert "== Roles" not in page(staged, module), f"{module} shows no roles"


def toy_with_annotations(folder: Path) -> Path:
    """A copy of the toy's schemas whose root carries its roles and workflow as annotations, with no file of either."""
    shutil.copytree(
        TOY,
        folder,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(
            "domain", "web", "golden", "migrations", "services", "*.roles.yaml", "*.workflow.yaml"
        ),
    )
    return folder / "library.yaml"


def toy_with_files(folder: Path) -> Path:
    """A copy of the toy's schemas whose root has no annotations, with its roles and workflow as files beside it."""
    root = toy_with_annotations(folder)
    schema = yaml.safe_load(root.read_text("utf-8"))
    behaviour = schema.pop("annotations")
    root.write_text(yaml.safe_dump(schema, sort_keys=False), encoding="utf-8")
    roles = behaviour["rp_policy"]["value"]
    (folder / "library.roles.yaml").write_text(yaml.safe_dump(roles), encoding="utf-8")
    workflow = behaviour["rp_workflows"]["value"][0]
    (folder / "review.workflow.yaml").write_text(yaml.safe_dump(workflow), encoding="utf-8")
    return root


def test_the_annotations_give_the_pages_the_files_gave(
    folder: Path, staging: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """TC-2.3-1."""
    root = toy_with_annotations(folder)
    run = Run(DOCS_TARGET, folder, staging, load_schema(root), targets=(DOCS_TARGET,))
    docs_step().run(run)
    for module in ("books", "library_access"):
        committed = (TOY / DOCS_FOLDER / f"{module}.adoc").read_text(encoding="utf-8")
        assert page(staging / DOCS_FOLDER, module) == committed, f"{module}.adoc as from the files"
    assert "deprecated" not in capsys.readouterr().err, "no warning when the schema carries them"


@pytest.mark.spec(
    "rp-generation",
    "The reference shows a class's workflow and the roles from the model",
    "hand-written files of an older schema",
)
def test_files_beside_a_schema_without_annotations_are_not_read(
    folder: Path, staging: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """TC-2.3-2: the files are ignored: no page shows their content, no warning, no problem."""
    root = toy_with_files(folder)
    view = load_schema(root)
    run = Run(DOCS_TARGET, folder, staging, view, targets=(DOCS_TARGET,))
    docs_step().run(run)
    for module in ("books", "library_access"):
        text = page(staging / DOCS_FOLDER, module)
        assert "== Roles" not in text, f"{module}: the roles file is not read"
        assert "in_review" not in text, f"{module}: the workflow file is not read"
    seen = capsys.readouterr()
    assert "deprecated" not in seen.out + seen.err, "no deprecation warning"
    assert behaviour_problems(view, root) == [], "no problem: the files are the service's"


# --- small schemas -------------------------------------------------------------------------------


@pytest.fixture
def small(folder: Path, staging: Path) -> Path:
    write(folder, "m.yaml", module_text("m", SMALL, imports=("vals",)))
    write(folder, "vals.yaml", module_text("vals", VALUES, kind="value"))
    return run_small(folder, staging) / "docs"


def test_t8_a_mixin_a_value_class_and_a_plain_root(small: Path) -> None:
    assert role_of(small, "m", "Tagged", "tst") == "Aggregate role:: mixin", "mixin"
    assert role_of(small, "vals", "Money", "tst") == "Aggregate role:: not stored", "value class"
    assert role_of(small, "m", "Other", "tst").startswith("Aggregate role:: root"), "root"


def test_t8_a_loaded_graph_slot_says_so_and_a_plain_slot_does_not(small: Path) -> None:
    thing = section(small, "m", "Thing", "tst")
    assert "loaded graph" in row_of(thing, "partner"), "partner is loaded with the graph"
    assert "owned" not in row_of(thing, "partner"), "a reference is not owned"
    assert "loaded graph" not in row_of(thing, "label"), "label is not"


def test_t8_a_range_of_the_toolkit_is_code_text_and_an_own_enum_a_link(small: Path) -> None:
    thing = section(small, "m", "Thing", "tst")
    assert "|`Principal` |" in row_of(thing, "principal_of"), "a toolkit range is code text"
    assert "<<" not in row_of(thing, "principal_of"), "and not a link"
    assert "|<<tst_Colour,Colour>> |" in row_of(thing, "colour"), "an own enum is a link"
    assert "[#tst_Colour]\n== Colour\n" in page(small, "m"), "the enum has its section"


@pytest.mark.spec(
    "rp-generation",
    "A module's class reference is generated as an includable AsciiDoc fragment",
    "a description that would break the table",
)
def test_t8_text_is_escaped_in_cells_and_paragraphs(small: Path) -> None:
    thing = section(small, "m", "Thing", "tst")
    assert "A thing with \\{type} in its text." in thing, "an attribute reference in a paragraph"
    assert "Either a \\| b." in row_of(thing, "label"), "a pipe in a cell"
    assert "Uses \\{type} too." in row_of(thing, "colour"), "an attribute reference in a cell"


def separators(row: str) -> int:
    """The count of ``|`` that open a cell: those not escaped."""
    return len(re.findall(r"(?<!\\)\|", row))


PIPED = """\
classes:
  Thing:
    title: Thing
    description: A thing.
    class_uri: tst:Thing
    mixins: [AggregateRoot, UnderWorkflow]
    annotations:
      rp_path: things
      workflow: flow
enums:
  Shade:
    description: The shades.
    permissible_values:
      "a|b":
        description: Pipe | and {type} here.
      "{type}":
        description: Plain.
"""
# the annotations of the root schema; the loader accepts any role name but only the five known actions
PIPED_BEHAVIOUR = (
    "  rp_policy:\n"
    "    tag: rp_policy\n"
    "    value:\n"
    "      roles:\n"
    "        - {role: 'ed|itor', level: tenant, actions: [read]}\n"
    "  rp_workflows:\n"
    "    tag: rp_workflows\n"
    "    value:\n"
    "      - id: https://example.org/ns/workflows/flow\n"
    "        workflow_name: flow\n"
    "        workflow_states: [open, done]\n"
    "        initial_state: open\n"
    "        workflow_transitions:\n"
    "          - {from_state: open, to_state: done, transition_roles: ['ed|itor']}\n"
)


@pytest.fixture
def piped(folder: Path, staging: Path) -> Path:
    write(folder, "m.yaml", module_text("m", PIPED, behaviour=PIPED_BEHAVIOUR))
    return run_small(folder, staging) / "docs"


@pytest.mark.spec(
    "rp-generation",
    "A module's class reference is generated as an includable AsciiDoc fragment",
    "a description that would break the table",
    confidence="medium",
    part=True,
)
def test_d5_a_name_in_an_enum_value_cell_is_escaped_and_keeps_the_columns(piped: Path) -> None:
    shade = section(piped, "m", "Shade", "tst")
    row = line_with(shade, "|`a\\|b` |")
    assert separators(row) == 3, f"the row keeps its three columns: {row!r}"
    assert "Pipe \\| and \\{type} here." in row, "the description is escaped as before"
    assert "|`\\{type}` |" in shade, "an attribute reference in the value text"


@pytest.mark.spec(
    "rp-generation",
    "A module's class reference is generated as an includable AsciiDoc fragment",
    "a description that would break the table",
    confidence="medium",
    part=True,
)
def test_d5_a_name_in_a_transitions_cell_is_escaped_and_keeps_the_columns(piped: Path) -> None:
    row = line_with(page(piped, "m"), "|`open` |`done` |")
    assert separators(row) == 5, f"the row keeps its five columns: {row!r}"
    assert "`ed\\|itor`" in row, "the role is escaped inside the code text"


@pytest.mark.spec(
    "rp-generation",
    "A module's class reference is generated as an includable AsciiDoc fragment",
    "a description that would break the table",
    confidence="medium",
    part=True,
)
def test_d5_a_name_in_a_roles_cell_is_escaped_and_keeps_the_columns(piped: Path) -> None:
    row = line_with(page(piped, "m"), "|`ed\\|itor` |tenant |")
    assert separators(row) == 4, f"the row keeps its four columns: {row!r}"
    assert "|`read` |" in row, "the actions keep their code text"
    assert "`open` to `done` (`flow`)" in row, "the transitions of the role"


@pytest.mark.spec(
    "rp-generation",
    "The reference shows a class's workflow and the roles from the model",
    "a workflow with no definition",
)
def test_t8_a_workflow_with_no_file_shows_its_name_only(small: Path) -> None:
    thing = section(small, "m", "Thing", "tst")
    assert "`missing`" in line_with(thing, "Workflow::"), "the name"
    assert "(no workflow of that name)" in thing, "the workflows live in the model, not beside it"


@pytest.mark.spec(
    "rp-generation", "The reference shows a class's workflow and the roles from the model"
)
def test_t8_no_roles_file_means_no_roles_table(small: Path) -> None:
    assert "== Roles" not in page(small, "m"), "no roles file, no table"


@pytest.mark.spec(
    "rp-generation",
    "A module's class reference is generated as an includable AsciiDoc fragment",
    "a target without docs",
)
def test_t11_a_target_without_docs_writes_no_page(tmp_path: Path) -> None:
    run_toy(docs_step(), tmp_path, DOCS_TARGET.model_copy(update={"docs": None}))
    assert not list(tmp_path.iterdir()), "no docs folder, no output"


@pytest.mark.spec(
    "rp-generation",
    "The reference shows a class's workflow and the roles from the model",
)
def test_t16_without_an_access_module_the_root_module_holds_only_the_roles(
    folder: Path, staging: Path
) -> None:
    write(folder, "m.yaml", module_text("m", "", behaviour=ROLES_ANNOTATION))
    docs = run_small(folder, staging) / "docs"
    assert [p.name for p in docs.iterdir()] == ["m.adoc"], "the root module gets a fragment"
    text = page(docs, "m")
    assert "[#tst_roles]\n== Roles\n" in text, "the roles table"
    assert "|`editor` |tenant |`read`, `modify` |none" in text, "its row"
    assert text.count("[#") == 1, "and nothing else"


@pytest.mark.spec(
    "rp-generation",
    "The reference shows a class's workflow and the roles from the model",
    "the roles of the toy library",
    confidence="medium",
    part=True,
)
def test_t16_the_roles_go_to_the_access_module_not_the_root(folder: Path, staging: Path) -> None:
    write(folder, "m.yaml", module_text("m", THING, imports=("acc",), behaviour=ROLES_ANNOTATION))
    write(folder, "acc.yaml", module_text("acc", VALUES, kind="access"))
    docs = run_small(folder, staging) / "docs"
    assert "== Roles" in page(docs, "acc"), "the access module carries the roles"
    assert "== Roles" not in page(docs, "m"), "and no other module does"


# --- the W3C mappings (DEC-4, D-4) ---------------------------------------------------------------

MODEL = Path(__file__).resolve().parents[3] / "rdf_persistence" / "model"
MAPPINGS_ROW = "W3C mappings"


def toolkit_section(module: str, name: str) -> str:
    """The section of a class of one of the toolkit's own modules, rendered from its schema."""
    from rdf_persistence_generation.extensions.asciidoc.render import render

    files = {file.name: file.text for file in render(MODEL / f"{module}.yaml")}
    text = files[f"{module}.adoc"]
    start = text.index(f"\n[#rp_{name}]\n")
    return NEXT_SECTION.split(text[start + 1 :], maxsplit=1)[0]


def slot_cell(text: str, slot: str) -> str:
    """A slot's table row with the lines its description cell goes on to, up to the next row."""
    start = text.index(f"|`{slot}` |")
    return re.split(r"\n(?=\|`|\|===)", text[start:], maxsplit=1)[0]


@pytest.mark.spec(
    "rp-generation",
    "The reference lists the W3C mappings",
    "the stored file",
)
@pytest.mark.parametrize(
    ("module", "name", "slot", "expected"),
    [
        (
            "rp_files",
            "StoredFile",
            None,
            "W3C mappings:: close: ldp:NonRDFSource, close: dcat:Distribution",
        ),
        ("rp_files", "StoredFile", "media_type", "W3C mappings: close: dcat:mediaType"),
        ("rp_files", "StoredFile", "sha256", "W3C mappings: close: spdx:checksumValue"),
        ("rp_files", "StoredFile", "uploaded_by", "W3C mappings: close: prov:wasAttributedTo"),
        ("rp_core", "Principal", None, "W3C mappings:: exact: ODRL:Party"),
        ("rp_core", "AggregateRoot", None, "W3C mappings:: broad: prov:Entity"),
    ],
)
def test_tc_1_4_a_class_or_slot_with_mappings_lists_them(
    module: str, name: str, slot: str | None, expected: str
) -> None:
    """TC-1.4-1 (StoredFile), TC-1.4-3 (Principal)."""
    text = toolkit_section(module, name)
    seen = slot_cell(text, slot) if slot else line_with(text, MAPPINGS_ROW)
    assert expected in seen, f"{name} {slot or ''} lists its mappings"


@pytest.mark.spec(
    "rp-metamodel",
    "The file metadata states its W3C equivalents",
    "the byte size",
)
def test_tc_1_4_the_byte_size_lists_dcat_byte_size_and_keeps_its_iri() -> None:
    """TC-1.4-2."""
    cell = slot_cell(toolkit_section("rp_files", "StoredFile"), "byte_size")
    assert "W3C mappings: exact: dcat:byteSize" in cell, "the slot lists its exact mapping"
    assert "|`rp:byteSize` |" in cell, "the slot's IRI is still rp:byteSize"


@pytest.mark.spec("rp-generation", "The reference lists the W3C mappings")
@pytest.mark.parametrize(
    ("module", "name", "slot"),
    [("rp_files", "BlobEntry", None), ("rp_files", "StoredFile", "file_name")],
)
def test_tc_1_4_a_class_or_slot_without_mappings_has_no_row(
    module: str, name: str, slot: str | None
) -> None:
    """TC-1.4-4."""
    text = toolkit_section(module, name)
    seen = slot_cell(text, slot) if slot else text
    assert MAPPINGS_ROW not in seen, f"{name} {slot or ''} has no mappings row"


@pytest.mark.spec("rp-generation", "The reference lists the W3C mappings")
def test_tc_1_4_the_mappings_come_in_the_order_exact_close_broad_narrow_related(
    folder: Path, staging: Path
) -> None:
    body = """\
classes:
  Thing:
    title: Thing
    description: A thing.
    class_uri: tst:Thing
    related_mappings: [tst:r]
    narrow_mappings: [tst:n]
    broad_mappings: [tst:b]
    close_mappings: [tst:c]
    exact_mappings: [tst:e]
"""
    write(folder, "m.yaml", module_text("m", body))
    thing = section(run_small(folder, staging) / "docs", "m", "Thing", "tst")
    assert line_with(thing, MAPPINGS_ROW) == (
        "W3C mappings:: exact: tst:e, close: tst:c, broad: tst:b, narrow: tst:n, related: tst:r"
    ), "the kinds in the stated order"
