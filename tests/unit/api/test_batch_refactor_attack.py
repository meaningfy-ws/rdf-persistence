"""Attack on the refactor of review-floor-sweep task 2.3: ``_replacement`` shares the rules of replace (D-7).

The class check bites before the part check. The part rules only run under the flat IRI policy (the nested
one refuses a foreign part earlier, as "not inside the aggregate"), so the probe goes to ``write_all`` over a
fake store.
"""

import json

import pytest
from rdflib import Dataset, Graph

from rdf_persistence.api.services.aggregates import Aggregates
from rdf_persistence.core.domain.exceptions import NotFound
from rdf_persistence.core.domain.media import JSON
from rdf_persistence.persistence.services.generated.rp_persistence_services import (
    PlannedWrite,
    WriteMethod,
)
from rdf_persistence.testkit import FakeStore
from rdf_persistence.testkit.fakes import FAKE_DATABASE
from tests.unit.api.graph_helpers import same
from tests.unit.api.iri_policy_helpers import (
    ADA,
    BOOK_CLASS,
    DOCUMENTS,
    IRIS,
    TENANT,
    TenancyDouble,
    body,
    chapter_ids,
    create,
    session_on,
)

pytestmark = pytest.mark.spec(
    "rp-service-api", "Several aggregates are written in one transaction", confidence="medium"
)

PUT, DELETE = WriteMethod.PUT, WriteMethod.DELETE


class Flat:
    """``write_all`` over a fake store under the flat IRI policy."""

    def __init__(self) -> None:
        self.store = FakeStore()
        self.aggregates = Aggregates(
            DOCUMENTS,
            TenancyDouble(lambda: session_on(self.store)),  # type: ignore[arg-type]
            iris=IRIS,
        )
        self.marks: list[int | None] = []

    async def open(self) -> str:
        """The IRI of a chapter of a stored book."""
        await self.store.create_dataset(FAKE_DATABASE)
        other = await create(self.aggregates, body({"number": 1}))
        (foreign,) = chapter_ids(
            await self.aggregates.read(TENANT, ADA, other, BOOK_CLASS, guard=None)
        )
        return foreign

    async def snapshot(self) -> dict[str, Graph]:
        """Every graph of the database, by name."""
        data = Dataset()
        data.parse(data=await self.store.export_quads(FAKE_DATABASE), format="nquads")
        return {str(g.identifier): Graph() + g for g in data.graphs()}

    async def write_all(self, *writes: PlannedWrite) -> list[PlannedWrite]:
        return await self.aggregates.write_all(
            TENANT,
            ADA,
            list(writes),
            at=self.marks.append,
            guard=None,
            readable=None,
        )


@pytest.mark.parametrize("method", [PUT, DELETE])
async def test_a_write_all_of_another_class_is_not_found_before_its_parts_are_judged(
    method: WriteMethod,
) -> None:
    """Probe of D-7: ``_replacement`` checks the class first, a delete checks it after ``expected``."""
    flat = Flat()
    foreign = await flat.open()
    magazine, _ = await flat.aggregates.create(
        TENANT,
        ADA,
        DOCUMENTS.aggregates["magazines"],
        "magazines",
        b'{"label": "M"}',
        JSON,
        guard=None,
    )
    _, _, version = await flat.aggregates.read(
        TENANT, ADA, magazine, DOCUMENTS.aggregates["magazines"], guard=None
    )
    before = await flat.snapshot()
    named = {
        "label": "Dune",
        "description": "A planet.",
        "chapters": [{"id": foreign, "number": 1}],
    }
    write = PlannedWrite(
        planned_method=method,
        planned_rp_path="books",
        planned_iri=magazine,
        planned_version=version,
        planned_body=json.dumps(named) if method == PUT else None,
    )

    with pytest.raises(NotFound):
        await flat.write_all(write)

    assert flat.marks[-1] == 0, "the refusal names the write"
    assert same(before, await flat.snapshot()), "nothing was written"
