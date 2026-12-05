# Docs owed: module-size-and-layers

Decided by the lead at accept, 2026-12-05.

No docs stage. The change altered the architecture and one public signature, and every page that
states them was rewritten inside the stage that changed it, checked by that stage's reviewers, its
checker and `make check-docs`:

- the layer order and its two entrypoint exceptions: `AGENTS.md` principle 1,
  `architecture/index.adoc` (layering, the contract table, the Superseded row),
  `develop/index.adoc`, `questions.adoc`, `CONTRIBUTING.md`, `openspec/config.yaml` (stages 2, 3);
- where a technical model is generated: `architecture/generation.adoc`, `reference/models.adoc`,
  `howto/generate.adoc` (stage 3);
- the verifier's required `iris`: `howto/serve.adoc`, `howto/test.adoc`, `howto/settings.adoc`, the
  two tutorials through the example apps (stage 3);
- the size guard: `develop/index.adoc` (stage 1).

Owed later, not here: the `reference/upgrade-notes.adoc` section for the two breaking entries of
*[Unreleased]*, written with the release that carries them (that page is written per version, DD-24).
