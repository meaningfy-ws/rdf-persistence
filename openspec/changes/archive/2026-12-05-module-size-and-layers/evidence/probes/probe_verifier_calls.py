"""Probe: every JwksTokenVerifier(...) call in Python files, and whether it passes iris= (or **kwargs)."""

import ast
import sys
from pathlib import Path

root = Path(sys.argv[1])
for folder in ("rdf_persistence", "tests", "docs"):
    for path in sorted((root / folder).rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
            if name != "JwksTokenVerifier":
                continue
            keys = [k.arg for k in node.keywords]
            if "iris" in keys:
                continue
            spread = " (**kwargs)" if None in keys else ""
            print(f"{path.relative_to(root)}:{node.lineno}{spread}")
