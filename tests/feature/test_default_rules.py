"""``install_service`` without ``rules``: the creator role holds every action on its tenant (public-faces D-8)."""

import logging
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI

from rdf_persistence import InvalidWorkflow
from tests.toy import REVIEW_WORKFLOW
from tests.toy_service import ADA, ToyService, installed, made

KIT_ARGUMENTS = "rdf_persistence.api.entrypoints.kit_arguments"
REQUIREMENT = "The access rules default from the creator role"


@pytest.mark.spec("rp-service-api", REQUIREMENT, "a first project with no rules")
async def test_a_first_project_with_no_rules_makes_a_tenant_and_writes_a_book(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # the toy's books follow a workflow, so the first project's own copy names only the creator role
    own = tmp_path / "review.workflow.yaml"
    own.write_text(REVIEW_WORKFLOW.read_text().replace("  - reviewer\n", ""))
    assert "reviewer" not in own.read_text()
    toy = ToyService()
    with caplog.at_level(logging.DEBUG, logger=KIT_ARGUMENTS):
        app = installed(FastAPI(), toy, rules=None, workflows=[own])
    warnings = [
        r for r in caplog.records if r.name == KIT_ARGUMENTS and r.levelno == logging.WARNING
    ]
    assert len(warnings) == 1, "install_service logs the default-rules warning once"
    headers = toy.bearer(ADA)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client,
    ):
        _, book, _ = await made(client, headers)
        read = await client.get(book, headers=headers)
    assert read.status_code == 200, f"the book reads back: {read.text}"


@pytest.mark.spec("rp-service-api", REQUIREMENT, "a first project with no rules")
async def test_a_workflow_naming_another_role_stops_the_start() -> None:
    toy = ToyService()
    with pytest.raises(InvalidWorkflow, match="reviewer"):
        installed(FastAPI(), toy, rules=None, workflows=[REVIEW_WORKFLOW])
