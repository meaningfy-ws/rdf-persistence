<!-- SECONDARY INPUT: the re-shape and planning session of 2026-12-22. Never groomed. The EPIC
     (../proposal.md) is the shaped truth. The rounds of 2026-11-06 and 2026-11-12 are in seed.md. -->

# Q&A record for second-store, session 2026-12-22

The planner ran as a subagent of the lead and could not ask the owner. What the existing DECs and
the code settle is recorded below as settled; every other concern is an assumption `A-<n>`, sent
to the owner as one question round through the lead. The owner answered on 2026-12-22, relayed
by the coordinating session; the answers are below.

## Inputs read

- `../proposal.md` (DEC-1 to DEC-11), `seed.md`, `reuse-rdflib-contrib.md`, the old delta
  `../specs/rp-aggregate-store/spec.md`.
- Issue #1051 (`gh issue view 1051`, open, no comments).
- `openspec/changes/README.md` (rows at lines 34 to 43, 76, 410, 418, 489, 530 to 543);
  `openspec/roadmap.yaml`; `openspec/changes/gated-sparql-graphql/design.md` D-3;
  `openspec/changes/public-faces/tasks.md`.
- Code on `develop` at `fda2c4a26`: `rdf_persistence/persistence/services/store.py`,
  `persistence/adapters/sparql_protocol.py`, `persistence/adapters/fuseki.py`,
  `testkit/fake_store.py`, `testkit/store_conformance.py`, `testkit/containers/compose.yaml` and
  `fixtures.py`, `tenancy/services/store_wiring.py`, `tenancy_wiring.py`, `tenant_dump.py`,
  `tenant_restore.py`, `api/entrypoints/kit_wiring.py`, `kit_arguments.py`,
  `model/technical/persistence/rp_persistence_adapters.yaml`,
  `tests/integration/store/test_store_conformance.py`, `tests/e2e/world.py`,
  `.github/workflows/ci.yaml`.
- Living specs: `rp-aggregate-store` (N-Quads at :193, atomic commit at :209), `rp-testkit`
  (containers at :18), `rp-tenancy` (dump and restore at :142 to :459, wired stores at :327 to :430).
- Docs: `adr/adr-001-sparql-client.adoc`, `architecture/index.adoc:334`, `questions.adoc:806`.

fit: the facts this EPIC changes each have one home: the port and its descriptor in
`rp-aggregate-store`, the containers in `rp-testkit`, the wiring check in `rp-aggregate-store`
(the requirement names the service start-up); no fact needs a second home.

## Settled by the existing DECs or the code

## Q: Do DEC-10 and DEC-11 still describe future work?
- Asked because: they name five changes as pending.
- Answer (code and README): no. All five are archived (`archive/2026-11-13-atomic-commit`,
  `2026-11-13-tenant-dump-restore`, `2026-11-14-cross-aggregate-unique-keys`,
  `2026-11-15-schema-migrations`, `2026-11-16-tenant-stores`). The atomicity case is in the suite
  (`store_conformance.py:185-195`); `export_quads` and `import_quads` are on the port
  (`store.py:47-58`); several wired stores are checked in `checked_stores`
  (`store_wiring.py:11-34`).
- → DEC-10 and DEC-11 rewritten as present facts.

## Q: Where does the start-up check run?
- Asked because: DEC-7 says the service refuses to start; the code has two start paths.
- Answer (code): `checked_stores` runs for every `Tenancy`, which `install_service` builds through
  `kit_wiring.wire` and `tenancy_wiring` (`tenancy_wiring.py:98`). It already refuses a bad wiring
  with `ValueError`. Checking there covers the kit and a library user who builds a `Tenancy`.
- → design D-3.

## Q: Where does the generated descriptor live?
- Asked because: DEC-3 says a LinkML class; the layers decide which schema.
- Answer (AGENTS.md, layers): an adapter may not import a service; services may import adapters.
  The class goes in `rp_persistence_adapters.yaml`, whose generated module both the adapters and the
  port may import.
- → design D-1.

## Q: Does a GraphDB adapter need a protocol client of its own?
- Asked because: the reuse note asks whether rdflib's clients back the port.
- Answer (code and ADR-001): `SparqlProtocolStore` already holds the protocol half (query, update,
  graph PUT, status mapping); a subclass adds paths, admin and quads, as `FusekiStore` does. The
  library choice is still the owner's (A-5).

