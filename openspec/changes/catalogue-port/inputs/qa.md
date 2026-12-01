# Q&A record: catalogue-port

Three rounds, asked by the planner and answered by the developer on 2026-12-01. Secondary input,
never groomed or deleted. Seeds: `seeds/`.

## Round 1

## Q-1: How far should catalogue-port go?
- Asked because: the exploration found four parts (port, summaries, lookup, bulk); #647 is the measured pain.
- Options: MEDIUM (port + #647 + spike; lookup and bulk later, recommended); LARGE (all of Phase 0); SMALL (#647 only, no port).
- Answer: **LARGE, all of Phase 0.**
- → DEC-1

## Q-2: How does a summary listing choose its fields?
- Asked because: #647 asks for `fields=` per request; the model could give a default.
- Options: model default + `fields=` (recommended); `fields=` only; model annotation only.
- Answer: **model default + `fields=`.**
- → DEC-3

## Q-3: Which responsiveness target does the EPIC commit to?
- Asked because: "super responsive" needs a number to decide done and to trigger EPIC B. The figures were proposals, not measurements.
- Options: page of 100 ≤ 300 ms p95, all 1,226 field summaries ≤ 1 s (recommended); ≤ 100 ms / ≤ 500 ms; no number, measure first.
- Answer: **page ≤ 300 ms p95, all ≤ 1 s**, on the eForms demo, local Fuseki stack.
- → DEC-9

## Q-4: Should aggregate-only grantees be able to list?
- Asked because: a listing needs `read` on the tenant, so a caller granted one aggregate cannot find it through search.
- Options: out of scope, recorded as a follow-up (recommended); in scope (`granted_graphs` in `ListPlan`).
- Answer: **out of scope, recorded.**
- → No-go; follow-up issue

## Round 2

## Q-5: Which slots does lookup match, and how?
- Asked because: #224 needs codes (`BT-21-Lot`) and words ("Buyer") across types.
- Options: annotation-marked slots (default identifier and label), case-insensitive contains, exact and prefix first (recommended); label slots only; every string slot.
- Answer: **marked slots, contains, exact and prefix first.**
- → DEC-5

## Q-6: How is "all of type X, filtered" served?
- Asked because: listings stop at 200 per page and deep `offset` costs O(offset).
- Options: keyset cursor + NDJSON stream (recommended); cursor only; stream only.
- Answer: **cursor + NDJSON stream.**
- → DEC-6

## Q-7: Is `Session.graphs_with` public for consumers (#647, point 3)?
- Asked because: MWB2 calls it from a service; the architecture page lists it among generic reads.
- Options: an equivalent read on the Catalogue port, public and stable (recommended); `Session.graphs_with` public as is; not public.
- Answer: **public, via the port.**
- → DEC-7

## Q-8: Risk: the SPARQL query, not the framing, is the bottleneck and the targets fail on Fuseki
- Asked because: query and framing were never timed apart (#220).
- Options: record the numbers, ship, open EPIC B with jena-text first (recommended); re-shape to add jena-text; cut lookup and stream.
- Answer: **record, ship, open EPIC B.**
- → DEC-10, RISK-1

## Round 3

## Q-9: Are hidden matches of lookup and the stream counted?
- Asked because: a count of hidden text matches lets a caller probe hidden content word by word.
- Options: neither listed nor counted (recommended); counted as `hidden_count`.
- Answer: **neither listed nor counted.**
- → DEC-8

## Q-10: Which behaviours must scenarios prove?
- Asked because: test-scenario interview (R-0003).
- Answer (all four): **access holds everywhere** (no other tenant's, nothing hidden, in summaries, any-of-IRIs, lookup, stream); **summary equals full body** (language tags, compact IRIs, multivalued slots); **cursor is stable** (no repeat, no skip of an item present throughout, under concurrent creates and deletes); **port parity** (every existing listing scenario passes unchanged through the port).
- → Solution outline, "Proved by"

## Q-11: How are the targets checked?
- Options: perf guard in the existing `test-perf` lane on a demo-size fixture + `@manual` check on the eForms demo with MWB2 (recommended); manual only; guard only.
- Answer: **perf guard + manual demo.**
- → DEC-9

## Q-12: Outside risk: MWB2 builds its own workaround meanwhile
- Asked because: MWB2 plans `mwb2-browsing-speed` now.
- Options: #647 parts in stage 1, MWB2 waits for stage 1 only (recommended); MWB2 proceeds on its own; MWB2 waits for everything.
- Answer: **MWB2 waits for everything** (one release).
- → DEC-11, RISK-2

## Round 4 (PLAN phase, from the designer's and spec author's open questions)

## Q-13: What does lookup match by default, now that the identifier slot is the IRI?
- Asked because: `id` (`dcterms:identifier`) has range `uri`; a contains on IRI text matches every IRI sharing the base.
- Options: exact IRI (full, compact or path id) + contains on labels, consumers mark code slots (recommended); contains on IRI text too; label slots only.
- Answer: **exact IRI; contains on labels, multilingual; plus additional selected properties (definition, comment, notes and the like), also multilingual.**
- → refines DEC-5 at PLAN level (design D-n): language-tagged slots are allowed for lookup; the selected properties are the slots marked `rp_lookup`.

## Q-14: The lookup route segment
- Options: `rp-lookup`, following `rp-events` and `rp-transactions` (recommended); `lookup` with a generator check reserving it.
- Answer: **`rp-lookup`.**

## Q-15: How a client asks for the default summary
- Options: empty `fields=` (recommended); `fields=*`; a media-type profile.
- Answer: **empty `fields=`.**

## Q-16: Which label a lookup item carries when the label has several languages
- Asked because: the spec author proposed all values as the body shows them; the designer proposed one string chosen by a `lang` parameter (D-17), whose language the client cannot see (OQ-5).
- Options: all values as the body shows them, sorted by the lowest, no `lang` (recommended); one string chosen by `lang`; one value with its language.
- Answer: **all values, as the body shows them.** No `lang` parameter.

## Round 5 (from the attack on the PLAN, 15 findings)

## Q-17: Is the public read by slot value (DEC-7) access-checked?
- Options: checked, kit-level call taking tenant and caller, answering generated objects (recommended); unchecked like `find`, for trusted code only.
- Answer: **checked, kit-level.**

## Q-18: Do full-body listings get a cursor?
- Asked because: full-body pages re-sort items in Python (`items_of`), so the store's keyset does not hold for them without changing the CONSTRUCT.
- Options: summary pages and the stream only (recommended); every listing.
- Answer: **summary pages and the stream only.** Full-body listings keep `limit`/`offset`.

## Q-19: How the new reads prepare for `fine-grained-access`
- Options: one per-caller seam giving each read its readable slot set (today all listable slots), recorded as RISK-10 (recommended); record the risk only.
- Answer: **one seam, recorded risk.**

## Q-20: What a spike miss of DEC-9 triggers
- Options: stop and ask the developer after stage 0 (recommended); continue as DEC-10.
- Answer: **continue as DEC-10** (ship the port and contract, open EPIC B with the numbers).

## Round 6 (from clarity gate run 1, 8.4/10)

## Q-21: What the perf guard asserts
- Asked because: DEC-9 sets p95 targets; a p95 assertion on the shared machine is flaky.
- Options: assert the median, record p95, judge p95 against DEC-9 in the spike and the manual acceptance (recommended); assert p95; p95 with one retry.
- Answer: **median asserted, p95 recorded.**

## Q-22: design.md over its size budget (about 40 KB against 16 KB for LARGE)
- Options: accept the overrun and remove duplicated parts (recommended); trim to budget.
- Answer: **accept, trim duplicates.** Recorded as an accepted gap in design.md.

The lead dropped the spec clause that the referrers route refuses NDJSON (gate OQ-2): outside the
EPIC; the route answers JSON whatever is asked today.

Settled by the lead (both members recommended the same, or existing behaviour decides): summaries and
lookup answer JSON only, JSON-LD is 406; the stream refuses `limit`, `offset` and `cursor`; item
keys follow `WriteResult` (`type` the class name, `id` the path segment, `iri` the IRI); a cursor
page still answers `total` and `offset` (designer D-11); a store failure mid-stream aborts the
connection (designer OQ-4); the exact IRI match is case-sensitive, as IRIs compare (spec author Q-I).
