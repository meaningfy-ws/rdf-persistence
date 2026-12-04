# Q&A record: toolkit-critical-review

Secondary input, never groomed or deleted. The EPIC (`proposal.md`) supersedes it.

## Round 1 (2026-12-03)

## Q: Is the EPIC analysis only, or analysis plus first refactors?
- Asked because: the brief, taken whole, is beyond HUGE; the method splits it.
- Answer: analysis only; it ends in a sequenced backlog of follow-up EPICs (refactors, docs rewrite). No library code changes.
- → DEC-1

## Q: Where do the analysis materials live?
- Asked because: draft findings versus published docs.
- Answer: `openspec/changes/toolkit-critical-review/analysis/`; promoted into Antora by the docs-rewrite follow-up EPIC.
- → DEC-2

## Q: Is the code pass blind to specs and docs?
- Asked because: reading specs first anchors the reader on what they claim.
- Answer: yes; P1 reads code only (GitNexus, Serena, ast-grep).
- → DEC-3

## Q: How radical may recommendations be?
- Asked because: questioning the architecture may break MWBv2.
- Answer: anything is open, including breaking changes; each recommendation states the migration cost for MWBv2.
- → DEC-4

## Q: In which notation is the target model?
- Asked because: P5 must give a model of the target toolkit.
- Answer: LinkML stays the single source of truth. The owner likes EA (`.qea`) modelling, which may be used to author and produce LinkML; W3C standards are reused.
- → DEC-5

## Q: Which reference applications measure the gaps?
- Asked because: gaps are only concrete against real application shapes.
- Answer: MWBv2, the toy library example, and one invented application (e.g. a review or approval tool with discussions).
- → DEC-6

## Q: What happens to the in-flight changes?
- Asked because: module-size-and-layers, fine-grained-access, graphql-read-api, second-store, ldes-view, class-hierarchy-parts overlap the analysis.
- Answer: they carry on as planned; the analysis comments on them.
- → DEC-7

## Q: What do we do if develop moves during the analysis?
- Asked because: risk; findings go stale.
- Answer: pin the analysis to one commit: `1431881bb` (origin/develop, 2026-12-03).
- → DEC-8, RISK-1

## Q: What is the budget?
- Asked because: cost control.
- Answer: lead plus about 4 parallel members, each pass run once (under 10 agents).
- → DEC-9

## Additions the owner made in round 1

- P5: yes, with the vibe-coding scenario. The middleware exposes, one at a time or incrementally, any of: REST APIs, GraphQL, MCP, and a gated, secured SPARQL endpoint.
- P6: yes. Assess generation versus configuration both for MWBv2 as the sample consumer and for what it means for refactoring this toolkit itself.
- → DEC-13 (API surfaces), DEC-14 (P6 assessed twice)

## Round 2 (2026-12-03)

The round opened by confirming round 1; the owner did not correct it.

## Q: What does each pass hand over?
- Asked because: P8 must merge findings and the owner must be able to check any claim.
- Answer: one finding format (id, claim, evidence as file:line, metric or spec, severity, recommendation, MWBv2 cost) plus a one-page summary per pass.
- → DEC-10

## Q: How is a pass checked before the next starts?
- Asked because: an agent's findings come back in a confident register whether true or not.
- Answer: an independent agent re-verifies a sample of about ten findings against their evidence; the owner reads the summary only.
- → DEC-11

## Q: What shape has the requirements catalogue?
- Asked because: P1 and P3 must be comparable.
- Answer: one catalogue; functional requirements grouped by capability, non-functional ones by ISO 25010 quality characteristic; each tagged with its source (code, spec, doc).
- → DEC-12

## Q: In which order are the API surfaces in the target?
- Asked because: the owner allows them one at a time or incrementally.
- Answer: REST, then MCP, then gated SPARQL, then GraphQL, all behind one access policy.
- → DEC-13

## Q: What does P5 produce in EA?
- Asked because: EA `.qea` authoring versus LinkML only.
- Answer: a `.qea` model of the target concepts, with LinkML derived from it; LinkML stays the source of truth for the code.
- → DEC-5

## Q: What is the docs benchmark?
- Asked because: "mature, easy to adopt" needs a yardstick.
- Answer: Diátaxis, benchmarked against two or three mature framework docs (e.g. FastAPI, Django, Hasura); each page tagged with its quadrant and the date it was last checked against the code.
- → DEC-15

## Q: What does P7 answer?
- Asked because: redundancy only, or the whole cycle time.
- Answer: redundancy mapped to scenarios, what could be generated or configured instead of hand-written, and a run strategy needing fewer full runs (change-based selection, contract tests at layer boundaries, fewer container tests).
- → DEC-16

## Q: How is the vibe-coding scenario proved?
- Asked because: analysis only (DEC-1).
- Answer: on paper, by walking the invented application's 5 to 8 user stories through the target middleware; a real React attempt becomes a follow-up EPIC.
- → DEC-17

## Round 3 (2026-12-03)

## Q: Who builds the `.qea` model, given an agent cannot write EA's file safely?
- Asked because: DEC-5 asked for a `.qea` model; the toolkit's converter only reads `.qea`.
- Answer: the owner likes co-authoring and revising EA models in EA, and likes the agent adding and modifying model elements there. Others, the owner included, may instead vibe-model LinkML directly, skip `.qea`, and revise from UML generated from the LinkML.
- → DEC-5 (revised), DEC-18, RISK-4

## Q: Are RISK-2 to RISK-4 accepted, and with which mitigations?
- Asked because: the agent added them on its own judgement.
- Answer: all three accepted; the owner accepts the agent's proposed mitigations.
- → RISK-2, RISK-3, RISK-4
