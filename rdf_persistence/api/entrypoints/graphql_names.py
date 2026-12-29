"""The GraphQL names of a model's classes and slots, and who has each (graphql-read-write D-1).

A name is the one the model states (``rp_graphql_name``), else the JSON name with ``-`` turned into
``_``. One table per scope (the types of a schema, the fields of a type) refuses a name GraphQL
cannot carry and a name two would share. It does not import ``graphql``.
"""

import re
from collections.abc import Mapping

from linkml_runtime.linkml_model.meta import ClassDefinition, SlotDefinition
from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.schema_annotations import (
    graphql_name,
    is_bookkeeping,
    is_internal,
    json_name,
)

# The keys of a field's ``extensions``: the name its value has in the JSON served, and the served
# class whose aggregate a reference points at (None for any other field).
JSON_KEY, FOLLOWS = "json", "follows"
# The key of an object type's ``extensions``: the model class it is the type of (graphql-rest-coverage D-15).
MODEL_CLASS = "class"
# Where a document says its class: the class an aggregate was rendered as, which the calls module
# adds, and the plain JSON's own, all a part has.
CLASS_KEY, TYPE_KEY = "@class", "type"
# The fields every aggregate has, to the JSON key of their value. The token's key is no slot's name:
# a class may have a ``version`` slot of its own, served under another GraphQL name.
ID, VERSION = "id", "version"
VERSION_KEY = "@version"
# What the caller may do there, as REST's two headers say it (graphql-rest-coverage D-5).
ALLOWED_ACTIONS, HELD_ROLES = "allowed_actions", "held_roles"
# Where REST serves a file's content (D-6), and where what a mutation left holds it.
CONTENT_URL, CONTENT_KEY = "content_url", "@content_url"

_NAME = re.compile(r"(?!__)[_A-Za-z][_0-9A-Za-z]*")
_AGGREGATE_FIELDS = {
    ID: "the aggregate's IRI",
    VERSION: "the aggregate's version token",
    ALLOWED_ACTIONS: "the actions the caller may take",
    HELD_ROLES: "the roles the caller holds",
    CONTENT_URL: "the address of a file's content",
}


class Names:
    """The names taken in one scope, each with what has it."""

    def __init__(self, taken: Mapping[str, str] | None = None) -> None:
        self._owners = dict(taken or {})

    def claim(self, name: str, owner: str) -> str:
        """Take ``name`` for ``owner``, a phrase that names the class or slot.

        Raises:
            ValueError: GraphQL cannot carry the name, or another owner has it.
        """
        if not _NAME.fullmatch(name):
            raise ValueError(
                f"GraphQL cannot carry {owner} as {name!r}; set `rp_graphql_name` on it"
            )
        if name in self._owners:
            raise ValueError(
                f"GraphQL cannot carry {owner} as {name!r}, the name of {self._owners[name]};"
                " set `rp_graphql_name` on it"
            )
        self._owners[name] = owner
        return name


def owner_of(cls: ClassDefinition) -> str:
    """How an error names the class."""
    return f"the class {cls.name}"


def type_name(cls: ClassDefinition) -> str:
    """The name of the class's own type; the names derived from the class start with it."""
    return graphql_name(cls) or str(cls.name).replace("-", "_")


def slot_owner(cls: ClassDefinition, slot: SlotDefinition) -> str:
    """How an error names the slot."""
    return f"the slot {cls.name}.{slot.name}"


def field_name(slot: SlotDefinition) -> str:
    """The name of the slot's field, in what is read and in what is asked."""
    return graphql_name(slot) or json_name(slot).replace("-", "_")


def slot_fields(
    view: SchemaView, cls: ClassDefinition, *, aggregate: bool
) -> dict[str, SlotDefinition]:
    """The served slots of ``cls`` by GraphQL name; an ``aggregate``'s ``id`` and ``version`` are not among them.

    Raises:
        ValueError: As ``Names.claim``, for two slots, or a slot and a field every aggregate has.
    """
    names = Names(_AGGREGATE_FIELDS if aggregate else None)
    found: dict[str, SlotDefinition] = {}
    for slot in view.class_induced_slots(cls.name):
        name = field_name(slot)
        own = aggregate and slot.identifier and name == ID
        if is_internal(slot) or is_bookkeeping(slot) or own:  # REST's document has no bookkeeping
            continue
        found[names.claim(name, slot_owner(cls, slot))] = slot
    return found
