"""The line between the generator and the library (generator-boundary, D-1, DEC-1).

The generator imports from ``rdf_persistence`` only across this interface; a unit test scans every
import of the generator and fails on any other. This module imports the standard library only:
``manifest.py`` imports it, and ``manifest.py`` sits under the ``works-without-the-generate-extra``
import-linter contract.

- ``READING``: the reading interface, the library modules whose content shapes what the generator
  writes. They are the manifest's library inputs: a change to one makes the outputs stale.
- ``CONTRACTS``: the base and exceptions of the generated models; every module in a ``generated``
  package is a contract too (``is_generated``).
- ``LOADERS``: modules that load the files the generator writes or reads beside a schema. They
  refuse what start-up would refuse and shape no output, so they are not inputs.
- ``TESTKIT_ONLY``: modules allowed only under ``rdf_persistence_generation/testkit/``, where the
  conformance kit must read a body exactly as the server does.
- ``FACADE_READERS``: importers allowed to import the two faces themselves: ``rdf_persistence``
  and the service face, ``SERVICE_FACE``.
"""

LIBRARY = "rdf_persistence"
SERVICE_FACE = f"{LIBRARY}.api"

READING: tuple[str, ...] = (
    "rdf_persistence.schema.services.schema",
    "rdf_persistence.schema.services.schema_structure",
    "rdf_persistence.schema.services.schema_annotations",
    "rdf_persistence.schema.services.schema_families",
    "rdf_persistence.schema.services.schema_roots",
    "rdf_persistence.schema.services.schema_slots",
    "rdf_persistence.schema.services.vocabulary",
    "rdf_persistence.core.services.artifacts",
    "rdf_persistence.core.domain.sparql",
    "rdf_persistence.iris.domain.layout",
    "rdf_persistence.persistence.services.list_parameters",
)

CONTRACTS: tuple[str, ...] = (
    "rdf_persistence.core.domain.base",
    "rdf_persistence.core.domain.exceptions",
)

LOADERS: tuple[str, ...] = (
    "rdf_persistence.access.services.access",
    "rdf_persistence.access.services.policy_file",
    "rdf_persistence.collaboration.services.workflows",
    "rdf_persistence.migrations.services.migrations",
)

TESTKIT_ONLY: tuple[str, ...] = (
    "rdf_persistence.testkit.graphs",
    "rdf_persistence.api.services.documents",
    "rdf_persistence.schema.services.shacl",
    "rdf_persistence.persistence.services.mapper",
)

FACADE_READERS: tuple[str, ...] = ("rdf_persistence_generation.technical_checks",)

_ALWAYS_ALLOWED = frozenset(READING + CONTRACTS + LOADERS)
_TESTKIT_PACKAGE = "rdf_persistence_generation.testkit"
_GENERATED = "generated"


def is_generated(module: str) -> bool:
    """True for a module with a ``generated`` package in its dotted path."""
    return f".{_GENERATED}." in module or module.endswith(f".{_GENERATED}")


def is_allowed(importer: str, module: str) -> bool:
    """True when ``importer`` may import ``module`` across the interface."""
    if module in (LIBRARY, SERVICE_FACE):
        return importer in FACADE_READERS
    if not module.startswith(LIBRARY + "."):
        return True
    if module in TESTKIT_ONLY:
        return importer == _TESTKIT_PACKAGE or importer.startswith(_TESTKIT_PACKAGE + ".")
    return is_generated(module) or module in _ALWAYS_ALLOWED