## Q: Is the seed's scenario "every query template resists injection on the second store" a new test?
- Asked because: the seed lists it.
- Answer (code): the conformance suite already stores hostile literal text as sent
  (`update_then_ask`, `a_literal_with_codepoint_escape_text_is_stored_as_sent`); run on GraphDB, it
  proves the scenario at the port. No new test.
- → design D-6.

## Assumptions, sent 2026-12-22 through the lead, answered the same day

## Q: A-1 How does #1051 enter this EPIC?
- Asked because: the portfolio review gave #1051 to this EPIC. The port takes whole bytes
  (`store.py:47-58`), and a restore holds the whole tenant in memory by design: it parses, migrates
  and rewrites one rdflib `Dataset` (`tenant_dump.py:233`, `tenant_restore.py:100-112`). More than
  20 test call sites in `tests/` read `export_quads` as bytes (Grep, 2026-12-22).
- Options: (a) the port streams (an async iterator of chunks) in a stage of this EPIC, the services
  still collect the chunks: no memory gain yet, every caller edited; (b) the port and the dump and
  restore stream: restore's in-memory migration and rewrite must be redesigned, appetite LARGE;
  (c) #1051 leaves this EPIC as a change of its own, and the port keeps bytes here.
- Assumed: (c). Recommended: (c), because (a) costs every caller and gives no memory gain, and (b)
  outgrows MEDIUM.
- Answer (owner, 2026-12-22): (b), stream end to end: the port, the dump and the restore; the
  appetite grows to LARGE. "Design it for real"; what cannot stream without changing behaviour
  becomes an open question with options. → DEC-12; design D-8, D-9, OQ-1.

## Q: A-2 Does this EPIC start after `gated-sparql-graphql` is archived?
- Asked because: `gated-sparql-graphql` D-3 adds `query_within` to the port, to
  `SparqlProtocolStore`, `ToolkitStore`, `TracedStore` and the fake: the files of stage 2 here, and
  a method a GraphDB adapter inherits and must prove.
- Options: (a) start after it is archived; (b) start now, and the later of the two rebases and adds
  `query_within` to GraphDB itself.
- Assumed: (a). Recommended: (a); it is first on the roadmap.
- Answer (owner, 2026-12-22): (a). → DEC-13.

## Q: A-3 Kind, success measure and demo
- Asked because: today's template needs them; the November text settles them only in part.
- Assumed: kind `development`; the success measure and demo as written in `../proposal.md`.
  Recommended: accept.
- Answer (owner, 2026-12-22): accepted as written; the success measure and demo were then widened
  by the plan attack (finding 2) and the streaming re-shape. → proposal.

## Q: A-4 Do the invariants INV-1 to INV-3 hold as proposed?
- Asked because: no invariants answer exists; design.md proposes three, from facts the EPIC keeps
  in two places (the descriptor and the suite; a tenant and its repository; one request and one
  transaction).
- Assumed: as proposed, not confirmed. Recommended: confirm.
- Answer (owner, 2026-12-22): accepted as written; INV-4 and INV-5 added by the streaming
  re-shape. → design Invariants.

## Q: A-5 Own httpx subclass or rdflib's GraphDB client?
- Asked because: rule P-0008 (reuse a mature library) and the reuse note.
- Options: (a) subclass `SparqlProtocolStore`, adding about 60 lines of admin and quads (ADR-001:
  "a second store reuses the first half"); (b) wrap `rdflib.contrib.graphdb` in a worker thread for
  admin and quads, if the spike shows it serves them.
- Assumed: (a), with the spike recording what (b) would serve. Recommended: (a).
- Answer (owner, 2026-12-22): (a), our own httpx subclass; the rdflib-contrib comparison (old S-9)
  dropped. → DEC-14.

## Q: A-6 Which risks are accepted?
- Asked because: the risk question was not asked; design.md lists RISK-1 to RISK-6.
- Assumed: each mitigated as written. Recommended: accept as written.
- Answer (owner, 2026-12-22): accepted as written, RISK-3 BREAKING included. → design Risks.
</content>
</invoke>
