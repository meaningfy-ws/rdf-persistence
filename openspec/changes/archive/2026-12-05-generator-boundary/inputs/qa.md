<!-- SECONDARY INPUT: preserved, never groomed. -->

# Q&A record of generator-boundary

The planner ran as a subagent on 2026-12-04 and could not ask the developer. The lead sent the
questions below to the developer in one round; **the developer answered on 2026-12-04, each with
the recommended option** (relayed by the lead). Each question gives a little context, the options
and the recommendation with its reason (R-0014).

## Round 1 (shaping, 2026-12-04): the developer's answers

| Q | Developer's answer (2026-12-04) | Decision |
|---|---|---|
| Q-02 the master on the EA path | (c) both, with a drift check | DEC-8 |
| Q-B10-1 how roles and workflows are written in LinkML | (a) annotations holding today's documents | DEC-4 |
| Q-B10-2 where service agents come from | (a) in the model's policy annotation, overridable at install | DEC-5 |
| Q-B10-3 hand-written roles and workflow files of LinkML-first consumers | (a) read with a warning for one minor release | DEC-6 |

## The questions as they were written

### Q-02 On the Enterprise Architect path, which file is the master?

Context: `rp-uml2linkml` reads the `.qea` read only; nothing writes back to it, so a hand edit of
the LinkML it produced is lost at the next conversion, or the two drift apart unseen (F-P1B-013).
After this EPIC the converter also writes the roles and workflows into the LinkML.

- (a) EA is the master; the LinkML is output only, never edited (a rule, no check).
- (b) LinkML is the master after the first conversion; the `.qea` is retired.
- (c) **Recommended.** Both are kept, and a drift check compares the committed LinkML with a
  fresh conversion: `rp-uml2linkml model.qea --package … --prefixes … --compare models/` exits 1
  and lists `changed models/library.yaml` when they differ. Reason: the cheapest option that keeps
  both paths (the review's DEC-18) and turns silent drift into a red CI line.
- (d) Write LinkML changes back into the `.qea` (a second converter, large).

### Q-B10-1 How are roles and workflows written in the LinkML model?

Context: option B and `AGENTS.md` principle 2 (B2) say behaviour data is generated from LinkML,
never written by hand; today a LinkML-first consumer hand-writes `<root>.roles.yaml` and
`*.workflow.yaml` beside the schema. LinkML annotations accept a structured value (spike: loads,
and every stock generator the toolkit runs passes).

- (a) **Recommended.** Two annotations on the root schema hold today's documents as they are:
  ```yaml
  annotations:
    rp_policy:
      tag: rp_policy
      value:
        roles:
          - {role: librarian, level: tenant, actions: [read, modify, delete, administer]}
    rp_workflows:
      tag: rp_workflows
      value:
        - {id: "https://example.org/ns/library#review", workflow_name: review,
           workflow_states: [draft, in_review, accepted], initial_state: draft,
           workflow_transitions: [{from_state: draft, to_state: in_review, transition_roles: [librarian]}]}
  ```
  Reason: one validator (the generated models the library already loads), the converter writes the
  same thing, no new mini-language; smallest change (R-0021).
- (b) States as a LinkML enum per workflow, transitions as annotations on each state, roles as an
  enum with annotated levels and actions. More model-like (states become a TypeScript union), but
  a new encoding, a translator both ways and a larger converter change.
- (c) Keep the hand-written files and record them as model inputs (not derived). Cheapest, but
  contradicts option B as B2 writes it.

### Q-B10-2 Where do the service agents of the policy come from?

Context: B5 grows the roles file into a policy file with `roles` and `agents` (an agent's IRI and
its ceiling of actions). Once the file is generated from the model, the agents must come from
somewhere; an agent IRI may contain the identity provider's issuer, which can differ per deployment.

- (a) **Recommended.** The model's `rp_policy` holds the whole document, `agents` included; a
  deployment whose agent IRIs differ builds its `AccessPolicy` in code and passes it to
  `install_service(rules=...)`, which B5 already accepts. Reason: one source, no new library
  feature; the escape hatch exists.
- (b) The model holds the roles; the agents come from the generated settings (P-0009), and B5's
  loader merges both. Cleaner for multi-deployment, but a library change in the access theme.
- (c) The generated file holds the roles; a hand-written agents file sits beside it. Two files,
  one hand-written: against option B.

### Q-B10-3 What happens to a LinkML-first consumer's hand-written files?

Context: today `rp-generate` reads `<root>.roles.yaml` and `*.workflow.yaml` beside the schema for
the reference pages, and the consumer passes their paths to `install_service`. After this EPIC the
model holds them and `rp-generate` writes them into the target's Python folder.

- (a) **Recommended.** For one minor release, files beside a schema without the annotations are
  still read, with a `deprecated` warning naming the annotation to write; a schema with the
  annotations and files beside it fails the run naming both. Reason: no consumer breaks on
  upgrade; the conversion is a copy into the schema.
- (b) Refuse files beside the schema at once (breaks every LinkML-first consumer on upgrade).
- (c) Keep both forms for good (two sources of one fact).
