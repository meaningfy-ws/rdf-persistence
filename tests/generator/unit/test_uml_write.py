"""TC-10 (write part): the files, the sorted report, the stale-file line, the byte-identical rerun (PD-22, I-2)."""

import errno
import os
from collections.abc import Callable
from pathlib import Path

import pytest
import yaml
from linkml_runtime.linkml_model.meta import Annotation, ClassDefinition, SchemaDefinition

from rdf_persistence.access.domain.generated.rp_access import PolicyDocument
from rdf_persistence.core.domain.exceptions import InvalidRoleDefinition, InvalidWorkflow
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence_generation.exceptions import OutputError, StagedFileRefused
from rdf_persistence_generation.generated.rp_generation import (
    CheckProblem,
    GenerationManifest,
    ManifestEntry,
    ReportKind,
)
from rdf_persistence_generation.manifest import MANIFEST_NAME
from rdf_persistence_generation.model_behaviour import policy_of, workflows_of
from rdf_persistence_generation.problems import format_problem, format_problems
from rdf_persistence_generation.uml.adapters import staged_behaviour
from rdf_persistence_generation.uml.adapters import write as write_module
from rdf_persistence_generation.uml.adapters.write import write
from tests.generator.uml_model import (
    BOOK,
    Converted,
    klass,
    model,
    object_,
    run,
)

from .uml_write_rows import (
    LIBRARY,
    ROLE_DEFINITION,
    ROOT,
    _loan,
    _report,
    _schemas,
    _write,
)

pytestmark = pytest.mark.spec(
    "rp-uml-import", "A UML class model converts to toolkit-conformant LinkML"
)


def _files(folder: Path) -> dict[str, bytes]:
    return {file.name: file.read_bytes() for file in sorted(folder.iterdir())}


def test_each_schema_and_the_report_are_written(tmp_path: Path) -> None:
    write(_schemas(), _report(), tmp_path, ROOT)

    files = _files(tmp_path)
    assert sorted(files) == [
        "lib.uml-report.txt",
        "lib_books.yaml",
        "lib_shelves.yaml",
    ], f"one file per schema and the report: {sorted(files)}"
    assert b"name: lib_books" in files["lib_books.yaml"], "lib_books.yaml holds the books schema"
    assert b"name: lib_shelves" in files["lib_shelves.yaml"], "lib_shelves.yaml holds shelves"


def test_the_report_is_sorted_and_prints_kinds_with_a_dash(tmp_path: Path) -> None:
    write(_schemas(), _report(), tmp_path, ROOT)

    text = (tmp_path / "lib.uml-report.txt").read_text(encoding="utf-8")
    assert text == "no-note\tlib:Book\tno note\nnot-generated\tlib:Shelf\tstereotype\n", repr(text)


@pytest.mark.spec(
    "rp-uml-import", "A UML class model converts to toolkit-conformant LinkML", "stable output"
)
def test_a_second_run_is_byte_identical(tmp_path: Path) -> None:
    write(_schemas(), _report(), tmp_path, ROOT)
    first = _files(tmp_path)

    write(_schemas(), list(reversed(_report())), tmp_path, ROOT)

    assert _files(tmp_path) == first, (
        "the second run, even with the report reversed, changes no byte"
    )


def test_a_file_this_run_did_not_write_is_kept_and_reported_stale(tmp_path: Path) -> None:
    (tmp_path / "lib_old.yaml").write_text("name: lib_old\n", encoding="utf-8")

    added = write(_schemas(), _report(), tmp_path, ROOT)

    assert (tmp_path / "lib_old.yaml").read_text(encoding="utf-8") == "name: lib_old\n", (
        "the stale file is kept as it was"
    )
    assert [(line.report_kind, line.element) for line in added] == [
        (ReportKind.STALE_FILE, "lib_old.yaml")
    ], f"the stale file is reported: {added}"
    text = (tmp_path / "lib.uml-report.txt").read_text(encoding="utf-8")
    assert "stale-file\tlib_old.yaml\t" in text, f"the report file names it: {text!r}"


