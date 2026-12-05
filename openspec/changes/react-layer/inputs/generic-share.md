<!-- SECONDARY INPUT: preserved, never groomed. -->

# F-P6-004 measured: the generic share of the first consumer's pages

Measured for this change on 2026-12-05 by a read-only helper of the planner (P-0054), spot-checked
by the planner (line total and the form-library claim re-run). The consumer's repository was read,
not changed. Consumer feature names are left out here (generic only); the helper's notes, with them,
stayed in the worktree's `temp/`.

- Read: the consumer's front end at commit `509d6284`, every non-test `.ts`/`.tsx` under its app
  folder (273 files, 22,497 lines, blank and comment lines included), and its shared components
  folder (39 files, 2,720 lines).
- Method: each file classified by its imports, JSX element names and header comment; seven mixed
  files split by component, estimated. Confidence medium; the bespoke majority holds whichever way
  the judgement calls go.

| Kind | Lines | Share |
|---|---:|---:|
| List (paged table, filters, row actions) | 3,032 | 13.5 % |
| Detail (read-only fields) | 1,065 | 4.7 % |
| Form (create or edit fields) | 1,767 | 7.9 % |
| Dialog that is a form or a delete confirmation | 1,252 | 5.6 % |
| Bespoke domain views (trees, editors, compare, wizards, dashboards) | 10,051 | 44.7 % |
| Page wiring, layouts, error pages | 2,422 | 10.8 % |
| Data access (server actions, fakes, proxy routes) | 2,908 | 12.9 % |

- **Generic list, detail and form code: 7,116 lines, 31.6 %** of the app code; 41.5 % of the UI
  code once wiring and data access are set aside. Not all of it is absorbable: lists carry domain
  columns, links and filters. At 60 to 75 % absorption a generic layer replaces about **4,300 to
  5,300 lines (19 to 24 %)**, plus part of the data access through a typed client (B7).
- **Bespoke is concentrated**: two features hold 6,546 of the 10,051 bespoke lines. Those pages stay
  bespoke under any generic layer.
- **No form library is used**: `formik` and `yup` are declared, imported nowhere (planner re-ran the
  search: 0 files). Every form is hand-written state over a component kit's fields.
- **No shared table, form or detail helper** exists in the shared components; each feature writes
  its own.

## What the generic layer must cover, ranked by lines it would absorb

1. **A server-paged list** (about 3,000 lines): page, filters and a text search held in the URL;
   references shown as links; a row opens the detail; row actions shown only when allowed. Ticked
   rows with bulk actions in two places only; no list sorts by column.
2. **A form, in a page or a dialog** (about 3,000): required text with a length limit, multiline
   text, a date, a checkbox list for several references, a select or a searched picker for one
   reference; server errors shown; the version read sent back on save, with 409 and 412 handled.
   Not seen: language-tagged text, numbers, nested sub-objects.
3. **A delete confirmation that lists what still uses the resource.**
4. **A read-only detail** (about 1,050).
5. **Actions shown or hidden by what the API allows**, across about 35 files.
6. A typed client for part of the data access (B7).

## How this shapes the change

The layer covers 1 to 5 (DEC-3); it leaves bulk actions, column sorting and nested sub-object
editing out (No-gos), and renders language-tagged text because the toy model has it, not because the
consumer needs it. Component kits differ by consumer, so the layer is headless first, with plain
default components (DEC-4).
