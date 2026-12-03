"""The toy library of the tutorial (``toy-service.adoc``, step 2), drawn as a ``.qea`` file.

A helper, not a test module. It draws what the page tells the reader to draw in Enterprise Architect:
``MODEL/library`` with the packages ``catalogue``, ``access`` and ``review``, the tenant root
``Library``, the workflow root ``Book``, two role objects and the three-state review machine.
"""

from pathlib import Path

from tests.generator.uml_qea import QeaBuilder

PACKAGE = "MODEL/library"
ROOT_NAME = "library"


def _run_state(role: str, level: str, actions: str) -> str:
    return "".join(
        f"@VAR;Variable={name};Value={value};Op==;@ENDVAR;"
        for name, value in (("role", role), ("level", level), ("actions", actions))
    )


def draw(qea: Path) -> Path:
    """Write the drawing of step 2 to ``qea`` and return its path."""
    builder = QeaBuilder(qea)
    model = builder.package("MODEL")
    library = builder.package("library", parent=model, note="A toy library.")
    catalogue = builder.package("catalogue", parent=library, note="The books and the library.")
    access = builder.package("access", parent=library, note="Who may do what.")
    review = builder.package("review", parent=library, note="The review of a book.")

    tenant = builder.cls(catalogue, "lib:Library", stereotype="tenant root", note="A library.")
    builder.attribute(tenant, "lib:city", "xsd:string", "0", "1", note="Its city.")
    book = builder.cls(catalogue, "lib:Book", note="A book.")
    builder.attribute(book, "lib:author", "xsd:string", "0", "*", note="Its authors.")
    builder.tag(book, "workflow", "review")

    builder.tag(builder.package_element(access), "module_kind", "access")
    holder = builder.cls(access, "lib:LibraryAccess", note="Who holds which role in a library.")
    builder.tag(holder, "rp_mixins", "TenantAccess")
    role_definition = builder.cls(access, "rp:RoleDefinition")
    builder.object_(
        access,
        "librarian",
        role_definition,
        _run_state("librarian", "tenant", "read, modify, delete, administer"),
    )
    builder.object_(access, "reviewer", role_definition, _run_state("reviewer", "tenant", "read"))

    machine = builder.state_machine("Review", review)
    initial = builder.state(review, "", ntype=3)
    draft = builder.state(review, "draft")
    in_review = builder.state(review, "in_review")
    accepted = builder.state(review, "accepted")
    builder.statechart("lib:review", review, (initial, draft, in_review, accepted), parent=machine)
    builder.state_flow(initial, draft)
    builder.state_flow(draft, in_review, tags={"roles": "librarian"})
    builder.state_flow(in_review, accepted, tags={"roles": "reviewer"})
    builder.state_flow(in_review, draft, tags={"roles": "reviewer", "comment_required": "true"})
    return builder.finish()
