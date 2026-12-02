"""Probe (#649): IRIs that name more than one element across a project's targets.

Usage: python -I probe_iris.py <project folder>
Index: IRI -> {(kind, module id, name, range)}, one entry per defining module and element, over the
union of every target's import closure. Prints the IRIs with more than one entry, by clash kind.
"""

import sys
from collections import defaultdict
from pathlib import Path

from rdf_persistence.schema.services.schema import load_schema, slot_iri
from rdf_persistence_generation.config import read_targets

base = Path(sys.argv[1]).resolve()
FILTER = len(sys.argv) > 2  # skip technical modules, resolve a missing range to default_range
targets = read_targets(base / "pyproject.toml")
index: dict[str, set[tuple[str, str, str, str]]] = defaultdict(set)
for target in targets:
    view = load_schema(base / target.schema_file)
    view.imports_closure()
    for schema in view.schema_map.values():
        module = str(schema.id)
        kind = schema.annotations.get("module_kind")
        if FILTER and kind is not None and str(kind.value) == "technical":
            continue
        default = str(schema.default_range or "string")
        for slot in [*schema.slots.values(), *(a for c in schema.classes.values() for a in c.attributes.values())]:
            if FILTER and slot.range is None:
                slot.range = default
        for cls in schema.classes.values():
            iri = str(view.expand_curie(str(cls.class_uri or f"{schema.default_prefix}:{cls.name}")))
            index[iri].add(("class", module, str(cls.name), ""))
            for attr in cls.attributes.values():
                if not attr.identifier:
                    index[slot_iri(view, schema, attr)].add(("slot", module, f"{cls.name}.{attr.name}", str(attr.range)))
        for slot in schema.slots.values():
            if not slot.identifier:
                index[slot_iri(view, schema, slot)].add(("slot", module, str(slot.name), str(slot.range)))
        for enum in schema.enums.values():
            iri = str(view.expand_curie(str(enum.enum_uri or f"{schema.default_prefix}:{enum.name}")))
            index[iri].add(("enum", module, str(enum.name), ""))
            for key, value in enum.permissible_values.items():
                if value.meaning:
                    index[str(view.expand_curie(str(value.meaning)))].add(("value", module, f"{enum.name}.{key}", ""))

counts: dict[str, int] = defaultdict(int)
for iri, entries in sorted(index.items()):
    if len(entries) < 2:
        continue
    kinds = sorted({e[0] for e in entries})
    slots = [e for e in entries if e[0] == "slot"]
    if kinds == ["slot"]:
        names = {e[2] for e in slots}
        ranges = {e[3] for e in slots}
        label = "slot-names" if len(names) > 1 else ("slot-ranges" if len(ranges) > 1 else "slot-same")
    elif kinds == ["value"]:
        label = "values-only"
    else:
        label = "+".join(kinds)
    counts[label] += 1
    if label not in ("slot-same", "values-only"):
        print(f"{label}: {iri}")
        for e in sorted(entries):
            print(f"    {e}")
print(dict(counts))
print(f"{len(targets)} targets")
