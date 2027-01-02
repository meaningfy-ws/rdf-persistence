"""The ``Tenancy`` bundle: ``invariants=`` and ``sessions=`` in place of eight session keywords (split-the-themes D-9)."""

import pytest

import rdf_persistence
from rdf_persistence import SessionInvariants, TenantSessionOptions
from rdf_persistence.collaboration.services.schema_sessions import schema_invariants
from rdf_persistence.core.domain.generated.rp_core import AggregateKey, Principal
from rdf_persistence.persistence.services.generated.settings.rp_persistence_settings import (
    LimitSettings,
)
from rdf_persistence.schema.services.served_structure import aggregate_keys
from rdf_persistence.tenancy.services import tenant_sessions
from rdf_persistence.tenancy.services.tenancy import Tenancy
from rdf_persistence.testkit import FakeFileStore, FakeStore
from tests.fixtures.library.domain.generated.library import Library
from tests.fixtures.library.domain.generated.library_access import LibraryAccess
from tests.toy import ADA, SETTINGS, library_slots, toy_mapper, toy_rules

REQ = "Tenancy is built from the session invariants and one options bundle"
pytestmark = pytest.mark.spec("rp-tenancy", REQ, confidence="medium")

CREATOR = Principal(id=ADA)


class _StopError(Exception):
    """Raised by the recording ``open_session`` once it has the keywords."""


def _clock():
    raise AssertionError("never called: the recorder stops first")


# one distinct stand-in per session keyword, so a mix-up shows
LISTINGS, GUARDS, ON_COMMIT, LIMITS = object(), object(), object(), object()
REMOVALS, DEPENDENT, DEPENDENCE = object(), (("C", "l"),), ()
# the keyword arguments the old constructor passed to ``open_session`` for the tenant's root write (TC-2.5a)
RECORDED = {
    "database": "ldd-a0",  # replaced by the tenant's database below
    "clock": _clock,
    "listings": LISTINGS,
    "guards": GUARDS,
    "dependent_records": DEPENDENT,
    "refused_types": frozenset(),
    "allowed_types": None,
    "record_activities": True,
    "on_commit": ON_COMMIT,
    "removals": REMOVALS,
    "may_read": None,
    "dependence": DEPENDENCE,
    "limits": LIMITS,
    "guard": None,
}


def _tenancy(**options) -> Tenancy:
    return Tenancy(
        FakeStore(),
        FakeFileStore(),
        SETTINGS,
        mapper=toy_mapper(),
        root_class=Library,
        access_class=LibraryAccess,
        rules=toy_rules(),
        **options,
    )


async def _recorded(monkeypatch, tenancy: Tenancy) -> dict:
    """The keywords of the first session opened on a tenant's database (a recording ``open_session``, X1)."""
    seen: list[dict] = []
    real = tenant_sessions.open_session

    def record(store, **kwargs):
        if kwargs["database"] == tenancy.system_database:
            return real(
                store,
                **{
                    **kwargs,
                    "listings": None,
                    "guards": None,
                    "on_commit": None,
                    "limits": None,
                    "removals": None,
                },
            )
        seen.append(kwargs)
        raise _StopError

    monkeypatch.setattr(tenant_sessions, "open_session", record)  # X2
    await tenancy.ensure_system_database()
    with pytest.raises(_StopError):
        await tenancy.create("Ghent", library_slots(), CREATOR)
    return seen[0]


@pytest.mark.spec("rp-tenancy", REQ, "the bundle opens the same sessions")
async def test_the_bundle_passes_the_keywords_the_eight_keywords_did(monkeypatch):
    tenancy = _tenancy(
        invariants=SessionInvariants(
            removals=REMOVALS, dependent_records=DEPENDENT, dependence=DEPENDENCE
        ),
        sessions=TenantSessionOptions(
            clock=_clock, listings=LISTINGS, guards=GUARDS, on_commit=ON_COMMIT, limits=LIMITS
        ),
    )
    got = await _recorded(monkeypatch, tenancy)
    keys = got.pop("keys")
    expected = {**RECORDED, "database": got["database"]}
    # the values the tenancy derives; the recorded run had no ``comment_classes``
    for derived in ("tenant_iri", "principal", "iris", "comment_classes"):
        got.pop(derived)
    assert got == expected, (
        "the session keywords differ from the ones recorded from the old constructor"
    )
    assert keys == aggregate_keys(toy_mapper().view), "the keys are the mapper's"


@pytest.mark.spec("rp-tenancy", REQ, "an old keyword")
def test_an_old_session_keyword_is_refused():
    with pytest.raises(TypeError, match="clock"):
        _tenancy(clock=_clock)


_OTHER = AggregateKey(key_name="other", root_class="urn:x:C", key_predicates=["urn:x:p"])
_OWN = aggregate_keys(toy_mapper().view)


@pytest.mark.spec("rp-tenancy", REQ, "invariants that carry other keys")
@pytest.mark.spec("rp-tenancy", REQ, "keys from the mapper")
@pytest.mark.parametrize(
    ("invariants", "refused"),
    [
        (SessionInvariants(), False),  # TC-2.5d: the keys are derived from the mapper
        (SessionInvariants(keys=_OWN), False),  # TC-2.5f: the kit's own, schema_invariants
        (SessionInvariants(keys=(_OTHER,)), True),  # TC-2.5c: not a key of the schema
    ],
    ids=["none", "the schema's own", "another"],
)
async def test_the_invariants_keys_are_the_schemas_or_none(monkeypatch, invariants, refused):
    if refused:
        with pytest.raises(ValueError, match="derives the unique keys from its mapper"):
            _tenancy(invariants=invariants)
        return
    got = await _recorded(monkeypatch, _tenancy(invariants=invariants))
    assert got["keys"] == _OWN, "the sessions check the schema's keys"


@pytest.mark.spec("rp-tenancy", REQ, "invariants derived from the schema")
def test_the_kits_own_invariants_are_accepted():
    view = toy_mapper().view
    _tenancy(invariants=schema_invariants(view, LimitSettings()))


@pytest.mark.spec("rp-tenancy", REQ)
def test_both_bundle_types_are_root_names():
    assert rdf_persistence.TenantSessionOptions is TenantSessionOptions, (
        "the root name is the class"
    )
    assert rdf_persistence.SessionInvariants.__module__.endswith(
        "persistence.services.session_scope"
    ), "SessionInvariants lives in session_scope"


@pytest.mark.spec("rp-tenancy", REQ)
async def test_the_access_records_are_reached_through_records():
    tenancy = _tenancy()
    await tenancy.ensure_system_database()
    assert await tenancy.records.tenants() == [], "records answers what tenants() answered"
    with pytest.raises(AttributeError):
        tenancy.tenants  # noqa: B018 - the delegate is gone (DEC-17)
