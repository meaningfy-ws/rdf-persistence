"""Write `llms.txt`, the index of the docs for a coding agent (docs-generated-reference D-7).

Text processing only: it reads `nav.adoc` and each page's `:description:` and imports nothing of
the toolkit. `docs/tools/reference.py` calls `llms_index` and writes the result at the repository root.
"""

import re
from pathlib import Path

ROOT_PAGES = "docs/modules/ROOT/pages"
ARCHITECTURE = "architecture"
ARCHITECTURE_PAGES = "architecture/modules/architecture/pages"
NAV = "docs/modules/ROOT/nav.adoc"
READ_FIRST = (
    "for-agents.adoc",
    "index.adoc",
    "tutorials/first-api.adoc",
    "howto/index.adoc",
    "reference/index.adoc",
)
LEFT_OUT = frozenset({"Contribute", "Archive"})
RETITLED = {"Explanation": "Optional"}
ENTRY = re.compile(r"^\*+ xref:(?P<target>[^\[]+)\[(?P<label>.*)\]\s*$")
DESCRIPTION = re.compile(r"^:description:\s*(?P<text>.+?)\s*$", re.MULTILINE)
INTRO = (
    "Links are relative to the repository root at the release you read.",
    "`include::partial$X[]` is `docs/modules/ROOT/partials/X`; `example$X` is "
    "`docs/modules/ROOT/examples/X`. On a page under `architecture/`, `example$X` is "
    "`architecture/modules/architecture/examples/X`.",
)


def _page(target: str) -> str:
    """The repository path of the page a nav xref names, `ROOT` when it names no module."""
    module, _, path = target.rpartition(":")
    pages = ARCHITECTURE_PAGES if module == ARCHITECTURE else ROOT_PAGES
    return f"{pages}/{path}"


def description(root: Path, target: str) -> str:
    """The `:description:` of the page the xref `target` names."""
    found = DESCRIPTION.search((root / _page(target)).read_text())
    if not found:
        raise ValueError(f"the page {target} has no :description: line, which llms.txt needs")
    return found["text"]


def nav_sections(root: Path) -> list[tuple[str, list[tuple[str, str]]]]:
    """The nav as (section title, [(label, target)]) in order; entries above the first
    `.Title` line sit in a section titled ``""``. Nested entries count as their section's."""
    sections: list[tuple[str, list[tuple[str, str]]]] = [("", [])]
    for line in (root / NAV).read_text().splitlines():
        if line.startswith(".") and not line.startswith(".."):
            sections.append((line[1:].strip(), []))
            continue
        entry = ENTRY.match(line)
        if entry:
            sections[-1][1].append((entry["label"], entry["target"]))
    return sections


def _line(root: Path, label: str, target: str) -> str:
    path = target.split("#")[0]
    return f"- [{label}]({_page(target)}): {description(root, path)}"


def llms_index(root: Path, read_first: tuple[str, ...] = READ_FIRST) -> str:
    """The text of `llms.txt`: a title, a summary, the Read first list, then the nav's sections."""
    summary = description(root, "index.adoc")
    sections = nav_sections(root)
    labels = {
        target.split("#")[0]: (label, target)
        for _, entries in sections
        for label, target in entries
    }
    lines = ["# rdf-persistence", "", f"> {summary}", "", *INTRO, "", "## Read first", ""]
    lines += [_line(root, *labels[page]) for page in read_first if page in labels]
    taken = set(read_first)
    for title, entries in sections:
        if title in LEFT_OUT:
            continue
        kept = [e for e in entries if e[1].split("#")[0] not in taken]
        if not kept:
            continue
        heading = RETITLED.get(title, title or "Overview")
        lines += ["", f"## {heading}", ""]
        lines += [_line(root, *e) for e in kept]
    return "\n".join(lines) + "\n"
