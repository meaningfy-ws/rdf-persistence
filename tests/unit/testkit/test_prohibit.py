"""``testkit.prohibit`` forbids a principal an action on a tenant or an aggregate through ``kit.set_grants`` (DEC-6, D-3)."""

from types import SimpleNamespace
from typing import Any

import pytest

from rdf_persistence.access.domain.generated.rp_access import Action, Grant, Prohibition
from rdf_persistence.access.services.generated.rp_access_services import GrantSet
from rdf_persistence.iris.domain.layout import graph_iri
from rdf_persistence.testkit import prohibit

TENANT = "https://example.org/tenant/t1"
AGGREGATE = "https://example.org/tenant/t1/job/j1"
OUTSIDE = "https://example.org/tenant/t2/job/j9"
VERSION = "v-7"
ME = "https://example.org/user/me"


class _Kit:
    """The part of the service kit that ``prohibit`` uses, over one in-memory access record."""

    def __init__(self, grants: list[Grant], prohibitions: list[Prohibition] | None) -> None:
        self.record = SimpleNamespace(grants=grants, prohibitions=prohibitions)
        self.written: list[tuple[Any, ...]] = []
        self.toolkit = object()
        self.tenancy = SimpleNamespace(get=self._get, toolkit=self.toolkit)
        self.iris = SimpleNamespace(is_aggregate=lambda tenant, iri: iri == AGGREGATE)

    async def _get(self, tenant: str) -> tuple[Any, str]:
        return self.record, VERSION

    async def set_grants(
        self, tenant: str, grants: GrantSet, if_version: str, principal: object
    ) -> str:
        self.written.append((tenant, grants, if_version, principal))
        return "v-8"


def _kit() -> _Kit:
    grant = Grant(assignee=ME, target=TENANT, role="editor")
    other = Prohibition(assignee="https://example.org/user/x", target=TENANT, action=Action.MODIFY)
    return _Kit([grant], [other])


@pytest.mark.parametrize(
    ("target", "scope"),
    [(AGGREGATE, str(graph_iri(AGGREGATE))), (TENANT, TENANT)],
    ids=["aggregate-graph", "tenant"],
)
async def test_prohibit_adds_one_prohibition_and_keeps_the_rest(target: str, scope: str) -> None:
    kit = _kit()

    answer = await prohibit(kit, TENANT, ME, target)  # type: ignore[arg-type]

    assert answer == "v-8", "the version set_grants answers is returned"
    assert len(kit.written) == 1, "one write"
    tenant, grants, if_version, principal = kit.written[0]
    assert (tenant, if_version, principal) == (TENANT, VERSION, kit.toolkit), (
        "written at the record's version, as the toolkit"
    )
    assert grants.grants == kit.record.grants, "every grant is kept"
    assert grants.prohibitions == [
        *kit.record.prohibitions,
        Prohibition(assignee=ME, target=scope, action=Action.READ),
    ], "the existing prohibitions are kept and the new one is appended"


async def test_a_target_outside_the_tenant_is_refused_before_any_write() -> None:
    kit = _kit()

    with pytest.raises(ValueError, match="t2/job/j9"):
        await prohibit(kit, TENANT, ME, OUTSIDE)  # type: ignore[arg-type]

    assert kit.written == [], "nothing is written"


async def test_prohibiting_twice_writes_once_and_answers_the_record_version() -> None:
    kit = _kit()
    kit.record.prohibitions = [Prohibition(assignee=ME, target=TENANT, action=Action.READ)]

    answer = await prohibit(kit, TENANT, ME, TENANT)  # type: ignore[arg-type]

    assert kit.written == [], "an equal prohibition is not written again"
    assert answer == VERSION, "the record's version is answered"
