# Figures

## Stage 1, before

Commit `fc763e773`, 2026-12-26, before any change of the EPIC; RISK-4, task 1.1. The model is
`tests/fixtures/library`, served over the in-memory store by the ASGI test client. Each run is a
process of its own: one `build_schema(kit)` after the service has started, timed with
`perf_counter`, then graphql-core's standard introspection query (`get_introspection_query()`)
posted to `rp-graphql`, its answer's body counted in bytes. Python 3.13.11, graphql-core 3.3.2, 20
cores. The load average is `uptime`'s, over 1, 5 and 15 minutes, right after the run.

| Run | `build_schema` (ms) | Introspection answer (bytes) | Types in the schema | Load average |
|---|---|---|---|---|
| 1 | 1.8 | 90,178 | 57 | 61.24, 59.25, 45.14 |
| 2 | 5.1 | 90,178 | 57 | 60.90, 59.22, 45.20 |
| 3 | 2.5 | 90,178 | 57 | 60.75, 59.21, 45.28 |

The machine was at about three times its cores, so the times are an upper bound and their spread is
noise; the bytes do not depend on the load. `build_schema` runs here on a warm schema view (the
service read it at start-up, its own `build_schema` included), so this is the cost of a second build.

## Stage 1, after

Commit `e871dceef`, 2026-12-26, tasks 1.2 to 1.10 in; RISK-4, task 1.12. Same model, method and
machine as above.

| Run | `build_schema` (ms) | Introspection answer (bytes) | Types in the schema | Load average |
|---|---|---|---|---|
| 1 | 8.2 | 178,402 | 130 | 5.28, 12.38, 24.09 |
| 2 | 8.1 | 178,402 | 130 | 5.34, 12.28, 23.99 |
| 3 | 8.7 | 178,402 | 130 | 5.34, 12.28, 23.99 |

Under both limits of RISK-4: the build takes at most 8.7 ms, where the limit is 2 s of added start-up,
and the answer is 0.18 MB, where the limit is 5 MB. The answer about doubled (1.98 times). The load was
lower than in the runs before, so the two sets of times do not compare exactly.

## Stage 2, with writes and deletes on

Commit `bc7cc6437`, 2026-12-26, tasks 2.1 to 2.10 in; RISK-4, task 2.13. Same model, method and machine
as above, with `allow_writes` and `allow_deletes` on; with both off the schema is that of stage 1.

| Run | `build_schema` (ms) | Introspection answer (bytes) | Types in the schema | Load average |
|---|---|---|---|---|
| 1 | 11.8 | 235,060 | 176 | 8.13, 7.87, 7.48 |
| 2 | 11.7 | 235,060 | 176 | 8.20, 7.89, 7.49 |
| 3 | 12.0 | 235,060 | 176 | 8.20, 7.89, 7.49 |

Under both limits of RISK-4: at most 12.0 ms of 2 s, and 0.24 MB of 5 MB, 1.32 times the answer of a
schema without the mutations.

## Stage 4, the final schema

Commit `b11b494f7`, 2026-12-27, all four stages in; RISK-4. Same model and machine. The introspection
query was run on the built schema and its answer written as compact JSON, not posted to the route.
Three runs each; the load average was about 7.

| Writes and deletes | `build_schema` (ms) | Introspection answer (bytes) | Types in the schema |
|---|---|---|---|
| off | 8.0 to 8.1 | 183,175 | 134 |
| on | 11.8 to 12.2 | 239,833 | 180 |

Under both limits of RISK-4: at most 12.2 ms of 2 s, and 0.24 MB of 5 MB.
