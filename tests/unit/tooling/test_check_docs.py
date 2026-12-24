"""The checks of docs/tools/check_docs.py: consumer terms (PD-20), the testkit names, the mermaid
pin and every link resolving to a page and an anchor (documentation-improvements DEC-7)."""

import importlib.util
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec("rp-developer-checks", confidence="medium")

_SPEC = importlib.util.spec_from_file_location(
    "check_docs", Path(__file__).resolve().parents[3] / "docs/tools/check_docs.py"
)
assert _SPEC, "the check script was found"
assert _SPEC.loader, "the check script has a loader"
check_docs = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(check_docs)

# Built from parts so this file does not trip the scan itself.
_TERM = "M" + "WB"


@pytest.mark.spec("rp-package-boundaries", "The toolkit depends on no consumer")
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (f"see the {_TERM} adapter", 1),
        (f"{_TERM}2 is a different word", 0),
        ("a toy library book", 0),
    ],
)
def test_forbidden_in_reports_whole_word_terms(tmp_path, monkeypatch, text, expected):
    monkeypatch.setattr(check_docs, "ROOT", tmp_path)
    planted = tmp_path / "rdf_persistence" / "planted.py"
    planted.parent.mkdir()
    planted.write_text(text)

    errors = check_docs.forbidden_in([planted])

    assert len(errors) == expected, errors


@pytest.mark.spec(
    "rp-package-boundaries",
    "The toolkit depends on no consumer",
    "a consumer term in an architecture page",
)
@pytest.mark.parametrize(
    ("folder", "reported"),
    [("reference", True), ("background", False)],
)
def test_forbidden_terms_are_read_in_every_page_but_the_background(
    tmp_path, monkeypatch, folder, reported
):
    monkeypatch.setattr(check_docs, "ROOT", tmp_path)
    monkeypatch.setattr(check_docs, "MODULE", tmp_path / "docs/modules/ROOT")
    page = tmp_path / "docs/modules/ROOT/pages" / folder / "planted.adoc"
    page.parent.mkdir(parents=True)
    page.write_text(f"see the {_TERM} adapter")

    errors = check_docs.check_forbidden_terms()

    assert bool(errors) is reported, f"{folder}: reported={reported}, errors {errors}"


@pytest.mark.spec("rp-package-boundaries", "The toolkit depends on no consumer")
def test_code_files_scans_the_package_and_the_tests(tmp_path, monkeypatch):
    monkeypatch.setattr(check_docs, "ROOT", tmp_path)
    for rel in ["rdf_persistence/a.py", "tests/b.yaml", "tests/__pycache__/c.py", "docs/d.py"]:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("")

    found = {f.relative_to(tmp_path).as_posix() for f in check_docs.code_files()}

    assert found == {"rdf_persistence/a.py", "tests/b.yaml"}, (
        "both the package and the test files are found"
    )


@pytest.mark.spec("rp-package-boundaries", "The toolkit depends on no consumer")
@pytest.mark.parametrize(
    ("rel", "scanned"),
    [
        ("examples/toy-library/app.py", True),
        ("examples/toy-library/.venv/lib/site.py", False),
        ("tests/fixtures/library/web/src/App.tsx", True),
        ("tests/fixtures/library/web/src/types.ts", True),
        ("tests/fixtures/library/web/node_modules/x.py", False),
        ("tests/fixtures/library/web/node_modules/pkg/index.ts", False),
        ("tests/fixtures/library/web/node_modules/pkg/package.json", False),
        ("examples/x/web/src/b.ts", True),
        ("examples/x/web/node_modules/p/a.ts", False),
    ],
)
def test_code_files_scans_the_examples_but_not_their_virtualenv(
    tmp_path, monkeypatch, rel, scanned
):
    monkeypatch.setattr(check_docs, "ROOT", tmp_path)
    (tmp_path / rel).parent.mkdir(parents=True)
    (tmp_path / rel).write_text("")

    found = {f.relative_to(tmp_path).as_posix() for f in check_docs.code_files()}

    assert (rel in found) is scanned, f"{rel}: scanned={scanned}, found {found}"


def _testkit_with_page(tmp_path, monkeypatch, page_text):
    """A tmp repo whose testkit exports `exported`, plus a testing page with `page_text`."""
    monkeypatch.setattr(check_docs, "ROOT", tmp_path)
    monkeypatch.setattr(check_docs, "MODULE", tmp_path / "docs")
    testkit = tmp_path / "rdf_persistence" / "testkit"
    (testkit / "containers").mkdir(parents=True)
    (testkit / "__init__.py").write_text('__all__ = ["exported"]\n')
    (testkit / "containers" / "__init__.py").write_text("")
    (testkit / "bootstrap.py").write_text("")
    page = tmp_path / "docs" / "pages" / "develop" / "testing.adoc"
    page.parent.mkdir(parents=True)
    page.write_text(page_text)


@pytest.mark.spec(
    "rp-developer-checks",
    "The testing checklist names only public helpers",
    "a helper the testkit does not export",
)
@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("use `testkit.exported`", 0),
        ("use `testkit.some_helper`", 1),
        ("see `testkit.containers.fixtures`", 0),
        ("see `testkit.bootstrap`", 0),
    ],
)
def test_testkit_names_must_be_exported_or_a_submodule(tmp_path, monkeypatch, text, expected):
    _testkit_with_page(tmp_path, monkeypatch, text)

    errors = check_docs.check_testkit_names()

    assert len(errors) == expected, errors
    assert all("some_helper" in e for e in errors), "each error names the helper"


@pytest.mark.spec("rp-developer-checks", "The testing checklist names only public helpers")
def test_a_testkit_without_all_is_reported_as_such_not_as_every_name_unexported(
    tmp_path, monkeypatch
):
    _testkit_with_page(tmp_path, monkeypatch, "use `testkit.exported` and `testkit.other`")
    (tmp_path / "rdf_persistence/testkit/__init__.py").write_text("")

    errors = check_docs.check_testkit_names()

    assert len(errors) == 1, errors
    assert "__all__" in errors[0], "the error says there is no __all__"
    assert "not exported" not in errors[0], "the error does not say names are unexported"


def _repo_with_pin(tmp_path, monkeypatch, pinned: str, served: list[str]):
    """A tmp repo whose Makefile pins `pinned` and whose playbooks serve the `served` versions."""
    monkeypatch.setattr(check_docs, "ROOT", tmp_path)
    (tmp_path / "Makefile").write_text(f"MERMAID_VERSION = {pinned}\n")
    (tmp_path / "docs").mkdir()
    for i, version in enumerate(served):
        url = f"https://cdn.jsdelivr.net/npm/mermaid@{version}/dist/mermaid.esm.min.mjs"
        (tmp_path / "docs" / f"antora-playbook{i}.yml").write_text(f"mermaid_library_url: {url}\n")


