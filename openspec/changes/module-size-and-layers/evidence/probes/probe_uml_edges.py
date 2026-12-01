"""Probe: the import edges between sibling modules inside each split package of the UML converter."""

import ast
import sys
from pathlib import Path

root = Path(sys.argv[1]) / "rdf_persistence_generation" / "uml"
PACKAGES = (
    "adapters/qea",
    "services/aggregates",
    "services/classes",
    "services/links",
    "services/conventions",
    "services/workflows",
)
for package in PACKAGES:
    folder = root / package
    dotted = "rdf_persistence_generation.uml." + package.replace("/", ".")
    names = sorted(p.stem for p in folder.glob("*.py") if p.stem != "__init__")
    print(f"== {package}: {', '.join(names)}")
    for p in sorted(folder.glob("*.py")):
        if p.stem == "__init__":
            continue
        tree = ast.parse(p.read_text(encoding="utf-8"))
        found = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                if node.module.startswith(dotted + "."):
                    found.add(node.module.removeprefix(dotted + ".").split(".")[0])
                elif node.module == dotted:
                    found.update(a.name for a in node.names)
                elif node.level == 1:
                    found.add((node.module or "").split(".")[0] or ",".join(a.name for a in node.names))
        lines = len(p.read_text(encoding="utf-8").splitlines())
        print(f"  {p.stem} ({lines}) -> {', '.join(sorted(found)) or '-'}")
