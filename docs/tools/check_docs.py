"""Consistency checks for the rdf-persistence docs (run by `make check-docs`).

1. Every page but the background study, the package and the tests use no consumer terms
   (capability rp-package-boundaries, PD-20).
2. Every page is reachable from the navigation.
3. The testing page names only exported testkit helpers (PD-7).
4. Every playbook serves the pinned mermaid.
5. Every xref and cross reference resolves to a page and an anchor (documentation-improvements
   DEC-7).
6. Every `include::example$` and `include::partial$` names a file and tagged regions that exist.
7. Every page header states its quadrant and, but for archive pages, when it was checked (D-11).
"""

import ast
import os
import re
import sys
import tomllib
from collections.abc import Iterator
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "docs/modules/ROOT"
ARCHITECTURE_PREFIX = "architecture:"
NAV_XREF = re.compile(r"xref:([\w./:\-]+\.adoc)")
OWED_NAME = "docs/pages-owed.toml"
PAGES_OWED = ROOT / OWED_NAME
OWED_KEYS = ("path", "gap", "nav", "change")
CODE_DIRS = ["rdf_persistence", "rdf_persistence_generation", "tests", "examples"]
BYTECODE_DIR = "__pycache__"
VENV_DIR = ".venv"
NODE_DIR = "node_modules"
ALL_NAME = "__all__"
MERMAID_PIN = "mermaid@"
CODE_SUFFIXES = {
    ".py",
    ".yaml",
    ".yml",
    ".toml",
    ".feature",
    ".ttl",
    ".jsonld",
    ".json",
    ".ini",
    ".md",
    ".ts",
    ".tsx",
}
FORBIDDEN = [
    "MWB",
    "Mapping Workbench",
    "mapping project",
    "conceptual mapping",
    "technical mapping",
]


def modules() -> dict[str, Path]:
    """Each module's folder by the prefix that names its pages, none for `ROOT`; one may be absent."""
    repo = MODULE.parents[2]
    return {"": MODULE, ARCHITECTURE_PREFIX: repo / "architecture/modules/architecture"}


def module_of(file: Path) -> tuple[str, Path]:
    return next(
        (prefix, folder) for prefix, folder in modules().items() if file.is_relative_to(folder)
    )


def pages() -> list[Path]:
    return [p for folder in modules().values() for p in sorted((folder / "pages").rglob("*.adoc"))]


def rel(page: Path) -> str:
    prefix, folder = module_of(page)
    return prefix + page.relative_to(folder / "pages").as_posix()


def qualify(target: str, prefix: str) -> str:
    """The name of the page a `target` written in the module of `prefix` means."""
    if target.startswith(ROOT_MODULE):
        return target.removeprefix(ROOT_MODULE)
    return target if MODULE_MARK in target else prefix + target


def nav_targets(text: str) -> list[str]:
    return [qualify(target, "") for target in NAV_XREF.findall(text)]


def code_files() -> list[Path]:
    return sorted(
        f
        for d in CODE_DIRS
        for f in (ROOT / d).rglob("*")
        if f.suffix in CODE_SUFFIXES
        and not {BYTECODE_DIR, VENV_DIR, NODE_DIR} & set(f.relative_to(ROOT).parts)
    )


def forbidden_in(files: list[Path]) -> list[str]:
    errors = []
    for f in files:
        lines = f.read_text(errors="replace").splitlines()
        errors += [
            f"{f.relative_to(ROOT)}:{number}: uses '{t}'"
            for number, line in enumerate(lines, 1)
            for t in FORBIDDEN
            if re.search(rf"\b{re.escape(t)}\b", line)
        ]
    return errors


def check_forbidden_terms() -> list[str]:
    read = [p for p in pages() if not rel(p).startswith("background/")]
    # The record tables are rendered into the pages by `include::example$` (D-20).
    tables = sorted((modules()[ARCHITECTURE_PREFIX] / "examples").glob("*.csv"))
    return forbidden_in(read + tables) + forbidden_in(code_files())


def check_nav() -> list[str]:
    linked = set(nav_targets((MODULE / "nav.adoc").read_text()))
    return [f"page not in nav: {rel(p)}" for p in pages() if rel(p) not in linked]


