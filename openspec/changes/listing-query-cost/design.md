> Derives from: EPIC `listing-query-cost` (proposal.md), DEC-1 to DEC-6; issues #963, #252, #971.

## Context

Read on `develop` at `17cbe10a5` by three read-only readers on 2026-12-22; nothing was run. Each
row is re-read on the stage's branch by task 1.1, 2.1, 3.1 or 4.1 before a builder starts. The
rows on rules and `deep` were read on 2026-12-22 by the planner, also without running anything.

| Path | Where the cost is, as read | Anchor |
|---|---|---|
| held listing | `held_plan` resolves every readable member in Python (`Collaboration.members`: the whole collection graph decoded, `policy.may` per member); `_membership_parts` writes the list as `VALUES ?root` or `NOT IN` into `$patterns`, which `MATCHING` embeds 2 times per query, 3 with a cursor | `api/entrypoints/listing_membership.py:21-54`, `persistence/services/listing_query.py:32-36, 72-80`, `collaboration/services/collection_reads.py:93-209` |
| rule and `deep` | a rule is matched by `Session.find` (a guarded catalogue walk of a `ListPlan` built from the rule's equalities); `deep` walks breadth first, reading every collection it enters whole and asking `heads` of all its members to find the sub-collections | `collection_reads.py:111-204`, `collection_rules.py:14-40`, `aggregate_reads.py:270-297`, `session_scope.py:138` |
| referrers page | one unordered read of all rows, then for every referrer: judge, name, sort, build a `Referrer` with `located`; the route slices the page last; `total` and `hidden_count` cover the whole answer | `collaboration/services/referrer_reads.py:45-123`, `api/entrypoints/reach_api.py:103-139` |
| refused cascade | `_still_referenced` runs the full `READ_REFERRERS` once per refusing removed root; `InUse` takes rows from the first root only and the IRIs of all | `persistence/services/commit_refusals.py:100-117`, `persistence/services/referrers.py:39-49` |
| stream | no sort, so the IRI-keyed page (no `MIN`, no `GROUP BY`). `25291d760` stopped projecting `?graph` from the page; the summary finds it again by a registry join that already sits in one group with the page sub-select (`catalogue_queries.py:49-52`). `COUNT`, `BEFORE` and the page each repeat `MATCHING`; which of them carries the cost is not known. 7 pages for 1,226 items, 1 request per page before and after | `persistence/services/catalogue_queries.py:47-53, 139-163`, `persistence/services/keyset_query.py:26-46` |

Facts the design rests on:

- **The listing already hides what the caller may not read.** `MATCHING` keeps a row only when
  `?graph NOT IN ($hidden)`, and `GuardedCatalogue._hiding` requires a readable tenant
  (`require_listing`) for a membership plan. `hidden` is the READ prohibitions, the same set
  `policy.may(member, READ)` judges by (`policy.py:246-254`, `role_permissions.py:181-186`).
- **But the two judge different graphs.** `policy.may(member, READ)` has the scope
  `{tenant, graph_iri(member)}` (`role_permissions.py:100-106`): the member's own graph only.
  `MATCHING` tests whichever registered graph matched, and a root may own two typed graphs
  (INV-5, `25291d760`). `graph_iri(root)` is the root's IRI with the suffix `/graph`
  (`iris/domain/layout.py:55-57`), so a query can name it. D-1 uses that.
- **Layers.** Theme order `api > collaboration > persistence` (`.importlinter:51-62`):
  `persistence` never imports `collaboration`, so the plan carries plain data.
- **`ListPlan` is generated** from `model/technical/persistence/rp_persistence_services.yaml`.
- **A rule is already a listing.** A `MembershipRule` holds equalities only (`rp_collections.yaml:37-57`;
  #489 is the trigger for more). `rule_plan` turns it into a `ListPlan` whose `targets` are the
  member class's family and whose `conditions` are the equalities (`collection_rules.py:32-40`,
  `listing.py:243-249`); `find` walks such a plan (`aggregate_reads.py:286-297`), and
  `Session.matches` renders the same conditions with `condition_patterns`, "the one renderer of
  conditions" (`listing_conditions.py:62-80`). In a guarded session the walk leaves out the
  guard's hidden graphs and refuses a condition on a protected slot (`session_scope.py:138`,
  `scope_guard.py:146-171`); `direct` turns that refusal into `StoredDataInvalid`
  (`collection_reads.py:196-203`).
- **The `deep` walk** (`collection_reads.py:111-190`). Breadth first from the collection, with a
  `visited` set, so a cycle ends and there is no depth limit. With `deep` each collection entered
  must have a served member class (`require_served`). A collection of collections enters its
  members the caller may read that are collections; they stay members (`nested`). A nesting
  collection enters the members of its own class the caller may read; they are structure, never
  listed, and one of another member class raises `StoredDataInvalid` (`sub_collections`). A
  sub-collection the caller may not read is not entered and stays a member. Each collection is read
  as the caller sees it (`get_graph` through `guard.visible`, judged on that collection's roles,
  `guard_slots.py:47-56`), so its hidden `has_part` or rule is empty for this caller. Its members
  are its visible `has_part` and the matches of its visible rule (`direct`).