def test_a_written_file_is_not_stale_on_a_rerun(tmp_path: Path) -> None:
    write(_schemas(), _report(), tmp_path, ROOT)

    assert write(_schemas(), _report(), tmp_path, ROOT) == [], "the files it wrote are not stale"


def test_a_file_outside_the_root_pattern_is_untouched_and_not_reported(tmp_path: Path) -> None:
    (tmp_path / "notes.yaml").write_text("keep: me\n", encoding="utf-8")
    (tmp_path / "other_x.yaml").write_text("keep: me\n", encoding="utf-8")

    added = write(_schemas(), _report(), tmp_path, ROOT)

    report = (tmp_path / "lib.uml-report.txt").read_text(encoding="utf-8")
    assert added == [], f"no file is reported stale: {added}"
    assert (tmp_path / "notes.yaml").read_text(encoding="utf-8") == "keep: me\n", "notes kept"
    assert "notes.yaml" not in report, "notes.yaml is not in the report"
    assert "other_x.yaml" not in report, "other_x.yaml is not in the report"


def test_the_temporary_folder_is_gone_afterwards(tmp_path: Path) -> None:
    out = tmp_path / "out"

    write(_schemas(), _report(), out, ROOT)

    assert sorted(path.name for path in tmp_path.iterdir()) == ["out"], "no temp folder is left"


def test_an_output_folder_that_does_not_exist_is_created(tmp_path: Path) -> None:
    out = tmp_path / "deep" / "out"

    write(_schemas(), [], out, ROOT)

    assert (out / "lib.uml-report.txt").read_text(encoding="utf-8") == "", "an empty report file"


def test_problems_print_sorted_one_line_each() -> None:
    problems = [
        CheckProblem(rule="no_rule", element="lib:B", message="second"),
        CheckProblem(rule="class_iri", element="lib:A", message="first"),
    ]

    assert format_problems(problems) == "\n".join(
        sorted(format_problem(problem) for problem in problems)
    ), "one line per problem, sorted"


# --- the roles file (PD-3, PD-4, PD-6, PD-8) -----------------------------------------------------


def _role(object_id: int, name: str, role: str, level: str, actions: str):
    return object_(
        object_id,
        name,
        ROLE_DEFINITION,
        ("role", role),
        ("level", level),
        ("actions", actions),
    )


def _drawn(*objects) -> Converted:
    uml = model(
        klass(BOOK, "lib:Book"), klass(ROLE_DEFINITION, "rp:RoleDefinition"), objects=objects
    )
    converted = run(uml, root_name=ROOT)
    assert converted.problems == [], converted.problem_texts()
    return converted


def _two_roles() -> Converted:
    return _drawn(
        _role(1, "writer", "writer", "tenant", "read, modify"),
        _role(2, "reader at tenant", "reader", "tenant", "read"),
        _role(3, "reader at aggregate", "reader", "aggregate", "read"),
    )


LOAN_ROLES = [
    {"role": "auditor", "level": "tenant", "actions": ["read"]},
    {"role": "librarian", "level": "tenant", "actions": ["read"]},
    {"role": "reader", "level": "tenant", "actions": ["read"]},
]


def _annotations(converted: Converted) -> dict[str, object]:
    """The root schema's annotations as plain data, ``tag`` to value."""
    return {tag: converted.annotation_value(tag) for tag in converted.schemas[ROOT].annotations}


@pytest.mark.spec(
    "rp-uml-import", "Role definitions drawn in UML convert to the schema's policy", "three roles"
)
def test_the_roles_and_the_workflow_are_annotations_of_the_root_and_no_file_is_written(
    tmp_path: Path,
) -> None:  # TC-2.4-1
    converted = _loan()

    _write(converted, tmp_path)

    found = _annotations(converted)
    assert found["rp_policy"] == {"roles": LOAN_ROLES}, "three roles, sorted by role and level"
    assert found["rp_workflows"] == [yaml.safe_load(LOAN_YAML)], "the loan workflow, as the design"
    assert converted.files == {}, "no roles or workflow file is handed to the writer"
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "lib.uml-report.txt",
        "lib.yaml",
        "lib_library.yaml",
    ], "the schemas and the report: no roles file, no workflows folder"


