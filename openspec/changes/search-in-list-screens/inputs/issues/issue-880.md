# #880 Let a listing search match any of several string slots
## Problem

A listing's filters are one query parameter per slot, all joined with AND (`persistence/services/listing.py`, `_root_patterns`); there is no OR and no `in`. One search box over two string slots of a class (for example a name and a file name) cannot be served by one paged listing: two listings merged by the caller break `total` and paging.

## Wanted

A listing filter that matches a text in any of several named string slots of the listed root (for example `q=<text>&q_in=identifier,file_name`), case-insensitive substring like `~`, combined with the other filters by AND, counted in `total` and paged like any filter.

## Acceptance

With A named `x` in file `f1` and B named `f-y` in file `f2`, a search for `f` over both slots lists A and B with `total` 2; over the name slot only, it lists B.


