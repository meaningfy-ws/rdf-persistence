# Seed of write-rule-hidden-matches (secondary; never deleted or groomed)

Copied verbatim on 2026-12-01 from the lead's copy at `temp/issues/652.md` (body; the issue had no
comments then).

---

# #652 A write rule cannot tell that AggregateReader.find hid matches
Source: github.com/meaningfy-ws/rdf-persistence/issues/652, opened 2026-12-01


**Context.** A consumer's write rule refuses a write when other aggregates refer to the root in a
given state. MWB2's case: an `OntologyFragment` may not be replaced while a `ConceptualMapping` that
is not editable points to it. The rule calls
`reader.find(ConceptualMapping, has_target_ontology_fragment=new.id)`, then
`reader.aggregate(iri)` for each.

**Problem.** `AggregateReader.find` (v0.22.0,
`rdf_persistence/collaboration/services/aggregate_validators.py`) drops the aggregates the writer
may not read and says nothing about them. `Collaboration.referrers` gives `hidden_count` for the
same situation. A rule that must refuse when *any* match exists cannot fail closed: if the writer
may not read a matching aggregate, the rule allows the write.

**Reproduction (sketch).** A tenant where a principal has `modify` on class A and no `read` on
some B aggregates. A rule on A that refuses when `find(B, ref=new.id)` is not empty. A B the
principal may not read points to the A. The principal replaces the A: the write is accepted.

**Asked.** One of, the maintainers to choose:
- `find` (or a sibling, `count`) also reports how many matches it hid, as `referrers` does; or
- a documented way for a rule to ask whether any aggregate matches, regardless of the writer's
  read access, without returning what it may not read.

**Not done by the consumer.** No own SPARQL query, no wider principal, no copy of the access check
(no workaround).

Found by MWB2 (`v2-06-coverage-and-checks`, TF-1). Not blocking MWB2 today.

---

## The lead's brief for this change (2026-12-01, abridged)

- Security-relevant gap (a write is accepted that a rule meant to refuse). Expected appetite: SMALL.
- Reconcile with `openspec/changes/catalogue-port` (draft PR #654): its DEC-8 and no-go "No
  `hidden_count` on the new reads" reject a hidden count because text probing would reveal
  protected values. Analyse whether the same leak applies to a write rule's `find` by slot value
  and how to prevent probing; propose options with a recommendation; say whether this lands before
  or after catalogue-port and whether files collide.
- Check `rp-access`, `architecture/access-control.adoc` ("counts without names"), and how MWB2
  writes the rule today, as evidence only.