def test_the_annotations_are_the_tag_value_form_and_load_back_equal(tmp_path: Path) -> None:
    converted = _loan()
    _write(converted, tmp_path)  # TC-2.4-5

    document = yaml.safe_load((tmp_path / "lib.yaml").read_text(encoding="utf-8"))["annotations"]
    view = load_schema(tmp_path / "lib.yaml")

    assert set(document["rp_policy"]) == {"tag", "value"}, f"explicit tag and value: {document}"
    assert set(document["rp_workflows"]) == {"tag", "value"}, f"explicit tag and value: {document}"
    assert policy_of(view) == PolicyDocument(roles=LOAN_ROLES), "the loaded policy is the converted"
    assert [w.workflow_name for w in workflows_of(view)] == ["loan"], "and its workflow"


@pytest.mark.spec(
    "rp-uml-import", "A model without roles or workflows converts as before", "nothing drawn"
)
def test_no_role_object_and_no_statechart_annotate_nothing(tmp_path: Path) -> None:
    converted = _drawn()  # TC-2.4-4

    _write(converted, tmp_path)

    assert converted.files == {}, "nothing drawn, nothing to write"
    assert _annotations(converted) == {}, "the root schema holds no behaviour annotation"
    assert "rp_" not in (tmp_path / "lib.yaml").read_text(encoding="utf-8"), "none in the file"


@pytest.mark.spec("rp-uml-import", "Role definitions drawn in UML convert to the schema's policy")
def test_a_second_run_with_roles_and_a_workflow_is_byte_identical(tmp_path: Path) -> None:
    _write(_loan(), tmp_path)
    first = _files(tmp_path)

    _write(_loan(), tmp_path)

    assert _files(tmp_path) == first, "the second run changes no byte"


OLD_ROLES = "library.roles.yaml"
OLD_WORKFLOW = "workflows/review.workflow.yaml"


def _earlier_run(out: Path) -> None:
    (out / "workflows").mkdir(parents=True)
    (out / OLD_ROLES).write_text("[]\n", encoding="utf-8")
    (out / OLD_WORKFLOW).write_text("keep: me\n", encoding="utf-8")


@pytest.mark.spec(
    "rp-uml-import",
    "Role definitions drawn in UML convert to the schema's policy",
    "files an earlier conversion wrote",
)
@pytest.mark.parametrize("drawn", [_loan, _drawn], ids=["a-model-that-draws-roles", "draws-none"])
def test_the_files_of_an_earlier_conversion_are_reported_and_kept(
    tmp_path: Path, drawn: Callable[[], Converted]
) -> None:  # TC-2.4-6
    _earlier_run(tmp_path)

    added = _write(drawn(), tmp_path)

    assert [(line.report_kind, line.element) for line in added] == [
        (ReportKind.STALE_FILE, OLD_ROLES),
        (ReportKind.STALE_FILE, OLD_WORKFLOW),
    ], f"both files are reported: {added}"
    assert all("delete it" in line.message for line in added), f"the message: {added}"
    assert (tmp_path / OLD_ROLES).exists(), "the roles file is kept"
    assert (tmp_path / OLD_WORKFLOW).exists(), "the workflow file is kept"


