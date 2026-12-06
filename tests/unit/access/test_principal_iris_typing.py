"""The toolkit's ``Iris`` is accepted where the verifier asks for ``PrincipalIris``, under mypy.

``make typecheck`` checks the package only, so this test runs mypy on the call a consumer writes
(``JwksTokenVerifier(..., iris=Iris(settings))``) with the repository's own ``mypy.ini``.
"""

from pathlib import Path

import pytest
from mypy import api

pytestmark = pytest.mark.spec("rp-iri-policy", "Principals are minted by the service's policy")

ROOT = Path(__file__).resolve().parents[3]

CONSUMER = """\
from rdf_persistence import Iris, JwksTokenVerifier, PrincipalIris, ServiceSettings


def as_port(settings: ServiceSettings) -> PrincipalIris:
    return Iris(settings)


def verifier(settings: ServiceSettings) -> JwksTokenVerifier:
    return JwksTokenVerifier(
        "https://issuer.example", "aud", "roles", jwks_uri="https://issuer.example/keys",
        iris=Iris(settings),
    )
"""


def test_an_iris_is_a_principal_iris_under_mypy(tmp_path: Path):
    probe = tmp_path / "consumer.py"
    probe.write_text(CONSUMER, encoding="utf-8")

    report, _, status = api.run(
        ["--config-file", str(ROOT / "mypy.ini"), "--no-incremental", str(probe)]
    )

    assert status == 0, f"mypy rejects the consumer's call:\n{report}"
