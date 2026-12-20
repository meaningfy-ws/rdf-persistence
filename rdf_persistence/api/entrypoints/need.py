"""What a route needs from the caller: the one value that builds its gate and its ``Needs:`` sentence (D-5).

A route names a ``Need``; ``Gate.need`` builds the dependency that checks it and ``route_options``
opens the operation's description with its ``sentence()``, so the document and the check cannot
disagree. The constants below are the needs more than one route has.
"""

from dataclasses import dataclass
from enum import Enum

from rdf_persistence.access.domain.generated.rp_access import Action


class Scope(Enum):
    """What a route's gate asks of the caller; the value is the words of the sentence."""

    NOTHING = "nothing"
    TOKEN = "a token"
    TENANT_CREATION = "a global role of the service's tenant_creator_roles"
    TENANT_RESTORE = "a global role of the service's tenant_restorer_roles"
    TENANT = "on the tenant"
    AGGREGATE = "on it"


@dataclass(frozen=True)
class Need:
    """What a route needs from the caller.

    ``action`` is the action on the tenant or on the aggregate (those two scopes only). ``extra``
    continues the sentence with what the route's code decides after its gate; it carries its own
    separator (``", and each operation's own permission"``).
    """

    scope: Scope
    action: Action | None = None
    extra: str | None = None

    def __post_init__(self) -> None:
        if (self.scope in {Scope.TENANT, Scope.AGGREGATE}) != (self.action is not None):
            raise ValueError(
                "an action goes with the tenant and aggregate scopes, and with them only"
            )

    def sentence(self) -> str:
        words = f"{self.action.value} {self.scope.value}" if self.action else self.scope.value
        return f"Needs: {words}{self.extra or ''}."


NOTHING = Need(Scope.NOTHING)
TOKEN = Need(Scope.TOKEN)
CREATE_TENANT = Need(Scope.TENANT_CREATION)
READ_TENANT = Need(Scope.TENANT, Action.READ)
MODIFY_TENANT = Need(Scope.TENANT, Action.MODIFY)
ADMINISTER_TENANT = Need(Scope.TENANT, Action.ADMINISTER)
READ_IT = Need(Scope.AGGREGATE, Action.READ)
MODIFY_IT = Need(Scope.AGGREGATE, Action.MODIFY)
DELETE_IT = Need(Scope.AGGREGATE, Action.DELETE)
ANNOTATE_IT = Need(Scope.AGGREGATE, Action.ANNOTATE)


def described(need: Need, description: str | None = None) -> str:
    """The description of an operation: the ``Needs:`` sentence, then ``description`` after one space."""
    return f"{need.sentence()} {description}" if description else need.sentence()
