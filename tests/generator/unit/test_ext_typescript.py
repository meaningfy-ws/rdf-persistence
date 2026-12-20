"""Step 6 (PD-25): the TypeScript types, one file per schema module plus an index, on the toy library."""

import re
from pathlib import Path

import pytest

from rdf_persistence.schema.services.schema import SERVED_SCHEMAS, metamodel_importmap
from rdf_persistence_generation.exceptions import SchemaGenerationError
from rdf_persistence_generation.extensions.typescript.files import SERVICE_MODULE
from rdf_persistence_generation.extensions.typescript.generator import (
    ToolkitTypescriptGenerator,
)
from rdf_persistence_generation.extensions.typescript.generator import generator as generator_of
from rdf_persistence_generation.extensions.typescript.render import render as typescript_render
from rdf_persistence_generation.extensions.typescript.served import _served_modules
from rdf_persistence_generation.steps.order import TYPESCRIPT_STEP

from .golden import (
    ROOT_SCHEMA,
    TOY_TARGET,
    Breaker,
    assert_matches_golden,
    assert_matches_toy,
    run_toy,
)

pytestmark = pytest.mark.spec(
    "rp-generation", "LinkML is the single source of every model artefact", confidence="medium"
)


@pytest.fixture(scope="module")
def rendered(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return run_toy(TYPESCRIPT_STEP, tmp_path_factory.mktemp("typescript"))


@pytest.fixture(scope="module")
def staged(rendered: Path) -> Path:
    return rendered / str(TOY_TARGET.typescript)


def test_the_generator_takes_its_source_folder_at_construction() -> None:
    with pytest.raises(TypeError):
        ToolkitTypescriptGenerator(str(MEASURES), importmap=metamodel_importmap())  # type: ignore[call-arg]
    built = ToolkitTypescriptGenerator(
        str(MEASURES), importmap=metamodel_importmap(), source_folder=MEASURES.parent
    )
    assert built.source_folder == MEASURES.parent
    assert isinstance(built.written, list)


def text(staged: Path, module: str) -> str:
    return (staged / f"{module}.ts").read_text(encoding="utf-8")


def test_the_output_equals_the_committed_tree(rendered: Path) -> None:
    assert_matches_toy(
        rendered, "web/src/domain/generated/*.ts", "web/src/domain/generated/rp_react/*"
    )


def test_every_module_has_a_file_and_the_index_exports_them(staged: Path) -> None:
    index = text(staged, "index")
    for module in (
        "books",
        "scans",
        "library_tenant",
        "library_access",
        "rp_core",
        "rp_access",
        "rp_tenancy",
    ):
        assert (staged / f"{module}.ts").is_file(), f"no file for {module}"
        assert f'export * from "./{module}";' in index, f"the index skips {module}"


def test_an_enum_is_a_union_of_its_values(staged: Path) -> None:
    books = text(staged, "books")
    assert "export type Genre =" in books, "the enum is a type"
    assert all(f'| "{value}"' in books for value in ("fiction", "nonfiction", "poetry")), (
        "a value is missing"
    )
    assert "enum Genre" not in books, "an enum would need runtime code"


def test_dates_are_iso_strings_and_numbers_are_numbers(staged: Path) -> None:
    books = text(staged, "books")
    assert "published?: string;" in books, "a date travels as an ISO string"
    assert "number?: number;" in books, "an integer is a number"
    assert "Date" not in books.replace("Publication date", ""), "no Date objects"


def test_owned_parts_are_nested_and_references_are_iris(staged: Path) -> None:
    assert "chapters?: Chapter[];" in text(staged, "books"), "an owned part is nested"
    assert "scan_of?: string;" in text(staged, "scans"), "another aggregate is referred to by IRI"


def test_a_type_of_another_module_is_imported(staged: Path) -> None:
    access = text(staged, "library_access")
    assert 'import type { TenantState } from "./rp_tenancy";' in access, (
        "an enum of another module is imported"
    )
    assert "import type { Grant, Prohibition } from" in access, (
        "a class of another module is imported"
    )


@pytest.mark.spec(
    "rp-generation",
    "The components follow the LinkML types",
    "a slot fixed to one string is that string",
)
@pytest.mark.parametrize(
    ("interface", "expected"),
    [
        ("BookCollection", 'member_class: "Book";'),
        ("BookCollectionWrite", 'member_class: "Book";'),
        ("Shelf", "member_class: string;"),
        ("ShelfWrite", "member_class: string;"),
    ],
)
def test_a_slot_fixed_to_one_value_is_that_literal(
    staged: Path, interface: str, expected: str
) -> None:
    """TC-1.4d-2: ``equals_string`` makes the literal, in the form and its write form; a free slot stays ``string``."""
    books = text(staged, "books")
    body = books.split(f"export interface {interface} {{", 1)[1].split("\n}", 1)[0]
    assert expected in body, f"{interface}.member_class is {expected}"


def test_an_internal_slot_is_skipped(staged: Path) -> None:
    files = {p.name: p.read_text(encoding="utf-8") for p in staged.iterdir() if p.is_file()}
    assert not [name for name, body in files.items() if "file_key" in body], "file_key is internal"
    assert "file_name?: string;" in files["scans.ts"], "the other file slots stay"


def test_a_write_interface_leaves_out_the_toolkit_filled_slots(staged: Path) -> None:
    """#933: the typed client offers no field the service refuses; the read interface keeps them."""
    activities = text(staged, "books_activities")
    read = activities.split("export interface Review {", 1)[1].split("\n}", 1)[0]
    write = activities.split("export interface ReviewWrite {", 1)[1].split("\n}", 1)[0]
    for name in (
        "generations",
        "invalidations",
        "started_at_time",
        "ended_at_time",
        "was_associated_with",
    ):
        assert f"{name}?" in read, f"Review shows {name}"
        assert name not in write, f"ReviewWrite leaves {name} out"
    assert "label: string;" in write, "the client's slots stay"


@pytest.mark.spec("rp-generation", "Each artefact goes to its declared place")
def test_an_unconfigured_target_writes_nothing(tmp_path: Path) -> None:
    run_toy(TYPESCRIPT_STEP, tmp_path, TOY_TARGET.model_copy(update={"typescript": None}))
    assert not list(tmp_path.iterdir()), "no TypeScript folder, no output"


@pytest.mark.spec("rp-generation", "Generated output is reproducible")
def test_the_output_is_reproducible(staged: Path, tmp_path: Path) -> None:
    again = run_toy(TYPESCRIPT_STEP, tmp_path) / str(TOY_TARGET.typescript)
    first = {p.relative_to(staged): p.read_bytes() for p in staged.rglob("*") if p.is_file()}
    second = {p.relative_to(again): p.read_bytes() for p in again.rglob("*") if p.is_file()}
    assert first == second, "two runs differ"


@pytest.mark.spec(
    "rp-generation", "TypeScript targets get the service's types", confidence="medium"
)
def test_the_service_types_are_written_with_any_as_unknown(staged: Path) -> None:
    service = text(staged, "rp_service")
    for name in (
        "AccountSummary",
        "TenantSummary",
        "TenantCreate",
        "Page",
        "Problem",
        "GrantSet",
        "LabelUpdate",
    ):
        assert f"export interface {name} " in service, f"{name} is missing from rp_service.ts"
    assert "root: unknown;" in service, "a slot ranging over Any is unknown"
    assert "items: unknown[];" in service, "a multivalued slot ranging over Any is unknown[]"
    assert "interface Any" not in service, "Any has no interface of its own"


@pytest.mark.spec("rp-generation", "TypeScript targets get the service's types")
def test_the_merged_file_keeps_the_name_of_the_service_schema_whatever_comes_first(
    staged: Path,
) -> None:  # TC-07
    first = SERVED_SCHEMAS[0].stem
    assert first != SERVICE_MODULE, "a schema is served before the service schema"
    assert (staged / "rp_service.ts").is_file(), "the types of the served schemas are rp_service.ts"
    assert not (staged / f"{first}.ts").exists(), "no file named after the first served schema"
    assert "export type IdKind =" in text(staged, "rp_service"), (
        "the first schema's types are in it"
    )


@pytest.mark.spec(
    "rp-generation", "TypeScript targets get the service's types", confidence="medium"
)
def test_the_index_exports_the_service_types_once(staged: Path) -> None:
    index = text(staged, "index")
    assert index.count('export * from "./rp_service";') == 1, "the index exports rp_service once"


def test_the_toy_typescript_equals_the_golden_files(tmp_path: Path) -> None:  # TC-07
    # The golden holds the service's modules; the React layer's copy is checked against the committed tree.
    plain = TOY_TARGET.model_copy(update={"react_layer": False})
    rendered = run_toy(TYPESCRIPT_STEP, tmp_path, plain)
    assert_matches_golden("served_typescript", rendered / str(TOY_TARGET.typescript))


EXTRA_SERVED = """id: https://example.org/ns/library/extra_served
name: extra_served
title: Extra served
description: A second served technical module.
prefixes:
  lib: https://example.org/ns/library#
  linkml: https://w3id.org/linkml/
default_prefix: lib
default_range: string
imports:
  - linkml:types
annotations:
  module_kind: technical

classes:
  ExtraPage:
    title: Extra page
    description: A class of the second served schema.
    attributes:
      extra_id:
        description: Identifier.
        identifier: true
"""


EXTRA_SERVED_DEPENDENT = (
    EXTRA_SERVED.replace("extra_served", "extra_dependent")
    .replace("  - linkml:types\n", "  - linkml:types\n  - extra_served\n")
    .replace("ExtraPage:", "DependentPage:")
)


def test_every_served_schema_is_merged_into_one_service_file_in_served_order(
    toy_copy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    extra = toy_copy / "extra_served.yaml"
    extra.write_text(EXTRA_SERVED, encoding="utf-8")
    dependent = toy_copy / "extra_dependent.yaml"
    dependent.write_text(EXTRA_SERVED_DEPENDENT, encoding="utf-8")
    monkeypatch.setattr(  # X1
        "rdf_persistence_generation.extensions.typescript.served.SERVED_SCHEMAS",
        (*SERVED_SCHEMAS, extra, dependent),
    )
    rendered_files = typescript_render(toy_copy / ROOT_SCHEMA)
    files = {f.name: f.text for f in rendered_files}
    service = files["rp_service.ts"]
    assert "extra_served.ts" not in files, "a served schema gets no file of its own"
    assert "extra_dependent.ts" not in files, "a served schema gets no file of its own"
    assert 'export * from "./extra_served";' not in files["index.ts"], (
        "the index names no such file"
    )
    assert files["index.ts"].count('export * from "./rp_service";') == 1, (
        "rp_service is exported once"
    )
    assert service.count("export interface ExtraPage ") == 1, "a type reached twice is written once"
    assert service.index("export interface AccountSummary ") < service.index(
        "export interface ExtraPage "
    ), "the served schemas keep their order inside rp_service.ts"
    assert service.index("export interface ExtraPage ") < service.index(
        "export interface DependentPage "
    ), "the served schemas keep their order inside rp_service.ts"
    assert service.count("Generated by rp-generate") == 1, "one header: it is one file"


USES_EXTRA = (
    EXTRA_SERVED.replace("extra_served", "uses_extra")
    .replace("  - linkml:types\n", "  - linkml:types\n  - extra_served\n")
    .replace("ExtraPage:", "Shelf:")
    .replace(
        "extra_id:\n        description: Identifier.\n        identifier: true",
        "shelf_id:\n        description: Identifier.\n        identifier: true\n"
        "      page:\n        description: A page of the second served schema.\n"
        "        range: ExtraPage\n        inlined: true",
    )
)


@pytest.mark.spec(
    "rp-generation", "TypeScript targets get the service's types", confidence="medium"
)
def test_a_module_that_names_a_served_type_imports_the_merged_file(
    toy_copy: Path, monkeypatch: pytest.MonkeyPatch
) -> None:  # D-10
    # the served schema lives in another folder, as the toolkit's do: a schema beside the root that
    # names a served module is refused (the reserved names)
    (toy_copy / "served").mkdir()
    (toy_copy / "served" / "extra_served.yaml").write_text(EXTRA_SERVED, encoding="utf-8")
    (toy_copy / "uses_extra.yaml").write_text(
        USES_EXTRA.replace("  - extra_served\n", "  - served/extra_served\n"), encoding="utf-8"
    )
    root = toy_copy / ROOT_SCHEMA
    root.write_text(
        root.read_text(encoding="utf-8").replace("  - books\n", "  - books\n  - uses_extra\n", 1),
        encoding="utf-8",
    )
    served = (*SERVED_SCHEMAS, toy_copy / "served" / "extra_served.yaml")
    monkeypatch.setattr(
        "rdf_persistence_generation.extensions.typescript.served.SERVED_SCHEMAS", served
    )  # X1

    files = {f.name: f.text for f in typescript_render(root)}

    shelf = files["uses_extra.ts"]
    assert 'import type { ExtraPage } from "./rp_service";' in shelf, (
        "the import points at the merged file"
    )
    assert "./extra_served" not in shelf, "no import of a file that is not written"


@pytest.mark.spec(
    "rp-generation",
    "The TypeScript names the family of a served class",
    "a served class with a subclass",
    part=True,
)
def test_a_served_class_with_a_subclass_has_a_family_type(staged: Path) -> None:  # T12, D-9
    books = text(staged, "books")
    assert "export type MagazineFamily = Magazine | SpecialIssue;" in books, (
        "the family lists the class, then its descendants"
    )
    assert "BookFamily" not in books, "a class without descendants has no family type"


def test_an_exactly_one_of_class_is_a_union_of_its_branches(staged: Path) -> None:  # #1058
    access = text(staged, "rp_access")
    assert "export interface GrantBase {" in access, "the fields stay in the base interface"
    assert (
        "export type Grant = GrantBase & ({ role: string; action?: never } "
        "| { action: Action; role?: never });"
    ) in access, "the OpenAPI oneOf, as a union that bars the other branch's slot"


ANY_OF_MODULE = """id: https://example.org/ns/library/reach
name: reach
title: Reach
description: A class reachable by at least one of two slots.
prefixes:
  lib: https://example.org/ns/library#
  linkml: https://w3id.org/linkml/
default_prefix: lib
default_range: string
imports:
  - linkml:types

classes:
  Reach:
    title: Reach
    description: Reachable by mail, phone or both.
    attributes:
      mail: {description: The mail address., range: string}
      phone: {description: The phone number., range: integer}
    any_of:
      - slot_conditions: {mail: {name: mail, required: true}}
      - slot_conditions: {phone: {name: phone, required: true}}
"""


def test_an_any_of_class_is_a_union_that_does_not_bar_the_other_slot(toy_copy: Path) -> None:
    (toy_copy / "reach.yaml").write_text(ANY_OF_MODULE, encoding="utf-8")
    root = toy_copy / ROOT_SCHEMA
    root.write_text(
        root.read_text(encoding="utf-8").replace("  - books\n", "  - books\n  - reach\n", 1),
        encoding="utf-8",
    )
    files = {f.name: f.text for f in typescript_render(root)}
    assert (
        "export type Reach = ReachBase & ({ mail: string } | { phone: number });"
        in (files["reach.ts"])
    ), "at least one branch, none barring the other's slot"


def interface_body(ts: str, name: str) -> str:
    """The text of ``export interface <name>``, from its doc comment to its closing brace."""
    found = re.search(rf"(?:/\*\*[^\n]*\*/\n)?export interface {name} \{{.*?\n\}}", ts, re.DOTALL)
    assert found, f"no interface {name}"
    return found.group(0)


@pytest.mark.spec(
    "rp-generation", "A class names the slots its writes derive", "a part's identifier"
)
def test_a_write_form_asks_only_what_the_client_sends(staged: Path) -> None:  # T8, D-7
    book = interface_body(text(staged, "books"), "BookWrite")
    assert "  id?: string;" in book, "the service mints the identifier"
    assert "  label: string;" in book, "the label is still asked"
    assert "  chapters?: ChapterWrite[];" in book, "a part is sent as its write form"
    assert "derives" not in book, "nothing is derived in the toy"


@pytest.mark.spec("rp-generation", "A class names the slots its writes derive")
def test_a_served_family_has_a_write_family_of_the_write_forms_of_its_kinds(staged: Path) -> None:
    books = text(staged, "books")  # T8, D-7
    assert "export type MagazineWriteFamily = MagazineWrite | SpecialIssueWrite;" in books, (
        "the write family lists the write forms of the kinds"
    )
    assert "BookWriteFamily" not in books, "a class without descendants has no write family"


@pytest.mark.spec("rp-generation", "A class names the slots its writes derive")
def test_a_family_of_a_service_written_root_has_no_write_family(break_toy: Breaker) -> None:
    root = break_toy(
        "books.yaml",
        "      rp_path: magazines\n",
        "      rp_path: magazines\n      rp_writes: service\n",
    )
    books = {f.name: f.text for f in typescript_render(root, folder=Path("ts"))}["books.ts"]
    assert "export type MagazineFamily = Magazine | SpecialIssue;" in books, "its family stays"
    assert "MagazineWrite" not in books, "its kinds are not written by a client"


@pytest.mark.spec("rp-generation", "A class names the slots its writes derive", "a derived label")
def test_a_derived_slot_is_optional_in_the_write_form_and_named_in_its_doc(
    derived_toy: Path,
) -> None:  # T8, D-7, "a derived label"
    books = {f.name: f.text for f in typescript_render(derived_toy, folder=Path("ts"))}["books.ts"]
    book = interface_body(books, "BookWrite")
    assert "  label?: string;" in book, "a derived slot is not asked"
    assert "the service mints the id and derives label." in book, "the doc names the slot"
    assert "  label: string;" in interface_body(books, "Book"), "the class still asks for it"


PART_MODULE = """
id: https://example.org/ns/parts
name: parts
title: Parts
version: "1"
description: A module of parts.
prefixes:
  pa: https://example.org/ns/parts#
  linkml: https://w3id.org/linkml/
default_prefix: pa
default_range: string
imports:
  - linkml:types
  - rdf_persistence/model/rp_core
  - rdf_persistence/model/rp_annotations
classes:
  Part:
    title: Part
    description: A part of a whole.
    mixins: [Described]
"""
WHOLE_MODULE = """
id: https://example.org/ns/whole
name: whole
title: Whole
version: "1"
description: A module whose root owns a part of another module.
prefixes:
  wh: https://example.org/ns/whole#
  linkml: https://w3id.org/linkml/
default_prefix: wh
default_range: string
imports:
  - linkml:types
  - rdf_persistence/model/rp_core
  - rdf_persistence/model/rp_annotations
  - parts
classes:
  Whole:
    title: Whole
    description: A served root that owns parts.
    mixins: [AggregateRoot, Described]
    slots: [pieces]
    annotations:
      rp_path: wholes
      database: tenant
slots:
  pieces:
    title: Pieces
    description: The parts of the whole.
    range: Part
    multivalued: true
    inlined_as_list: true
    annotations:
      owned: true
"""


@pytest.mark.spec("rp-generation", "A class names the slots its writes derive", confidence="medium")
def test_a_write_form_nested_across_modules_is_imported(tmp_path: Path) -> None:  # T8, D-7
    (tmp_path / "parts.yaml").write_text(PART_MODULE, encoding="utf-8")
    (tmp_path / "whole.yaml").write_text(WHOLE_MODULE, encoding="utf-8")
    files = {f.name: f.text for f in typescript_render(tmp_path / "whole.yaml", folder=Path("ts"))}
    assert 'import type { Part, PartWrite } from "./parts";' in files["whole.ts"], (
        "the write form of a part of another module is imported with the part"
    )
    assert "  pieces?: PartWrite[];" in interface_body(files["whole.ts"], "WholeWrite"), (
        "the part is sent as its write form"
    )


MIXIN_FAMILY_SCHEMA = """
id: https://example.org/ns/kin
name: kin
title: Kin
version: "1"
description: A served class and a class that takes it as a mixin.
prefixes:
  ki: https://example.org/ns/kin#
  linkml: https://w3id.org/linkml/
default_prefix: ki
default_range: string
imports:
  - linkml:types
  - rdf_persistence/model/rp_core
  - rdf_persistence/model/rp_annotations
classes:
  Parent:
    title: Parent
    description: A served class.
    mixins: [AggregateRoot, Described]
    annotations:
      rp_path: parents
  Borrower:
    title: Borrower
    description: A served class that takes Parent as a mixin.
    mixins: [Parent]
    annotations:
      rp_path: borrowers
"""


@pytest.mark.spec(
    "rp-generation",
    "The TypeScript names the family of a served class",
    "a class that takes the served class as a mixin",
)
def test_a_class_that_takes_a_served_class_as_a_mixin_joins_its_family_type(
    tmp_path: Path,
) -> None:  # D-9, the mixin rule
    schema = tmp_path / "kin.yaml"
    schema.write_text(MIXIN_FAMILY_SCHEMA, encoding="utf-8")
    files = {f.name: f.text for f in typescript_render(schema, folder=Path("ts"))}
    assert "export type ParentFamily = Parent | Borrower;" in files["kin.ts"], (
        "the mixin user is a member of the family of the class it takes as a mixin"
    )


@pytest.mark.spec(
    "rp-generation",
    "A slot over a class family is typed as its concrete classes",
    "the union in Python, TypeScript and OpenAPI",
)
@pytest.mark.parametrize(
    ("module", "interface", "line"),
    [
        pytest.param(
            "hier_books",
            "Book",
            "  kinds?: (DigitalFormat | PrintFormat | Scan)[];",
            id="an-abstract-range",
        ),
        pytest.param(
            "hier_books",
            "BookWrite",
            "  kinds?: (DigitalFormatWrite | PrintFormatWrite | ScanWrite)[];",
            id="its-write-form-is-the-union-of-the-write-forms",
        ),
        pytest.param(
            "hier_books",
            "Brochure",
            "  kinds?: (DigitalFormat | Scan)[];",
            id="a-slot-usage-narrows-it",
        ),
        pytest.param(
            "hier_books", "Book", "  notes?: (Note | MarginNote)[];", id="a-concrete-range-first"
        ),
        pytest.param("hier_books", "Book", "  lends?: string;", id="a-reference-is-an-iri"),
        pytest.param("hier_books", "Book", "  plaque?: Plaque;", id="a-lone-range-is-unchanged"),
        pytest.param(
            "hier_core",
            "Shelf",
            "  formats?: (DigitalFormat | PrintFormat | Scan)[];",
            id="a-member-of-an-importing-module",
        ),
    ],
)
def test_a_held_slot_over_a_class_family_is_the_union_of_its_members(
    hierarchy_root: Path, module: str, interface: str, line: str
) -> None:  # D-3, "the union in Python, TypeScript and OpenAPI"
    files = {f.name: f.text for f in typescript_render(hierarchy_root, folder=Path("ts"))}
    assert line in interface_body(files[f"{module}.ts"], interface), f"{interface} in {module}"


@pytest.mark.spec(
    "rp-generation",
    "A slot over a class family is typed as its concrete classes",
    "the union in Python, TypeScript and OpenAPI",
)
def test_a_union_member_of_another_module_is_imported(hierarchy_root: Path) -> None:  # D-3
    files = {f.name: f.text for f in typescript_render(hierarchy_root, folder=Path("ts"))}
    imported = re.search(r'import type \{([^}]*)\} from "\./hier_extra";', files["hier_core.ts"])
    assert imported, "the core imports from the module that declares a member"
    assert "DigitalFormat" in imported.group(1), "the member its slot names is imported"


@pytest.mark.spec(
    "rp-generation", "The TypeScript names the family of a served class", confidence="medium"
)
def test_the_families_are_computed_once_per_generator_run() -> None:  # F-S23
    generator = generator_of(MEASURES)
    assert generator.families is generator.families, "a second read recomputed the families"


@pytest.mark.spec(
    "rp-generation",
    "The TypeScript names the family of a served class",
    "a declared name equal to a family type",
)
def test_a_declared_name_equal_to_a_family_type_is_refused(toy_copy: Path) -> None:  # T12, D-9
    books = toy_copy / "books.yaml"
    books.write_text(
        books.read_text(encoding="utf-8").replace(
            "  SpecialIssue:\n",
            "  MagazineFamily:\n    description: A class named like a family type.\n"
            "  SpecialIssue:\n",
            1,
        ),
        encoding="utf-8",
    )
    with pytest.raises(SchemaGenerationError) as refused:
        typescript_render(toy_copy / ROOT_SCHEMA)
    message = str(refused.value)
    assert "MagazineFamily" in message, "the declared name is named"
    assert "Magazine" in message.replace("MagazineFamily", ""), "the served class is named"


@pytest.mark.parametrize(
    "line",
    [
        "filters?: Filter[];",
        "conditions?: Condition[];",
        "caller_access: CallerAccess;",
        "iri_policy?: IriPolicy;",
    ],
)
def test_an_inlined_class_range_names_its_interface(staged: Path, line: str) -> None:
    assert line in text(staged, "rp_service"), f"{line!r} is missing: an inlined class is a string"


@pytest.mark.spec("rp-generation", confidence="medium")
def test_the_served_schemas_are_built_once_per_process() -> None:
    served = tuple(SERVED_SCHEMAS)
    first = _served_modules(served)
    second = _served_modules(served)
    assert first is second, (
        "a second call rebuilt the served schemas' modules instead of reusing them"
    )
    assert isinstance(first[0], tuple), "the cached names are mutable; a caller could change them"


# --- decimal and float are strings, double a number (langstring-support PD-5, PD-6, PD-8) ----------

MEASURES = Path(__file__).parents[2] / "fixtures" / "measures" / "measures.yaml"


@pytest.mark.spec(
    "rp-generation", "A decimal number has one form in JSON and TypeScript", confidence="medium"
)
@pytest.mark.parametrize(
    ("type_name", "expected"),
    [
        pytest.param("integer", "number", id="integer"),
        pytest.param("double", "number", id="double"),
        pytest.param("decimal", "string", id="decimal"),
        pytest.param("float", "string", id="float"),
        pytest.param("boolean", "boolean", id="boolean"),
        pytest.param("string", "string", id="string"),
        pytest.param("date", "string", id="date"),
        pytest.param(None, "string", id="no-range"),
    ],
)
def test_a_scalar_type_follows_the_xsd_type_of_its_uri(
    type_name: str | None, expected: str
) -> None:
    generator = generator_of(MEASURES)
    assert generator._scalar(type_name) == expected, f"the TypeScript type of {type_name}"


@pytest.mark.spec(
    "rp-generation",
    "A decimal number has one form in JSON and TypeScript",
    "reading the three ranges",
    part=True,
)
def test_the_three_ranges_read_as_string_string_number() -> None:
    files = {f.name: f.text for f in typescript_render(MEASURES, folder=Path("ts"))}
    lines = files["measures.ts"].splitlines()
    assert "  dec?: string;" in lines, "a decimal is a string"
    assert "  flt?: string;" in lines, "a float is a string"
    assert "  dbl?: number;" in lines, "a double is a number"


DERIVED_SCHEMA = """
id: https://example.org/ns/derived
name: derived
title: Derived
version: "1"
description: Types derived from decimal and float.
prefixes:
  de: https://example.org/ns/derived#
  linkml: https://w3id.org/linkml/
default_prefix: de
default_range: string
imports:
  - linkml:types
  - rdf_persistence/model/rp_core
  - rdf_persistence/model/rp_annotations
types:
  money:
    typeof: decimal
    description: An amount of money.
  ratio:
    typeof: float
    description: A share.
classes:
  Derived:
    title: Derived
    description: A class with derived types.
    mixins: [AggregateRoot, Described]
    slots: [price, share]
    annotations:
      rp_path: derived
slots:
  price:
    title: Price
    description: The price.
    range: money
  share:
    title: Share
    description: The share.
    range: ratio
"""


@pytest.mark.spec(
    "rp-generation",
    "A decimal number has one form in JSON and TypeScript",
    "a type derived from decimal, and the property's text",
    part=True,
)
def test_a_type_derived_from_decimal_or_float_is_a_string(tmp_path: Path) -> None:
    schema = tmp_path / "derived.yaml"
    schema.write_text(DERIVED_SCHEMA, encoding="utf-8")
    files = {f.name: f.text for f in typescript_render(schema, folder=Path("ts"))}
    lines = files["derived.ts"].splitlines()
    assert "  price?: string;" in lines, "a type derived from decimal is a string"
    assert "  share?: string;" in lines, "a type derived from float is a string"


# --- a language string is an inline value object (langstring-support PD-13, P-4) -------------------

LANG_SCHEMA = """
id: https://example.org/ns/many
name: many
title: Many
version: "1"
description: Language strings.
prefixes:
  ma: https://example.org/ns/many#
  linkml: https://w3id.org/linkml/
default_prefix: ma
default_range: string
imports:
  - linkml:types
  - rdf_persistence/model/rp_core
  - rdf_persistence/model/rp_annotations
classes:
  Many:
    title: Many
    description: Many labels.
    mixins: [AggregateRoot, Described]
    slots: [caption, captions, name]
    annotations:
      rp_path: many
slots:
  caption:
    title: Caption
    description: A caption.
    range: lang_string
  captions:
    title: Captions
    description: Captions.
    range: lang_string
    multivalued: true
  name:
    title: Name
    description: A name.
    range: string
"""
LANG_OBJECT = '{ "@value": string; "@language": string }'


@pytest.mark.spec(
    "rp-generation",
    "A slot can hold language-tagged strings",
    "the generated targets of a language-string slot",
    part=True,
)
@pytest.mark.parametrize(
    ("slot", "expected"),
    [
        pytest.param("caption", f"  caption?: {LANG_OBJECT};", id="single"),
        pytest.param("captions", f"  captions?: {LANG_OBJECT}[];", id="multivalued"),
        pytest.param("name", "  name?: string;", id="string-stays-string"),
    ],
)
def test_a_language_string_slot_is_an_inline_value_object(
    tmp_path: Path, slot: str, expected: str
) -> None:
    schema = tmp_path / "many.yaml"
    schema.write_text(LANG_SCHEMA, encoding="utf-8")
    files = {f.name: f.text for f in typescript_render(schema, folder=Path("ts"))}
    assert expected in files["many.ts"].splitlines(), f"the TypeScript field {slot}"