def _owed_row_problem(row: dict, seen: set[str]) -> str | None:
    for key in OWED_KEYS:
        if key not in row:
            return f"missing {key}"
        if not isinstance(row[key], str):
            return f"{key} is not a string"
    if not row["path"].endswith(".adoc"):
        return f"path {row['path']} is not .adoc"
    if not re.fullmatch(r"G\d+|-", row["gap"]):
        return f"gap {row['gap']} is not G<n> or -"
    if row["path"] in seen:
        return f"path {row['path']} twice"
    return None


def _nav_sections() -> dict[str, set[str]]:
    sections: dict[str, set[str]] = {}
    title = "(top)"
    for line in (MODULE / "nav.adoc").read_text().splitlines():
        if heading := re.match(r"^\.(\S.*)$", line):
            title = heading.group(1)
        for target in nav_targets(line):
            sections.setdefault(target, set()).add(title)
    return sections


def check_pages_owed() -> list[str]:
    if not PAGES_OWED.is_file():
        return [f"{OWED_NAME}: missing"]
    rows = tomllib.loads(PAGES_OWED.read_text()).get("page", [])
    changes = ROOT / "openspec/changes"
    sections = _nav_sections()
    errors: list[str] = []
    seen: set[str] = set()
    for n, row in enumerate(rows, start=1):
        if problem := _owed_row_problem(row, seen):
            errors.append(f"{OWED_NAME}: page {n}: {problem}")
            continue
        path, change = row["path"], row["change"]
        seen.add(path)
        archived = any(
            re.fullmatch(rf"\d{{4}}-\d{{2}}-\d{{2}}-{re.escape(change)}", d.name)
            for d in (changes / "archive").glob("*")
            if d.is_dir()
        )
        present = (MODULE / "pages" / path).is_file()
        if not (changes / change).is_dir() and not archived:
            errors.append(f"{OWED_NAME}: {path} names no change {change}")
        elif not (changes / change).is_dir() and not present:
            errors.append(f"{change} is archived but owes {path}")
        if present:
            errors += [
                f"{path}: in nav under {found}, register says {row['nav']}"
                for found in sorted(sections.get(path, set()) - {row["nav"]})
            ]
    return errors


def testkit_exports(testkit: Path) -> set[str] | None:
    """The names in the testkit's ``__all__``, or None if it declares none."""
    init = testkit / "__init__.py"
    for node in ast.parse(init.read_text()).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == ALL_NAME for t in node.targets
        ):
            return set(ast.literal_eval(node.value))
    return None


def check_testkit_names() -> list[str]:
    testkit = ROOT / "rdf_persistence/testkit"
    exports = testkit_exports(testkit)
    if exports is None:
        return [f"{testkit.relative_to(ROOT)}/__init__.py: defines no __all__"]
    known = (
        exports
        | {p.stem for p in testkit.glob("*.py")}
        | {p.name for p in testkit.iterdir() if p.is_dir()}
    )
    page = MODULE / "pages/develop/testing.adoc"
    return [
        f"{rel(page)}: testkit.{name} is not exported"
        for name in sorted(set(re.findall(r"testkit\.(\w+)", page.read_text())) - known)
    ]


def check_mermaid_pin() -> list[str]:
    """Every playbook serves the mermaid the Makefile pins, so the site draws what `make check-diagrams` rendered."""
    pin = re.search(r"^MERMAID_VERSION\s*=\s*(\S+)", (ROOT / "Makefile").read_text(), re.M)
    if not pin:
        return ["Makefile: no MERMAID_VERSION"]
    wanted = f"mermaid@{pin.group(1)}/"
    return [
        f"{book.relative_to(ROOT)}: serves another mermaid than {pin.group(1)}"
        for book in sorted((ROOT / "docs").glob("antora-playbook*.yml"))
        if MERMAID_PIN in book.read_text() and wanted not in book.read_text()
    ]


VERBATIM = re.compile(r"^(-{4,}|\.{4,}|\+{4,}|/{4,})\s*$")
CODE_SPAN = re.compile(r"`[^`]*`")
XREF = re.compile(r"xref:([^\[\s]*)\[")
CROSS_REF = re.compile(r"<<([^>,\s]+)(?:,[^>]*)?>>")
HEADING = re.compile(r"^(={2,6})\s+(.+?)\s*$")
EXPLICIT_IDS = [
    re.compile(r"\[\[([\w:.-]+)(?:,[^\]]*)?\]\]"),
    re.compile(r"^\[[\w-]*#([\w:-]+)[^\]]*\]\s*$"),
    re.compile(r"anchor:([\w:-]+)\["),
]
ALIASES = re.compile(r"^:page-aliases:\s*(.+)$", re.M)
ROOT_MODULE = "ROOT:"
MODULE_MARK = ":"  # a target still holding one names another component or module
ATTRIBUTE_MARK = "{"  # a target built from an attribute cannot be resolved statically


