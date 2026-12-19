from pathlib import Path

from linkml_runtime.utils.schemaview import SchemaView

from rdf_persistence.schema.services.schema import PACKAGE, PACKAGE_DIR
from rdf_persistence.schema.services.schema_structure import is_toolkit_schema, own_schemas
from rdf_persistence_generation.checks.boundary.kinds import VALUE, is_technical, kind_of
from rdf_persistence_generation.config import toolkit_roots
from rdf_persistence_generation.generated.rp_generation import (
    BoundaryRule,
    CheckProblem,
    TargetKind,
)
from rdf_persistence_generation.problems import rule_problem

# PD-4: the folder before ``generated`` that each target kind allows, and the packages outside the themes.
GENERATED = "generated"
DOMAIN_FOLDERS = ("domain",)
TECHNICAL_FOLDERS = ("services", "adapters", "entrypoints")
LAYER_FOLDERS = DOMAIN_FOLDERS + TECHNICAL_FOLDERS
THEME_PATH = (PACKAGE,)  # a theme sits directly under the library package
FOLDER_EXEMPT = ("rdf_persistence.testkit", "rdf_persistence_generation")


def derived_kind(view: SchemaView, folder: Path) -> TargetKind:
    """The kind of the target that generates ``folder`` (PD-1): technical when every own module is."""
    schemas = own_schemas(view, folder)
    if schemas and all(is_technical(schema) for schema in schemas):
        return TargetKind.TECHNICAL
    return TargetKind.DOMAIN


def mixed_kind_problems(view: SchemaView, folder: Path) -> list[CheckProblem]:
    """A target generates one kind: technical modules beside others are refused (PD-2)."""
    schemas = own_schemas(view, folder)
    technical = [schema.name for schema in schemas if is_technical(schema)]
    if not technical or len(technical) == len(schemas):
        return []
    message = (
        f"generates technical modules {', '.join(technical)} beside domain ones: "
        "a target generates one kind"
    )
    return [rule_problem(BoundaryRule.TARGET_KIND, "", message)]


def _is_exempt(package: str) -> bool:
    """Whether ``package`` is one of ``FOLDER_EXEMPT`` or inside it (whole segments, not a prefix)."""
    return any(package == p or package.startswith(f"{p}.") for p in FOLDER_EXEMPT)


def toolkit_themes() -> frozenset[str]:
    """The themes of the library: its subpackages, the testkit (outside the themes) apart.

    The package folders are the one list; a test holds it equal to the themes of ``tests.changed``,
    and the layout tests and ``themes-layered`` refuse a folder that is none.
    """
    return frozenset(
        init.parent.name
        for init in PACKAGE_DIR.glob("*/__init__.py")
        if f"{PACKAGE}.{init.parent.name}" not in FOLDER_EXEMPT
    )


def _in_a_theme(segments: list[str]) -> bool:
    """Whether ``segments`` (the package before the layer) are ``<library package>.<theme>``."""
    return (
        len(segments) == len(THEME_PATH) + 1
        and segments[:1] == list(THEME_PATH)
        and segments[1] in toolkit_themes()
    )


def _folder_message(
    package: str, kind: TargetKind, toolkit: bool, has_value: bool = False
) -> str | None:
    """What is wrong with the folder of ``package`` for a target of ``kind``; ``None`` when it fits.

    ``has_value``: a module of the target is ``module_kind: value``, so the hint says where it belongs.
    """
    allowed = DOMAIN_FOLDERS if kind == TargetKind.DOMAIN else TECHNICAL_FOLDERS
    segments = package.split(".")
    layer = segments.index(GENERATED) - 1 if GENERATED in segments else -1
    if layer < 0 or segments[layer] not in LAYER_FOLDERS:
        return f"has no layer before {GENERATED}: a {kind.value} target's package ends in <{'|'.join(allowed)}>.{GENERATED}"
    if segments[layer] not in allowed:
        hint = (
            "; if its modules are technical, annotate them module_kind: technical"
            if kind == TargetKind.DOMAIN
            else ""
        ) + ("; a value module stays in domain" if has_value else "")
        return f"is not in a folder a {kind.value} target allows: {' or '.join(allowed)} before {GENERATED}{hint}"
    if toolkit and not _in_a_theme(segments[:layer]):
        return (
            f"is not in a theme: a {kind.value} target's layer folder is {PACKAGE}.<theme>.<layer>, "
            "and the theme is one of "
            f"{', '.join(sorted(toolkit_themes()))}"
        )
    return None


def kind_folder_problems(
    folder: Path, package: str, kind: TargetKind, view: SchemaView | None = None
) -> list[CheckProblem]:
    """The ``package`` of a target that sits in a folder its ``kind`` does not allow (PD-3, DEC-3).

    The segment before ``generated`` is ``domain`` for a domain target and a technical layer for a
    technical one; a group after ``generated`` is allowed, the testkit and the generator are exempt.
    For the toolkit's own run, the one before that is also a theme of the library
    (``rdf_persistence.<theme>.<layer>``); a consumer's package has no theme to check. With the ``view``,
    a target holding a value module is told that it stays in domain.
    """
    if _is_exempt(package):
        return []
    has_value = view is not None and any(
        kind_of(schema) == VALUE for schema in own_schemas(view, folder)
    )
    message = _folder_message(
        package, kind, is_toolkit_schema(folder, roots=toolkit_roots()), has_value
    )
    return [rule_problem(BoundaryRule.TARGET_KIND, package, message)] if message else []