@pytest.mark.spec("rp-developer-checks", "The docs' diagrams render with the site's mermaid")
def test_playbooks_serving_the_pinned_mermaid_pass(tmp_path, monkeypatch):
    _repo_with_pin(tmp_path, monkeypatch, "12.3.0", ["12.3.0", "12.3.0"])

    assert check_docs.check_mermaid_pin() == [], "pinned playbooks pass"


@pytest.mark.spec(
    "rp-developer-checks",
    "The docs' diagrams render with the site's mermaid",
    "a playbook loads another mermaid",
)
@pytest.mark.parametrize("other", ["10", "12.3.1", "12"])
def test_a_playbook_serving_another_mermaid_fails(tmp_path, monkeypatch, other):
    _repo_with_pin(tmp_path, monkeypatch, "12.3.0", ["12.3.0", other])

    assert len(check_docs.check_mermaid_pin()) == 1, "exactly one playbook is reported"


@pytest.mark.spec("rp-developer-checks", "The docs' diagrams render with the site's mermaid")
def test_a_makefile_without_a_mermaid_pin_fails(tmp_path, monkeypatch):
    _repo_with_pin(tmp_path, monkeypatch, "12.3.0", ["12.3.0"])
    (tmp_path / "Makefile").write_text("all:\n")

    assert check_docs.check_mermaid_pin() == ["Makefile: no MERMAID_VERSION"], (
        "a Makefile with no pin is reported"
    )


@pytest.mark.spec("rp-developer-checks", "The docs' diagrams render with the site's mermaid")
def test_mermaid_markdown_holds_every_block_of_every_page(tmp_path, monkeypatch):
    monkeypatch.setattr(check_docs, "MODULE", tmp_path)
    page = tmp_path / "pages" / "a.adoc"
    page.parent.mkdir(parents=True)
    page.write_text(
        "= A\n\n[mermaid]\n....\nflowchart LR\n  X --> Y\n....\n\ntext\n\n"
        "[mermaid]\n....\nsequenceDiagram\n  A->>B: hi\n....\n"
    )

    markdown = check_docs.mermaid_markdown()

    assert markdown.count("```mermaid\n") == 2, "both mermaid blocks are in the markdown"
    assert "flowchart LR\n  X --> Y\n```" in markdown, "the flowchart block is in the markdown"
    assert "sequenceDiagram\n  A->>B: hi\n```" in markdown, "the sequence block is in the markdown"


def test_mermaid_markdown_expands_included_partials(tmp_path, monkeypatch):
    monkeypatch.setattr(check_docs, "MODULE", tmp_path)
    (tmp_path / "partials" / "model").mkdir(parents=True)
    (tmp_path / "partials" / "model" / "m.mmd").write_text("classDiagram\n    class A\n")
    (tmp_path / "pages").mkdir()
    (tmp_path / "pages" / "a.adoc").write_text(
        "= A\n\n[mermaid]\n....\ninclude::partial$model/m.mmd[]\n....\n"
    )

    markdown = check_docs.mermaid_markdown()

    assert "```mermaid\nclassDiagram\n    class A\n```" in markdown, "the partial's diagram"


def _site(tmp_path, monkeypatch, pages: dict[str, str], nav: str = "") -> None:
    """A tmp docs module with the given pages (path -> text) and nav."""
    monkeypatch.setattr(check_docs, "MODULE", tmp_path)
    for path, text in pages.items():
        (tmp_path / "pages" / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "pages" / path).write_text(text)
    (tmp_path / "nav.adoc").write_text(nav)


@pytest.mark.spec("rp-developer-checks", confidence="medium")
@pytest.mark.spec("rp-developer-checks", "Every docs link resolves to a page and an anchor")
@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Where things are", "where-things-are"),
        ("1. Install", "1-install"),
        ("The `Session` and its *unit* of work", "the-session-and-its-unit-of-work"),
        ("Errors: what a caller sees!", "errors-what-a-caller-sees"),
        ("Moving from the old keywords (0.4)", "moving-from-the-old-keywords-0-4"),
    ],
)
def test_section_ids_follow_the_site_settings(title, expected):
    assert check_docs.section_id(title) == expected, "the id the site (idseparator '-') gives"


def test_section_ids_follow_asciidoctor_defaults():
    assert check_docs.section_id("1. Install", "_", "_") == "_1_install", "Asciidoctor's default"


@pytest.mark.spec("rp-developer-checks", confidence="medium")
@pytest.mark.spec(
    "rp-developer-checks",
    "Every docs link resolves to a page and an anchor",
    "a link through an alias",
)
def test_resolving_links_pass(tmp_path, monkeypatch):
    _site(
        tmp_path,
        monkeypatch,
        {
            "a.adoc": "= A\n\n[#here]\n== Here\n\n"
            "See <<here>>, <<more,more>> and xref:b.adoc#two[two].\n\n== More\n",
            "b.adoc": "= B\n:page-aliases: old/b.adoc\n\n== Two\n\n"
            "[[pin]]text xref:old/b.adoc#pin[] xref:ROOT:a.adoc[]\n",
        },
        nav="* xref:a.adoc[A]\n* xref:b.adoc#two[B]\n",
    )

    assert check_docs.check_links() == [], "every link resolves"


def test_an_explicit_id_replaces_the_title_id(tmp_path, monkeypatch):
    _site(tmp_path, monkeypatch, {"a.adoc": "= A\n\n[#here]\n== Over there\n\n<<over-there>>\n"})

    assert len(check_docs.check_links()) == 1, "the title's own id is not defined"


def test_repeated_titles_get_numbered_ids(tmp_path, monkeypatch):
    _site(tmp_path, monkeypatch, {"a.adoc": "= A\n\n== Limits\n\n== Limits\n\n<<limits-2>>\n"})

    assert check_docs.check_links() == [], "the second title's id ends in -2"