- **A path does not cross graphs.** Each collection's `has_part` statements sit in its own graph,
  and a property path inside one `GRAPH` clause stays in that graph. SPARQL 1.1 has no other
  recursion, and a query cannot raise the walk's refusals. So the walk of the collections cannot
  be one query; the members of each collection can be joined.

Where the time goes in each path was read, not measured. Tasks 1.1, 2.1, 3.1 and 4.1 profile first.

## Goals / Non-Goals

**Goals.** The four targets of the EPIC's success measure, with every answer unchanged (DEC-3).

**Non-Goals.** The EPIC's no-gos. Added by this PLAN: `Collaboration.referrers` and
`Collaboration.members` keep their signatures and results. Still in Python, by necessity: the
`deep` walk of the collections themselves, never of their members (D-2, OQ-1). On the member list
still: a collection whose `has_part` holds a plain literal (D-3, OQ-5).

## Decisions

### D-1 The plan carries a member source, and the query joins it

DEC-2. `ListPlan` gains `held_join` and `excluded_join`, each a `MemberJoin` whose `join_sources`
are `MemberSource`s, each with two IRIs: `source_collection` and `source_graph` (the named graph
that holds the collection). Stage 4 adds the rule and the structure to these classes (D-2).
Because: `persistence` may not call `collaboration`, and two IRIs do not grow with the
collection. So for a join of one source `_membership_parts` renders, inside `$patterns`, the
following (written with the source's two IRIs in place; task 1.3 renders it as the one-row
`VALUES` table of D-2, with the variables named as D-2 says, which is the same answer):

```sparql
# held_join: a readable member
GRAPH <source_graph> { <source_collection> dct:hasPart ?root }
FILTER (IRI(CONCAT(STR(?root), "/graph")) NOT IN ($hidden))
# excluded_join: only a readable member is left out
FILTER NOT EXISTS {
  GRAPH <source_graph> { <source_collection> dct:hasPart ?root }
  FILTER (IRI(CONCAT(STR(?root), "/graph")) NOT IN ($hidden)) }
```

