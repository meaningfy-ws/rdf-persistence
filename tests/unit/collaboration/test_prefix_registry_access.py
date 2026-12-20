"""The prefix registry's access face (tenant-prefix-registry D-3; T4; E7, E8)."""

from collections.abc import Awaitable, Callable
from typing import Any

import pytest

from rdf_persistence import generated_models
from rdf_persistence.access.services.access import AccessRules
from rdf_persistence.access.services.policy import AccessPolicy
from rdf_persistence.access.services.policy_file import load_role_definitions
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.collaboration.services.prefixes import MODULE_MISSING, PrefixRegistry
from rdf_persistence.core.domain.exceptions import Forbidden, NotFound
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.persistence.services.session import Session
from rdf_persistence.schema.services.schema import load_schema
from tests.toy import MODULES, ROLES, VALUE_SCHEMA, caller, held, role, toy_mapper

pytestmark = pytest.mark.spec(
    "rp-prefix-registry", "Readers read the declarations and modifiers write them"
)

EPO = "http://data.europa.eu/a4g/ontology#"
ANY_VERSION = "v1"
WRITES: dict[str, Callable[[PrefixRegistry], Awaitable[Any]]] = {
    "declare": lambda registry: registry.declare("epo", EPO),
    "replace": lambda registry: registry.replace("p1", "epo", EPO, ANY_VERSION),
    "remove": lambda registry: registry.remove("p1", ANY_VERSION),
}


def _registry(collaboration: Callable[..., Collaboration], tenant_role: str) -> PrefixRegistry:
    return collaboration(caller(), held(role(tenant_role))).prefixes


async def test_a_reader_lists_the_declarations(collaboration) -> None:
    """E7, positive: ``read`` is enough to list."""
    registry = _registry(collaboration, "reader")
    assert (await registry.entries()).entries == [], "a reader lists, here an empty tenant"
    assert await registry.mapping() == {}, "and reads the mapping"


@pytest.mark.spec(
    "rp-prefix-registry",
    "Readers read the declarations and modifiers write them",
    "a reader without modify",
)
@pytest.mark.parametrize("write", WRITES)
async def test_a_write_needs_modify(collaboration, write: str) -> None:
    """E7: a reader is refused each write; a librarian reaches the core, which finds no ``p1``."""
    with pytest.raises(Forbidden):
        await WRITES[write](_registry(collaboration, "reader"))
    if write == "declare":
        entry = await WRITES[write](_registry(collaboration, "librarian"))
        assert entry.prefix_name == "epo", "a librarian declares"
        assert await _registry(collaboration, "reader").mapping() == {"epo": EPO}, (
            "a reader sees what the librarian declared"
        )
        return
    with pytest.raises(NotFound):
        await WRITES[write](_registry(collaboration, "librarian"))


@pytest.mark.spec(
    "rp-prefix-registry",
    "A collaboration reads the tenant's prefix mapping",
    "the module is not imported",
)
def test_a_schema_without_the_module_has_no_prefixes(toy_session: Session) -> None:
    """E8: the lookup names the module."""
    view = load_schema(VALUE_SCHEMA)
    bare = Collaboration(
        toy_session,
        view=view,
        policy=AccessPolicy.from_rules(AccessRules(load_role_definitions(ROLES))),
        iris=DEFAULT_IRIS,
        mapper=toy_mapper(),
        models=generated_models(*MODULES),
        listings=Listings(view),
        caller=caller(),
        access=held(role("reader")),
    )
    with pytest.raises(LookupError, match="rp_prefixes") as refused:
        bare.prefixes  # noqa: B018
    assert str(refused.value) == MODULE_MISSING, "the one message of the core"