@pytest.mark.spec("rp-developer-checks", confidence="medium")
@pytest.mark.spec(
    "rp-developer-checks",
    "Every docs link resolves to a page and an anchor",
    "a link to a moved section",
)
@pytest.mark.parametrize(
    ("text", "missing"),
    [
        ("xref:nowhere.adoc[x]", "nowhere.adoc"),
        ("xref:b.adoc#gone[x]", "b.adoc#gone"),
        ("<<gone>>", "gone"),
        ("<<b.adoc#gone,x>>", "b.adoc#gone"),
    ],
)
def test_a_broken_link_is_reported(tmp_path, monkeypatch, text, missing):
    _site(tmp_path, monkeypatch, {"a.adoc": f"= A\n\n{text}\n", "b.adoc": "= B\n\n== Two\n"})

    errors = check_docs.check_links()

    assert len(errors) == 1, errors
    assert "a.adoc" in errors[0], "the page is named"
    assert missing in errors[0], "the target is named"


def _site_with_partials(tmp_path, monkeypatch, pages: dict[str, str], partials: dict[str, str]):
    _site(tmp_path, monkeypatch, pages)
    for path, text in partials.items():
        (tmp_path / "partials" / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "partials" / path).write_text(text)


_TAGGED = "// tag::a[]\n[[in_a]]x\n// end::a[]\n// tag::b[]\n[[in_b]]y\n// end::b[]\n"


@pytest.mark.spec(
    "rp-developer-checks",
    "Every docs link resolves to a page and an anchor",
    "an anchor defined in an included partial",
)
@pytest.mark.parametrize(
    ("include", "partial", "link", "failures"),
    [
        ("include::partial$m.adoc[]", "[[rp_X]]x\n", "xref:models.adoc#rp_X[]", 0),
        ("include::partial$m.adoc[tag=a]", _TAGGED, "xref:models.adoc#in_a[]", 0),
        ("include::partial$m.adoc[tag=a]", _TAGGED, "xref:models.adoc#in_b[]", 1),
        ("include::partial$m.adoc[tags=*]", _TAGGED, "xref:models.adoc#in_b[]", 0),
        ("include::partial$m.adoc[leveloffset=+1]", "= Deep\n", "<<deep>>", 0),
    ],
    ids=["whole", "tag-in", "tag-out", "wildcard", "leveloffset"],
)
def test_links_resolve_through_included_partials(
    tmp_path, monkeypatch, include, partial, link, failures
):
    _site_with_partials(
        tmp_path,
        monkeypatch,
        {"models.adoc": f"= M\n\n{include}\n\n{link}\n"},
        {"m.adoc": partial},
    )

    assert len(check_docs.check_links()) == failures, "the anchors the include brings in"


@pytest.mark.spec(
    "rp-developer-checks",
    "Every docs link resolves to a page and an anchor",
    "a broken link inside a partial",
)
def test_a_broken_link_inside_a_partial_names_the_page(tmp_path, monkeypatch):
    _site_with_partials(
        tmp_path,
        monkeypatch,
        {"a.adoc": "= A\n\ninclude::partial$m.adoc[]\n"},
        {"m.adoc": "xref:nowhere.adoc[]\n"},
    )

    errors = check_docs.check_links()

    assert len(errors) == 1, errors
    assert "a.adoc" in errors[0], "the page is named"
    assert "nowhere.adoc" in errors[0], "the target is named"


@pytest.mark.spec("rp-developer-checks", "Every docs partial is included", "a partial nobody shows")
@pytest.mark.spec(
    "rp-developer-checks",
    "Every docs partial is included",
    "a partial included through another partial",
)
@pytest.mark.parametrize(
    ("partials", "unused"),
    [
        ({"x/used.adoc": "x\n"}, []),
        ({"x/used.adoc": "x\n", "x/unused.adoc": "y\n"}, ["x/unused.adoc"]),
        ({"x/used.adoc": "include::partial$x/nested.mmd[]\n", "x/nested.mmd": "graph\n"}, []),
        ({"x/used.adoc": "x\n", "x/unused.mmd": "graph\n"}, ["x/unused.mmd"]),
    ],
    ids=["used", "unused-adoc", "nested", "unused-mmd"],
)
def test_every_partial_must_be_included(tmp_path, monkeypatch, partials, unused):
    _site_with_partials(
        tmp_path,
        monkeypatch,
        {"a.adoc": "= A\n\ninclude::partial$x/used.adoc[]\n"},
        partials,
    )

    errors = check_docs.check_partials_used()

    assert len(errors) == len(unused), errors
    assert all(f"partials/{name}" in e for name, e in zip(unused, errors, strict=True)), errors


@pytest.mark.spec("rp-developer-checks", "Every docs partial is included")
def test_the_real_tree_has_no_unused_partial():
    assert check_docs.check_partials_used() == [], "every partial on develop is included"


@pytest.mark.spec("rp-developer-checks", confidence="medium")
@pytest.mark.spec("rp-developer-checks", "Every docs link resolves to a page and an anchor")
def test_a_broken_link_in_the_nav_is_reported(tmp_path, monkeypatch):
    _site(tmp_path, monkeypatch, {"a.adoc": "= A\n"}, nav="* xref:a.adoc#nope[A]\n")

    errors = check_docs.check_links()

    assert len(errors) == 1, errors
    assert "nav.adoc" in errors[0], "the nav is named"


_R = "docs/modules/ROOT/"
_A = "architecture/modules/architecture/"
_COVERS = "The docs checks cover the architecture module"
_HEADER = "= P\n:page-quadrant: reference\n:page-checked: 2026-01-01\n\n"
_LINK = {_R + "pages/a.adoc": "xref:architecture:index.adoc#here[x]\n"}
_INCLUDE = {_A + "pages/index.adoc": "include::partial$p.adoc[]\n"}


def _judge_two_modules(tmp_path, monkeypatch, check: str, files: dict, expected: list[str]):
    """Run `check` on a tmp tree holding `files`: no error, or one naming every `expected` part."""
    monkeypatch.setattr(check_docs, "ROOT", tmp_path)
    monkeypatch.setattr(check_docs, "MODULE", tmp_path / _R)
    site = {"docs/antora-playbook.yml": "idprefix: ''\nidseparator: '-'\n", _R + "nav.adoc": ""}
    for path, text in (site | files).items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(text)

    errors = getattr(check_docs, check)()

    assert len(errors) == bool(expected), errors
    assert all(fragment in errors[0] for fragment in expected), errors


@pytest.mark.spec("rp-developer-checks", _COVERS, "a broken anchor across modules")
@pytest.mark.parametrize(
    ("target", "expected"),
    [
        (
            "[#here]\n== H\n\nxref:ROOT:a.adoc[] xref:d/b.adoc[]\n",
            [],
        ),
        ("= I\n", ["a.adoc", "architecture:index.adoc#here"]),
    ],
    ids=["anchors across modules", "broken anchor"],
)
def test_a_link_into_the_architecture_module_needs_its_anchor(
    tmp_path, monkeypatch, target, expected
):
    files = _LINK | {
        _A + "pages/index.adoc": target,
        _A + "pages/d/b.adoc": "xref:ROOT:a.adoc[]\n",
    }

    _judge_two_modules(tmp_path, monkeypatch, "check_links", files, expected)


