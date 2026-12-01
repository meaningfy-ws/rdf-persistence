# Q&A record of generic-api-client-types (secondary; never deleted or groomed)

The planner ran as a subagent on 2026-12-01 and could not ask the owner. Each question gives the
context, the options read from the code and the consumer, the one the planner recommends and why,
and the evidence (anchors in [code-facts.md](code-facts.md)). Every recommendation became a `DEC-`
of `proposal.md` or a `D-`/`RISK-` of `design.md`; the owner decided every one on 2026-12-01, as
recommended (*The owner's answers*, at the end).

## Round 1: the shape (2026-12-01)

**Q-1 Which issues, and in what order?** Three issues share the theme "the contract states what a
client sends and gets". #497 asks to type member pages "when a consumer needs typed members".
- a. #613 and #633 in, #497 out; two stages, #633 first (no generator change, smaller).
- b. All three.
- c. #613 alone; #633 later.
**Recommended: a.** The consumer needs #613 (its hand `CmContent` type, MA-4 (c)) and #633 (its
delete pre-check lists every referrer class to name holders); it reads member pages for IRIs only
(Q-9). → DEC-1.

**Q-2 How does the toolkit learn which slots a write transformer derives?** A transformer is code
registered at `install_service`; the components file and the TypeScript are written earlier, by
`rp-generate`.
- a. In the model: a class annotation `rp_derived: "label"` (slot names, space-separated), carried
  by subclasses.
- b. With the transformer: `install_service(write_transformers=…, derived={"Book": ["label"]})`,
  read when the OpenAPI document is built.
- c. Both, and the start refuses when they differ.
**Recommended: a.** Only the model reaches the TypeScript, which is what the consumer's client
types its bodies with (it does not use the OpenAPI document). A class tagged value in EA becomes
the annotation with no converter change (`tags.py` l.1-5), and `label` is the `Described` mixin's,
so a slot-level marker could not be drawn on the consumer's class. b fixes the served document
only; c keeps two sources of one fact. → DEC-2.

**Q-3 What do the create and replace bodies become?** Today they name the class's own component,
which requires `id` (read-only, but required) and every required slot; a create that sends `id`
is refused.
- a. A generated write form `<Class>Write` per client-written class and per owned class it holds:
  the same slots, the identifier and the derived slots not required; one form for create and
  replace; answers keep the class.
- b. Drop `required` for the derived slots in the class's own component.
- c. Two forms, `<Class>Create` without `id` and `<Class>Replace` with an optional `id`.
**Recommended: a.** b makes every read of the class lie (a read always has the label). c doubles
the types for a difference the server already enforces (the path names the id). → DEC-3.

**Q-4 What if a class declares derived slots and no transformer is registered for it?** Its
creates would then answer 422 (the shapes still require the slot) while the contract says
optional.
- a. Refuse to start, naming the class and the slots.
- b. Log a warning and start.
- c. Nothing.
**Recommended: a.** As generic-write-contract DEC-9 refuses a transformer that would never run;
a broken contract shows at the first start, not at a client's first create. → DEC-4.

**Q-5 How does a client ask for referrer labels?** The issue offers `?with=label`.
- a. `with=label`, at most once; another value is `400 bad-query`.
- b. `labels=true`.
- c. Always, no option.
**Recommended: a.** The issue's own form; it can name another field later without a new boolean;
the default answer stays byte for byte (`model_response` drops absent fields). → DEC-5.

**Q-6 What is a referrer's label, and when has it none?** A consumer root mixes in `Described`,
whose `label` (`skos:prefLabel`) is required; the toolkit's `Comment` root has no `label` slot
(`rp_discussion.yaml` l.60-91), and a comment that references an aggregate is one of its referrers.
- a. The root's `label` value in its own graph; the lexically first when several; absent when
  none (a comment, or the referrer deleted since the listing).
- b. As a, falling back to the IRI or the class name.
**Recommended: a.** The page already carries the IRI and class; a fallback would hide that no
label exists. → DEC-6.

