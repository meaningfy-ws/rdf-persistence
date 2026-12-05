"""The testkit helper that declares a tenant's prefixes (tenant-prefix-registry D-6; T8)."""

import pytest

from rdf_persistence.collaboration.services.prefixes import PrefixDeclarations
from rdf_persistence.iris.services.iris import DEFAULT_IRIS
from rdf_persistence.persistence.services.listing import Listings
from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.served_structure import aggregate_keys
from rdf_persistence.testkit import declare_prefixes, fake_session
from tests.toy import TOY_SCHEMA, toy_mapper

pytestmark = pytest.mark.spec(
    "rp-prefix-registry",
    "Tests set a tenant's prefixes without a store",
    "prefixes set on the in-memory store",
)

EPO = "http://data.europa.eu/a4g/ontology#"
M8G = "http://data.europa.eu/m8g/"
VIEW = load_schema(TOY_SCHEMA)
MAPPER = toy_mapper()


async def test_declare_prefixes_declares_each_item_in_key_order() -> None:
    """T8: two prefixes declared through the helper are the tenant's mapping."""
    async with fake_session(keys=aggregate_keys(VIEW), listings=Listings(VIEW)) as session:
        entries = await declare_prefixes(
            session, {"epo": EPO, "m8g": M8G}, view=VIEW, iris=DEFAULT_IRIS, mapper=MAPPER
        )
        registry = PrefixDeclarations(session, view=VIEW, iris=DEFAULT_IRIS, mapper=MAPPER)
        mapping = await registry.mapping()
    assert [e.prefix_name for e in entries] == ["epo", "m8g"], "one entry per item, in key order"
    assert mapping == {"epo": EPO, "m8g": M8G}, "the registry reads back what was declared"