@pytest.mark.spec("rp-developer-checks", _COVERS, "a consumer term in the architecture module")
@pytest.mark.parametrize(
    ("text", "expected"),
    [(f"see the {_TERM} adapter", [_A + "pages/index.adoc", _TERM]), ("a toy library", [])],
    ids=["consumer term", "no consumer term"],
)
def test_the_architecture_module_names_no_consumer(tmp_path, monkeypatch, text, expected):
    files = {_A + "pages/index.adoc": text}

    _judge_two_modules(tmp_path, monkeypatch, "check_forbidden_terms", files, expected)


@pytest.mark.spec("rp-developer-checks", _COVERS, "a consumer term in the architecture module")
@pytest.mark.parametrize(
    ("row", "expected"),
    [(f"D-1,{_TERM}", [_A + "examples/risks.csv:2", _TERM]), ("D-1,a toy library", [])],
    ids=["consumer term", "no consumer term"],
)
def test_the_record_tables_name_no_consumer(tmp_path, monkeypatch, row, expected):
    files = {_A + "examples/risks.csv": f"id,text\n{row}\n"}

    _judge_two_modules(tmp_path, monkeypatch, "check_forbidden_terms", files, expected)


@pytest.mark.spec("rp-developer-checks", _COVERS)
@pytest.mark.parametrize(
    ("check", "files", "expected"),
    [
        pytest.param(
            "check_links",
            {
                _R + "pages/a.adoc": "xref:old/x.adoc[x]\n",
                # its own unprefixed link stays within the module
                _A + "pages/d/x.adoc": "= X\n:page-aliases: ROOT:old/x.adoc\n\nxref:d/x.adoc[]\n",
            },
            [],
            id="alias of a moved page",
        ),
        pytest.param(
            "check_page_tags",
            {_A + "pages/index.adoc": "= I\n:page-checked: 2026-01-01\n"},
            ["architecture:index.adoc", "page-quadrant"],
            id="no quadrant",
        ),
        pytest.param(
            "check_page_tags", {_A + "pages/index.adoc": _HEADER}, [], id="quadrant stated"
        ),
        pytest.param(
            "check_nav",
            {_A + "pages/index.adoc": "= I\n"},
            ["page not in nav: architecture:index.adoc"],
            id="not in nav",
        ),
        pytest.param(
            "check_nav",
            {
                _A + "pages/index.adoc": "= I\n",
                _R + "nav.adoc": "* xref:architecture:index.adoc[I]\n",
            },
            [],
            id="in nav",
        ),
        pytest.param(
            "check_includes",
            _INCLUDE | {_R + "partials/p.adoc": "x\n"},
            ["architecture:index.adoc", "partial$p.adoc"],
            id="include only another module has",
        ),
        pytest.param(
            "check_includes", _INCLUDE | {_A + "partials/p.adoc": "x\n"}, [], id="own include"
        ),
        pytest.param(
            "check_partials_used",
            _INCLUDE | {_A + "partials/p.adoc": "x\n"},
            [],
            id="partial used",
        ),
        pytest.param(
            "check_partials_used",
            {_A + "partials/p.adoc": "x\n"},
            ["architecture:partials/p.adoc"],
            id="partial unused",
        ),
    ],
)
def test_the_checks_cover_the_architecture_module(tmp_path, monkeypatch, check, files, expected):
    _judge_two_modules(tmp_path, monkeypatch, check, files, expected)


@pytest.mark.spec("rp-developer-checks", _COVERS)
@pytest.mark.parametrize(
    ("link", "expected"),
    [
        ("xref:ROOT:a.adoc#here[x]", []),
        ("xref:ROOT:a.adoc#gone[x]", ["architecture:index.adoc", "a.adoc#gone"]),
        # a moved page that kept its old unprefixed link must not be satisfied by ROOT's page
        ("xref:a.adoc[x]", ["architecture:index.adoc", "architecture:a.adoc"]),
    ],
    ids=["prefixed", "broken anchor", "unprefixed stays in its module"],
)
def test_a_link_out_of_the_architecture_module_is_resolved(tmp_path, monkeypatch, link, expected):
    files = {_R + "pages/a.adoc": "[#here]\n== H\n", _A + "pages/index.adoc": f"{link}\n"}

    _judge_two_modules(tmp_path, monkeypatch, "check_links", files, expected)


@pytest.mark.spec("rp-developer-checks", _COVERS)
def test_mermaid_markdown_holds_the_architecture_modules_diagrams(tmp_path, monkeypatch):
    monkeypatch.setattr(check_docs, "MODULE", tmp_path / _R)
    files = {
        _A + "pages/index.adoc": "[mermaid]\n....\ninclude::partial$m.mmd[]\n....\n",
        _A + "partials/m.mmd": "classDiagram\n",
    }
    for path, text in files.items():
        (tmp_path / path).parent.mkdir(parents=True)
        (tmp_path / path).write_text(text)

    markdown = check_docs.mermaid_markdown()

    assert "```mermaid\nclassDiagram\n```" in markdown, "the diagram, from the module's own partial"


def _specs(tmp_path, monkeypatch, files: dict[str, str]) -> Path:
    """A tmp repo: `files` (path from the root -> text); the specs root is openspec/specs."""
    monkeypatch.setattr(check_docs, "ROOT", tmp_path)
    monkeypatch.setattr(check_docs, "SPECS", tmp_path / "openspec/specs")
    (tmp_path / "openspec/specs").mkdir(parents=True, exist_ok=True)
    for path, text in files.items():
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(text)
    return tmp_path / "openspec/specs/rp-x/spec.md"


def _spec_link_errors(tmp_path, monkeypatch, link: str, files: dict[str, str] | None = None):
    """The `check_spec_links` errors for a spec holding `link`, beside a docs page and a sibling spec."""
    _specs(
        tmp_path,
        monkeypatch,
        {
            "docs/a.adoc": "",
            "openspec/specs/other/spec.md": "",
            **(files or {}),
            "openspec/specs/rp-x/spec.md": link,
        },
    )
    return check_docs.check_spec_links()