**Q-7 Where are labels read, and what does it cost?**
- a. In the route, for the page's referrers only, after the cut: one query (`Session.root_texts`)
  for at most 200 IRIs.
- b. In the service: `Collaboration.referrers(labelled=True)` labels the whole list.
**Recommended: a.** The cost stays one query bounded by `limit`, whatever the referrer count; the
route already reads heads of service-filtered IRIs in `members` and in `collections-of-route` D-3.
→ DEC-7.

**Q-8 Which referrers may be labelled?**
- a. Only those the page lists: they passed the listing's `read` filter (a comment by its
  thread); a hidden one is counted, never labelled; no new check.
- b. Re-check `read` per label.
**Recommended: a.** The issue asks for "the same read filter"; b would drop the label of a
comment the thread shows to the caller. → DEC-8.

**Q-9 Is #497 (typed member items) in?**
- a. Out: the consumer reads member pages for IRIs only (`collections.ts` l.49-57 maps each item
  to `m.id`; the port answers `Listed<string>`), and types its client from the generated
  TypeScript, not the OpenAPI document (no `openapi-typescript` in `package.json`).
- b. In, as the issue's option B.
**Recommended: a.** The issue's own trigger has not fired. → DEC-9.

**Q-10 Labels elsewhere: the `in-use` problem and the `…/collections` route?** The consumer's
`in-use` dialog reads one document per referrer (`port.label`); `collections-of-route` adds a
route whose items have no label.
- a. Not here; each a no-go with its trigger.
- b. Both now, with the same `Session.root_texts`.
**Recommended: a.** Neither is asked for in an issue; the `in-use` problem is a write's refusal,
where a further read changes the delete path. → DEC-10.

**Q-11 Build order against `collections-of-route`?** It edits `router.py`, `openapi.py`,
`rp_collaboration_services.yaml` and the goldens.
- a. After it merges, rebased on it.
- b. In parallel.
**Recommended: a.** It is about to be delivered and its PLAN fixes the same files. → DEC-11.

**Q-12 Risks (R-0002): what outside this work could change, who is hurt, how badly, what we do,
what we accept?** Derived from this work's context:
- A consumer upgrades without regenerating: its components file has no write forms, the start
  fails. Who: any consumer; how badly: the service does not start, loudly. Options: a. accept,
  the CHANGELOG says so (recommended: a pin bump always regenerates, and the freshness check
  already flags a stale target); b. fall back to the class's component when the write form is
  missing.
- A consumer has a class named `<X>Write` for a served `X`. Options: a. generation fails naming
  both (recommended); b. a different suffix.
- A client typed from the old body type: every write form accepts every body the class form
  accepted, so nothing it sends is refused anew. Accept.
- A transformer that returns no value for a derived slot: 422 by the shapes, as today. Accept.
- A page of 200 referrers with long labels: one query, 200 IRIs. Accept; measured by a unit test
  that counts queries.
