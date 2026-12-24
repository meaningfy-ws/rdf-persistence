"""docs/tools/llms_index.py writes llms.txt from the nav and the pages' descriptions
(docs-generated-reference task 2.4, D-7)."""

import importlib.util
from pathlib import Path

import pytest

_SPEC = importlib.util.spec_from_file_location(
    "llms_index", Path(__file__).resolve().parents[3] / "docs/tools/llms_index.py"
)
assert _SPEC, "the llms_index script was found"
assert _SPEC.loader, "the llms_index script has a loader"
llms = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(llms)

PAGES = "docs/modules/ROOT/pages"
NAV = """* xref:index.adoc[Introduction]
* xref:questions.adoc[Common questions]

.Start here
* xref:tutorials/first-api.adoc[Your first API]
* xref:tutorials/other.adoc[Another]

.How-to: build an application
* xref:howto/index.adoc#build-an-application[Build an application]

.Explanation
* xref:architecture/index.adoc[Architecture overview]

.Contribute
* xref:develop/index.adoc[Working on the library]
** xref:adr/adr-001.adoc[ADR-001]

.Archive
* xref:background/old.adoc[Old background]
"""


def _write(root: Path, nav: str = NAV, missing: str | None = None) -> None:
    (root / PAGES).mkdir(parents=True, exist_ok=True)
    (root / "docs/modules/ROOT/nav.adoc").write_text(nav)
    for line in nav.splitlines():
        if "xref:" not in line:
            continue
        path = line.split("xref:")[1].split("[")[0].split("#")[0]
        if path == missing:
            continue
        page = root / PAGES / path
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(f"= T\n:description: About {path}.\n\nBody.\n")


def _render(root: Path) -> str:
    return llms.llms_index(root, read_first=("index.adoc", "tutorials/first-api.adoc"))


@pytest.mark.spec(
    "rp-developer-checks",
    "The docs carry an index for agents",
    "an archived page is not offered to agents",
)
def test_a_nav_section_is_listed_unless_it_is_contribute_or_archive(tmp_path):
    _write(tmp_path)

    text = _render(tmp_path)

    assert f"- [Another]({PAGES}/tutorials/other.adoc): About tutorials/other.adoc." in text, (
        "a page of the section Start here is listed with its label, path and description"
    )
    assert "## Start here" in text, "the section is titled as in the nav"
    assert "Old background" not in text, "the Archive section is left out"
    assert "Working on the library" not in text, "the Contribute section is left out"
    assert "ADR-001" not in text, "a nested entry of a left-out section is left out"
    assert "## Optional" in text, "Explanation is titled Optional"


@pytest.mark.spec(
    "rp-developer-checks",
    "The docs carry an index for agents",
    "a page without a description",
)
def test_a_nav_page_without_a_description_raises_naming_it(tmp_path):
    _write(tmp_path)
    (tmp_path / PAGES / "tutorials/other.adoc").write_text("= T\n\nBody.\n")

    with pytest.raises(ValueError, match="tutorials/other.adoc"):
        _render(tmp_path)


@pytest.mark.spec("rp-developer-checks", "The generated reference is fresh")
def test_a_nav_anchor_is_kept_in_the_link(tmp_path):
    _write(tmp_path)

    text = _render(tmp_path)

    assert (
        f"- [Build an application]({PAGES}/howto/index.adoc#build-an-application): "
        "About howto/index.adoc."
    ) in text, "the link keeps the anchor and the description is read from the page"


@pytest.mark.spec("rp-developer-checks", "The generated reference is fresh")
def test_a_page_in_read_first_and_a_section_is_listed_once(tmp_path):
    _write(tmp_path)

    text = _render(tmp_path)
    first, _, rest = text.partition("## Read first")
    read_first, _, sections = rest.partition("## Overview")

    link = f"]({PAGES}/tutorials/first-api.adoc)"
    assert link in read_first, "the page is listed under Read first"
    assert text.count(link) == 1, "the page is listed once"
    assert link not in sections, "its section does not list it again"


@pytest.mark.spec("rp-developer-checks", "The docs carry an index for agents")
def test_a_page_of_the_architecture_module_is_listed_from_its_own_folder(tmp_path):
    _write(tmp_path, nav="* xref:index.adoc[Introduction]\n* xref:architecture:index.adoc[A]\n")
    pages = "architecture/modules/architecture/pages"
    (tmp_path / pages).mkdir(parents=True)
    (tmp_path / pages / "index.adoc").write_text("= T\n:description: The module.\n")

    text = _render(tmp_path)

    assert f"- [A]({pages}/index.adoc): The module." in text, (
        "the link and the description come from the module's page"
    )


@pytest.mark.spec(
    "rp-developer-checks",
    "The generated reference is fresh",
    "two runs give one text",
)
def test_two_runs_give_one_text(tmp_path):
    _write(tmp_path)

    assert _render(tmp_path) == _render(tmp_path), "the text is the same on every run"
