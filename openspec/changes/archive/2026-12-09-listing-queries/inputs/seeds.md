## #771 Filter an aggregate listing by the collections that hold it (in, not in)

## Summary
An aggregate listing cannot leave out, or keep only, the aggregates a given collection holds
(named or by rule, with or without its sub-collections). A consumer that pages a listing cannot
offer "everything not in collection X" without reading every aggregate and every member.

## Context
- Consumer: mapping-workbench-v2, change `v2-03-resources-one-view`, task 3.1; the resources view's
  filter "Not in <collection>".
- The view lists one page of a kind's files (`GET …/{kind}?limit=25&offset=…&sort=file_name`) and,
  for a selected collection, one page of its members (`GET …/{id}/members`). Since 0.24 it reads the
  holders of each listed file (`GET …/{id}/collections`, #567). "Not in X" is the one filter left: it
  needs the files of the kind minus the members of X (deep), which no single paged read answers.
- Library: v0.27.0.

## What is missing
A listing filter on holding collections. Today a consumer must read the whole listing and the whole
membership of X to cut one page, which grows with the number of aggregates; MWB2 drops the filter
instead.

## Proposed capability
Two listing filters, combinable with the existing ones, paging, sort, `total` and cursors:
- `held_by=<collection id or IRI>`: only the aggregates the collection holds (named or by rule);
- `not_held_by=<collection id or IRI>`: only the aggregates it does not hold;
- `deep=true` beside either: the collection's sub-collections count as holding too.

```http
GET /projects/{t}/test-data-files?not_held_by=<cid>&deep=true&limit=25&offset=0&sort=file_name
```

A collection the caller may not read, or one that does not exist, answers 404 for the filter; a
`deep` without `held_by`/`not_held_by` answers 400.

## Why it belongs in the library
Membership (named and by rule) is the toolkit's: the consumer must not evaluate rules (MWB2's rule,
and the toolkit's own `collections_of`). Any consumer that pages a listing and has collections needs
"in"/"not in" to stay bounded.

## Acceptance
- Given a collection X naming `a` and holding `b` by rule, and aggregates `a`, `b`, `c` of the
  class, When a client lists the class with `not_held_by=X`, Then the page holds `c` only and
  `total` is 1.
- Given X names sub-collection Y holding `c`, When it lists with `not_held_by=X&deep=true`, Then the
  page is empty; without `deep`, it holds `c`.
- Given `held_by=X`, Then the page holds `a` and `b`, sorted as asked (which the members route
  cannot do today: it takes no sort or filter).

## Impact on the consumer
MWB2 ships the resources view without "Not in <collection>" (D-10); the filter returns when a
release carrying this is pinned. `held_by` would also give the view search and sort inside a
collection (MWB2 task 3.5).

## #879 A listing filter takes several values of one slot, ORed

## What is missing

A listing accepts several values only for `id` ("A listing takes any of several IRIs",
`rp-service-api`). `workflow_status`, and every other slot filter, take one value.

A consumer needs the aggregates in any of several states, or with any of several values of one
slot, as **one** paged and counted listing. Two examples:
- a tab that holds two or three workflow states;
- a Status filter with several ticks.

## Wanted

A repeated slot filter, for example `workflow_status=a&workflow_status=b`:
- the values are ORed;
- it combines with the other filters as filters already combine;
- it has the same bound as `id`: 50 distinct values, else `400 bad-query`.

## Acceptance

Books in `draft` and `review`, listed with both values, answer one page, and its total is the sum
of the two.

## Consumer impact

MWB2's CM list tabs and Status filter show one state at a time until this ships (MWB2 change
`v2-06-cm-review-states`, found on v0.34.0). There is no workaround in MWB2.


## #881 Return and sort an aggregate's creation time in listings

## Problem

Every commit stamps `dcterms:created` and `dcterms:modified` on the aggregate's graph (`persistence/services/stored_triples.py`, `_tracking_triples`), but these are bookkeeping: documents leave them out (`api/services/documents.py`) and a listing can neither return nor sort by them (`sort` takes one root slot). A consumer cannot show "created at" in a list or order a list by it without keeping a second clock of its own.

## Wanted

For any `Tracked` class: each listed item carries its `created` (and `modified`), and `sort` accepts `created`, `-created`, `modified`, `-modified`.

## Acceptance

Three aggregates created one after another list in creation order with `sort=created` and in reverse with `sort=-created`, each item carrying its `created`.


## #880 Let a listing search match any of several string slots

## Problem

A listing's filters are one query parameter per slot, all joined with AND (`persistence/services/listing.py`, `_root_patterns`); there is no OR and no `in`. One search box over two string slots of a class (for example a name and a file name) cannot be served by one paged listing: two listings merged by the caller break `total` and paging.

## Wanted

A listing filter that matches a text in any of several named string slots of the listed root (for example `q=<text>&q_in=identifier,file_name`), case-insensitive substring like `~`, combined with the other filters by AND, counted in `total` and paged like any filter.

## Acceptance

With A named `x` in file `f1` and B named `f-y` in file `f2`, a search for `f` over both slots lists A and B with `total` 2; over the name slot only, it lists B.


## #489 Collection membership rules: operators beyond equality (prefix, pattern, in)

## What happens
A reference collection's membership rule (#79) supports equalities only (`rule_equalities`, `reference_collections.py`): "slot equals value". A rule cannot match by prefix, pattern or set (e.g. a name that matches `can_*`).

## Reproduction
1. A `ReferenceCollection` class `C` whose members carry a `name` slot.
2. Store a rule for `c1` meaning "every member whose name starts with `can_`".

Expected: a rule operator beyond equality (at least prefix or pattern, ideally `in` a set), turned into the matching listing filter.
Actual: only equality can be stated.

## Why it matters
Consumer: Mapping Workbench 2, change `v2-03-collection-management`, stage 4 (rule-based collections, waits for #419); use case UC-215's pattern example `can_*`. The developer accepts equality-only for now and asks to extend later; this issue records the need, low priority.

## Suggested fix
Add rule operators (prefix, regex or glob, `in`) mirrored by listing filters, so a rule and a filter mean the same thing. Tests per operator on the reproduction above.


## #497 Type the items of a members page in the OpenAPI document

Follow-up named by the EPIC of `collection-members-route` (#419, PR #490): rabbit-hole "Typing the
items in the OpenAPI document", RISK-5, accepted with Q-5 on 2026-11-28.

`GET …/{rp_path}/{id}/members` declares one item schema for every collection class: an object
with `id`. A client of the generated TypeScript gets `{ id: string } & Record<…>` items and narrows
them itself.

Proposal (Q-5 option B): where the collection class fixes its member class (`equals_string`), the
page's items reference that class's schema; otherwise, or for a deep read of a collection of
collections (which mixes classes), keep the object with `id`, or a `oneOf` of the served classes
the walk can reach.

When: when a consumer needs typed members in its client.