- A consumer route already at `…/referrers?with=…`: the generic route answers first today. Accept.
- A toolkit class held by a consumer's write form keeps its own form (its identifier, if any,
  stays required). Accept (planner's attack, no toolkit owned class has one today).
→ RISK-1 to RISK-7 in design.md.

**Q-12b The test-scenario interview: what must the EPIC prove?** Proposed:
- a body without `id` or a derived label is valid against the write form, and the create succeeds
  with a transformer; a class without `rp_derived` keeps its required slots in the write form;
- a read still answers the class with `id` and `label` required;
- a nested part's `id` is optional in the write form;
- the start fails for a derived class with no transformer;
- `rp_derived` naming an unknown slot, the identifier, or on a service-written root fails
  generation; a UML class tagged value `rp_derived` converts;
- `with=label` labels every listed referrer of the page in one query, leaves an unlabelled one
  without, never names a hidden one, and changes nothing without it; a bad `with` is 400.
→ the features and T1 to T11 of design.md.

## Round 2: the plan (2026-12-01)

**Q-13 The name of the write form?** a. `<Class>Write` (recommended: the toolkit's bodies already
say `WriteOperation`, `WriteBatch`, `TenantCreate`); b. `<Class>Input`; c. `<Class>Body`. → DEC-3.

**Q-14 A family's write type in TypeScript?** a. `<Root>WriteFamily`, the union of the kinds'
write forms, beside `<Root>Family` (recommended: symmetry with the reads); b. none. → DEC-12.

**Q-15 `type` in the write forms?** a. Listed in the write component (as in the class component,
the create of a family names its kind with it), absent from the write interface (as from the read
one, generic-write-contract DEC-10) (recommended); b. in both. → DEC-12.

## Round 3: after the gate's run 1 (2026-12-01, asked by the coordinator)

**Q-16 Which release carries stage 2?** A consumer whose components file has no write forms fails
to start until it runs `make generate` (RISK-1).
- a. A minor bump while 0.x, under *BREAKING* with a migration note ("run `make generate`"),
  `BREAKING CHANGE:` in the commit, no compatibility window.
- b. A major bump (1.0.0).
- c. a, plus one release that falls back to the class's component when the write form is missing.
**Recommended: a.** The toolkit has shipped its breaking changes as 0.x minor bumps (0.18, 0.20,
0.21, 0.22 in `CHANGELOG.md`); a consumer's pin bump always regenerates; c keeps code for one
release to save one command. → DEC-13.

**Q-17 The body schemas change name, `<Class>` to `<Class>Write`: keep the old names as aliases?**
- a. No alias: `<Class>` stays for the answers, and a `<Class>` value fits `<Class>Write`.
- b. Aliases for the request bodies.
**Recommended: a.** A client typed from the document keeps compiling (fewer required fields, same
slots); an alias would be two names for one body for ever. → DEC-14.

## The owner's answers

Relayed by the coordinator on 2026-12-01: "all as recommended".

- Q-1 Owner's answer (2026-12-01): as recommended, a (#613 and #633 in, #497 out, #633 first). → DEC-1
- Q-2 Owner's answer (2026-12-01): as recommended, a (the class annotation `rp_derived`). → DEC-2
- Q-3 Owner's answer (2026-12-01): as recommended, a (one write form per class). → DEC-3
- Q-4 Owner's answer (2026-12-01): as recommended, a (refuse to start). → DEC-4
- Q-5 Owner's answer (2026-12-01): as recommended, a (`with=label`). → DEC-5
- Q-6 Owner's answer (2026-12-01): as recommended, a (the root's `label`, no fallback). → DEC-6
- Q-7 Owner's answer (2026-12-01): as recommended, a (in the route, per page, one query). → DEC-7
- Q-8 Owner's answer (2026-12-01): as recommended, a (only listed referrers). → DEC-8
- Q-9 Owner's answer (2026-12-01): as recommended, a (#497 out). → DEC-9
- Q-10 Owner's answer (2026-12-01): as recommended, a (no label on `in-use` or `…/collections`). → DEC-10
- Q-11 Owner's answer (2026-12-01): as recommended, a (after `collections-of-route`). → DEC-11
- Q-12 Owner's answer (2026-12-01): as recommended, each risk's recommended option. → RISK-1 to RISK-7
- Q-12b Owner's answer (2026-12-01): as recommended, the scenarios as listed. → the features
- Q-13 Owner's answer (2026-12-01): as recommended, a (`<Class>Write`). → DEC-3
- Q-14 Owner's answer (2026-12-01): as recommended, a (`<Root>WriteFamily`). → DEC-12
- Q-15 Owner's answer (2026-12-01): as recommended, a (`type` in the component, not the interface). → DEC-12
- Q-16 Owner's answer (2026-12-01): as recommended, a (a 0.x minor bump with a migration note, no window). → DEC-13
- Q-17 Owner's answer (2026-12-01): as recommended, a (no alias). → DEC-14
