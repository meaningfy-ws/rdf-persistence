"""rdflib's SPARQL parser, called by several threads at once, never fails (it did: ``Param.postParse2() missing
1 required positional argument``, from pyparsing's shared arity counter, for the rest of the process).

The race is in the first parse of a process, so each round starts a new one. The worker is ``tests.unit.package.sparql_threads``.
"""

import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.spec("rp-aggregate-store", confidence="low")

ROUNDS = 5
SUBPROCESS_TIMEOUT = 90  # seconds, below pytest's 120: a hung worker fails this test, not the run
ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.slow
@pytest.mark.parametrize("round_number", range(ROUNDS))
def test_threads_that_parse_sparql_at_once_all_succeed(round_number: int):
    done = subprocess.run(
        [sys.executable, "-m", "tests.unit.package.sparql_threads"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=SUBPROCESS_TIMEOUT,
        check=False,
    )
    assert done.returncode == 0, done.stderr
