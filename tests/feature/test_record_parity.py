"""What each reader of the activities gives is what its golden file says (rp-messages, INV-3 of comment-activity-graph).

One run on the toy library: a book is created, commented on, replaced together with a reply, and moved
with a comment. The activities are then read from the event stream, the GraphQL subscription, the
history of the book and of each comment, and the message bus. Only what those readers answer is
compared; no stored graph is read. A difference is a failure to fix in the code, never a new golden:
``RP_REFRESH_GOLDEN=1`` rewrites the files, and a missing file fails the test.
"""

import asyncio
import json
import os
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from rdflib import Literal, URIRef

from rdf_persistence.access.domain.generated.rp_access import Action
from rdf_persistence.api.entrypoints.generated.settings.rp_api_settings import (
    GraphqlSettings,
    ToolkitSettings,
)
from rdf_persistence.collaboration.services.collaboration import Collaboration
from rdf_persistence.discussion.domain.generated.rp_discussion import PostReply
from rdf_persistence.provenance.services.activity_ids import new_activity_id
from rdf_persistence.schema.services import vocabulary as v
from rdf_persistence.testkit import InMemoryBroker, InMemoryEventBus
from tests.events_follow import bodies, follow, opening
from tests.generator.unit.golden import REFRESH_VARIABLE
from tests.relay_helpers import triples
from tests.scene import Scene, commenting_rules
from tests.toy import toy_mapper
from tests.toy_service import ADA, DUNE_BODY, ToyService

pytestmark = pytest.mark.spec(
    "rp-messages",
    "A record reads the same wherever its statements are kept",
    "the same activities for a consumer",
)

GOLDEN = Path(__file__).parent / "golden" / "record_parity"
SUBSCRIPTION = (
    "subscription { activities { id kind at who started_at service_agent"
    " changed { id class_name version at ended_version } } }"
)
FOLLOWED = 5  # a follower is not sent the two activities of a comment that is no longer stored


class Labels:
    """The stable label of each thing a run mints; a thing with none is written as it is, so it shows."""

    def __init__(self) -> None:
        self.names: dict[str, str] = {}
        self.times: dict[tuple[str, str], datetime] = {}

    def add(self, thing: str, label: str) -> None:
        assert thing not in self.names, f"{label} is already {self.names.get(thing)}"
        assert label not in self.names.values(), f"two things are called {label}"
        self.names[thing] = label

    def term(self, value: Any, slot: str, activity: str) -> str:
        """``value`` of ``slot`` in N-Triples; a time is labelled only when it is its activity's own."""
        text = str(value)
        if text in self.names:
            return f"<urn:label:{self.names[text]}>"
        if slot in ("started_at", "started_at_time", "at", "at_time", "ended_at_time"):
            which = "started" if slot.startswith("started") else "ended"
            if datetime.fromisoformat(text) == self.times.get((activity, which)):
                return f"<urn:label:{self.names[activity]}/{which}>"
        return URIRef(text).n3() if text.startswith(("http", "urn:")) else Literal(text).n3()

    def lines(self, node: str, answer: dict[str, Any], activity: str) -> Iterator[str]:
        """The statements of ``answer`` about ``node``, each part under a node named by what it is about."""
        for slot, value in answer.items():
            for one in value if isinstance(value, list) else [value]:
                if isinstance(one, dict):
                    about = self.names.get(one.get("entity") or one["id"], "unknown")
                    version = self.names.get(one.get("entity_version", ""), "")
                    part = f"<urn:label:{self.names.get(activity)}/{slot}/{about}/{version}>"
                    yield f"{node} <urn:slot:{slot}> {part} ."
                    yield from self.lines(part, one, activity)
                elif one is not None:
                    yield f"{node} <urn:slot:{slot}> {self.term(one, slot, activity)} ."

    def written(self, answers: list[tuple[str, dict[str, Any]]]) -> str:
        """The activities, each with its kind, as sorted lines; a statement given twice is there twice."""
        found = [
            line
            for kind, answer in answers
            for line in self.lines(
                self.term(answer["id"], "id", ""), {"kind": kind, **answer}, answer["id"]
            )
        ]
        return "\n".join(sorted(found)) + "\n"