def test_the_outputs_a_manifest_in_out_records_are_not_stale(tmp_path: Path) -> None:
    out = tmp_path / "pkg" / "gen"  # a target's Python folder under the pyproject folder
    (tmp_path / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
    _earlier_run(out)  # TC-2.4-7
    manifest = GenerationManifest(  # recorded as the generator does: from the pyproject folder
        linkml="1.0",
        outputs=[
            ManifestEntry(path=f"pkg/gen/{name}", sha256="0" * 64)
            for name in (OLD_ROLES, OLD_WORKFLOW)
        ],
    )
    (out / MANIFEST_NAME).write_text(manifest.model_dump_json(), encoding="utf-8")

    added = _write(_loan(), out)

    assert added == [], f"files the generator wrote are not stale: {added}"


@pytest.mark.spec("rp-uml-import", "Role definitions drawn in UML convert to the schema's policy")
def test_a_staged_file_the_loader_refuses_moves_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(path: Path):
        raise InvalidRoleDefinition(f"{path.name}: entry 1: refused")

    monkeypatch.setattr(staged_behaviour, "load_policy", refuse)  # X3
    out = tmp_path / "out"
    out.mkdir()
    (out / "lib_main.yaml").write_text("kept: yes\n", encoding="utf-8")

    with pytest.raises(StagedFileRefused, match="lib.roles.yaml: entry 1: refused"):
        _write(_two_roles(), out)

    assert sorted(file.name for file in out.iterdir()) == ["lib_main.yaml"], "nothing was moved"
    assert (out / "lib_main.yaml").read_text(encoding="utf-8") == "kept: yes\n"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["out"], "no temp folder is left"


# --- the workflow files (PD-4, PD-6, PD-8) -------------------------------------------------------

LOAN_YAML = f"""\
id: {LIBRARY}loan
workflow_name: loan
workflow_states:
- approved
- refused
- requested
- returned
initial_state: requested
workflow_transitions:
- from_state: approved
  to_state: returned
  transition_roles:
  - librarian
  - reader
- from_state: refused
  to_state: requested
  transition_roles:
  - reader
- from_state: requested
  to_state: approved
  transition_roles:
  - librarian
- from_state: requested
  to_state: refused
  transition_roles:
  - librarian
  comment_required: true
"""


@pytest.mark.spec(
    "rp-uml-import",
    "Workflows drawn as state machines convert to the schema's workflows",
    "a workflow the service would refuse",
)
def test_a_staged_workflow_the_loader_refuses_moves_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(path: Path):
        raise InvalidWorkflow(f"{path.name}: refused")

    monkeypatch.setattr(staged_behaviour, "load_workflow", refuse)  # X3
    out = tmp_path / "out"
    out.mkdir()

    with pytest.raises(StagedFileRefused, match="loan.workflow.yaml: refused"):
        _write(_loan(), out)

    assert list(out.iterdir()) == [], "nothing was moved"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["out"], "no temp folder is left"


# --- the write fails or is interrupted (PD-3, DEC-4, G-3) ----------------------------------------


def _full_disk_on_the_second_move():
    """A move that works once, then fails as a full disk, naming the target it was moving to."""
    calls: list[Path] = []

    def move(source: Path, target: Path) -> None:
        calls.append(target)
        if len(calls) == 2:
            raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC), str(target))
        os.replace(source, target)

    return move, calls


@pytest.mark.spec(
    "rp-uml-import",
    "The model is read without change and the output is written whole or visibly not",
    "an interrupted write",
)
def test_a_failed_move_leaves_no_report_and_names_the_file(tmp_path: Path) -> None:
    clean = tmp_path / "clean"
    write(_schemas(), _report(), clean, ROOT)
    out = tmp_path / "out"
    write(_schemas(), [], out, ROOT)  # a previous run, with its report
    assert (out / "lib.uml-report.txt").exists(), "the previous run left a report"
    move, calls = _full_disk_on_the_second_move()

    with pytest.raises(OutputError) as raised:
        write(_schemas(), _report(), out, ROOT, move=move)

    assert raised.value.path == calls[1], f"the error names the failing target: {raised.value.path}"
    assert raised.value.reason == os.strerror(errno.ENOSPC), raised.value.reason
    assert not (out / "lib.uml-report.txt").exists(), "an interrupted write leaves no report"
    assert [path.name for path in out.iterdir() if path.name.startswith(".")] == [], (
        "the staging folder is gone"
    )
    write(_schemas(), _report(), out, ROOT)
    assert _files(out) == _files(clean), "a re-run writes the bytes of a clean run"


