"""The pure functions of the IRI policy: its checks, its effective form, the ids it draws and the patterns it compiles (PD-3 to PD-6, PD-10, PD-11, PD-14b).

Nothing here holds state: ``iri_templates`` builds on these, and ``iris`` is the face (split-the-themes D-4).
"""

import re
import secrets
from collections.abc import Callable
from typing import Any
from uuid import uuid4

from rdf_persistence.core.domain.exceptions import InvalidIri
from rdf_persistence.iris.domain.layout import tenant_name_prefix
from rdf_persistence.iris.services.generated.rp_iris_services import (
    IdKind,
    IdSpec,
    IriPolicy,
    ServiceSettings,
)
from rdf_persistence.iris.services.generated.templates.rp_iris_templates import (
    IriParts,
    IriTemplateVariables,
)

# The template placeholders and regex group names the matching code tests for.
OPEN_BRACE = "{"
TYPE_PLACEHOLDER = "{type}"
RP_PATH_PLACEHOLDER = "{rp_path}"
TENANT_ID_PLACEHOLDER = "{tenant_id}"
_DEPLOYMENT_PLACEHOLDER = "{deployment}"
TENANT_GROUP = "tenant"
TENANT_ID_GROUP = "tenant_id"

DEFAULT_ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyz"
UUID_PATTERN = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
VARIABLE = re.compile(r"(\{[a-z_]+\})")
WORD = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
ANY = ".+"
_NOTHING = "(?!)"
SUB = "[^/]+"  # a principal's {sub} is percent-quoted whole: it holds no slash
MAX_RESERVED_REDRAWS = 100
UUID4 = IdSpec(kind=IdKind.UUID4)
_TEMPLATE_SLOTS = tuple(name for name in IriPolicy.model_fields if name.endswith("_template"))
DEFAULT_POLICY = IriPolicy()
_ID_SPECS = ("tenant_id", "object_id")
ACTIVITY_SLOT = "activity_template"
SCHEME = re.compile(r"[a-z][a-z0-9+.-]*:")
PROVISIONAL_PREFIX = "urn:uuid:"
# The UUID a probe aggregate or activity is minted with: a UUID that no random draw gives.
PROBE_UUID = "00000000-0000-4000-8000-000000000000"


def resource_name_of(prefix: str, tenant_id: str) -> str:
    """The database and bucket name of a tenant: ``{prefix}-t-{tenant id without hyphens}``."""
    return f"{tenant_name_prefix(prefix)}{tenant_id.replace('-', '')}"


def templates_of(policy: IriPolicy) -> dict[str, str]:
    """The templates a policy sets, by slot name."""
    return {name: value for name, value in policy if name.endswith("_template") and value}


def check_iri_policy(settings: ServiceSettings) -> None:
    """Refuse what the generated models cannot state.

    The template variables, the closing id variable and the literal characters are patterns of the
    schema; what remains is that ``{deployment}`` needs a ``deployment`` slug (PD-1) and that a
    ``random`` id has a length. Absent policy and absent id specs are the defaults and always valid.
    ``Iris`` also refuses templates whose graphs collide (PD-14d).

    Raises:
        InvalidIri: a template uses ``{deployment}`` and no slug is set, or a random id has no length.
    """
    policy = settings.iri_policy
    if policy is None:
        return
    for name, template in templates_of(policy).items():
        check_template(name, template, settings)
    for name in _ID_SPECS:
        spec = getattr(policy, name)
        if spec is not None and spec.kind == IdKind.RANDOM and spec.length is None:
            raise InvalidIri(f"{name}: length is required for random ids")


def check_template(name: str, template: str, settings: ServiceSettings) -> None:
    """Refuse one template of ``check_iri_policy``: ``{deployment}`` without a slug."""
    if _DEPLOYMENT_PLACEHOLDER in template and not settings.deployment:
        raise InvalidIri(f"{name} uses {{deployment}} but the settings set no deployment")


