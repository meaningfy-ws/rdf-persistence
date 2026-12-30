"""The error mapping is a function REST and MCP both call (mcp-surface D-8; TC-1.5-1 to TC-1.5-3)."""

import logging
import sys
from types import ModuleType

import pytest

from rdf_persistence import RuleRefusal
from rdf_persistence.api import Problem
from rdf_persistence.api.entrypoints.problems import problem_of
from rdf_persistence.core.domain import exceptions
from tests.fixtures.library.services.generated.library_problems import HeldKeyProblem
from tests.scene import PROBLEMS

pytestmark = pytest.mark.spec(
    none="tooling; the error mapping as a function, a move (mcp-surface D-8)"
)

BASE = "https://example.org/library/"
LOGGER = "rdf_persistence.api.entrypoints.problems"


class Unregistered(Problem):
    """A problem class the caller was not given."""


def held() -> HeldKeyProblem:
    return HeldKeyProblem(
        type=f"{PROBLEMS}key-held",
        title="Key held",
        status=409,
        detail="isbn x is held",
        holder="urn:holder",
    )


def records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [r for r in caplog.records if r.name == LOGGER]


def test_a_not_found_is_the_not_found_problem(caplog) -> None:  # TC-1.5-1
    caplog.set_level(logging.DEBUG, LOGGER)
    problem = problem_of(exceptions.NotFound("x"), base=BASE, locate=None, refusal_problems=())
    assert problem.status == 404, "the status REST answers"
    assert str(problem.type).endswith("not-found"), "the not-found kind"
    assert not records(caplog), "not a fault of ours: no record"


def test_a_stored_data_fault_is_an_internal_error_with_one_record(caplog) -> None:  # TC-1.5-2
    caplog.set_level(logging.DEBUG, LOGGER)
    error = exceptions.StoredDataInvalid("bad")
    problem = problem_of(error, base=BASE, locate=None, refusal_problems=())
    [record] = records(caplog)
    assert problem.status == 500, "an internal error"
    assert str(problem.type).endswith("internal-error"), "the internal-error kind"
    assert record.levelno == logging.ERROR, "logged at error"
    assert record.getMessage() == "internal error answered", "a constant message"
    assert not record.exc_info, "no traceback: the error's text can quote a stored value"
    assert vars(record)["error.type"].endswith(".StoredDataInvalid"), "its type is still named"


def test_an_application_s_own_graphql_module_does_not_stop_the_answer(caplog, monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "graphql", ModuleType("graphql"))
    error = exceptions.MessageLimitExceeded(5)
    problem = problem_of(error, base=BASE, locate=None, refusal_problems=())
    [record] = records(caplog)
    assert problem.status == 500, "an internal error"
    assert record.exc_info, "the record keeps the traceback"
    assert record.exc_info[1] is error, "the very error"


def test_a_registered_refusal_is_the_problem_as_built(caplog) -> None:  # TC-1.5-3
    caplog.set_level(logging.DEBUG, LOGGER)
    built = held()
    problem = problem_of(
        RuleRefusal(built), base=BASE, locate=None, refusal_problems=(HeldKeyProblem,)
    )
    assert problem is built, "the problem as the rule built it"
    assert not records(caplog), "a registered refusal is not a fault"


def test_an_unregistered_refusal_is_an_internal_error_with_one_record(caplog) -> None:  # TC-1.5-3
    caplog.set_level(logging.DEBUG, LOGGER)
    refusal = RuleRefusal(Unregistered(type=f"{PROBLEMS}x", title="X", status=409))
    problem = problem_of(refusal, base=BASE, locate=None, refusal_problems=(HeldKeyProblem,))
    [record] = records(caplog)
    assert str(problem.type).endswith("internal-error"), "the internal-error kind"
    assert record.getMessage() == "rule refusal answered as internal error", "the refusal's record"
    assert record.exc_info, "the refusal travels with it"
    assert record.exc_info[1] is refusal, "the very refusal"
