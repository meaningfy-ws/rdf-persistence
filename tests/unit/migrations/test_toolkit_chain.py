"""The toolkit's own migration chain: the versions it holds and what its last two migrations do
(collection-has-part TC-1, comment-activity-graph D-7)."""

import pytest
from rdflib import URIRef

from rdf_persistence.iris.domain.layout import stamps_graph_iri
from rdf_persistence.migrations.services.migrations import (
    chain_of,
    load_migration,
    migration_request,
    versions,
    with_classes,
)
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.vocabulary import TOOLKIT_MIGRATIONS, metamodel

pytestmark = pytest.mark.spec(
    "rp-reference-collections",
    "Collections state their members with dct:hasPart",
    "stored collections are migrated",
)

SECOND_TO_THIRD = TOOLKIT_MIGRATIONS / "2__3.yaml"
THIRD_TO_FOURTH = TOOLKIT_MIGRATIONS / "3__4.yaml"
STAMPS = stamps_graph_iri("https://example.org/")


@pytest.mark.spec(
    "rp-schema-migrations",
    "The toolkit's migration to version 5 places stored comment activities by every class of a comment",
)
def test_the_toolkits_chain_runs_from_version_one_to_five():
    _, chain = chain_of(metamodel(), TOOLKIT_MIGRATIONS)
    assert versions(chain) == ("1", "2", "3", "4", "5"), "version 5 follows version 4"


@pytest.mark.spec(
    "rp-schema-migrations",
    "The toolkit's migration to version 5 places stored comment activities by every class of a comment",
)
def test_the_step_from_four_to_five_lists_the_classes_it_is_given():
    found = chain_of(metamodel(), TOOLKIT_MIGRATIONS)
    own = [URIRef(f"https://example.org/ns/{name}") for name in ("Remark", "Note")]
    of_one, of_all = f"IN (<{v.ANNOTATION}>)", f"IN (<{v.ANNOTATION}>, <{own[1]}>, <{own[0]}>)"

    _, (_, filled) = with_classes(found, v.ANNOTATION, own)

    _, (_, before) = found
    assert filled[:-1] == before[:-1], "the published steps stay as they are"
    for old, new in zip(before[-1].steps, filled[-1].steps, strict=True):
        assert of_one in old.where_pattern, f"{old.title}: it names the toolkit's class"
        assert new.where_pattern == old.where_pattern.replace(of_one, of_all), old.title
        assert new.insert_into_sibling == "/comments", f"{old.title}: into the sibling"
        assert new.insert_pattern == new.delete_pattern, f"{old.title}: what it takes, it keeps"
    assert migration_request(filled[-1], STAMPS), "each step passes the check of its patterns"
    assert with_classes(found, v.ANNOTATION, ()) == found, "none given: the toolkit's class alone"


@pytest.mark.spec(
    "rp-schema-migrations",
    "The toolkit's migration to version 4 moves stored comment activities",
)
def test_the_migration_from_three_to_four_moves_what_it_matches_to_the_sibling():
    migration = load_migration(THIRD_TO_FOURTH)
    assert (migration.from_version, migration.to_version) == ("3", "4"), "it moves 3 to 4"
    steps = migration.steps or []
    assert len(steps) == 10, "the steps of D-7"
    for step in steps:
        assert step.insert_into_sibling == "/comments", f"{step.title}: into the sibling"
        assert step.insert_pattern == step.delete_pattern, f"{step.title}: what it takes, it keeps"
    assert migration_request(migration, STAMPS), "each step passes the check of its patterns"


def test_the_migration_from_two_to_three_is_one_step_that_loads_and_makes_a_request():
    migration = load_migration(SECOND_TO_THIRD)  # refuses a prefixed name or a ?rp_ variable
    assert (migration.from_version, migration.to_version) == ("2", "3"), "it moves 2 to 3"
    assert migration.steps, "it has steps"
    assert len(migration.steps) == 1, "one step"
    assert migration_request(migration, STAMPS), "the step becomes a guarded update request"