@pytest.mark.spec(
    "rp-developer-checks",
    "Relative links in the living specs resolve",
    "a link the archive left one level too deep",
)
@pytest.mark.parametrize(
    ("link", "broken"),
    [
        ("[a](../../../../docs/a.adoc)", True),
        ("[a](../../../docs/a.adoc)", False),
        ("[a](../../../docs/a.adoc#sec)", False),
        ("[a](../other/spec.md)", False),
    ],
)
def test_a_too_deep_spec_link_is_reported(tmp_path, monkeypatch, link, broken):
    errors = _spec_link_errors(tmp_path, monkeypatch, link)

    assert len(errors) == (1 if broken else 0), errors
    assert all(
        e.startswith("openspec/specs/rp-x/spec.md: links to a file that does not exist: ")
        for e in errors
    ), "the file and the target are named"


@pytest.mark.spec("rp-developer-checks", "Relative links in the living specs resolve")
def test_a_link_to_a_folder_is_reported(tmp_path, monkeypatch):
    errors = _spec_link_errors(tmp_path, monkeypatch, "[a](../../../docs)")

    assert len(errors) == 1, errors
    assert errors[0].startswith(
        "openspec/specs/rp-x/spec.md: links to a file that does not exist: "
    ), "a link naming no file is reported with the file and the target"


@pytest.mark.spec(
    "rp-developer-checks",
    "Relative links in the living specs resolve",
    "links that are not checked",
)
@pytest.mark.parametrize(
    "link",
    [
        "[a](https://example.org/gone.md)",
        "[a](#here)",
        "```\n[a](gone.md)\n```",
        "see `[a](gone.md)` here",
    ],
    ids=["url", "anchor", "fenced block", "code span"],
)
def test_links_that_are_not_checked_pass(tmp_path, monkeypatch, link):
    errors = _spec_link_errors(tmp_path, monkeypatch, link)

    assert errors == [], "a URL, an anchor and a link inside code are not checked"


@pytest.mark.spec("rp-developer-checks", "Relative links in the living specs resolve")
@pytest.mark.parametrize(
    ("link", "target", "files", "broken"),
    [
        ('[a](gone.md "t")', "gone.md", {}, True),
        ("[a](gone.md 'single')", "gone.md", {}, True),
        ("[a](a(b).md)", "a(b).md", {}, True),
        ('[a](../other/spec.md "t")', "../other/spec.md", {}, False),
        ("[a](../../../docs/a(b).md)", "../../../docs/a(b).md", {"docs/a(b).md": ""}, False),
    ],
    ids=[
        "titled",
        "single-quoted title",
        "parentheses",
        "titled, resolves",
        "parentheses, resolves",
    ],
)
def test_a_titled_link_and_a_target_with_parentheses_are_read_like_any_other(
    tmp_path, monkeypatch, link, target, files, broken
):
    errors = _spec_link_errors(tmp_path, monkeypatch, link, files)

    expected = [f"openspec/specs/rp-x/spec.md: links to a file that does not exist: {target}"]
    assert errors == (expected if broken else []), errors


_DEEP = "[d](../../../../docs/a.adoc#sec) and `[k](../../x.md)`\n"


@pytest.mark.spec(
    "rp-developer-checks",
    "Relative links in the living specs resolve",
    "the fixer repairs the depth",
)
def test_fix_spec_links_rewrites_a_unique_target_and_is_idempotent(tmp_path, monkeypatch):
    spec = _specs(tmp_path, monkeypatch, {"docs/a.adoc": "", "openspec/specs/rp-x/spec.md": _DEEP})

    first = check_docs.fix_spec_links()
    fixed = spec.read_text()
    second = check_docs.fix_spec_links()

    assert first == [], "nothing is left unfixed"
    assert fixed == "[d](../../../docs/a.adoc#sec) and `[k](../../x.md)`\n", (
        "the link is relative from the spec folder, anchor kept, code untouched"
    )
    assert second == [], "the second run has nothing left"
    assert spec.read_text() == fixed, "a second run changes nothing"
    assert check_docs.check_spec_links() == [], "the fixed link resolves"


@pytest.mark.spec(
    "rp-developer-checks",
    "Relative links in the living specs resolve",
    "the fixer repairs the depth",
    part=True,
)
def test_fix_spec_links_rewrites_a_link_after_a_code_span(tmp_path, monkeypatch):
    spec = _specs(
        tmp_path,
        monkeypatch,
        {
            "docs/a.adoc": "",
            "openspec/specs/rp-x/spec.md": '`x` [a](../../../../docs/a.adoc "t")\n',
        },
    )

    left = check_docs.fix_spec_links()

    assert left == [], "nothing is left unfixed"
    assert spec.read_text() == '`x` [a](../../../docs/a.adoc "t")\n', (
        "the link after the code span is rewritten; the code span and the title are untouched"
    )


@pytest.mark.spec("rp-developer-checks", "Relative links in the living specs resolve")
def test_fix_spec_links_keeps_the_title_of_a_link(tmp_path, monkeypatch):
    spec = _specs(
        tmp_path,
        monkeypatch,
        {
            "docs/a.adoc": "",
            "openspec/specs/rp-x/spec.md": '[d](../../../../docs/a.adoc#sec "the title")\n',
        },
    )

    left = check_docs.fix_spec_links()

    assert left == [], "nothing is left unfixed"
    assert spec.read_text() == '[d](../../../docs/a.adoc#sec "the title")\n', (
        "the target is rewritten and the title kept"
    )


@pytest.mark.spec(
    "rp-developer-checks",
    "Relative links in the living specs resolve",
    "a link the fixer cannot place",
)
@pytest.mark.parametrize(
    ("files", "target"),
    [
        ({}, "../../../../gone.adoc"),
        ({"a.adoc": "", "openspec/a.adoc": ""}, "../../../../a.adoc"),
    ],
    ids=["no target", "two targets"],
)
def test_fix_spec_links_leaves_a_link_with_no_or_several_targets(
    tmp_path, monkeypatch, files, target
):
    link = f"[d]({target})\n"
    spec = _specs(tmp_path, monkeypatch, {**files, "openspec/specs/rp-x/spec.md": link})

    left = check_docs.fix_spec_links()

    assert left == [f"cannot fix openspec/specs/rp-x/spec.md: {target} (no or several targets)"], (
        left
    )
    assert spec.read_text() == link, "the link is left as it was"


