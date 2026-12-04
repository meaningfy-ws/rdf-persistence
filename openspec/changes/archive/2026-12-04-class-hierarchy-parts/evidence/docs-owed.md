# Docs owed: class-hierarchy-parts

Decided by the lead at the acceptance, 2026-12-04 (`epic-delivery`, stage-loop "After the last
build stage").

The build stages wrote their own pages and the checker passed `make check-docs` on each:
- task 1.7: the rule in `architecture/index.adoc` (§Mapper) and `architecture/generation.adoc`
  (*Kinds*), the `mapper.py` docstring, the how-to's SPARQL retype (`howto/migrate.adoc#abstract-part`),
  the release note's RISK-1 paragraph;
- task 2.5: the section "Which class a node is" in `architecture/index.adoc` and
  `specificity.py`'s docstring.

The acceptance fix stage (DD-21, PR #791) changed user-facing behaviour that no page states yet:
a plain JSON read now refuses an aggregate holding a part the `Mapper` refuses (500
`internal-error`), while JSON-LD shows the stored data. Owed, in the acceptance PR:

| Page | What it gains |
|---|---|
| `howto/migrate.adoc` (`#abstract-part`) | How such a book reads: plain JSON answers 500 `internal-error`, JSON-LD shows the part's stored types, which is how to find the parts the update must retype |
| `architecture/index.adoc` ("Which class a node is", the mapper's row) | The plain JSON read asks the same rule (`api/services/stored_parts.py`) |

Verify: `make check-docs`; a cold reader on the how-to section (a how-to changed).
