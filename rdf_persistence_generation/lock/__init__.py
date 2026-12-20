"""The schema lock, its comparison and the migration it drafts (PD-3, PD-5).

``summary.summarise`` reads what a target stores, as RDF sees it: IRIs, not LinkML names, so a rename
that keeps its IRIs changes nothing. ``changes.changes`` classifies each difference between two locks
by the table of PD-3; ``draft.draft`` turns them into the steps of a migration for the developer to
review.
"""