def playbook_attribute(name: str, default: str) -> str:
    """An AsciiDoc attribute the site playbook sets, e.g. `idseparator: '-'`."""
    playbook = (ROOT / "docs/antora-playbook.yml").read_text()
    found = re.search(rf"^\s*{name}:\s*'([^']*)'", playbook, re.M)
    return found.group(1) if found else default


def section_id(title: str, prefix: str = "", separator: str = "-") -> str:
    """The id Asciidoctor gives a section title (the site sets idprefix '' and idseparator '-')."""
    text = re.sub(r"`([^`]*)`", r"\1", title)
    text = re.sub(r"(?<!\w)[*_]+(\S(?:.*?\S)?)[*_]+(?!\w)", r"\1", text)
    text = re.sub(r"[^\w .-]+", "", text.lower())
    text = (prefix + re.sub(r"[ .-]+", separator, text)).rstrip(separator)
    return text.lstrip(separator) if not prefix else text


def content_lines(text: str) -> list[str]:
    """The lines of a page outside verbatim blocks and comments, code spans removed."""
    lines, fence = [], None
    for line in text.splitlines():
        delimiter = VERBATIM.match(line)
        if fence:
            fence = None if line.strip() == fence else fence
        elif delimiter:
            fence = delimiter.group(1)
        elif not line.startswith("//"):
            lines.append(CODE_SPAN.sub("", line))
    return lines


def page_ids(text: str, prefix: str = "", separator: str = "-") -> set[str]:
    """Every anchor a page defines: explicit ids and the implicit ids of its section titles."""
    ids: set[str] = set()
    explicit_above = False
    for line in content_lines(text):
        found = [m for rx in EXPLICIT_IDS for m in rx.findall(line)]
        ids.update(found)
        heading = HEADING.match(line)
        if heading and not explicit_above:
            base = section_id(heading.group(2), prefix, separator)
            candidate, n = base, 1
            while candidate in ids:
                n += 1
                candidate = f"{base}{separator}{n}"
            ids.add(candidate)
        explicit_above = bool(found) and line.lstrip().startswith("[") and not heading
    return ids


def link_targets(text: str) -> list[tuple[str, str]]:
    """Each link of a page as (page, anchor); page '' is the page itself."""
    targets = []
    for line in content_lines(text):
        for target in XREF.findall(line) + CROSS_REF.findall(line):
            page, _, anchor = target.partition("#")
            if not page.endswith(".adoc"):
                page, anchor = "", anchor or page
            targets.append((page, anchor))
    return targets


def check_links() -> list[str]:
    """Every xref and cross reference names a page (or an alias) and an anchor that exist."""
    prefix, separator = playbook_attribute("idprefix", "_"), playbook_attribute("idseparator", "_")
    texts = {rel(p): expand_partials(p.read_text(), module_of(p)[1]) for p in pages()}
    ids = {name: page_ids(text, prefix, separator) for name, text in texts.items()}
    for name, text in texts.items():
        for line in ALIASES.findall(text):
            for alias in line.split(","):
                ids[qualify(alias.strip(), name[: name.find(MODULE_MARK) + 1])] = ids[name]
    sources = {**texts, "nav.adoc": (MODULE / "nav.adoc").read_text()}
    errors = []
    for name, text in sources.items():
        for written, anchor in link_targets(text):
            page = written and qualify(written, name[: name.find(MODULE_MARK) + 1])
            other = MODULE_MARK in page.removeprefix(ARCHITECTURE_PREFIX)
            if other or ATTRIBUTE_MARK in page + anchor:
                continue  # another component or module, or an attribute: not ours to resolve
            target = page or name
            shown = f"{page}#{anchor}" if page and anchor else page or anchor
            if target not in ids:
                errors.append(f"{name}: links to a page that does not exist: {shown}")
            elif anchor and anchor not in ids[target]:
                errors.append(f"{name}: links to an anchor that does not exist: {shown}")
    return errors


