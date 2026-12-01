# Web App browsing: slow elements and fragments, the business-term hierarchy, one resources view

https://github.com/meaningfy-ws/mapping-workbench-v2/issues/220 (opened 2026-12-01T09:21:37Z)

Findings from trying the Web App on a clean local stack with the eForms demo project on 2026-12-01. The stack ran rdf-persistence v0.22.0, branch of #214, rebased on develop. The project held 1,226 fields, 286 nodes and 1,064 ontology fragments for ePO 4.0.0 and 5.2.0. Five points follow, each with what the code does today. Each needs its own shaping before it is built.

## 1. Source elements load very, very slowly

The elements page reads **every** field and node of the source version before it shows anything. `readAll` in `frontend/src/adapters/api/source.ts:24` reads pages of 100 filtered by `has_source_version`, which for SDK 1.10.0 is 13 requests and 1,512 full bodies. The toolkit frames each body one by one on a single API process (see 4). Under parallel page reads a listing sometimes answers 500, a toolkit race filed separately.

Ideas to weigh, not yet decided:
- load the tree lazily, one level when it is opened;
- list elements without their body (identifier, kind, parent) and read one element's body on click;
- search or filter on the server instead of loading all.

## 2. Data elements or the business-term hierarchy: what am I looking at, and where is the hierarchy?

The elements page shows the **SDK's data elements** (`Field`, `Node`, from `fields.json`). The **business-term hierarchy** (`BusinessGroup`, `BusinessTerm`) is a separate part of the model with its own routes. `GET …/business-terms`, `…/business-groups` and `…/business-versions` all answer 200. Two gaps:
- **The hierarchy is written only when the import names a business version.** `mwb2/services/source_import.py:205–206` imports `business-term_en.xml` only `if record.has_business_version`. An import made without a business version number, like the demo's, leaves the project with 0 business terms. The import dialog's business-version field is easy to miss, and nothing says the hierarchy was skipped.
- **The Web App has no page to browse business terms and groups.** No route under `projects/[id]` reads them.

Wanted: the hierarchy browsable on its own, kept clearly separate from the data elements and never conflated with them, with the links between them (a field's business term) visible from both sides. To confirm against the model, so neither the model nor the page conflates the two.

## 3. One resources view with collections; one ontologies view, the latest only

Resources and collections are two places today (`projects/[id]/resources`, `projects/[id]/collections`), plus a separate `projects/[id]/ontologies`.
- Merge **resources and collections into a single resources view** in which resources can be grouped into collections.
- The **old ontologies view is no longer useful**: show only the latest ontology state, with its terms and its collections.

## 4. Fragments take far too long to open: is there no pagination?

The fragments table is paged by 25, but each view first reads **all** fragments (`fragments.list` → `readAll`, `frontend/src/adapters/api/fragments.ts:36`; called from `projects/[id]/fragments/page.tsx:86`). It then reads the version's report, then the checks of every multi-version fragment on the page. With 1,064 fragments that is 11 listing pages before anything renders. Under load, one view took 30–40 s; on an idle machine about 8–10 s.

The API runs as **one uvicorn process** (`uvicorn mwb2.bootstrap:create_app --factory`, no workers). So overlapping views queue on one core, and clicking again only adds renders the server does not cancel: the API sat at 100% CPU with a backlog. To decide:
- page the catalogue on the server (only the 25 fragments of the page, plus their checks);
- run more than one API worker process;
- a loading state that stops repeated clicks from stacking renders.

## 5. Clicking a collection shows only that collection's resources, in sync with the filter

Selecting a collection should narrow the resources list to that collection's members, and act as, or stay in sync with, the list's filter. Today the collection pages and the resource list are separate (see 3).

## Not in this issue

- The pyld cache race behind the intermittent 500s on parallel listings, a toolkit issue: rdf-persistence, filed separately.
- `scripts/demo_fragments.py:246` crashes printing its report (`code.value` on a plain string, on v0.20.0 too); the uploaded SDK archive is stored as `sdk-<name>.zip.zip`. Small, can be split out.

Seen while trying the `mwb2-toolkit-v0-22` upgrade, but none of the points above is caused by it.


## Comments

Related, filed 2026-12-01: the document-class view is #221; the two small defects (demo-fragments report crash, doubled `.zip`) are #222; the pyld cache race behind the intermittent 500s on parallel listings (point 1) is meaningfy-ws/rdf-persistence#640.

---

Measured on the same data, 2026-12-01 (median of 5, seconds; only the API swapped between rdf-persistence v0.20.0 and v0.22.0): fragments one page of 100: 0.41 / 0.37; all 1,064 fragments: 4.88 / 4.37; fields of the version, one page of 100: 0.63 / 0.57; all 1,226 fields: 8.82 / 8.14; **fragment report of 25 checks: 5.72 / 5.95**. So the toolkit upgrade is not the cause. Reading whole catalogues (points 1 and 4) costs 4–8 s on an idle machine, and the version report itself costs about 6 s for one page of 25, so it deserves its own look when point 4 is shaped.

