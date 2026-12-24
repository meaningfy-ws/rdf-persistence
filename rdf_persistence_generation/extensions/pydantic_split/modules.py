"""Where a generated module imports the metamodel's classes and ``RpModel`` from (PD-3, PD-8, DEC-7)."""

from functools import cache

from linkml.generators.pydanticgen.template import (
    Imports,
    PydanticBaseModel,
    PydanticModule,
)
from linkml_runtime.linkml_model.meta import SchemaDefinition

from rdf_persistence.schema.services.schema import load_schema
from rdf_persistence.schema.services.schema_annotations import annotation_text
from rdf_persistence.schema.services.vocabulary import METAMODEL
from rdf_persistence_generation.config import METAMODEL_ROOT
from rdf_persistence_generation.exceptions import SchemaGenerationError
from rdf_persistence_generation.generated.rp_generation import GenerationAnnotation
from rdf_persistence_generation.schema_reading import is_dotted_name

METAMODEL_DIR = METAMODEL.parent
BASE_MODEL = "RpModel"
BASE_MODULE = "base"
GENERATED_LEAF = "generated"


@cache
def public_package() -> str:
    """The package an application imports the metamodel's classes from: the ``public_package`` of ``rp.yaml`` (DEC-7)."""
    root = load_schema(METAMODEL_DIR / METAMODEL_ROOT).schema
    return _required_annotation(root, GenerationAnnotation.PUBLIC_PACKAGE)


def _required_annotation(schema: SchemaDefinition, tag: GenerationAnnotation) -> str:
    text = annotation_text(schema, tag)
    if text is None:
        raise SchemaGenerationError(f"{schema.name} has no {tag.value} annotation")
    return text


def metamodel_module(schema: SchemaDefinition, *, toolkit: bool) -> str:
    """The module a class of the metamodel's ``schema`` module is imported from.

    A toolkit run imports it from the package the module says it lives in (``python_package``),
    an application's run from the public package, which ``rp.yaml`` names (DEC-7, PD-6).
    """
    if not toolkit:
        return public_package()
    return target_module(schema)


@cache
def toolkit_base_module() -> str:
    """The module that holds ``RpModel``, for the toolkit's own run (PD-8).

    It sits beside the metamodel's generated package: ``python_package`` of ``rp.yaml`` with its
    ``generated`` leaf replaced by ``base`` (``rdf_persistence.core.domain.generated`` gives
    ``rdf_persistence.core.domain.base``).
    """
    root = load_schema(METAMODEL_DIR / METAMODEL_ROOT).schema
    package = _dotted_package(root)
    parent, _, leaf = package.rpartition(".")
    if leaf != GENERATED_LEAF or not parent:
        raise SchemaGenerationError(
            f"the python_package of rp.yaml ({package}) must end in .{GENERATED_LEAF}, "
            f"so the module of {BASE_MODEL} can be found beside it"
        )
    return f"{parent}.{BASE_MODULE}"


def base_model_module(*, toolkit: bool) -> str:
    """The module a generated module imports ``RpModel`` from: the public package for an
    application, its own module for the toolkit, whose top package imports the generated code (PD-8)."""
    return toolkit_base_module() if toolkit else public_package()


class RpBaseModel(PydanticBaseModel):  # type: ignore[misc, unused-ignore]  # -- LinkML is untyped
    """The base-model template's data, plus the module ``RpModel`` is imported from."""

    module: str = ""


class RpModule(PydanticModule):  # type: ignore[misc, unused-ignore]  # -- LinkML is untyped
    """The module template's data, plus the imports a module of a cycle makes for the type checker only (PD-5)."""

    deferred: Imports | None = None
    in_cycle: bool = False


def target_module(schema: SchemaDefinition) -> str:
    """The module a class of ``schema`` is imported from: its ``python_package``, then its name (PD-3)."""
    return f"{_dotted_package(schema)}.{schema.name}"


def _dotted_package(schema: SchemaDefinition) -> str:
    """The ``python_package`` of ``schema``: a dotted name of identifiers, or a refusal naming it."""
    tag = GenerationAnnotation.PYTHON_PACKAGE
    package = _required_annotation(schema, tag)
    if not is_dotted_name(package):
        raise SchemaGenerationError(
            f"{schema.name}: the {tag.value} annotation ({package!r}) is not a dotted Python name"
        )
    return package