def mermaid_markdown() -> str:
    """Every `[mermaid]` block of every page, as one Markdown file the mermaid CLI renders at once."""
    blocks = re.compile(r"^\[mermaid\]\n\.{4}\n(.*?)\n\.{4}$", re.M | re.S)
    partial = re.compile(r"^include::partial\$([^\[]+)\[\]$", re.M)

    def expanded(page: Path, body: str) -> str:
        root = module_of(page)[1] / "partials"
        return partial.sub(lambda m: (root / m.group(1)).read_text().rstrip(), body)

    return "".join(
        f"<!-- {rel(page)} -->\n```mermaid\n{expanded(page, body)}\n```\n\n"
        for page in pages()
        for body in blocks.findall(page.read_text())
    )


SPECS = ROOT / "openspec/specs"
MD_LINK_OPEN = "]("
MD_TITLE = re.compile(r"""\s+(?:"[^"]*"|'[^']*')\s*\)""")
MD_FENCE = re.compile(r"^\s*(```|~~~)")
MD_CODE_SPAN = re.compile(r"(`[^`]*`)")
SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")
FIX_FLAG = "--fix-spec-links"
MERMAID_FLAG = "--mermaid-markdown"


def _link_target_end(line: str, start: int) -> int | None:
    """The end of the link target that begins at `start`: the `)` that balances the link, or the whitespace before a title; None when the link does not close."""
    depth, end = 1, start
    while end < len(line) and not line[end].isspace():
        depth += {"(": 1, ")": -1}.get(line[end], 0)
        if depth == 0:
            return end if end > start else None
        end += 1
    if depth == 1 and end > start and MD_TITLE.match(line, end):
        return end
    return None


def spec_links(text: str) -> Iterator[tuple[int, str]]:
    """Each link of the Markdown `text` outside fenced blocks and inline code, as (offset, target).

    The target runs to the `)` that balances it; a title after whitespace is left out of it.
    """
    offset, fenced = 0, False
    for line in text.splitlines(keepends=True):
        if MD_FENCE.match(line):
            fenced = not fenced
        elif not fenced:
            part_at = offset
            for part in MD_CODE_SPAN.split(line):
                if not part.startswith("`"):
                    at = part.find(MD_LINK_OPEN)
                    while at != -1:
                        start = at + len(MD_LINK_OPEN)
                        end = _link_target_end(part, start)
                        if end is not None:
                            yield part_at + start, part[start:end]
                        at = part.find(MD_LINK_OPEN, start)
                part_at += len(part)
        offset += len(line)


def map_spec_links(text: str, rewrite) -> str:
    """The Markdown `text` with each link target (its title kept) passed through `rewrite`."""
    pieces, last = [], 0
    for start, target in spec_links(text):
        pieces += [text[last:start], rewrite(target)]
        last = start + len(target)
    return "".join(pieces) + text[last:]


def local_target(target: str) -> str | None:
    """The file part of a link target, or None when it is a URL or an anchor of the same page."""
    if SCHEME.match(target) or target.startswith("#"):
        return None
    return target.partition("#")[0] or None


def spec_files() -> list[Path]:
    return sorted(SPECS.rglob("*.md"))


def is_present(candidate: Path) -> bool:
    """True when `candidate` resolves to a file under the repository root (not a directory, not outside)."""
    resolved = candidate.resolve()
    return resolved.is_file() and resolved.is_relative_to(ROOT.resolve())


def broken_path(spec: Path, target: str) -> str | None:
    """The file part of `target` when it names no file from `spec`'s folder; None for a link that resolves or is not checked."""
    path = local_target(target)
    return path if path and not is_present(spec.parent / path) else None


def check_spec_links() -> list[str]:
    """Every relative link of a living spec names a file that exists (D-4)."""
    return [
        f"{spec.relative_to(ROOT)}: links to a file that does not exist: {target}"
        for spec in spec_files()
        for _, target in spec_links(spec.read_text())
        if broken_path(spec, target) is not None
    ]


