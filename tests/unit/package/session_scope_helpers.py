"""What the scope test and the ledger-scope test share: the session parts, read from ``.importlinter``."""

import configparser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CONTRACT = "importlinter:contract:session-parts"
SESSION_MODULE = "rdf_persistence.persistence.services.session"
SCOPE_MODULE = "rdf_persistence.persistence.services.session_scope"


def session_modules(importlinter_text: str) -> list[str]:
    """The modules the ``session-parts`` layers name, ``|`` or a new line between them, in order."""
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_string(importlinter_text)
    layers = parser.get(CONTRACT, "layers", fallback="")
    return [
        name.strip() for line in layers.splitlines() for name in line.split("|") if name.strip()
    ]
