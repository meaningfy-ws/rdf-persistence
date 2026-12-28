"""The data of the parity world (graphql-read-write D-18): the callers, the policy and a tenant's library.

``tests.parity_world`` holds the steps.
"""

from dataclasses import dataclass
from typing import Any

from rdf_persistence import GrantSet, load_role_definitions
from rdf_persistence.access.domain.generated.rp_access import (
    Action,
    Grant,
    PolicyDocument,
    Prohibition,
    RoleDefinition,
    RoleLevel,
    SlotRule,
)
from rdf_persistence.access.services.policy import AccessPolicy
from tests.scene import Scene
from tests.toy import ROLES, graph_of
from tests.toy_service import ADA, DUNE_BODY, RITA, body_of, nesting_shelf, principal_of

CALLERS = {
    "a reader": RITA,
    "a reader without the right to a slot": "wil",
    "an editor with a Prohibition on a book": "ed",  # the book is dune
    "a caller with a right on one book only": "mia",  # the book is ulysses
}
THEME, GLOSS, BIOGRAPHY = "Hidden Trees", "Hidden gloss", "Hidden biography"
PROTECTED = (
    ("Book", "published"),
    ("Author", "description"),
    ("Magazine", "description"),
    ("SpecialIssue", "theme"),
)


def policy() -> AccessPolicy:
    """The toy's roles and an ``assistant``, who reads the tenant but none of the ``PROTECTED`` slots."""
    assistant = RoleDefinition(role="assistant", level=RoleLevel.TENANT, actions=[Action.READ])
    slots = [
        SlotRule(
            class_name=cls,
            slot_name=slot,
            reader_roles=["librarian", "reader"],
            modifier_roles=["librarian"],
        )
        for cls, slot in PROTECTED
    ]
    roles = [*load_role_definitions(ROLES), assistant]
    return AccessPolicy.from_document(PolicyDocument(roles=roles, slots=slots))


@dataclass
class Library:
    """One of the two tenants: its scene, and the IRI of each aggregate by name."""

    scene: Scene
    iris: dict[str, str]

    async def make(self, name: str, collection: str, **body: Any) -> None:
        scene = self.scene
        made = await scene.http.post(
            f"{scene.tenant}/{collection}", json=body, headers=scene.headers(ADA)
        )
        assert made.status_code == 201, made.text
        self.iris[name] = made.json()["id"]

    async def fill(self) -> None:
        """Two authors, three books beside dune, two nested shelves, a magazine and a special issue."""
        iris, shelf = self.iris, body_of(nesting_shelf())
        await self.make("frank", "authors", label="Frank Herbert", description=BIOGRAPHY)
        await self.make("jane", "authors", label="Jane Austen", description=BIOGRAPHY)
        messiah = {
            "label": "Dune Messiah",
            "description": "A sequel.",
            "isbn": "2",
            "published": "1969-10-15",
            "titles": [{"@value": "Der Herr des Wüstenplaneten", "@language": "de"}],
            "written_by": iris["frank"],
            "sequel_of": iris["dune"],
            "formats": [
                {"type": "PrintFormat", "pages": 256, "printed_by": iris["frank"]},
                {"type": "DigitalFormat", "file_size": 4, "checksums": [{"value": "ab"}]},
            ],
            "chapters": [
                {
                    "number": 1,
                    "notes": [{"type": "MarginNote", "label": "m", "margin_side": "left"}],
                }
            ],
        }
        await self.make("messiah", "books", **{**DUNE_BODY, **messiah})
        await self.make(
            "emma",
            "books",
            label="Emma",
            description="A novel, and no dune in it.",
            isbn="3",
            published="1815-12-23",
            genre="nonfiction",
            written_by=iris["jane"],
            sequel_of=iris["messiah"],
        )
        await self.make("ulysses", "books", label="Ulysses", description="A day.")
        await self.make("inner", "shelves", **{**shelf, "label": "In", "has_part": [iris["emma"]]})
        held = [iris["dune"], iris["inner"]]
        await self.make("top", "shelves", **{**shelf, "label": "Top", "has_part": held})
        await self.make("plain", "magazines", label="Plain", description=GLOSS)
        await self.make(
            "issue", "magazines", type="SpecialIssue", label="Issue", description=GLOSS, theme=THEME
        )

    async def grant(self, own: Action = Action.READ) -> None:
        """Give each of ``CALLERS`` what its name says; ``own`` is the right on the one book."""
        scene, iris = self.scene, self.iris
        roles = {ADA: "librarian", "ed": "librarian", RITA: "reader", "wil": "assistant"}
        grants = [
            Grant(assignee=principal_of(who), target=scene.tenant_iri, role=role)
            for who, role in roles.items()
        ]
        own = Grant(assignee=principal_of("mia"), target=graph_of(iris["ulysses"]), action=own)
        ban = Prohibition(
            assignee=principal_of("ed"), target=graph_of(iris["dune"]), action=Action.READ
        )
        scene.access_etag = await scene.set_grants(
            GrantSet(grants=[*grants, own], prohibitions=[ban])
        )
