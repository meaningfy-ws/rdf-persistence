"""Probe: internal import edges of rdf_persistence_generation outside uml/, and its external I/O libraries."""

import ast
import sys
from pathlib import Path

root = Path(sys.argv[1])
pkg = root / "rdf_persistence_generation"
IO = {"subprocess", "pathlib", "shutil", "os", "yaml", "json", "importlib", "jinja2", "linkml", "click", "argparse"}
for p in sorted(pkg.rglob("*.py")):
    rel = p.relative_to(root).with_suffix("").as_posix().replace("/", ".")
    if ".uml" in rel or ".generated" in rel:
        continue
    tree = ast.parse(p.read_text(encoding="utf-8"))
    inner, outer, lib = set(), set(), set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            mod = node.module
        elif isinstance(node, ast.Import):
            mod = node.names[0].name
        else:
            continue
        if mod.startswith("rdf_persistence_generation"):
            inner.add(mod.removeprefix("rdf_persistence_generation."))
        elif mod.startswith("rdf_persistence"):
            outer.add(mod.split(".")[1] if "." in mod else mod)
        elif mod.split(".")[0] in IO:
            lib.add(mod.split(".")[0])
    short = rel.removeprefix("rdf_persistence_generation.")
    print(f"{short}: gen[{', '.join(sorted(inner))}] lib-themes[{', '.join(sorted(outer))}] io[{', '.join(sorted(lib))}]")
