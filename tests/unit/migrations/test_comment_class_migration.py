"""The toolkit's migration from 4 to 5: the activity of a comment is kept with the comment activities whatever its class."""

import sys

import pytest
from hypothesis import given, settings

from rdf_persistence.migrations.services.migrations import with_classes
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.schema.services.comment_classes import CommentClasses
from rdf_persistence.tenancy.services.migration_runner import migrate_database, migrate_dataset
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.migration_helpers import RP, STAMPS, stamp
from tests.unit.activity_helpers import B1, BOOK, opened
from tests.unit.activity_records import comment_slots_name_comments, record, small_records
from tests.unit.migrations.comment_activity_fixture import (
    REGISTRY,
    REMARK,
    REMARKS,
    STORED,
    TOOLKIT,
    WITH_REMARK,
    at_version_four,
    at_version_three,
    every_activity,
    expected_quads,
    put_dataset,
    quads_held,
    quads_of,
)

REQUIREMENT = (
    "rp-schema-migrations",
    "The toolkit's migration to version 5 places stored comment activities by every class of a comment",
)
pytestmark = pytest.mark.spec(*REQUIREMENT)


@pytest.fixture
async def store() -> FakeStore:
    """The tenant of the fixture at version 4, its comments of the application's own class."""
    made = FakeStore()
    await made.create_dataset(FAKE_DATABASE)
    await put_dataset(made, FAKE_DATABASE, at_version_four(REMARKS))
    return made


@pytest.mark.spec(*REQUIREMENT, "a comment of a class with its own class IRI")
@pytest.mark.parametrize("start", [at_version_three, at_version_four])
@pytest.mark.parametrize("records", [STORED, REMARKS], ids=["the toolkit's class", "its own"])
def test_each_stored_record_is_divided_as_a_new_one(start, records):
    data = start(records)
    migrate_dataset(data, WITH_REMARK, STAMPS, registry=REGISTRY)
    assert quads_of(data) == expected_quads(records, REMARK), "the halves of the placement rule"


@pytest.mark.spec(*REQUIREMENT, "a class the schema does not know")
@pytest.mark.spec(*REQUIREMENT, "a stored statement that names a comment")
def test_a_record_of_a_class_the_schema_does_not_know_is_divided_as_one_of_a_comment():
    known = CommentClasses([v.ANNOTATION])
    known.others = frozenset({BOOK})
    data = at_version_four(REMARKS)
    migrate_dataset(
        data, [with_classes(TOOLKIT[0], v.ANNOTATION, known)], STAMPS, registry=REGISTRY
    )
    assert quads_of(data) == expected_quads(REMARKS, REMARK), "the halves of the placement rule"


SAID = "https://example.org/comment/{}"
KNOWN = CommentClasses([v.ANNOTATION])
KNOWN.others = frozenset({BOOK})
CHAINS = {
    "a class of the application's": WITH_REMARK,
    "a class the schema does not know": [with_classes(TOOLKIT[0], v.ANNOTATION, KNOWN)],
}
CHANGED = {
    "a book and many comments": lambda n: [(B1,), (SAID.format(n),), (B1, SAID.format(n))][n % 3],
    "one comment many times": lambda n: (SAID.format(0),),
    "a book and one comment many times": lambda n: (B1, SAID.format(0)),
}


def calls_to_migrate(size: int, changed, chain) -> int:
    """How many Python calls the step takes in memory for ``size`` records of what is ``changed``:
    the work, whatever the speed of the machine."""
    records = {}
    for n in range(size):
        iri, made = f"urn:uuid:{n}", changed(n)
        classes = {one: str(BOOK if one == B1 else REMARK) for one in made}
        records[iri] = record(iri, n, made=made, classes=classes)
    data, calls = at_version_four(records), 0

    def count(frame, event, arg):
        nonlocal calls
        calls += event == "call"

    before = sys.getprofile()
    sys.setprofile(count)
    try:
        migrate_dataset(data, chain, STAMPS, registry=REGISTRY)
    finally:
        sys.setprofile(before)
    assert quads_of(data) == expected_quads(records, REMARK), "the premise: they are divided"
    return calls


@pytest.mark.parametrize("chain", CHAINS.values(), ids=CHAINS)
@pytest.mark.parametrize("changed", CHANGED.values(), ids=CHANGED)
def test_the_work_of_the_step_in_memory_grows_evenly_with_the_records(changed, chain):
    none, once, twice = (calls_to_migrate(size, changed, chain) for size in (0, 60, 120))
    assert twice - none < 2.5 * (once - none), "twice the records, about twice the work"


@pytest.mark.slow
@settings(max_examples=min(settings().max_examples, 20))  # three migrations each
@given(small_records(str(REMARK)).filter(comment_slots_name_comments))
def test_any_stored_records_are_divided_as_new_ones(records):
    data = at_version_four(records)
    migrate_dataset(data, WITH_REMARK, STAMPS, registry=REGISTRY)
    once = quads_of(data)
    assert once == expected_quads(records, REMARK), "the halves of the placement rule"

    data.graph(STAMPS).set(stamp(RP, "4"))  # without the guard of the stamp
    migrate_dataset(data, WITH_REMARK, STAMPS, registry=REGISTRY)
    assert quads_of(data) == once, "the steps find nothing in what they left"


@pytest.mark.spec(*REQUIREMENT, "a second run of the step to version 5")
async def test_the_activities_read_are_those_read_before_and_a_second_run_changes_nothing(store):
    async with opened(store) as session:
        before = await every_activity(session)
    assert all(before[:2]), "some are pending and some relayed"

    for run in ("the first run", "the second run"):
        await migrate_database(store, FAKE_DATABASE, WITH_REMARK, STAMPS, registry=REGISTRY)
        held = await quads_held(store, FAKE_DATABASE)
        assert held == expected_quads(REMARKS, REMARK), f"{run}: in the store as in memory"
        async with opened(store) as session:
            assert await every_activity(session) == before, f"{run}: the same activities"
