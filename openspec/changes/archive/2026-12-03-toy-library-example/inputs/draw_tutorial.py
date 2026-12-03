"""Probe (planning evidence, throw-away): draw the toy-service tutorial's step 2 with QeaBuilder,
then run step 3's two converter commands. Usage: python draw_tutorial.py <out-folder>."""

import sys
from pathlib import Path

from rdf_persistence_generation.uml.entrypoints.cli import main as convert
from tests.generator.uml_qea import QeaBuilder

PREFIXES = """\
schema_base: https://example.org/ns/library/
default_prefix: lib
version: "1"
prefixes:
  lib: https://example.org/ns/library#
  rp: https://meaningfy.ws/ns/rdf-persistence#
"""


def run_state(role: str, level: str, actions: str) -> str:
    return "".join(
        f"@VAR;Variable={k};Value={v};Op==;@ENDVAR;"
        for k, v in (("role", role), ("level", level), ("actions", actions))
    )


def draw(qea: Path) -> Path:
    b = QeaBuilder(qea)
    model = b.package("MODEL")
    library = b.package("library", parent=model, note="A toy library.")
    catalogue = b.package("catalogue", parent=library, note="The books and the library.")
    access = b.package("access", parent=library, note="Who may do what.")
    review = b.package("review", parent=library, note="The review of a book.")
    lib = b.cls(catalogue, "lib:Library", stereotype="tenant root", note="A library.")
    b.attribute(lib, "lib:city", "xsd:string", "0", "1", note="Its city.")
    book = b.cls(catalogue, "lib:Book", note="A book.")
    b.attribute(book, "lib:author", "xsd:string", "0", "*", note="Its authors.")
    b.tag(book, "workflow", "review")
    b.tag(b.package_element(access), "module_kind", "access")
    acc = b.cls(access, "lib:LibraryAccess", note="Who holds which role in a library.")
    b.tag(acc, "rp_mixins", "TenantAccess")
    rd = b.cls(access, "rp:RoleDefinition")
    b.object_(access, "librarian", rd, run_state("librarian", "tenant", "read, modify, delete, administer"))
    b.object_(access, "reviewer", rd, run_state("reviewer", "tenant", "read"))
    machine = b.state_machine("Review", review)
    initial = b.state(review, "", ntype=3)
    draft = b.state(review, "draft")
    in_review = b.state(review, "in_review")
    accepted = b.state(review, "accepted")
    b.statechart("lib:review", review, (initial, draft, in_review, accepted), parent=machine)
    b.state_flow(initial, draft)
    b.state_flow(draft, in_review, tags={"roles": "librarian"})
    b.state_flow(in_review, accepted, tags={"roles": "reviewer"})
    b.state_flow(in_review, draft, tags={"roles": "reviewer", "comment_required": "true"})
    return b.finish()


if __name__ == "__main__":
    out = Path(sys.argv[1])
    (out / "uml").mkdir(parents=True, exist_ok=True)
    (out / "uml/prefixes.yaml").write_text(PREFIXES)
    qea = draw(out / "uml/library.qea")
    common = [str(qea), "--package", "MODEL/library", "--prefixes", str(out / "uml/prefixes.yaml")]
    print("check exit", convert([*common, "--check"]))
    print("convert exit", convert([*common, "--out", str(out / "models"), "--root-name", "library"]))