def canonical_spec(spec: IdSpec | None) -> IdSpec:
    """``spec`` with the defaults written in: a UUIDv4 for none, the default alphabet for a missing one."""
    if spec is None or spec.kind == IdKind.UUID4:
        return UUID4
    return spec.replaced(alphabet=spec.alphabet or DEFAULT_ALPHABET)


def iri_template_variables(settings: ServiceSettings) -> IriTemplateVariables:
    """The settings' values the IRI templates write in: the base, the deployment (``""`` if none) and the tenant segment."""
    return IriTemplateVariables(
        base=settings.base,
        deployment=settings.deployment or "",
        tenant_segment=settings.tenant_segment,
    )


def effective_policy(policy: IriPolicy | None, settings: ServiceSettings) -> IriPolicy:
    """``policy`` with every unset part filled in, so two spellings of one policy are equal (PD-14b).

    Unset or empty templates take the default; the settings' ``{base}``, ``{deployment}`` and
    ``{tenant_segment}`` are written into them, so changing a setting a template uses changes the
    result; the id specs and the alphabet are filled.
    """
    policy = policy or DEFAULT_POLICY
    fixed = iri_template_variables(settings)
    update: dict[str, object] = {}
    for name in _TEMPLATE_SLOTS:
        template = str(getattr(policy, name) or getattr(DEFAULT_POLICY, name))
        for variable, value in fixed.model_dump().items():
            template = template.replace(f"{{{variable}}}", value)
        update[name] = template
    update.update({name: canonical_spec(getattr(policy, name)) for name in _ID_SPECS})
    return policy.replaced(**update)


def policy_differences(stored: IriPolicy, configured: IriPolicy) -> list[str]:
    """The dotted names of the fields on which two policies differ (give effective ones)."""
    return _differences(stored.model_dump(), configured.model_dump(), "")


def _differences(stored: dict[str, Any], configured: dict[str, Any], path: str) -> list[str]:
    found: list[str] = []
    for name in stored:
        if isinstance(stored[name], dict) and isinstance(configured[name], dict):
            found += _differences(stored[name], configured[name], f"{path}{name}.")
        elif stored[name] != configured[name]:
            found.append(f"{path}{name}")
    return found


IdSource = Callable[[IdSpec], str]


def draw_id(spec: IdSpec) -> str:
    """A fresh id by ``spec``: a UUIDv4, or ``length`` characters of its alphabet drawn with ``secrets``."""
    if spec.kind == IdKind.UUID4:
        return str(uuid4())
    alphabet = spec.alphabet or DEFAULT_ALPHABET
    return "".join(secrets.choice(alphabet) for _ in range(spec.length or 0))


def id_pattern(spec: IdSpec) -> str:
    """The regex an id of ``spec`` matches."""
    if spec.kind == IdKind.UUID4:
        return UUID_PATTERN
    return f"[{spec.alphabet or DEFAULT_ALPHABET}]{{{spec.length}}}"


def alternation(types: frozenset[str]) -> str:
    """The regex that matches any of ``types``, and nothing for none."""
    return "(?:" + "|".join(map(re.escape, sorted(types))) + ")" if types else _NOTHING


def compile_template(
    template: str, fixed: dict[str, str], groups: dict[str, str]
) -> re.Pattern[str]:
    """``template`` as a regex: ``fixed`` variables written in, the others named groups (a repeat is a backreference)."""
    pieces: list[str] = []
    seen: set[str] = set()
    for piece in filter(None, VARIABLE.split(template)):
        name = piece[1:-1]
        if not piece.startswith("{"):
            pieces.append(re.escape(piece))
        elif name in fixed:
            pieces.append(re.escape(fixed[name]))
        elif name in seen:
            pieces.append(f"(?P={name})")
        else:
            seen.add(name)
            pieces.append(f"(?P<{name}>{groups[name]})")
    return re.compile("".join(pieces), re.DOTALL)


def parts(found: re.Match[str]) -> IriParts:
    """The named groups of a match, validated at once (the library boundary of ``re``; PD-5)."""
    return IriParts.model_validate(found.groupdict())
