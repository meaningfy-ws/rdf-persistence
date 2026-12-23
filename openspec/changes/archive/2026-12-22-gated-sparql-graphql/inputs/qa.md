<!-- SECONDARY INPUT: preserved, never groomed. -->

# Q&A record of gated-sparql-graphql (secondary; never deleted or groomed)

The planner ran as a subagent on 2026-12-05 and could not ask the developer. The questions went to
the developer in one round through the lead (R-0014: context, options, one recommendation with its
reason). Evidence: [recheck.md](recheck.md); the backlog row: [seed.md](seed.md).

**The developer's answers (2026-12-05, through the coordinator):** option (a) for every question,
Q-B9-1 to Q-B9-8. These are the developer's answers, not the planner's assumptions; each DEC cites
its question as `(Q-B9-n (a))`. The todos the (a) options leave stay in `tasks.md` *Open issues*,
archiving `graphql-read-api` as superseded included, which the lead does at merge.

## Round 1 (shaping, 2026-12-05): answered by the developer, (a) each

**Q-B9-1 What happens to `graphql-read-api`?** It is a proposal with a seed and one delta, no
PLAN, deferred by you on 2026-11-06 ("only remember preference"). B9 is its surface on B5's point.
(a) **B9 absorbs it** (recommended): its intent and seven scenarios move into `rp-graphql-surface`,
its open questions are answered in B9's DEC-1, and the folder is archived as superseded. One PLAN,
one contract. (b) Keep it as its own change, reshaped onto B5's point; B9 does SPARQL only. Two
PLANs to keep consistent for one surface.

**Q-B9-2 How is SPARQL gated?** No standard says (F-P4-013). The toolkit stores one database per
tenant and one named graph per aggregate, so access is a set of graphs.
(a) **The Protocol's own dataset** (recommended): the caller's text goes unchanged to Fuseki with
`default-graph-uri` and `named-graph-uri` naming the permitted graphs; the store's engine does the
rest. Simplest, nothing of ours to keep correct per operator; cost grows with the number of
aggregates (RISK-3). (b) Rewrite the query's algebra to filter every pattern's graph: scales to any
tenant, but the rewrite is ours to keep correct and rdflib's algebra-to-text is not faithful.
(c) A per-caller view in Fuseki (`jena-fuseki-access`): static per-user graph lists in the store's
configuration, not B5's policy.

**Q-B9-3 What does the dataset hold?**
(a) **Every readable aggregate graph, and the provenance graph only when nothing is hidden from the
caller** (recommended): S6's audit works for whole-tenant readers, and an activity on a hidden
aggregate never shows. Never the registry, the meta graph or loaded graphs (a todo). (b) Aggregate
graphs only: no audit over SPARQL. (c) Also loaded graphs.

**Q-B9-4 Which queries run?** A raw `?s ?p ?o` reads internal values REST never shows, such as a
stored file's key.
(a) **A checked subset** (recommended): `SELECT`, `ASK`, `CONSTRUCT`; refused: updates,
`DESCRIBE`, `FROM`/`FROM NAMED`, `SERVICE`, a variable or negated property set as predicate, an
internal or relay predicate, store-extension IRIs. No surface shows more than REST. (b) Everything
the store accepts but updates and `SERVICE`, internal values visible and documented.

**Q-B9-5 Who may use SPARQL?**
(a) **Off by default; switched on, any caller who may read the whole tenant** (recommended), an
agent within its ceiling; refused while per-property access restricts the caller. The policy alone
decides. (b) As (a) plus a global role setting, closed by default, like `tenant_restorer_roles`.
(c) On by default.

**Q-B9-6 The cost limits' defaults** (settings, P-0009; the figures are the planner's, not
measured). (a) **`timeout_seconds` 10, `max_result_bytes` 10 MiB, `max_query_bytes` 16 KiB,
`max_graphs` 5000 (task 1.1 may lower it to what Fuseki carries), `max_concurrent` 4 per process;
GraphQL `max_depth` 4, `max_aggregates` 200** (recommended). (b) Your figures.

**Q-B9-7 Which GraphQL library?**
(a) **graphql-core** (recommended): the reference implementation, already in `uv.lock` through a
test dependency; the schema is built in code from the model at start-up, FastAPI carries HTTP.
(b) Ariadne: schema-first, so we would print SDL from the model to parse it back; its HTTP layer
duplicates FastAPI's. (c) Strawberry: code-first from type hints; a schema read from the model
fights it or needs generated Python per class (option B rules that out).

**Q-B9-8 How does GraphQL read?**
(a) **Whole aggregates through the caller's checked session, rendered as REST's JSON, references
followed by IRI with a per-request cache, depth and aggregate count bounded** (recommended): every
node passes B5's check exactly as REST and MCP read. Reads more than a field selection needs.
(b) Compile each query to SPARQL `CONSTRUCT` per level: fewer bytes, but a second read path with its
own access filter and N+1 batching to write.

## Leader's choices (no question; the planner's, overrulable)

DEC-8 (schema built at start-up, option B), DEC-10 (one error vocabulary), DEC-11 (paths under the
reserved prefix, mounted by a setting, not in the OpenAPI document), DEC-12 (`Store.query_within`),
DEC-13 (two stages, SPARQL first), the appetite kept at MEDIUM.
