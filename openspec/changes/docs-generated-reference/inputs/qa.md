<!-- SECONDARY INPUT: preserved, never groomed. -->

# Q&A record (secondary, never groomed)

One round, asked of the developer through the lead in R-0014 form (context, options, a recommended
option with its reason). Answered by the developer on 2026-12-05: every question takes option (a),
the recommended one.

## Round 1

| Id | Question | Options | Answer | Becomes |
|---|---|---|---|---|
| Q-1 | Which extractor writes the Python API reference (218 public names, no signatures today)? | (a) extend `docs/tools/reference.py` with the standard library's `inspect`: no new tool, Antora-native, one stale check; (b) griffe, a new dependency; (c) pdoc HTML pages, outside the site's nav and search | (a) | DEC-1 |
| Q-2 | Where does the permission each route needs come from? The OpenAPI document does not state it; the code holds it only in each route's gate dependency (`router.py:874-1036`, `gate.tenant(Action.X)`). (Context corrected 2026-12-05 after the review gate; the answer stands.) | (a) a `Needs:` sentence in each OpenAPI operation's description, one source, seen in `/docs` too; (b) a hand-kept map checked for coverage; (c) drop the column | (a) | DEC-4 |
| Q-3 | Where do adopters' agents read the docs? The site is published nowhere. | (a) a generated `llms.txt` at the repository root, linking the AsciiDoc sources by relative path, so a tag's copy points at its own pages; (b) plus Markdown copies of every page; (c) publish the site | (a) | DEC-5 |
| Q-4 | What does an adopter's agent read first? | (a) a new page `for-agents.adoc`: reading order and rules, each rule citing its page; (b) rules in `llms.txt` only; (c) an installable agent skill | (a) | DEC-6 |
| Q-5 | Which references are generated? | (a) Python API, both CLIs' options, `[tool.rp-generate]` keys, routes, settings, metamodel; (b) also spans and Make targets | (a) | DEC-7; spans and Make targets stay todos |
| Q-6 | How is the EPIC cut? | (a) two stages, one PR each: stage 1 changes no served behaviour, stage 2 changes the OpenAPI document; (b) one PR | (a) | DEC-9 |