def unique_target(spec: Path, path: str) -> Path | None:
    """The one existing file that the link's tail names from the root or from `openspec/`, if exactly one."""
    tail = path
    while tail.startswith(("../", "./")):
        tail = tail.split("/", 1)[1]
    if not tail or tail.startswith("/"):
        return None
    found = {c.resolve(): c for c in (ROOT / tail, ROOT / "openspec" / tail) if is_present(c)}
    return next(iter(found.values())) if len(found) == 1 else None


def fix_spec_links() -> list[str]:
    """Rewrite each broken spec link whose target is unique (D-5); return the `cannot fix` lines of the others."""
    left = []
    for spec in spec_files():
        text = spec.read_text()

        def fix(target: str, spec: Path = spec) -> str:
            path = broken_path(spec, target)
            if path is None:
                return target
            found = unique_target(spec, path)
            if found is None:
                left.append(
                    f"cannot fix {spec.relative_to(ROOT)}: {target} (no or several targets)"
                )
                return target
            anchor = target.partition("#")[1:]
            return os.path.relpath(found, spec.parent).replace(os.sep, "/") + "".join(anchor)

        fixed = map_spec_links(text, fix)
        if fixed != text:
            spec.write_text(fixed)
    return left


UNRELEASED = "Unreleased"
RELEASE_URL = "https://github.com/meaningfy-ws/rdf-persistence"


def changelog_sections(text: str) -> list[tuple[str, int, str]]:
    """Each `## ` section of the changelog as (name, line number of its heading, its text)."""
    heads = list(re.finditer(r"^## .*$", text, re.M))
    return [
        (
            h.group()[3:],
            text.count("\n", 0, h.start()) + 1,
            text[h.start() : heads[i + 1].start() if i + 1 < len(heads) else len(text)],
        )
        for i, h in enumerate(heads)
    ]


def _bracketed(name: str) -> str | None:
    """The text inside the leading brackets of a section name, or None for a heading with none."""
    found = re.match(r"\[([^\]]+)\]", name)
    return found[1] if found else None


def _repeated_headings(sections: list[tuple[str, int, str]]) -> list[str]:
    """One error for each `### ` heading a section repeats."""
    errors = []
    for name, line, body in sections:
        seen: set[str] = set()
        for heading in re.finditer(r"^### .*$", body, re.M):
            if heading.group() in seen:
                at = line + body.count("\n", 0, heading.start())
                errors.append(
                    f"CHANGELOG.md line {at}: repeats the heading {heading.group()} of {name.partition(' - ')[0]}: "
                    "merge its entries under the first"
                )
            seen.add(heading.group())
    return errors


def check_changelog() -> list[str]:
    """CHANGELOG.md holds the release in `VERSION`: its dated section, the release link, no repeated heading, the foot links (D-6)."""
    version = (ROOT / "VERSION").read_text().strip()
    text = (ROOT / "CHANGELOG.md").read_text()
    sections = changelog_sections(text)
    errors = []
    own = [
        s
        for s in sections
        if re.match(rf"^\[{re.escape(version)}\] - \d{{4}}-\d{{2}}-\d{{2}}\s*$", s[0])
    ]
    if not own:
        errors.append(
            f"CHANGELOG.md has no section for {version}: rename [Unreleased] to [{version}] - <date> (develop/index.adoc#release)"
        )
    elif f"releases/tag/v{version}" not in own[0][2]:
        errors.append(
            f"CHANGELOG.md: the [{version}] section does not link its release: end it with "
            f"`Every commit: [the GitHub release]({RELEASE_URL}/releases/tag/v{version}).`"
        )
    errors += _repeated_headings(sections)
    if not re.search(rf"^\[{re.escape(version)}\]: \S+", text, re.M):
        errors.append(
            f"CHANGELOG.md has no foot link for {version}: add `[{version}]: {RELEASE_URL}/compare/v<previous>...v{version}`"
        )
    top = next(
        (b for name, _, _ in sections if (b := _bracketed(name)) not in (None, UNRELEASED)), None
    )
    if top and not re.search(
        rf"^\[{UNRELEASED}\]: \S+/compare/v{re.escape(top)}\.\.\.HEAD$", text, re.M
    ):
        errors.append(
            f"CHANGELOG.md: [{UNRELEASED}] must compare from the topmost section: write `[{UNRELEASED}]: {RELEASE_URL}/compare/v{top}...HEAD`"
        )
    return errors