@pytest.mark.spec(
    "rp-developer-checks",
    "Relative links in the living specs resolve",
    "the fixer repairs the depth",
    part=True,
)
@pytest.mark.parametrize("kind", ["outside the root", "absolute"])
def test_a_target_outside_the_root_is_broken_and_only_an_inside_one_is_fixed(
    tmp_path, monkeypatch, kind
):
    """A worktree sits inside the main checkout: a link one level too deep must not resolve there."""
    outside = tmp_path / "docs" / "a.adoc"
    outside.parent.mkdir()
    outside.write_text("")
    target = "../../../../docs/a.adoc" if kind == "outside the root" else str(outside)
    link = f"[d]({target})\n"
    repo = tmp_path / "repo"
    spec = _specs(repo, monkeypatch, {"docs/a.adoc": "", "openspec/specs/rp-x/spec.md": link})

    errors = check_docs.check_spec_links()
    left = check_docs.fix_spec_links()

    assert len(errors) == 1, errors
    if kind == "outside the root":
        assert left == [], "the unique target inside the root is found"
        assert spec.read_text() == "[d](../../../docs/a.adoc)\n", "rewritten to the inside target"
    else:
        assert left == [
            f"cannot fix openspec/specs/rp-x/spec.md: {target} (no or several targets)"
        ], left
        assert spec.read_text() == link, "an absolute link is left as it was"


@pytest.mark.spec(
    "rp-developer-checks",
    "Relative links in the living specs resolve",
    "a link the fixer cannot place",
    part=True,
)
def test_main_fix_spec_links_exits_one_when_a_link_is_left(tmp_path, monkeypatch, capsys):
    _specs(tmp_path, monkeypatch, {"openspec/specs/rp-x/spec.md": "[d](../../../gone.md)\n"})
    monkeypatch.setattr(check_docs.sys, "argv", ["check_docs.py", "--fix-spec-links"])

    assert check_docs.main() == 1, "a link left makes the exit 1"
    assert "cannot fix" in capsys.readouterr().out, "the link is printed"


_RELEASE = "https://github.com/o/r/releases/tag"
_SOUND_CHANGELOG = f"""# Changelog

## [Unreleased]

### Added
- x

## [0.2.0] - 2026-01-02

### Added
- y

Every commit: [the GitHub release]({_RELEASE}/v0.2.0).

## [0.1.0] - 2026-01-01

### Added
- z

Every commit: [the GitHub release]({_RELEASE}/v0.1.0).

[Unreleased]: https://github.com/o/r/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/o/r/compare/v0.1.0...v0.2.0
[0.1.0]: {_RELEASE}/v0.1.0
"""
_CUT_ABOVE_VERSION = _SOUND_CHANGELOG.replace(
    "## [0.2.0] - 2026-01-02",
    f"## [0.3.0] - 2026-01-03\n\nEvery commit: [the GitHub release]({_RELEASE}/v0.3.0).\n\n"
    "## [0.2.0] - 2026-01-02",
).replace(
    "[Unreleased]: https://github.com/o/r/compare/v0.2.0...HEAD",
    "[Unreleased]: https://github.com/o/r/compare/v0.3.0...HEAD\n"
    "[0.3.0]: https://github.com/o/r/compare/v0.2.0...v0.3.0",
)


@pytest.mark.spec(
    "rp-developer-checks",
    "The CHANGELOG has a section for the released version",
    "a release merged without the cut",
)
@pytest.mark.spec(
    "rp-developer-checks",
    "The CHANGELOG has a section for the released version",
    "a section with two Added headings",
)
@pytest.mark.spec(
    "rp-developer-checks",
    "The CHANGELOG has a section for the released version",
    "a changelog cut at the release",
)
@pytest.mark.parametrize(
    ("changelog", "fragment"),
    [
        (_SOUND_CHANGELOG, None),
        (_CUT_ABOVE_VERSION, None),
        (
            _SOUND_CHANGELOG.replace("## [0.2.0] - 2026-01-02", "## [0.2.0] - undated"),
            "has no section for 0.2.0",
        ),
        (
            _SOUND_CHANGELOG.replace(f"{_RELEASE}/v0.2.0", f"{_RELEASE}/v0.1.9"),
            "releases/tag/v0.2.0",
        ),
        (
            _SOUND_CHANGELOG.replace("- x\n", "- x\n\n### Added\n- x2\n"),
            "repeats the heading ### Added of [Unreleased]",
        ),
        (
            _SOUND_CHANGELOG.replace("- y\n", "- y\n\n### Added\n- y2\n"),
            "repeats the heading ### Added of [0.2.0]",
        ),
        (
            _SOUND_CHANGELOG.replace(
                "[0.2.0]: https://github.com/o/r/compare/v0.1.0...v0.2.0\n", ""
            ),
            "[0.2.0]: ",
        ),
        (
            _SOUND_CHANGELOG.replace("compare/v0.2.0...HEAD", "compare/v0.1.0...HEAD"),
            "compare/v0.2.0...HEAD",
        ),
    ],
    ids=[
        "sound",
        "a cut section above the version",
        "the version's section is not dated",
        "no release link",
        "heading repeated in Unreleased",
        "heading repeated in a version",
        "no foot link of the version",
        "Unreleased link not from the topmost section",
    ],
)
def test_check_changelog_judges_the_changelog_against_the_version(
    tmp_path, monkeypatch, changelog, fragment
):
    monkeypatch.setattr(check_docs, "ROOT", tmp_path)
    (tmp_path / "VERSION").write_text("0.2.0\n")
    (tmp_path / "CHANGELOG.md").write_text(changelog)

    errors = check_docs.check_changelog()

    if fragment is None:
        assert errors == [], "a sound changelog passes"
    else:
        assert len(errors) == 1, errors
        assert fragment in errors[0], "the error names what to write"


_APP = "# tag::service[]\nx = 1\n# end::service[]\n# tag::setup[]\n# end::setup[]\n"


def _include_errors(tmp_path, monkeypatch, line: str, app: str | None = _APP, linked=False):
    """The `check_includes` errors for a page holding `line`, beside the example's app file."""
    monkeypatch.setattr(check_docs, "MODULE", tmp_path / "module")
    folder = tmp_path / ("outside" if linked else "module/examples/toy-library")
    folder.mkdir(parents=True)
    if linked:
        (tmp_path / "module/examples").mkdir(parents=True)
        (tmp_path / "module/examples/toy-library").symlink_to(folder, target_is_directory=True)
    if app is not None:
        (folder / "app.py").write_text(app)
    page = tmp_path / "module/pages/tutorials/t.adoc"
    page.parent.mkdir(parents=True)
    page.write_text(f"= T\n\n----\n{line}\n----\n")
    return check_docs.check_includes()