@pytest.mark.spec(
    "rp-uml-import",
    "The model is read without change and the output is written whole or visibly not",
)
def test_staging_happens_inside_out(tmp_path: Path) -> None:
    out = tmp_path / "out"
    seen: list[Path] = []

    def move(source: Path, target: Path) -> None:
        seen.append(source)
        os.replace(source, target)

    write(_schemas(), _report(), out, ROOT, move=move)

    assert seen, "something was moved"
    assert all(out in source.parents for source in seen), f"staged inside out: {seen}"
    assert seen[-1].name == "lib.uml-report.txt", "the report is moved last"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["out"], "nothing beside out"


@pytest.mark.spec(
    "rp-uml-import",
    "The model is read without change and the output is written whole or visibly not",
)
def test_a_left_staging_folder_is_reported_not_deleted(tmp_path: Path) -> None:
    left = tmp_path / f"{write_module.STAGING_PREFIX}abc123"
    left.mkdir()
    (left / "lib_books.yaml").write_text("half: written\n", encoding="utf-8")

    added = write(_schemas(), _report(), tmp_path, ROOT)

    assert [(line.report_kind, line.element, line.message) for line in added] == [
        (ReportKind.STALE_FILE, left.name, "left by an interrupted run; delete it")
    ], f"the left folder is reported, not the run's own staging: {added}"
    assert (left / "lib_books.yaml").exists(), "and never deleted"


@pytest.mark.spec(
    "rp-uml-import",
    "The model is read without change and the output is written whole or visibly not",
    "an output folder that cannot be written",
)
def test_an_output_folder_that_is_a_file_is_an_output_error(tmp_path: Path) -> None:
    out = tmp_path / "out"
    out.write_text("not a folder", encoding="utf-8")

    with pytest.raises(OutputError) as raised:
        write(_schemas(), _report(), out, ROOT)

    assert raised.value.path == out, f"the error names --out: {raised.value.path}"


# --- the whole-model start-up check (PD-4, DEC-3) ------------------------------------------------

SHARED_IRI = f"{LIBRARY}Loanable"


def _workflow(name: str) -> dict[str, object]:
    return {
        "id": f"{LIBRARY}{name}",
        "workflow_name": name,
        "workflow_states": ["open"],
        "initial_state": "open",
    }


def _class(name: str, workflow: str) -> ClassDefinition:
    return ClassDefinition(
        name=name,
        class_uri=SHARED_IRI if name in ("First", "Second") else f"{LIBRARY}{name}",
        annotations={"workflow": workflow},
    )


def _root_schema(*classes: ClassDefinition) -> SchemaDefinition:
    return SchemaDefinition(
        id=LIBRARY.rstrip("/"),
        name=ROOT,
        prefixes={"lib": LIBRARY},
        default_prefix="lib",
        classes={each.name: each for each in classes},
    )


def _with_behaviour(schema: SchemaDefinition, *workflows: str) -> SchemaDefinition:
    """``schema`` annotated with one role and the named workflows, in D-5's ``tag``/``value`` form."""
    schema.annotations["rp_policy"] = Annotation(
        tag="rp_policy",
        value={"roles": [{"role": "librarian", "level": "tenant", "actions": ["read"]}]},
    )
    if workflows:
        schema.annotations["rp_workflows"] = Annotation(
            tag="rp_workflows", value=[_workflow(name) for name in workflows]
        )
    return schema


@pytest.mark.spec(
    "rp-uml-import",
    "Workflows drawn as state machines convert to the schema's workflows",
    confidence="medium",
)
def test_the_start_up_check_refuses_a_staged_workflow(tmp_path: Path) -> None:
    out = tmp_path / "out"
    schema = _root_schema(_class("First", "loan"), _class("Second", "return"))

    with pytest.raises(StagedFileRefused) as raised:  # TC-2.4-3
        write([_with_behaviour(schema, "loan", "return")], [], out, ROOT)

    text = str(raised.value)
    assert text.startswith("the written files would stop the service: "), text
    assert "class Second" in text, f"the class _by_iri reports: {text}"
    assert SHARED_IRI in text, f"the shared class IRI: {text}"
    assert "'loan'" in text, f"the first workflow: {text}"
    assert "'return'" in text, f"the second workflow: {text}"
    assert ".uml-write-" not in text, f"no staging path: {text}"
    assert list(out.iterdir()) == [], "nothing was moved and no staging folder is left"


