# Acceptance demo: comment-activity-graph

2026-12-30, commit `c41fccb2e`, Python 3.14, one shared machine of 20 cores. Load over one minute: 39.7
at step 1 on Fuseki, 4.5 at step 3 on Fuseki, about 6 at the later runs.

**Result.** Every step passes on Fuseki. On Oxigraph the event stream, the history, the migration and
the restore pass. Gated SPARQL there gives no row to a caller with nothing hidden, not even for books:
a known fault (second-store D-22). To a caller with one book hidden it answers, and no answer holds a
comment. Activities on books found through gated SPARQL are not shown on Oxigraph.

## What was run

The toy library over HTTP, with comments, on a Fuseki container started for the run or an embedded
Oxigraph. Tokens, identity and file store are those of the testkit.

1. **The current version.** Create a tenant and two books; comment, reply, post another comment and
   remove it (in code, as no HTTP route removes one comment); move a book with a comment. Read the
   event stream and the history, then ask gated SPARQL as Ada, a librarian, and Rita, a reader.
2. **The earlier version**, `589e1bde6`: the same changes. Stream and history recorded, tenant dumped
   at toolkit version 3. Gated SPARQL off.
3. **The upgrade.** That dump restored into the current version and compared with the recording; gated
   SPARQL asked as in step 1.
4. **The way back by restore.** The same dump restored into an empty store by the earlier version and
   compared with the recording. Gated SPARQL off.

Steps 1, 3 and 4 ran on both stores, step 2 on Fuseki.

## What was seen

**Step 1, event stream, live.** It gives the activities on books and on comments:

```
Add (three)              the tenant, book-a, book-b
PostComment, PostReply   comment, reply
PostComment              removed
Transition               book-b, move-comment
```

The removal is not sent, and a replay leaves out the removed comment's post, as a follower is not sent
the activities of a comment no longer stored. Both versions do so. The stored history has both.

**Step 1, gated SPARQL on Fuseki,** the same for Ada and Rita:

```
activities on books        all found: Add, Add, Transition
activities on a comment    none, in 10 rows
a comment's IRI            in no answer: 178 queries, 55 different terms
GRAPH naming the comment activity graph    no row
FROM naming it             refused: the service names the dataset
```

The 178 queries ask for every served predicate, with and without `GRAPH ?g`. The store held 65
statements in the comment activity graph and 62 in the provenance graph.

**Step 3.** A restore publishes nothing again, so stored activities were compared, not the stream. The
readers were the HTTP history, `Collaboration.history` and `Outbox.history`; the new tenant's id was
replaced first. On both stores every history equals the recorded one, and so do all 7 activities the
earlier stream sent. Gated SPARQL on Fuseki answers as in step 1, with 57 different terms.

**Step 4.** Every history and all 7 activities equal the recorded ones, on both stores.

**Oxigraph, steps 1 and 3, nothing hidden: "activities on books are found" fails,** for Ada and Rita.
No query gives a row, so finding no comment proves nothing. With nothing hidden, the query that lists
the graphs a caller may read contains `?graph NOT IN ()`: true by SPARQL 1.1, false in `pyoxigraph`
0.5.13. The service then offers no graph. Second-store D-22 (decisions log on the branch of pull
request 1211) holds that change until a `pyoxigraph` release corrects it. No way round it was built.

**Oxigraph, steps 1 and 3, Rita with one book hidden** by a prohibition of read on `book-a`. The new
and the migrated tenant gave the same:

```
hidden list the service used    one entry, book-a
graphs offered                  book-b alone
books                           book-b found, book-a in no answer
a comment's IRI                 in no answer: 178 queries, 30 with rows, 20 different terms
GRAPH naming the comment activity graph    no row
activities on book-b            FAIL: 0 of 2 found
```

The last line is the documented rule, not the fault: the provenance graph is offered only when nothing
is hidden from the caller (`howto/gated-sparql.adoc`, section 3). So no activity at all was offered.

## Reading

| Point | Fuseki | Oxigraph |
|---|---|---|
| Gated SPARQL finds the activities on books, new and migrated tenant | shown | not shown |
| No answer holds a comment or a comment activity, new and migrated tenant | shown | shown for a caller with one book hidden; with the provenance graph offered, only in the store, by `test_a_dataset_without_the_comment_activity_graph_holds_no_statement_of_it` |
| Stream and history as in the earlier version; upgrade and way back by restore | shown | shown |

## What was not shown

- A migration at start-up of a stored tenant: the demo migrates by restore. `test_migration_requests.py`
  covers the steps on both stores.
- The earlier version started on a store that the two way-back updates brought to version 3. A container
  test compares the stored statements only.
- A comment that joined another commit, the subscription and the message bus: covered by unit and
  feature tests. What an agent finds about comments: a feature test shows only that it is admitted.
- Behaviour under load or with many records.

Four faults of the demo script, none of the library, were corrected between runs: a wrong field name;
`Collaboration.history` asked for a removed comment; no role for Rita after the restore; and the stream
compared with histories that show only one entity's parts (5 of 7, and 7 of 7 with whole activities).
Step 4 and the Oxigraph runs were added after the planned ones.
