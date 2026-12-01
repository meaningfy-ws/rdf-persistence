"""The connectors no rule maps: a stereotype, an association class, a composite, a direction (PD-3, PD-7)."""

from rdf_persistence_generation.generated.rp_generation import (
    ReportKind,
    UmlLink,
    UmlLinkKind,
    UmlRule,
)
from rdf_persistence_generation.uml.models.connectors import is_association_class, wrong_direction
from rdf_persistence_generation.uml.models.ea_terms import COMPOSITE_MARK
from rdf_persistence_generation.uml.models.naming import slot_name
from rdf_persistence_generation.uml.services.context import Context
from rdf_persistence_generation.uml.services.links.dependent_parts import name_of


def _refusal(link: UmlLink) -> str | None:
    """Why a connector is refused: a stereotype, an association class, a composite whole or a direction."""
    if link.uml_stereotype:
        return f"connector stereotype {link.uml_stereotype}"
    if is_association_class(link):
        return "association class"
    if link.target_aggregate == COMPOSITE_MARK:
        return "a composite whose whole is the destination"
    return wrong_direction(link)


def _composite_association(ctx: Context, link: UmlLink) -> bool:
    """A composite association whose whole is the source is refused, naming the two-connector form (PD-3)."""
    if link.link_kind != UmlLinkKind.ASSOCIATION or link.source_aggregate != COMPOSITE_MARK:
        return False
    whole, part = name_of(ctx, link.source_id), name_of(ctx, link.target_id)
    role = slot_name(link.target_role) if link.target_role else ""
    ctx.findings.problem(
        UmlRule.BOUNDARY_OWNED,
        f"{whole}.{role}".rstrip("."),
        f"a composite association; draw an Aggregation (composition) {whole} -> {part} "
        "beside a plain association",
    )
    return True


def refused(ctx: Context, link: UmlLink) -> bool:
    """A connector no rule maps (see ``_refusal``), or one with no role at all."""
    if _composite_association(ctx, link):
        return True
    reason = _refusal(link)
    if reason is not None:
        role = slot_name(link.target_role) if link.target_role else ""
        ctx.findings.no_rule(f"{name_of(ctx, link.source_id)}.{role}".rstrip("."), reason)
    elif not link.source_role and not link.target_role:
        ctx.findings.no_rule(
            f"{name_of(ctx, link.source_id)} -> {name_of(ctx, link.target_id)}",
            "link with no role",
        )
    else:
        return False
    return True


def dependency_target_ok(ctx: Context, link: UmlLink) -> bool:
    if not link.target_role:
        role = slot_name(link.source_role) if link.source_role else ""
        ctx.findings.no_rule(
            f"{name_of(ctx, link.source_id)}.{role}".rstrip("."),
            "a dependency with a source role only, it needs a destination role",
        )
        return False
    if ctx.not_generated_enum(link.target_id):
        element = f"{name_of(ctx, link.source_id)}.{slot_name(link.target_role)}"
        ctx.findings.note(
            ReportKind.NOT_GENERATED,
            f"{element} -> {name_of(ctx, link.target_id)}",
            "the target is not generated, so no slot (R-30)",
        )
        return False
    target = ctx.classified.elements.get(link.target_id)
    if target is not None and not target.is_enum:
        ctx.findings.no_rule(
            f"{name_of(ctx, link.source_id)}.{link.target_role}",
            "dependency on a class, not an enumeration",
        )
        return False
    return True
