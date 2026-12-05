"""The scenario map file's fixed form (scenario-map-from-markers D-4).

Rows sorted by their seven columns, exact duplicates dropped, written with LF endings: two runs on
the same rows give the same bytes. The one reason to change here is the file's form.
"""

import csv
import io
from collections.abc import Iterable, Mapping
from dataclasses import astuple, fields

from tests.audit.spec_markers import MapRow

COLUMNS = tuple(field.name for field in fields(MapRow))
LF = "\n"


def render(rows: Iterable[MapRow]) -> str:
    """The map text of `rows`: the header, then the distinct rows in sorted order."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator=LF)
    writer.writerow(COLUMNS)
    writer.writerows(astuple(row) for row in sorted(set(rows), key=astuple))
    return out.getvalue()


def committed_rows(records: Iterable[Mapping[str, str]]) -> list[MapRow]:
    """The rows of a read map (dicts by column) as `MapRow`s; extra columns are ignored."""
    return [MapRow(*(record[column] for column in COLUMNS)) for record in records]