@pytest.mark.spec("rp-developer-checks", "Every docs include resolves", "a renamed tag")
@pytest.mark.spec("rp-developer-checks", "Every docs include resolves", "a missing file")
@pytest.mark.spec(
    "rp-developer-checks", "Every docs include resolves", "an include shown as syntax"
)
@pytest.mark.parametrize(
    ("line", "app", "fragment"),
    [
        ("include::example$toy-library/app.py[tag=service]", _APP, None),
        ("include::example$toy-library/app.py[tag=gone]", _APP, "includes tag gone that"),
        (
            "include::example$toy-library/app.py[tag=service]",
            "# tag::service[]\n",
            "includes tag service that",
        ),
        ("include::example$toy-library/gone.py[]", _APP, "includes a file that does not exist"),
        ("include::example$toy-library/app.py[tags=**]", "x = 1\n", None),
        (
            "include::example$toy-library/app.py[tags=setup;!service]",
            "# tag::setup[]\n# end::setup[]\n",
            None,
        ),
        ("\\include::partial$model/books.adoc[]", None, None),
        ("include::other:ROOT:example$x.py[tag=a]", None, None),
    ],
    ids=[
        "tag present",
        "tag missing",
        "tag never closed",
        "file missing",
        "all tags, none present",
        "excluded tag skipped",
        "escaped include",
        "another module",
    ],
)
def test_an_include_must_resolve_to_a_file_and_its_tags(tmp_path, monkeypatch, line, app, fragment):
    errors = _include_errors(tmp_path, monkeypatch, line, app)

    if fragment is None:
        assert errors == [], "the include passes or is not checked"
    else:
        assert len(errors) == 1, errors
        assert errors[0].startswith("tutorials/t.adoc: "), "the page is named"
        assert fragment in errors[0], "the file or the tag is named"
        assert "example$toy-library/" in errors[0], "the target is named"


@pytest.mark.spec("rp-developer-checks", "Every docs include resolves", "includes in step")
def test_an_include_through_a_symlinked_folder_passes(tmp_path, monkeypatch):
    errors = _include_errors(
        tmp_path, monkeypatch, "include::example$toy-library/app.py[tag=service]", linked=True
    )

    assert errors == [], "a symlink is followed"


def test_links_in_listings_and_comments_are_ignored(tmp_path, monkeypatch):
    page = "= A\n\n----\nxref:x.adoc[] <<y>>\n----\n\n// xref:z.adoc[]\n\n....\n<<w>>\n....\n"
    _site(tmp_path, monkeypatch, {"a.adoc": page})

    assert check_docs.check_links() == [], "verbatim blocks and comments are not links"


_PIN_FILE = "examples/first-api/pyproject.toml"
_PIN_LINE = (
    'rdf-persistence = {{ git = "https://example.org/rdf-persistence", tag = "{tag}" }}'
    "  # x-release-please-version\n"
)


@pytest.mark.spec(
    "rp-developer-checks", "The first tutorial names the current release", "a pin left behind"
)
@pytest.mark.spec(
    "rp-developer-checks", "The first tutorial names the current release", "a pin in step"
)
@pytest.mark.parametrize(
    ("pyproject", "expected"),
    [
        (_PIN_LINE.format(tag="v0.28.0"), []),
        (
            _PIN_LINE.format(tag="v0.27.0"),
            [f"{_PIN_FILE}: pins v0.27.0, expected v0.28.0"],
        ),
        (
            '[project]\nname = "first-api"\n',
            [f"{_PIN_FILE}: has no rdf-persistence tag pin, expected v0.28.0"],
        ),
    ],
)
def test_the_first_api_pin_follows_the_release(tmp_path, monkeypatch, pyproject, expected):
    monkeypatch.setattr(check_docs, "ROOT", tmp_path)
    (tmp_path / "VERSION").write_text("0.28.0\n")
    (tmp_path / _PIN_FILE).parent.mkdir(parents=True)
    (tmp_path / _PIN_FILE).write_text(pyproject)

    assert check_docs.check_example_pin() == expected, "the pin equals v plus VERSION"


_TODAY = date(2026, 12, 5)


def _page(*attributes: str) -> str:
    return "\n".join(["= A page", ":description: what it says", *attributes]) + "\n\nBody.\n"


@pytest.mark.spec(
    "rp-developer-checks",
    "Every docs page states its quadrant and when it was checked",
    "a page without a quadrant",
)
@pytest.mark.spec(
    "rp-developer-checks",
    "Every docs page states its quadrant and when it was checked",
    "a quadrant outside the five",
)
@pytest.mark.spec(
    "rp-developer-checks",
    "Every docs page states its quadrant and when it was checked",
    "a product page without a date",
)
@pytest.mark.spec(
    "rp-developer-checks",
    "Every docs page states its quadrant and when it was checked",
    "a date in the future or malformed",
)
@pytest.mark.spec(
    "rp-developer-checks",
    "Every docs page states its quadrant and when it was checked",
    "the old marker",
)
@pytest.mark.parametrize(
    ("text", "named"),
    [
        (_page(":page-checked: 2026-12-04"), ["planted.adoc", "page-quadrant"]),
        (_page(":page-quadrant: manual", ":page-checked: 2026-12-04"), ["planted.adoc", "manual"]),
        (_page(":page-quadrant: how-to"), ["planted.adoc", "page-checked"]),
        (
            _page(":page-quadrant: how-to", ":page-checked: 2099-01-01"),
            ["planted.adoc", "2099-01-01"],
        ),
        (
            _page(":page-quadrant: how-to", ":page-checked: last week"),
            ["planted.adoc", "last week"],
        ),
        (
            _page(":page-quadrant: how-to", ":page-checked: 2026-13-45"),
            ["planted.adoc", "page-checked", "2026-13-45"],
        ),
        (
            _page(":page-quadrant: how-to", ":page-checked: 2026-12-04 by the developer"),
            ["planted.adoc", "page-checked", "by the developer"],
        ),
        (
            _page(
                ":page-quadrant: how-to", ":page-checked: 2026-12-04", ":page-revised: 2026-11-10"
            ),
            ["planted.adoc", "page-revised"],
        ),
    ],
)
def test_a_page_with_a_bad_tag_fails_naming_the_page_and_the_attribute(text, named):
    errors = check_docs.page_tag_errors(Path("planted.adoc"), text, _TODAY)

    assert len(errors) == 1, errors
    assert all(name in errors[0] for name in named), errors


@pytest.mark.spec(
    "rp-developer-checks",
    "Every docs page states its quadrant and when it was checked",
    "an archive page without a date",
)
@pytest.mark.parametrize(
    "text",
    [
        _page(":page-quadrant: archive"),
        _page(":page-quadrant: reference", ":page-checked: 2026-12-05"),
        _page(":page-quadrant: archive") + ":page-revised: 2026-11-10\n",
    ],
    ids=["archive without a date", "a valid page", "a tag after the header is not read"],
)
def test_a_page_with_good_tags_passes(text):
    assert check_docs.page_tag_errors(Path("planted.adoc"), text, _TODAY) == []