class Run:
    """The commits of the run, each labelled with its activity, its aggregates and their versions."""

    def __init__(self, scene: Scene, collaboration: Collaboration, labels: Labels) -> None:
        self.scene, self.collaboration, self.labels = scene, collaboration, labels
        self.session = collaboration.session
        self.path = self.book = ""
        self.aggregates: dict[str, str] = {}  # label: IRI

    async def version(self, iri: str) -> str:
        [head] = await self.session.heads([iri])
        return head.head_version

    async def committed(self, act: str, **new: str) -> None:
        """Label what the one commit ``act`` made: its activity, its times, the aggregates ``new`` and each new version."""
        for label, iri in new.items():
            self.labels.add(iri, label)
            self.aggregates[label] = iri
        waiting = await self.session.outbox.pending_activities()
        [(activity, graph)] = [(i, g) for i, g in waiting if i not in self.labels.names]
        self.labels.add(activity, act)
        for which, slot in (("started", v.ACTIVITY_STARTED), ("ended", v.ACTIVITY_ENDED)):
            [at] = graph.objects(URIRef(activity), slot)
            self.labels.times[activity, which] = at.toPython()
        for label, iri in self.aggregates.items():
            for head in await self.session.heads([iri]):
                if head.head_version not in self.labels.names:
                    self.labels.add(head.head_version, f"{label}-version-by-{act}")

    async def post(self, path: str, body: dict[str, Any], **headers: str) -> Any:
        made = await self.scene.http.post(
            path, json=body, headers=self.scene.headers(ADA, **headers)
        )
        assert made.is_success, made.text
        return made

    async def comment(self, text: str, **slots: str) -> str:
        made = await self.post(f"{self.path}/comments", {"body_value": text, **slots})
        return made.json()["id"]

    async def commits(self) -> None:
        made = await self.post(f"{self.scene.tenant}/books", DUNE_BODY)
        self.path, self.book = made.headers["location"], made.json()["id"]
        await self.committed("create", book=self.book)
        first = await self.comment("one")
        await self.committed("post", first=first)
        await self.committed("reply", second=await self.comment("two", replies_to=first))
        removed = await self.comment("three")
        await self.committed("post-removed", removed=removed)
        await self.session.remove(removed, await self.version(removed))
        await self.committed("removal")
        await self.committed("join", joined=await self.join(first))
        await self.post(
            f"{self.path}/transitions",
            {"target_state": "in_review", "comment": "ready"},
            **{"If-Match": f'"{await self.version(self.book)}"'},
        )
        known = set(self.aggregates.values())
        [moved] = [c.id for c in await self.collaboration.thread(self.book) if c.id not in known]
        await self.committed("move", moved=moved)

    async def join(self, first: str) -> str:
        """A reply to ``first`` stored by the commit that also replaces the book."""
        reply = PostReply(id=new_activity_id(), used_resource=self.book, replies_to=first)
        version = await self.version(self.book)
        async with self.session.transaction(served=toy_mapper().served(reply)) as transaction:
            await transaction.replace_graph(self.book, triples(self.book), version)
            return await self.collaboration.comment(
                self.book, "four", reply_to=first, transaction=transaction
            )

    async def history(self, label: str) -> list[tuple[str, dict[str, Any]]]:
        page = await self.collaboration.history(self.aggregates[label])
        return [
            (type(a).__name__, a.model_dump(mode="json", exclude_none=True))
            for a in page.history_activities
        ]


async def channels() -> dict[str, str]:
    """What each reader gives of one run, by the name of its golden file."""
    broker, labels = InMemoryBroker(), Labels()
    toy = ToyService(
        rules=commenting_rules(),
        toolkit=ToolkitSettings(graphql=GraphqlSettings(enabled=True)),
        event_bus=InMemoryEventBus(broker),
        deployment="deployment-a",
    )
    kit, streams = toy.kit, set[asyncio.Task]()
    async with toy.app.router.lifespan_context(toy.app), toy.client() as http:
        scene = await Scene.set_up(toy, http)
        await kit.relay.run_once()
        before = len(broker.messages)
        last = json.loads(broker.messages[-1][1])["id"]
        tenant_id = scene.tenant_iri.rsplit("/", 1)[-1]
        ada = await kit.require(scene.headers(ADA)["Authorization"], tenant_id, Action.MODIFY)
        async with kit.collaboration(ada) as collaboration:
            run = Run(scene, collaboration, labels)
            async with (
                kit.relay.paused()
            ):  # what a follower sees must not depend on when a round runs
                await run.commits()
                live = await follow(streams, scene, SUBSCRIPTION, who=ADA, events=FOLLOWED)
            await kit.relay.run_once()
            replay = opening(
                streams, scene, ADA, prefix="", events=FOLLOWED, **{"Last-Event-ID": last}
            )
            subscribed = [body["data"]["activities"] for body in bodies(await live)]
            answers = {
                "stream": [(str(e.event), json.loads(e.data or "")) for e in (await replay).events],
                "subscription": [(a.pop("kind"), a) for a in subscribed],
                "bus": [
                    (envelope.activity_class, json.loads(body))
                    for envelope, body in broker.messages[before:]
                ],
                **{
                    f"history-{label}": await run.history(label)
                    for label in ("book", "first", "second", "joined", "moved")
                },
            }
    return {f"{name}.nt": labels.written(given) for name, given in answers.items()}


async def test_each_reader_gives_the_activities_of_its_golden_file() -> None:
    found = await channels()
    if os.environ.get(REFRESH_VARIABLE):
        GOLDEN.mkdir(parents=True, exist_ok=True)
        for name, text in found.items():
            (GOLDEN / name).write_text(text, encoding="utf-8")
    golden = {path.name: path.read_text(encoding="utf-8") for path in GOLDEN.glob("*")}
    assert set(found) == set(golden), "one golden file for each reader"
    for name, text in found.items():
        assert text.splitlines() == golden[name].splitlines(), (
            f"{name} differs from the golden file: fix the code, not the golden"
        )
