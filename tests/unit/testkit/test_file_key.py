"""``file_key``: a test signer's key kept in a file, created once and loaded after (D-4)."""

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from rdf_persistence.testkit.tokens import TokenSigner, file_key, new_key

pytestmark = pytest.mark.spec(
    "rp-testkit", "A test signer's key can be kept in a file", confidence="medium"
)

ES256 = "ES256"
THREADS = 8


def _public_numbers(key: object) -> object:
    return key.public_key().public_numbers()  # type: ignore[attr-defined]


def _jwk(signer: TokenSigner) -> dict[str, object]:
    return signer._jwk(signer.kid, signer._keys[signer.kid])


@pytest.mark.spec(
    "rp-testkit",
    "A test signer's key can be kept in a file",
    "a restart keeps the key",
    confidence="medium",
)
def test_file_key_creates_the_file_once_and_loads_it_after(tmp_path: Path) -> None:
    path = tmp_path / "toy-key.pem"
    created = file_key(path, ES256)
    written = path.read_bytes()
    loaded = file_key(path, ES256)
    assert _public_numbers(loaded) == _public_numbers(created), (
        "the second call loads the first key"
    )
    assert path.read_bytes() == written, "the file is never rewritten"
    assert path.stat().st_mode & 0o777 == 0o600, "the file is readable by its owner only"
    assert [p.name for p in tmp_path.iterdir()] == ["toy-key.pem"], "no temporary file is left"


@pytest.mark.spec(
    "rp-testkit",
    "A test signer's key can be kept in a file",
    "a server and a client in two processes",
    confidence="medium",
)
@pytest.mark.slow
def test_a_fresh_interpreter_loads_the_same_key(tmp_path: Path) -> None:
    path = tmp_path / "toy-key.pem"
    here = _jwk(TokenSigner(key=file_key(path, ES256), algorithm=ES256))
    code = (
        "import json, sys; from rdf_persistence.testkit import TokenSigner, file_key; "
        "s = TokenSigner(key=file_key(sys.argv[1], 'ES256'), algorithm='ES256'); "
        "print(json.dumps(s._jwk(s.kid, s._keys[s.kid])))"
    )
    out = subprocess.run(
        [sys.executable, "-I", "-c", code, str(path)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert json.loads(out) == here, "another process reads the same JWKS key"


def _encrypted_pem() -> bytes:
    return new_key(ES256).private_bytes(  # type: ignore[union-attr]
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(b"secret"),
    )


@pytest.mark.spec(
    "rp-testkit", "A test signer's key can be kept in a file", "a file that holds no key"
)
@pytest.mark.parametrize(
    ("content", "algorithm"),
    [
        pytest.param(b"not a key\n", "RS256", id="not-pem"),
        pytest.param(_encrypted_pem(), ES256, id="encrypted-pem"),
        pytest.param(
            ec.generate_private_key(ec.SECP256R1()).private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            ),
            "RS256",
            id="key-does-not-fit-the-algorithm",
        ),
    ],
)
def test_a_file_without_a_fitting_key_is_refused_and_left_unchanged(
    tmp_path: Path, content: bytes, algorithm: str
) -> None:
    path = tmp_path / "bad.pem"
    path.write_bytes(content)
    with pytest.raises(ValueError, match="bad.pem"):
        file_key(path, algorithm)
    assert path.read_bytes() == content, "the file is unchanged"


@pytest.mark.spec(
    "rp-testkit", "A test signer's key can be kept in a file", "the file is written once"
)
def test_eight_racing_callers_answer_the_one_stored_key(tmp_path: Path) -> None:
    path = tmp_path / "race.pem"
    with ThreadPoolExecutor(THREADS) as pool:
        keys = list(pool.map(lambda _: file_key(path, ES256), range(THREADS)))
    stored = file_key(path, ES256)
    assert {_public_numbers(k) for k in keys} == {_public_numbers(stored)}, (
        "every caller answers the key the file holds"
    )
    assert [p.name for p in tmp_path.iterdir()] == ["race.pem"], "no temporary file is left"


def test_a_missing_folder_is_a_file_not_found_error(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        file_key(tmp_path / "absent" / "toy-key.pem", ES256)