@pytest.mark.spec(
    "rp-developer-checks", "Every docs page states its quadrant and when it was checked"
)
def test_the_default_today_is_the_day_of_the_run_anywhere_on_earth(tmp_path, monkeypatch):
    class _Clock(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 12, 4, 12, 0, tzinfo=UTC).astimezone(tz)

    monkeypatch.setattr(check_docs, "datetime", _Clock)
    monkeypatch.setattr(check_docs, "MODULE", tmp_path / "docs/modules/ROOT")
    page = tmp_path / "docs/modules/ROOT/pages/reference/planted.adoc"
    page.parent.mkdir(parents=True)
    page.write_text(_page(":page-quadrant: reference", ":page-checked: 2026-12-05"))

    assert check_docs.check_page_tags() == [], "a page dated the day ahead of UTC passes"


@pytest.mark.spec(
    "rp-developer-checks", "Every docs page states its quadrant and when it was checked"
)
@pytest.mark.parametrize("folder", ["reference", "howto", "background"])
def test_a_product_page_without_tags_fails_the_run(tmp_path, monkeypatch, folder):
    monkeypatch.setattr(check_docs, "MODULE", tmp_path / "docs/modules/ROOT")
    page = tmp_path / "docs/modules/ROOT/pages" / folder / "planted.adoc"
    page.parent.mkdir(parents=True)
    page.write_text("= A page\n:description: x\n\nBody.\n")

    errors = check_docs.check_page_tags(today=_TODAY)

    assert errors, f"{folder}: no error for a page without tags"
    assert all(f"{folder}/planted.adoc" in error for error in errors), errors


def _row(path="howto/a.adoc", gap="-", nav="Reference", change='"b"'):
    return f'[[page]]\npath = "{path}"\ngap = "{gap}"\nnav = "{nav}"\nchange = {change}\n'


_NAV = ".Reference\n* xref:howto/a.adoc[A]\n"
_OWED_CASES = [
    # id, register (None: no file), nav, page present, change folders, expected failures
    ("no register file", None, _NAV, False, [], ["docs/pages-owed.toml: missing"]),
    (
        "row without nav",
        '[[page]]\npath = "howto/a.adoc"\ngap = "-"\nchange = "b"\n',
        _NAV,
        False,
        ["b"],
        ["docs/pages-owed.toml: page 1: missing nav"],
    ),
    (
        "same path twice",
        _row() + _row(),
        _NAV,
        False,
        ["b"],
        ["docs/pages-owed.toml: page 2: path howto/a.adoc twice"],
    ),
    (
        "archive folder of another change",
        _row(),
        _NAV,
        False,
        ["archive/2026-01-01-ab"],
        ["docs/pages-owed.toml: howto/a.adoc names no change b"],
    ),
    ("active change, page absent", _row(), _NAV, False, ["b"], []),
    (
        "archived change, page absent",
        _row(),
        _NAV,
        False,
        ["archive/2026-01-01-b"],
        ["b is archived but owes howto/a.adoc"],
    ),
    (
        "page under another nav section",
        _row(nav="How-to: x"),
        _NAV,
        True,
        ["b"],
        ["howto/a.adoc: in nav under Reference, register says How-to: x"],
    ),
    ("archived change, page in place", _row(), _NAV, True, ["archive/2026-01-01-b"], []),
    ("active wins over archived", _row(), _NAV, False, ["b", "archive/2026-01-01-b"], []),
    ("page not in the nav", _row(), ".Reference\n", True, ["b"], []),
    ("anchor xref counts", _row(), ".Reference\n* xref:howto/a.adoc#x[A]\n", True, ["b"], []),
    (
        "path not adoc",
        _row(path="howto/a.md"),
        _NAV,
        False,
        ["b"],
        ["docs/pages-owed.toml: page 1: path howto/a.md is not .adoc"],
    ),
    (
        "change not a string",
        _row(change="3"),
        _NAV,
        False,
        [],
        ["docs/pages-owed.toml: page 1: change is not a string"],
    ),
    (
        "gap not G<n>",
        _row(gap="X1"),
        _NAV,
        False,
        ["b"],
        ["docs/pages-owed.toml: page 1: gap X1 is not G<n> or -"],
    ),
    ("gap dash", _row(gap="-"), _NAV, False, ["b"], []),
    (
        "line before any title is (top)",
        _row(path="index.adoc", nav="(top)"),
        "* xref:index.adoc[Home]\n.Reference\n",
        True,
        ["b"],
        [],
    ),
]


@pytest.mark.spec("rp-developer-checks", "A change cannot be archived without the pages it owes")
@pytest.mark.spec(
    "rp-developer-checks",
    "A change cannot be archived without the pages it owes",
    "a change archived without its page",
)
@pytest.mark.spec(
    "rp-developer-checks",
    "A change cannot be archived without the pages it owes",
    "a row names no change",
)
@pytest.mark.spec(
    "rp-developer-checks",
    "A change cannot be archived without the pages it owes",
    "a page in the wrong navigation section",
)
@pytest.mark.spec(
    "rp-developer-checks",
    "A change cannot be archived without the pages it owes",
    "a change still in delivery",
)
@pytest.mark.parametrize(
    ("register", "nav", "page", "folders", "expected"),
    [case[1:] for case in _OWED_CASES],
    ids=[case[0] for case in _OWED_CASES],
)
def test_the_register_of_pages_owed_is_checked_by_rule(
    tmp_path, monkeypatch, register, nav, page, folders, expected
):
    module = tmp_path / "docs/modules/ROOT"
    monkeypatch.setattr(check_docs, "ROOT", tmp_path)
    monkeypatch.setattr(check_docs, "MODULE", module)
    monkeypatch.setattr(check_docs, "PAGES_OWED", tmp_path / "docs/pages-owed.toml")
    module.mkdir(parents=True)
    (module / "nav.adoc").write_text(nav)
    if register is not None:
        (tmp_path / "docs/pages-owed.toml").write_text(register)
    for folder in folders:
        (tmp_path / "openspec/changes" / folder).mkdir(parents=True)
    if page:
        name = "index.adoc" if "index.adoc" in register else "howto/a.adoc"
        (module / "pages" / name).parent.mkdir(parents=True)
        (module / "pages" / name).write_text("= A\n")

    errors = check_docs.check_pages_owed()

    assert errors == expected, f"expected {expected}, got {errors}"
