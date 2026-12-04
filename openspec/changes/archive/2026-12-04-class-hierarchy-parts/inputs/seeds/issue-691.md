<!-- verbatim from meaningfy-ws/rdf-persistence #691, read 2026-12-02 -->
# #691 fix: list a referrer stored with two types once

A referrer stored with two types is listed once per type in the referrers listing.

**Where:** `named` (`rdf_persistence/collaboration/services/referrer_naming.py`) keeps one row per known type: `ReferrerRow.referrer_class` is one `rdf:type` per row (`persistence/services/referrers.py`). A referrer stored as `Shelf` and `StudyShelf` therefore appears twice, once under each class, and `total` counts it twice.

**When it happens:** only for data written past the API (the mapper writes one `rdf:type`), for example a migration or a store written by another tool.

**What would fix it:** one row per referrer and slot, named by its most specific class, with the rule `review-floor-sweep` introduced (`rdf_persistence/schema/services/specificity.py`, `most_specific`), which the collections route, the referrers' address and `collection_class` already use. It changes a listing (row counts, `total`), so it needs its own requirement in `rp-reverse-references` ("A session lists the referrers of a resource": listed once per slot) and a scenario.

**Origin:** `review-floor-sweep` Q-20 (owner's answer (a), 2026-12-01: a follow-up issue after stage 3), `openspec/changes/archive/2026-12-02-review-floor-sweep/inputs/qa.md` and design details D-17, "Not in scope".