def _module(name: str, other: str, klass_: ClassDefinition) -> SchemaDefinition:
    """A module that imports ``other``, which imports it back (a cycle of two modules)."""
    return SchemaDefinition(
        id=f"{LIBRARY}{name}",
        name=name,
        prefixes={"lib": LIBRARY},
        default_prefix="lib",
        imports=[other],
        classes={klass_.name: klass_},
    )


@pytest.mark.spec(
    "rp-uml-import", "Workflows drawn as state machines convert to the schema's workflows"
)
def test_the_start_up_check_loads_modules_that_import_each_other(tmp_path: Path) -> None:
    """RISK-6: ``load_schema`` follows a cyclic import to the classes of both modules."""
    out = tmp_path / "out"
    books = _module(f"{ROOT}_books", f"{ROOT}_shelves", _class("First", "loan"))
    shelves = _module(f"{ROOT}_shelves", f"{ROOT}_books", _class("Second", "return"))
    root = _with_behaviour(_root_schema(), "loan", "return")
    root.imports = [books.name, shelves.name]

    with pytest.raises(StagedFileRefused) as raised:
        write([root, books, shelves], [], out, ROOT)

    text = str(raised.value)
    assert text.startswith("the written files would stop the service: "), text
    assert "'loan'" in text, f"the workflow of the first module's class: {text}"
    assert "'return'" in text, f"the workflow of the second module's class: {text}"
    assert SHARED_IRI in text, f"the shared class IRI: {text}"
    assert list(out.iterdir()) == [], "nothing was moved and no staging folder is left"


@pytest.mark.spec(
    "rp-uml-import",
    "The model is read without change and the output is written whole or visibly not",
    confidence="medium",
)
def test_a_refusal_naming_a_file_names_it_under_out(tmp_path: Path) -> None:
    out = tmp_path / "out"
    schema = _root_schema(_class("Lonely", "missing"))

    with pytest.raises(StagedFileRefused) as raised:
        write([_with_behaviour(schema, "loan", "return")], [], out, ROOT)

    text = str(raised.value)
    assert "class Lonely names workflow 'missing'" in text, text
    for name in ("loan", "return"):
        assert f"{out}/workflows/{name}.workflow.yaml" in text, f"listed under out: {text}"
    assert ".uml-write-" not in text, f"no staging path: {text}"


@pytest.mark.spec("rp-uml-import", "A converted schema names the package it is generated into")
@pytest.mark.parametrize(
    ("python_package", "expected"),
    [("app.domain", "app.domain"), (None, None)],
    ids=["given-annotates-root-and-modules", "absent-annotates-nothing"],
)
def test_the_python_package_setting_annotates_the_root_and_every_module(
    python_package: str | None, expected: str | None
) -> None:
    converted = run(model(klass(BOOK, "lib:Book")), python_package=python_package)

    assert sorted(converted.schemas) == ["app", "app_library"], "a root and one module"
    for name, schema in converted.schemas.items():
        found = schema.annotations.get("python_package")
        assert (found.value if found else None) == expected, f"{name}: {schema.annotations}"


@pytest.mark.spec(
    "rp-uml-import", "A model without roles or workflows converts as before", confidence="medium"
)
@pytest.mark.parametrize(
    ("workflows", "loaded"),
    [
        ((), False),
        (("loan",), True),
    ],
    ids=["no-workflow-loads-no-schema", "a-workflow-loads-the-root-schema"],
)
def test_a_run_without_workflows_loads_no_schema(
    tmp_path: Path, workflows: tuple[str, ...], loaded: bool
) -> None:
    seen: list[Path] = []

    def load(path: Path):
        seen.append(path)
        return load_schema(path)

    out = tmp_path / "out"

    root = _with_behaviour(_root_schema(_class("Loan", "loan")), *workflows)

    write([root], [], out, ROOT, load_view=load)

    assert bool(seen) == loaded, f"the schema loads only for a workflow: {seen}"
    assert [path.name for path in seen] == (["lib.yaml"] if loaded else []), seen