EXAMPLE_PIN_FILE = "examples/first-api/pyproject.toml"
EXAMPLE_PIN = re.compile(r'^rdf-persistence\s*=\s*\{[^}]*\btag\s*=\s*"([^"]+)"', re.M)


def check_example_pin() -> list[str]:
    """The first tutorial's example pins the release in `VERSION`: its `tag = "v…"` equals `v` + `VERSION` (D-3)."""
    expected = f"v{(ROOT / 'VERSION').read_text().strip()}"
    pin = EXAMPLE_PIN.search((ROOT / EXAMPLE_PIN_FILE).read_text())
    if not pin:
        return [f"{EXAMPLE_PIN_FILE}: has no rdf-persistence tag pin, expected {expected}"]
    if pin.group(1) != expected:
        return [f"{EXAMPLE_PIN_FILE}: pins {pin.group(1)}, expected {expected}"]
    return []


INCLUDE = re.compile(r"^include::(example|partial)\$([^\[]+)\[([^\]]*)\]")
TAG_WILDCARDS = {"*", "**"}
TAG_EXCLUDE = "!"
MAX_INCLUDE_DEPTH = 10  # a partial that includes itself stops here


def include_tags(attributes: str) -> list[str]:
    """The region names an include asks for: `tag=` and `tags=` values, without wildcards and exclusions."""
    names = []
    for attribute in attributes.split(","):
        key, _, value = attribute.strip().partition("=")
        if key in ("tag", "tags"):
            names += value.strip("\"'").split(";")
    return [n for n in names if n and n not in TAG_WILDCARDS and not n.startswith(TAG_EXCLUDE)]


TAG_OPEN, TAG_CLOSE, PARTIAL = "tag", "end", "partial"
LEVEL_OFFSET = re.compile(r"leveloffset=([+-]?\d+)")
SECTION_MARK = re.compile(r"^=+(?=\s)")


def _tagged(lines: list[str], tags: list[str]) -> list[str]:
    """The lines between `tag::<name>[]` and `end::<name>[]` of each named region."""
    kept, open_tags = [], set()
    for line in lines:
        marks = re.findall(r"\b(tag|end)::([^\[\s]+)\[\]", line)
        open_tags |= {name for kind, name in marks if kind == TAG_OPEN}
        open_tags -= {name for kind, name in marks if kind == TAG_CLOSE}
        if not marks and open_tags & set(tags):
            kept.append(line)
    return kept


def expand_partials(
    text: str, module: Path, used: set[Path] | None = None, offset: int = 0, depth: int = 0
) -> str:
    """`text` with each `include::partial$` line replaced by the partial's text, recursively (D-9).

    A `tag=`/`tags=` include keeps only its regions; wildcards and exclusions keep the whole file;
    `leveloffset` shifts the section marks; an `example$` include stays as it is. Partials are those
    of `module`; the files met go into `used`.
    """
    out = []
    for line in text.splitlines():
        found = INCLUDE.match(line)
        if offset and not found:
            line = SECTION_MARK.sub(lambda m: "=" * (len(m.group()) + offset), line)
        if not found or found.group(1) != PARTIAL or depth > MAX_INCLUDE_DEPTH:
            out.append(line)
            continue
        target, attributes = found.group(2), found.group(3)
        file = module / "partials" / target
        if MODULE_MARK in target or ATTRIBUTE_MARK in target or not file.is_file():
            out.append(line)
            continue
        if used is not None:
            used.add(file)
        lines = file.read_text(errors="replace").splitlines()
        tags = include_tags(attributes)
        shift = LEVEL_OFFSET.search(attributes)
        out.append(
            expand_partials(
                "\n".join(_tagged(lines, tags) if tags else lines),
                module,
                used,
                offset + int(shift.group(1) if shift else 0),
                depth + 1,
            )
        )
    return "\n".join(out)


def check_partials_used() -> list[str]:
    """Every file under `partials/` is included by a page, or by a partial that is used (D-9)."""
    used: set[Path] = set()
    for page in pages():
        expand_partials(page.read_text(), module_of(page)[1], used)
    return [
        f"{prefix}{file.relative_to(folder).as_posix()}: no page includes it"
        for prefix, folder in modules().items()
        for file in sorted((folder / "partials").rglob("*"))
        if file.is_file() and file not in used
    ]


