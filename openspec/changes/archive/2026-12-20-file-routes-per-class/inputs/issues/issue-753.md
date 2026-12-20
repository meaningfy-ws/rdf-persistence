# #753 Let an aggregate validator read a stored file
## Problem

An aggregate validator receives `(old, new, who, reader)` (`collaboration/services/aggregate_validators.py`); neither the tenant nor a file store is among them, and a stored file's bytes are reached through the tenant's bucket (`api/entrypoints/kit.py`, `bucket_of`). So a validator cannot check a write against the content of a stored file the aggregate names, such as the columns of a CSV.

## Wanted (either)

- the tenant in the validator's context; or
- a read-only file accessor on the reader, bounded in size.

## Acceptance

A validator refuses a write naming a column that the referenced stored CSV's header lacks.

