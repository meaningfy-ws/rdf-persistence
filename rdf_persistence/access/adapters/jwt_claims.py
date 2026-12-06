"""What a verified token's claims say about who acts and with which roles (RFC 8693 ``act``, a roles claim)."""

from collections.abc import Mapping

from pydantic import ValidationError

from rdf_persistence.access.adapters.generated.rp_access_adapters import ActorClaim, JwtClaims
from rdf_persistence.core.domain.exceptions import InvalidToken

# A principal IRI ending in one of these is empty or a dot segment, which IRI normalisation resolves away (PD-14h).
UNUSABLE_SUBJECTS = ("", ".", "..")
ACTOR_CLAIM = "act"  # RFC 8693: the party acting for the subject


def actor_subject(claims: JwtClaims) -> str | None:
    """The subject of the ``act`` claim (RFC 8693), or ``None`` if the token has no ``act``.

    An ``act`` that is no object, names no usable subject or nests another ``act`` (a chain) is refused.
    """
    extra = claims.model_extra or {}
    return _usable_subject(extra[ACTOR_CLAIM]) if ACTOR_CLAIM in extra else None


def _usable_subject(act: object) -> str:
    """The ``sub`` of an ``act`` object that nests no other ``act``, else ``InvalidToken``."""
    if not isinstance(act, Mapping) or ACTOR_CLAIM in act:
        raise InvalidToken("the token's act claim is malformed")
    try:
        subject = ActorClaim.model_validate(act).sub
    except ValidationError as error:
        raise InvalidToken("the token's act claim names no usable agent") from error
    if subject in UNUSABLE_SUBJECTS:
        raise InvalidToken("the token's act claim names no usable agent")
    return subject


def roles_of(claims: JwtClaims, roles_claim: str) -> list[str]:
    """The role names under ``roles_claim``: the keys of an object or the items of a list, else none."""
    claim = (claims.model_extra or {}).get(roles_claim)
    if isinstance(claim, Mapping | list):
        return [str(role) for role in claim]
    return []
