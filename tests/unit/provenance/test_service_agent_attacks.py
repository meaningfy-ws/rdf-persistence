"""Attacks on the delegation triples of a service agent (mcp-surface D-9, TC-3.1-6, TC-3.1-7)."""

import itertools

import pytest
from rdflib import Graph
from rdflib.namespace import PROV

from tests.toy import ADA, BOB
from tests.unit.provenance.service_agent_helpers import ACT, ACT2, AGENT, built, triples

pytestmark = pytest.mark.spec(
    "rp-messages", "A commit made through a service agent names the agent"
)

OTHER_AGENT = "https://example.org/agents/other"
ACT3 = "urn:uuid:7a1e1d6e-2f0b-4c57-9a52-2f2f5d1f6a12"
ACT4 = "urn:uuid:7a1e1d6e-2f0b-4c57-9a52-2f2f5d1f6a13"


def test_two_agents_and_two_users_in_one_graph_keep_each_delegation_to_its_own_pair() -> None:
    graph, expected = Graph(), set()
    pairs = itertools.product((AGENT, OTHER_AGENT), (ADA, BOB))
    for activity_id, (agent, who) in zip((ACT, ACT2, ACT3, ACT4), pairs, strict=True):
        model = built(agent=agent, who=who).model_copy(update={"id": activity_id})
        graph += triples(model, principal=who)
        expected.add((agent, activity_id, who))
    found = {
        (str(agent), str(graph.value(node, PROV.hadActivity)), str(graph.value(node, PROV.agent)))
        for agent, node in graph.subject_objects(PROV.qualifiedDelegation)
    }
    assert found == expected, (
        "each agent holds one delegation per activity, for that activity's user"
    )