def check_includes() -> list[str]:
    """Every `include::example$` and `include::partial$` names a file that exists and the tagged regions it asks for (D-5)."""
    errors = []
    sources = {rel(p): p for p in pages()} | {
        prefix + p.relative_to(folder).as_posix(): p
        for prefix, folder in modules().items()
        for p in sorted((folder / "partials").rglob("*.adoc"))
    }
    for name, page in sources.items():
        module = module_of(page)[1]
        for line in page.read_text().splitlines():
            found = INCLUDE.match(line)
            if not found:
                continue
            family, target, attributes = found.groups()
            if MODULE_MARK in target or ATTRIBUTE_MARK in target:
                continue  # another module, or an attribute: not ours to resolve
            file = module / f"{family}s" / target
            shown = f"{family}${target}"
            if not file.is_file():
                errors.append(f"{name}: includes a file that does not exist: {shown}")
                continue
            text = file.read_text(errors="replace")
            errors += [
                f"{name}: includes tag {tag} that {shown} does not open and close"
                for tag in include_tags(attributes)
                if f"tag::{tag}[]" not in text or f"end::{tag}[]" not in text
            ]
    return errors


REVISED = "revised"
CHECKED = "checked"
ARCHIVE = "archive"
QUADRANTS = {"tutorial", "how-to", "reference", "explanation", ARCHIVE}
PAGE_TAG = re.compile(r"^:page-([\w-]+):[ \t]*(.*?)\s*$")
CHECKED_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def page_header_tags(text: str) -> dict[str, str]:
    """The `:page-*:` attributes of a page's header, the title line to the first blank line."""
    tags: dict[str, str] = {}
    for line in text.splitlines():
        if not line.strip():
            break
        found = PAGE_TAG.match(line)
        if found:
            tags.setdefault(found.group(1), found.group(2))
    return tags


def _checked_error(name: str, value: str, today: date) -> str | None:
    try:
        when = date.fromisoformat(value) if CHECKED_DATE.match(value) else None
    except ValueError:
        when = None
    if when is None:
        return f"{name}: page-checked is not a YYYY-MM-DD date: {value!r}"
    if when > today:
        return f"{name}: page-checked is later than today ({today}): {value}"
    return None


def page_tag_errors(page: Path, text: str, today: date) -> list[str]:
    """What is wrong with the quadrant and date tags of one page header (D-11)."""
    name, tags, errors = page.as_posix(), page_header_tags(text), []
    if REVISED in tags:
        errors.append(f"{name}: page-revised is replaced by page-checked: remove it")
    quadrant = tags.get("quadrant")
    if quadrant is None:
        errors.append(f"{name}: no page-quadrant in the header")
    elif quadrant not in QUADRANTS:
        errors.append(f"{name}: page-quadrant {quadrant!r} is not one of {sorted(QUADRANTS)}")
    if quadrant != ARCHIVE:
        if CHECKED not in tags:
            errors.append(f"{name}: no page-checked in the header")
        elif (error := _checked_error(name, tags[CHECKED], today)) is not None:
            errors.append(error)
    return errors


def check_page_tags(today: date | None = None) -> list[str]:
    """Every page states its quadrant and, but for archive pages, when it was checked (D-11)."""
    # The furthest-ahead day on Earth (UTC+14): a page dated just after midnight there must pass a UTC job.
    today = today or datetime.now(tz=timezone(timedelta(hours=14))).date()
    return [
        error
        for page in pages()
        for error in page_tag_errors(Path(rel(page)), page.read_text(), today)
    ]


def main() -> int:
    if sys.argv[1:2] == [MERMAID_FLAG]:
        Path(sys.argv[2]).write_text(mermaid_markdown())
        return 0
    if sys.argv[1:2] == [FIX_FLAG]:
        left = fix_spec_links()
        print("\n".join(left) if left else "spec links fixed")
        return 1 if left else 0
    errors = (
        check_forbidden_terms()
        + check_nav()
        + check_testkit_names()
        + check_mermaid_pin()
        + check_links()
        + check_includes()
        + check_partials_used()
        + check_spec_links()
        + check_changelog()
        + check_example_pin()
        + check_page_tags()
        + check_pages_owed()
    )
    for e in errors:
        print(f"FAIL {e}")
    print(f"{len(errors)} problem(s)" if errors else "docs check passed")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
