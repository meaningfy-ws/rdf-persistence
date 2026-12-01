"""Probe: modules over 300 lines outside uml/, with statements and top-level definitions."""

import ast
import sys
from pathlib import Path

root = Path(sys.argv[1])
for pkg in ("rdf_persistence", "rdf_persistence_generation"):
    for p in sorted((root / pkg).rglob("*.py")):
        rel = p.relative_to(root).as_posix()
        if "/uml/" in rel:
            continue
        text = p.read_text(encoding="utf-8")
        n = len(text.splitlines())
        if n <= 300:
            continue
        tree = ast.parse(text)
        stmts = sum(isinstance(x, ast.stmt) for x in ast.walk(tree))
        defs = [
            x.name
            for x in tree.body
            if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
        ]
        gen = "GEN" if "/generated/" in rel else "   "
        print(f"{n:5d} {stmts:4d} {gen} {rel} | {len(defs)} defs: {', '.join(defs)[:500]}")