The second line is the member-list path's `policy.may(member, READ)`, said in the query: a member
counts when its own graph is not hidden, whichever of its graphs the listing matched. Because:
without it a root with two typed graphs and a prohibition on its own graph is listed by the join
and hidden by the member list, and the reverse under `not_held_by` (the attack's first finding).
So `_membership_parts` takes the hidden terms it is rendered with, and the suffix comes from
`layout.GRAPH_SUFFIX`, never typed. The predicate is `vocabulary.HAS_PART`.

`held_iris` and `excluded_iris` stay and render as today. `held_plan` is the only producer of
these slots and sets one form per filter. `GuardedCatalogue._hiding` already applies
`require_listing` to every plan that names no `iris` (`scope_guard.py:149-153`), so the guard
does not change. The cursor fingerprint is an explicit field list (`cursor.py:154-169`): the new
slots do not enter it.

### D-2 Every collection filter is joined: the plain case in stage 1, rules and `deep` in stage 4

DEC-2 in full: the owner's answer to the old OQ-1 (closing round, 2026-12-22).
`ReferenceCollections.member_source(iri, deep)` returns the collection's `MemberJoin`, and
`held_plan` sets `held_join` or `excluded_join`. Built in two steps:

- **Stage 1.** A plain, shallow collection: `deep` is false, the collection as the caller sees it
  has no rule, and it has a `has_part` value the caller sees, which is an IRI (D-3). One source.
  Any other case returns the `MemberList` of `members(iri, deep=deep)`, and `held_plan` sets
  `held_iris` or `excluded_iris` as today, until stage 4. Such a shelf pays one more read than
  today (`head_graph`, then `members`); a `deep` request is known up front and pays none.
- **Stage 4.** Every case but one: a collection whose visible `has_part` holds a literal with no
  language tag keeps the member list (D-3, OQ-5). `held_plan` otherwise never sets `held_iris` or
  `excluded_iris`; that form stays as the oracle of D-4 and for that one case.

**What a source carries (stage 4).** `MemberSource` gains `source_names` (the caller sees the
collection's `has_part`: the sampled statement of D-3 survives `guard.visible`), and
`rule_targets` and `rule_conditions` (the `targets` and `conditions` of `rule_plan` for the rule
the caller sees; absent with no rule). `MemberJoin` gains `join_structure`: the IRIs of the
sub-collections a `deep` walk treats as structure.

**The rule in the query.** For a source with a rule, `_membership_parts` adds a branch that holds
what `find` holds in a guarded session:

```sparql
{ GRAPH <registry> { ?held_rule_graph_n <kind> <aggregate> ; <owned_by> ?root }
  GRAPH ?held_rule_graph_n { ?root a ?held_rule_type_n . VALUES ?held_rule_type_n { <rule_targets> }
                             <condition_patterns("root", rule_conditions)> }
  FILTER (?held_rule_graph_n NOT IN ($hidden)) }
```

The conditions go through `condition_patterns`, the renderer of the listing's own filters and of
`Session.matches`, so the rule cannot match one way here and another in `find`. The registry
pattern and the hidden filter are `MATCHING`'s own (`listing_query.py:32-36`), because `find`'s
walk is a listing of the member class's family with the guard's hidden graphs added
(`scope_guard.py:156`). A rule with no equality renders the type pattern alone: every aggregate of
the family, as the model says (`rp_collections.yaml:40-42`). If #489 adds operators, they reach
`rule_plan` as filters and render the same way.

**Variable names.** Every variable a join adds starts with its join's name, `held_` or
`excluded_`, and ends with the source's number `n` where it has one. Because: the held join's
patterns sit in the outer group, so a variable they bind would be substituted inside the
excluded join's `NOT EXISTS`; with `held_by` and `not_held_by` both ruled, `?rule_graph_0` in
both would list wrongly. `MATCHING` and the sort patterns use `?graph`, `?root`, `?type`,
`?value`, `?m`, `?c` and `?key` only (`listing_query.py:32-50, 83-101`). The rule's conditions
are equalities, which render as `?root <p> <v> .` with no other variable
(`sparql_patterns.py:18-22`); contains and path patterns keep their variables inside their own
`FILTER EXISTS` (`listing_conditions.py:45-80`).

**The rule's checks, in `find`'s order.** Before the plan is built, `member_source` runs, for a
collection with a rule the caller sees and at the point of the walk where `direct` calls `find`,
what `direct` and `find` run before `find` reads (`collection_reads.py:196-203`,
`aggregate_reads.py:286-297`, `scope_guard.py:146-171`): `rule_filters` (a path raises),
`models.named`, `rule_plan` (`served_root`, then the plan), all inside the same `stored_valid`;
then `guard.require_listing()`, which raises `Forbidden`; then the refusal of a protected slot,
`guard.refused_slot` on `rule_targets`, inside `stored_valid`. So a refused rule raises what it
raises today, in the same order.

**Several sources and the structure.** The `has_part` branches of a join are one pattern: a
`VALUES (?held_source ?held_source_graph) { (<c1> <g1>) … }` table of the sources with
`source_names`, joined with `GRAPH ?held_source_graph { ?held_source dct:hasPart ?root }`. By
SPARQL's algebra a join with an inline table is the union of the pattern over its rows, so the
answer is that of one branch per source; the text names each source once, not a `GRAPH` pattern
per source. That pattern and one branch per source with a rule are joined by `UNION`. A held join
reads:

```sparql
{ <has_part table and pattern> } UNION { <rule branch 0> } UNION …
FILTER (IRI(CONCAT(STR(?root), "/graph")) NOT IN ($hidden))
FILTER (?root NOT IN (<join_structure>))      # only when join_structure is not empty
```

An excluded join puts the same three parts, the structure filter included, inside its
`FILTER NOT EXISTS { … }`, so a structure sub-collection is not left out, as `gather` returns
`named - structure` (`collection_reads.py:133`). A held join with no branch keeps no root
(`FILTER (?root != ?root)`, as `_asked_roots` does); an excluded join with no branch leaves
nothing out. A root reached by two branches or two rows is one root: the count is
`COUNT(DISTINCT ?root)` and the pages select `DISTINCT` or group by `?root`
(`listing_query.py:37-50`). With one plain source it is D-1's pattern as a one-row table, which
task 1.3 already renders, so stage 4 does not change it. Where a
rule and `has_part` both apply, a member counts when either holds it, as `listed(named, ruled)`
does (`collection_reads.py:93-109`).

**The `deep` walk.** Python walks the collections, never their members. `member_source(iri,
deep=True)` runs `gather`'s loop (`collection_reads.py:111-133`) with three changes.

1. Each collection is read with `head_graph` (D-3) instead of `get_graph`.
2. Where `descend` would enter something (a collection of collections, or one that `nests`,
   `collection_reads.py:143-150`), it is handed, instead of all the members, the members that
   are of the classes it would enter: a `ListPlan` whose `targets` are the collection classes
   (`collection_reads.py:89-91`) for a collection of collections, or the collection's own class
   for a nesting one, and whose `held_join` is that collection's one source, walked through
   `Session.catalogue.walk` with the IRI projection, as `find` walks
   (`aggregate_reads.py:270-275`). This walk runs in a `trusted` block, as `rule_holders` reads
   (`collection_reads.py:239-241`): it adds no hidden graph and calls no `require_listing`, as
   `heads` calls none today. `nested` and `sub_collections` then judge as today: `policy.may`
   per sub-collection, the member-class refusal, `visited` against cycles. `sub_collections`
   takes these IRIs in place of its `heads` read, since the walk already kept the registered
   aggregates of the own class (`collection_reads.py:162-167`).
3. A collection with a rule runs the rule's checks above where `direct` would call `find`.

Every collection entered gives one source, with its own visible `has_part` and rule;
`join_structure` is the structure set `gather` subtracts. Because: a path does not cross graphs
and a query cannot raise (Context), and the sub-collections are few beside the members. So the
query text names the collections the walk enters and no other member, and the refusals come in
today's order: the walk raises no `Forbidden` that `members` would not raise at the same point.

**Requests per collection entered** (read, not run). Today: `get_graph`, plus `heads` for a
nesting collection, plus the pages of `find` for a rule. After stage 4: `head_graph`, plus for a
collection that enters something one walk, one request while its answer fits one page
(`sparql_catalogue.py:78-90`), and nothing for a rule. So a nesting collection makes 2 requests,
as today; a collection of collections 2 against today's 1; a ruled one 1 against today's 1 plus
`find`'s pages. Task 4.1 counts them on the store.

**Access, in D-1's terms.** Every member, named or ruled, at any depth, counts only when its own
graph is not in `$hidden`: `listed` judges both by `policy.may(member, READ)`. A ruled member
also needs a typed graph that is not hidden and meets the rule, as `find` does under the guard;
so a member of two typed graphs whose own graph is hidden is held by no branch, and one whose rule
is met only in a hidden second graph is held by no rule branch. A hidden `has_part` gives no
`has_part` branch and a hidden rule no rule branch, each judged on its own collection's roles. A
sub-collection the caller may not read is not entered, as today, because `may` still decides it
in Python; it is then a member, and the own-graph filter drops it, as `listed` drops it today.

What stays on the member list: only a collection whose visible `has_part` holds a literal with no
language tag, a value the toolkit's writes do not make (read, not run; OQ-5). What remains in
Python is the walk of the collections, and a `deep` request on a collection of collections names
every readable collection among its members in the query text, so that text grows with their
number (RISK-7, OQ-1).

### D-3 The collection is read without its members

`member_source` needs the rule and the visibility of `has_part`, not the members. A new read
`Session.head_graph(iri, sample=<predicate>)` returns `(graph, graph_iri, version)` like
`get_graph`, through the same `guard.visible`, where the graph holds every statement of the
aggregate's graph except those of `sample`, and at most one statement of `sample`:

```sparql
CONSTRUCT { ?s ?p ?o } WHERE { GRAPH $graph {
  { ?s ?p ?o FILTER (?p != $sample) }
  UNION { SELECT ?s ?p ?o WHERE { ?s ?p ?o FILTER (?p = $sample) }
          ORDER BY DESC(isLiteral(?o)) LIMIT 1 } } }
```

Because: decoding 10,000 `has_part` statements is a cost that grows with the collection. So the
one sampled statement tells, after `guard.visible`, whether the caller sees the slot and whether
it is empty. It raises as `get_graph` does.

**The sample is the worst value, so the refusal is decided over all values.** Today `decoded`
decodes every visible `has_part` (`collection_reads.py:216-221`). For a slot of range `uri` the
reader refuses only a literal with a language tag (`StoredDataInvalid`,
`graph_reader.py:156-160`); an IRI, a plain or typed literal and a blank node all become their
text (`graph_reader.py:161-162`). So "invalid" is a language-tagged literal. The sample takes a
literal first if the store holds one (`ORDER BY DESC(isLiteral(?o))`), so decoding the sampled
graph raises when any value would, whichever one, and the store, not chance, decides. The
outcomes for `member_source`: an IRI sampled means every value is an IRI, and the join reads the
same values `decoded` would; a language-tagged literal raises the same `StoredDataInvalid`; any
other literal means a value the join cannot match by its text, so the collection keeps the
member list (D-2, OQ-5), which decodes every value and so still raises if a tagged one is among
them. The order is SPARQL 1.1's for booleans (false before true); tasks 1.4 and 1.8 check it on
the fake store and on Fuseki. A blank node gives the same answer both ways: its text names no root.
No extra request. `member_source` runs the checks `members` runs
(`require_collections`, `require_aggregate`, `policy.decide(collection, READ)`), in that order.
In stage 4 the `deep` walk reads every collection it enters this way; the rule is read whole, as
it is not the sampled predicate.

### D-4 The old path is the oracle

DEC-3. One property test builds a tenant, lists with the join, lists again with `member_source`
patched to return today's `MemberList`, and asserts the same items, order, total and refusals.
Its cases: a member with a READ prohibition; a member that is not of the listed class; a root
with two typed aggregate graphs, one hidden; a caller under an agent ceiling; an empty
collection; a hidden `has_part` slot; both filters at once; a cursor across a membership change;
a collection replaced; a member deleted, and the collection deleted, before the listing; members
loaded by `import_quads`; one language-tagged `has_part` among 1,000 IRIs (the same
`StoredDataInvalid`); the JSON page, the summary page and the stream. In stage 1 the empty
collection and the hidden `has_part` take the member list on both sides, so they hold by
identity; they carry weight from stage 4, when they are joined. Stage 4 adds: a rule alone; a
rule and `has_part` naming the same member; both filters, a rule on both; a rule met only in a
hidden second graph; a hidden rule slot; a rule on a protected slot (the same refusal); a caller
who may read the collection but not list the tenant, with a sub-collection whose stored rule or
member class is refused (the same error first); a plain literal in `has_part` (the member list on
both sides); `deep` on a nesting collection with a sub-collection the caller may not read, one
with its own rule, one with a hidden `has_part`, and a cycle; `deep` on a collection of
collections; `not_held_by` with `deep` on a listing of the collection class (structure is not
left out). A failing case is OQ-2, never a patched test.

### D-5 The referrers page builds only its own items

`ReferrerReads` gains `referrer_page(iri, *, class_name, slot, offset, limit)` returning the
`ReferrerList` of the page and the total. It reads, judges and names all rows as today, sorts the
`(referrer, class, slot)` triples, counts them, and calls `referrer_item` and `locate` for the
slice only. `Collaboration.referrer_page` delegates; `ReachApi.referrers` calls it and no longer
slices. `Collaboration.referrers` is unchanged. Because: `total` and `hidden_count` are the whole
answer's (`rp-service-api`, "Every page tells the same counts"), so the scan and the judgement
cannot be cut without redefining them. The EPIC's outline said the route "reads and judges only
the referrers of the page"; DEC-3 forbids that, and the outline is corrected (decisions log,
2026-12-22). `policy.may` per referrer and `discussion.judged` stay (`referrer_reads.py:66-67,
76-91`), and their cost over 10,000 referrers is not measured. So task 2.1's profile decides:
task 2.3 is built only when item building (`referrer_item`, `locate`) is the largest share of
the page's time. Otherwise the stage stops at task 2.2 for the page and the shares go to the
owner as OQ-3.

### D-6 The diagnosis reads rows once

`_still_referenced` starts, as today, from the roots `_refusing_among` returns
(`commit_refusals.py:94`; the diagnosis reads in system reach, `session_parts.py:79`, DD-31, so
a root the caller cannot read counts too: D-13), never from all removed roots. It asks one query
for those of them that still have a referrer outside the removed set (`VALUES ?target { … }` over
the pattern of `READ_REFERRERS`, selecting `DISTINCT ?target`), sorts the answer by IRI in
Python (the query has no order), then runs `READ_REFERRERS` for the first. Two reads, whatever
the number of roots. `InUse` is built from the same values as today: all still-referenced
IRIs, the first one's rows. Not: one `ASK` per root, which is 498 requests at 499.

### D-7 The stream: measure the parts, then two reads per page

DEC-4. The registry join is already nested with the page sub-select, so no rewrite of it is
planned. In order:

1. Task 3.1 times the parts of one summary request on Fuseki, each sent alone: the count, the
   `BEFORE` part, the page sub-select, and the whole request. The shares go to
   `evidence/figures.md`.
2. The lead stops and brings the four medians to the owner, who chooses step 3 or step 4
   (closing round, 2026-12-22). The lead's recommendation is step 3 only when the summary join
   (the whole request less its three parts) is the largest share.
3. Task 3.2, when the owner chooses it: two reads per page, as the body projection does: the page's roots, then their summary
   statements by `VALUES ?root`. 7 more requests per stream. A root deleted or hidden between
   the two reads is left out of the page and `next_after` is kept, as `_bodies` and `_graphs` do
   (`rp-catalogue` RISK-12); `_summaries` never indexes a root the second read did not return.
4. Task 3.3, the re-baseline of DEC-4: when the owner chooses it, or step 3 leaves the median of three
   runs over 1,045 ms.

`25291d760` is never reverted; the IRI-keyed page keeps selecting roots only. If the largest
share is the count, the `BEFORE` part or the page, the cost is the correct answer's (DEC-4) and
step 3 applies; a cheaper form of those parts is not planned here. The living spec's target
(`rp-catalogue`, "The reads meet their targets": 1 s, or the measured median times 1.2) already
allows the budget of 1,045 ms and a re-baseline, so no delta is needed.

## Algorithm / approach

Every operation here is a read; a retry or a replay repeats it with no effect.

**Held listing, joined case.** `GET /books?held_by=<shelf>`: `held_plan` → `authorise_related`
(as today) → `collaboration.member_source(shelf, deep=False)` → `head_graph(shelf,
sample=HAS_PART)` → decoded collection with no rule and one `has_part` → a `MemberJoin` of one
`MemberSource(shelf, graph)` → `plan.held_join`. The query's `$patterns` hold a one-row
`VALUES` table of two IRIs, one `GRAPH` pattern and the own-graph filter. A book whose own graph is hidden is dropped by that
filter, as `policy.may` drops it today; a hidden second graph is dropped by
`?graph NOT IN ($hidden)`.

**Held listing, ruled shelf (stage 4).** `GET /books?held_by=<shelf>` on a shelf that names book
d and whose rule is `genre` equal to `poetry`: one source with `source_names` and the rule's
targets and one condition. `$patterns` hold `{ <has_part table and pattern> } UNION
{ <rule branch, variables ?held_rule_graph_0 and ?held_rule_type_0> }`, then the own-graph
filter. Books a and b of genre `poetry` and d are
held; a prohibited b is dropped by the own-graph filter, as `listed` drops it today.

**Held listing, `deep` (stage 4).** `GET /books?held_by=<A>&deep=true`, A a nesting shelf
naming book a and shelf B, B naming book b and shelf C, C naming B (a cycle). The walk reads A
with `head_graph`, asks A's members that are collections (B), enters B, asks B's (C), enters C,
asks C's (B, visited). Three sources A, B, C; structure B and C. The text names A, B and C and no
book; a and b are held. With `not_held_by=<A>&deep=true` on a listing of shelves, the structure
filter sits inside the `NOT EXISTS`, so B and C stay listed, as today. Before stage 4 this
request takes the member list.

**Referrers.** `GET /authors/a/referrers?limit=50&offset=100` on 10,000 referrers: 1 read,
10,000 judged and named, 10,000 triples sorted, 50 `Referrer` models built. `total` 10,000.

**Refused cascade.** A shelf of 499 authors, each referenced: 1 query naming the 499
still-referenced roots, 1 `READ_REFERRERS` for the first. `InUse.iris` has 499, `referrers` the
first author's.

### Anti-patterns

| Don't | Do instead | Why |
|---|---|---|
| cap the members or refuse a large collection | join in the query (D-1) | no-go; DEC-2 |
| call collaboration code from `listing_query.py` | carry `MemberJoin` in the plan | the theme order |
| render a rule's equalities by hand | `condition_patterns` on `rule_plan`'s conditions (D-2) | the rule must match as `find` matches |
| keep the member list as a fallback for `deep` or a rule | the walk of the collections (D-2) | DEC-2 in full; the list is the oracle, and the path of OQ-5's case only |
| name a join's variable without its join's prefix | `?held_…` and `?excluded_…` (D-2) | the outer group's bindings reach into `NOT EXISTS` |
| cut the referrers read with `LIMIT` | keep the scan, build the page's items only (D-5) | `total` and `hidden_count` |
| edit `rp_persistence_services.py` by hand | change the YAML, `make generate` | principle 2 |
| change a test's expected answer to pass | return the case to the planner (OQ-2) | DEC-3 |
| raise a budget, shrink a fixture, add a cache | the steps of D-7; OQ-3 | the EPIC's success measure |
| revert `25291d760` | D-7 | DEC-4 |

## Invariants

Write paths, shared by every row: **create** a member, referrer or prohibition; **update** a
collection's `has_part`, a rule, a grant or a prohibition; **replace** a collection or an
aggregate; **delete** a member, a referrer or a collection; **bulk or import** `import_quads` and
the tenant restore; **internal** none.

Each property below is one stateful test whose steps are the five paths; a step is named after
its path, so a failure names the path. After every step the property asserts the invariant.
Steps marked (stage 4) are added by task 4.7 and run on ruled and nesting shelves.

| Id | Invariant | Example (holds; breaks) | Write paths that can break it | Test |
|---|---|---|---|---|
| INV-1 | A filtered listing returns the same items, order and total with the join as with the member list, for every IRI the policy mints | holds: `held_by` a shelf of 3 lists the 3; breaks: a root with two graphs, its own hidden, is listed by a join that lacks the own-graph filter | create; update; replace; delete; bulk or import; internal: none | tester, `tests/unit/api/test_listing_membership_equivalence.py`, steps of `test_join_equals_member_list`: create: `add_member` (a new root put on the shelf), `add_sub_shelf` (stage 4: a new sub-shelf created and named by a nesting shelf); update: `change_has_part` (the shelf's members rewritten), `change_rule` (stage 4: the shelf's rule rewritten), `edit_member_slot` (stage 4: a member's slot edited so it starts or stops meeting the rule), `unnest_sub_shelf` (stage 4: a sub-shelf taken off `has_part`), `change_sub_shelf_nests` and `change_sub_shelf_member_class` (stage 4: `nests` or `member_class` changed on a sub-shelf); replace: `replace_shelf`; delete: `delete_member`, `delete_shelf`, `delete_sub_shelf` (stage 4); bulk or import: `import_members` (`import_quads`), `restore_tenant` (the tenant restored from its dump), `import_ruled_members` (stage 4: roots that meet the rule) |
| INV-2 | A caller never sees or counts a member or referrer it may not read | holds: a prohibited book is absent under both filters and counted in `hidden_count` of the referrers; breaks: the join lists a book through a hidden `has_part` slot | create; update; replace; delete; bulk or import; internal: none | tester, the same file, steps of `test_join_hides_what_the_member_list_hides`: create: `prohibit_member` (a READ prohibition on a member's own graph), `prohibit_sub_shelf` (stage 4: a READ prohibition on a sub-shelf's graph); update: `hide_has_part` (a rule hiding the slot), `hide_membership_rule` (stage 4: a slot rule hiding a shelf's rule), `lift_prohibition`; replace: `replace_member` (a prohibited member replaced), `replace_ruled_member` (stage 4: a ruled member replaced with a second typed graph, its own hidden); delete: `delete_prohibited_member`; bulk or import: `import_prohibited_member`. Referrers: the property of INV-3, whose steps each include a referrer the caller may not read |
| INV-3 | Every referrers page is the slice of the full answer, with the whole answer's `total` and `hidden_count` | holds: `offset=2&limit=2` gives items 3 and 4 of `Collaboration.referrers`; breaks: a page built before a referrer is judged shifts by one | create; update; replace; delete; bulk or import; internal: none | tester, `tests/unit/api/test_referrers_route.py`, steps of `test_every_page_is_a_slice_of_the_full_answer`: create: `add_referrer`; update: `repoint_referrer` (its reference moved to another target); replace: `replace_referrer`; delete: `delete_referrer`; bulk or import: `import_referrers` (`import_quads`); every step also adds or keeps one referrer the caller may not read |
| INV-4 | A refused removal carries the same `InUse` as before: every still-referenced IRI, the first one's rows and counts | holds: two refused roots, rows of the first; breaks: a referrer removed in the same transaction is counted | create; update; replace; delete; bulk or import; internal: none | builder: `tests/unit/persistence/test_session_referenced_removal.py` (existing cases at :145, :158, :379 stay; new, each asserting `InUse`: create: `test_in_use_counts_a_referrer_created_in_the_transaction`; update: `test_in_use_drops_a_referrer_repointed_elsewhere`; replace: `test_in_use_follows_a_replaced_referrer`; delete: `test_in_use_drops_a_referrer_deleted_in_the_transaction`; bulk or import: `test_in_use_counts_an_imported_referrer`) |
| INV-5 | A keyset walk reaches every root once, a root with two typed graphs included (`25291d760`) | holds: 1,226 lines for 1,226 books; breaks: the walk ends early at a two-graph root | create; update: none; replace: none; delete; bulk or import; internal: none | `tests/unit/persistence/test_catalogue.py`: create: the existing two-graph walk at :282-305 (a second typed graph created for a root) stays green; delete: new `test_a_walk_skips_a_root_deleted_between_its_reads` (task 3.2); bulk or import: new `test_a_walk_reaches_imported_roots_once` (roots loaded by `import_quads`, task 3.2). On Fuseki, `tests/integration/store/test_catalogue.py`: new `test_a_two_graph_root_is_reached_once` (task 3.2b) |

When task 3.2 is not taken the walk's code does not change: INV-5 then rests on the existing
tests and on task 3.2b, and its two new unit tests are not written.

## Error matrix

| Failure mode | How it is detected | Expected handling |
|---|---|---|
| A root is deleted or hidden between the two reads of a summary page (D-7 step 2) | the second read returns no statement for it | left out of the page, `next_after` kept; no `KeyError` |
| A removed root the caller cannot read still has a referrer | the diagnosis reads in system reach | counted, as today (D-6, D-13) |
| The item building is not the largest share of the referrers page | task 2.1's profile | task 2.3 is not built; OQ-3 |
| The fake store or Fuseki refuses a `GRAPH` inside `GRAPH ?graph` | task 1.3's unit test, task 1.8's Fuseki test | the pattern moves to a second placeholder beside `$patterns` in `MATCHING`; back to the planner if `COUNT`, `BEFORE` or the summary differ |
| An equivalence case fails (D-4) | the property of INV-1 and INV-2 | the builder stops; the case goes to the owner as OQ-2. No fallback to a cap |
| A collection, a rule, a sub-collection or a ruled member changes or is deleted between `member_source` and the query | the query reads the later state; a deleted collection matches nothing | the page answers the state the query reads; the member list would answer the earlier one. Both are states that existed; no error, no retry |
| A rule names a path or a protected slot, or its member class is not served (stage 4) | `member_source`'s checks of D-2 | `StoredDataInvalid`, as `direct` raises it today (`collection_reads.py:196-203`) |
| A walked sub-collection has another member class, or a walked collection's member class is not served (stage 4) | `sub_collections`, `require_served`, unchanged | `StoredDataInvalid`, as today |
| The caller may read the collection but not list the tenant (stage 4) | `require_listing` where `direct` would call `find`; the level walk is trusted and calls none (D-2) | the same error as today at the same point: `Forbidden` at the first ruled collection, or the `StoredDataInvalid` of a refused sub-collection met before it; with no rule, the listing's own `Forbidden` (`scope_guard.py:152-153`) |
| A `has_part` value is a language-tagged literal, among any number of IRIs | the sample of D-3 takes a literal first | `StoredDataInvalid`, as `decoded` raises it today |
| A `has_part` value is a literal with no language tag | the sample of D-3 | that collection keeps the member list (OQ-5) |
| The fake store or Fuseki refuses `UNION`, a nested `GRAPH ?var` or `VALUES` inside the membership pattern (stage 4) | tasks 4.3 to 4.3c, task 4.8's Fuseki test | back to the planner; no fallback to the member list in production |
| `head_graph` on an aggregate with no graph | `NotFound`, as `get_graph` | the route's existing 404; unchanged |
| The held page is over 300 ms after stage 1 | task 1.9, three runs | the profile shares go to the owner (OQ-3 form); no budget is raised |
| A ruled or `deep` page is over 300 ms after stage 4 | task 4.9, three runs | the profile shares go to the owner (OQ-3 form); no budget is raised |
| The referrers page is over 300 ms after task 2.3 | task 2.5 | OQ-3 |
| The cascade's before and after ranges overlap | task 2.5 | the fix is not accepted; the shares of task 2.1 go to the planner |
| The stream is over budget after task 3.2, or 3.2 is not taken | the lead's profile run | task 3.3, the recorded re-baseline (DEC-4) |
| The machine is loaded during a run | load average recorded beside each figure | compare before and after in one session; profile runs one at a time, never beside another stage's Fuseki lane; acceptance figures on an idle machine (DEC-6, `performance-assessment` DEC-12) |
| The setup of a 100,000 run times out | the fixture's `StoreUnavailable` | reported as not measured; not a criterion (DEC-5) |

## Risks / Trade-offs

- **RISK-1** (the EPIC): a loaded machine. Mitigation: three runs, non-overlapping ranges, DEC-6.
- **RISK-2** Two forms of one filter in `ListPlan`. Accepted: the member-list form is the oracle
  (D-4), and the path of D-2's kept cases until stage 4. Mitigation: `held_plan` is the only
  producer; task 1.6 tests that it sets one form per filter, task 4.6 that it sets the join only.
- **RISK-3** The engine may evaluate the join of D-1 in an order that does not help, or the
  `CONCAT` filter may cost more than it saves. Mitigation: stage 1 measures before and after.
- **RISK-4** The cost of the referrers page may sit in the scan and the judgement, where D-5
  gains nothing and the exits left are the owner's (OQ-3). Mitigation: task 2.1 profiles first
  and task 2.3 is built only on its result.
- **RISK-5** The stream may end with a re-baseline and no gain. Accepted: the owner chooses the
  stream's fix or the re-baseline from task 3.1's timing (D-7, DEC-4); the figures and the reason
  are logged.
- **RISK-6** The cascade's budget is set from its own after figure (the EPIC's success measure),
  so any gain passes. Accepted: no budget existed before; the before and after ranges are logged.
- **RISK-7** A `deep` request still walks the collections in Python, with the requests D-2 counts
  per collection entered, and names each in the query: one row of the `has_part` table, one rule
  branch per ruled collection, and the structure list, each three times per query (`COUNT`, the
  page, and `BEFORE` with a cursor). On a collection of collections that grows with its members,
  and no cap may bound it. Mitigation: task 4.8 measures a `deep` page on a collection of 1,000
  sub-shelves of 10 books each, reported with its request count and query length. It is not a
  criterion: the EPIC's success measure names no such size and no budget may be invented (DEC-5);
  its figure goes to the owner with OQ-1.
- **RISK-8** The `UNION` of branches and the rule's registry join may cost the engine more than
  the member list it replaces. Mitigation: stage 4 measures before and after, and the ruled and
  `deep` pages take the page budget (task 4.8).

## Open Questions

- **OQ-1 (answered by the owner, 2026-12-22: (a)).** The owner asked that the `deep` walk move into the query.
  It cannot move whole. Each collection keeps its `has_part` in its own named graph; a SPARQL 1.1
  property path stays inside one graph, and SPARQL has no other recursion. A query also cannot
  raise the walk's refusals (a sub-collection of another member class, a member class no longer
  served) or judge per level what the caller may read. So D-2 has Python walk the collections
  only, and the query joins the members of each; the query text then names each collection
  entered, and on a collection of collections that text grows with the number of its readable
  collections (RISK-7). Options: (a) accept that; (b) read the store's union of graphs with one
  property path, which depends on a store setting outside this toolkit and still neither judges
  each level's access nor raises; (c) bound the depth or the number of sub-collections, which
  the EPIC forbids (no cap). Recommended: (a), with task 4.8's figure at 1,000 sub-shelves in
  front of the owner.
- **OQ-2 (only if D-4 fails).** A case where the join and the member list differ. The known one
  (a root with two graphs, a prohibition on its own graph) is answered by D-1's own-graph filter
  and is a case of the property; any other goes to the owner, and stage 1 waits for the answer.
- **OQ-3 (only if a 300 ms target is missed after its fix).** The owner chooses between a budget
  set from the measured figure and a deeper change; redefining `total` is a breaking change.
- **OQ-4 (answered by the owner, 2026-12-22: (a)).** `ListPlan` is not in the served OpenAPI document (the golden
  `tests/fixtures/library/golden/openapi/openapi.json` holds no `ListPlan`), but it is in the
  served TypeScript types: `rp_service.ts` declares `ListPlan` with `held_iris` (golden
  `tests/fixtures/library/golden/served_typescript/rp_service.ts:275-315`). Tasks 1.2 and 4.2 add
  `MemberJoin`, `MemberSource` and optional `ListPlan` fields there. No route takes or returns a
  `ListPlan`. Options: (a) accept the added optional types, as `held_iris` was accepted;
  (b) keep the join out of `ListPlan` in a hand-written class, against principle 2; (c) take
  `ListPlan` out of the served types first, a change of its own. Recommended: (a).
- **OQ-5 (answered by the owner, 2026-12-22: (a)).** A collection whose visible `has_part` holds a literal with no
  language tag (only an import or a migration writes one; read, not run) is read today as the IRI
  its text spells, and the join cannot match a literal to a root. Options: (a) such a collection
  keeps the member list, the answer unchanged (D-2); (b) the `has_part` pattern also matches
  `IRI(STR(?v))`, for every join, to serve a data fault; (c) refuse it, a new refusal and a
  no-go. Recommended: (a).
