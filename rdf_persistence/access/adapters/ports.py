"""What the access adapters need of the rest of the toolkit, as ports (D-12).

An adapter imports no service: the clock and the IRI policy a verifier uses are described here, and
the services (``Iris``) satisfy them structurally.
"""

from collections.abc import Callable
from typing import Protocol

from rdflib import URIRef

EpochClock = Callable[[], float]
"""A clock that answers seconds since the epoch, as the ``exp`` and ``nbf`` claims count them."""


class PrincipalPolicy(Protocol):
    """The part of an IRI policy that shapes a principal."""

    @property
    def principal_template(self) -> str: ...


class PrincipalIris(Protocol):
    """What the verifier needs of an IRI policy: the principal it mints, and the template it mints by."""

    def principal(self, issuer: str, sub: str) -> URIRef: ...

    @property
    def effective_policy(self) -> PrincipalPolicy: ...
