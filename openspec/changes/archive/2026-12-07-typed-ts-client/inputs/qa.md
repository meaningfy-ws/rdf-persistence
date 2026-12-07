<!-- SECONDARY INPUT: preserved, never groomed. -->

# Questions and the developer's answers (typed-ts-client, B7)

One round (R-0014), sent by the lead on 2026-12-04; answered by the developer on 2026-12-04,
relayed by the coordinator: **Q-B7-1 to Q-B7-5 all (a)**. Each answer is the option the planner
recommended; the decisions that rest on them are in proposal.md (DEC-1, DEC-2, DEC-3, DEC-6, DEC-7).

| Question | Options | Answer |
|---|---|---|
| **Q-B7-1** How are the calls generated? (DEC-1) | (a) openapi-typescript and openapi-fetch over the served document, path-based calls, a small toolkit module; (b) hey-api `openapi-ts`; (c) orval; (d) a toolkit template from the model | **(a)** |
| **Q-B7-2** Where does the client ship? (DEC-2) | (a) `rp-generate` writes `rp_client.ts` for an entry with `typescript-client = true`, versioned with the wheel; (b) an npm package published from this repository | **(a)** |
| **Q-B7-3** Which types does the client use? (DEC-3) | (a) the document's components, with a type test holding each equal to the LinkML interface of the same name, `Page` the one known difference; (b) rewrite the `paths` type to the LinkML interfaces; (c) components, no check | **(a)**, stated explicitly: the OpenAPI types plus the drift test against the LinkML types (`Page` the one known difference), which keeps the rule of 2026-11-27, "models from the model, no second source" |
| **Q-B7-4** React hooks now? (DEC-6) | (a) no, B11 decides; (b) yes, through openapi-react-query | **(a)** |
| **Q-B7-5** How is the client proved? (DEC-7) | (a) a type lane plus Node tests against the toy over the fakes on loopback, uvicorn a dev dependency, CI job `client`; (b) the same against Fuseki in the container lane; (c) the type lane only | **(a)** |

The scenarios of `specs/` were presented with the round; their sign-off is recorded with the
stage's delivery (tasks.md 0.2).
