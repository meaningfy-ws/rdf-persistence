<!-- SECONDARY INPUT: preserved, never groomed. -->

# Questions and answers of react-layer (backlog B11)

One round, asked by the planner through the lead (R-0014). The developer answered on 2026-12-05,
relayed by the lead: "every B11 question takes your recommended option (a)". No DEC, D-n or task
changed: the PLAN was written on these options. Still open: the scenario sign-off (tasks.md 0.2).

| Question | Answer | Decision |
|---|---|---|
| Q-B11-1 What renders the forms? | (a) | DEC-1 |
| Q-B11-2 Where does the layer ship? | (a) | DEC-2 |
| Q-B11-3 Which app is the real attempt? | (a) | DEC-8 |
| Q-B11-4 Who may read the shapes and workflows? | (a) | DEC-5, RISK-7 |
| Q-B11-5 Which UI test tool? | (a) | DEC-10 |
| Q-B11-6 How far does the layer go? | (a) | DEC-3 |

## The questions as asked

- **Q-B11-1 What renders the forms?** Context: the layer turns shapes into screens; P-0008 asks to
  reuse first. (a) **recommended**: our own thin mapping over react-hook-form, TanStack Query and
  `n3`, about 1,000 lines with plain components, because it calls B7's typed JSON client and lets a
  consumer swap any field for its own component. (b) `@ulb-darmstadt/shacl-form` (MIT, active,
  4.0.1): a ready SHACL form web component, but RDF in and out, so it bypasses B7's client and its
  fields cannot be the consumer's components. (c) `@rjsf/core` over a JSON Schema translated from
  the shapes: mature forms, but a translator and a second schema language to keep, forms only.
- **Q-B11-2 Where does the layer ship?** Context: B7 ships its runtime through `rp-generate`. (a)
  **recommended**: the same way, `react-layer = true` writes `rp_react/` beside `rp_client.ts`,
  versioned with the wheel and checked. (b) a private npm folder in this repository the consumer
  copies (no version, no check). (c) only inside the example app (every consumer copies it).
- **Q-B11-3 Which app is the real attempt?** Context: the brief named `examples/toy-library/web/`,
  which does not exist; the tutorial example has two classes. (a) **recommended**: a new app in the
  test toy's `tests/fixtures/library/web/`, served by `tests/toy_service.py`, because the toy has
  files, comments, workflow and assignees and B7 already serves it on loopback. (b)
  `examples/toy-library/web/`, enriching the tutorial model (rewrites the first-hour pages
  `docs-first-hour` is editing). (c) a new example app shaped on P5's invented application.
- **Q-B11-4 Who may read the shapes and workflows?** Context: the screens need them; the context is
  public today. (a) **recommended**: public like `/context.jsonld`, because the OpenAPI document
  already publishes every class and route. (b) any caller with a valid token. (c) not served; the
  app bundles the generated files (loses S8 without a rebuild).
- **Q-B11-5 Which UI test tool?** Context: `AGENTS.md` names none; features run through pytest-bdd.
  (a) **recommended**: Playwright from pytest (`pytest-playwright`), journeys as pytest-bdd
  features, one runner for the queue, the markers and the scenario map. (b) Playwright Test in
  TypeScript. (c) Cypress, the first consumer's tool.
- **Q-B11-6 How far does the layer go?** Context: the measurement ranks list, form, delete, detail
  and allowed actions; stories S3 to S5 also need moves, a thread and live refresh. (a)
  **recommended**: list, detail, form, delete and the three panels, which read toolkit routes the
  same for every model. (b) list, detail, form and delete only.
