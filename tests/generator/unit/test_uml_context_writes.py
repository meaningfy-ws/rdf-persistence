"""PD-9 (S7): no pass of ``uml/`` writes the ``Context``, except ``services/convert.py`` and ``services/context.py``.

An ``ast`` walk over every module of ``rdf_persistence_generation/uml/`` but those two. An offence
is an assignment, augmented assignment or deletion whose target is ``ctx.<attr>`` or a subscript
or attribute chain of it, or a call of a mutating method on such a chain, for any ``<attr>`` but
``findings``; or an assignment to ``<x>.is_root`` or ``<x>.is_abstract_root``. Every pass names
its parameter ``ctx`` (124 of 124 annotated ``ctx: Context``).
"""

import ast
from pathlib import Path

import pytest

import rdf_persistence_generation.uml as uml_package

pytestmark = pytest.mark.spec(none="design decision PD-9")

UML_DIR = Path(uml_package.__file__).parent
EXEMPT = {"services/convert.py", "services/context.py"}
CONTEXT_NAME = "ctx"
ALLOWED_ATTR = "findings"
MUTATORS = {"setdefault", "add", "append", "update", "pop", "extend", "clear"}
FLAGS = {"is_root", "is_abstract_root"}


def _context_attr(node: ast.expr) -> str | None:
    """The ``<attr>`` of ``ctx.<attr>`` at the root of an attribute or subscript chain."""
    while True:
        if isinstance(node, ast.Subscript):
            node = node.value
        elif isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name) and node.value.id == CONTEXT_NAME:
                return node.attr
            node = node.value
        else:
            return None


def _written(target: ast.expr) -> bool:
    if isinstance(target, ast.Tuple | ast.List):
        return any(_written(element) for element in target.elts)
    if isinstance(target, ast.Starred):
        return _written(target.value)
    if isinstance(target, ast.Attribute) and target.attr in FLAGS:
        return True
    attr = _context_attr(target)
    return attr is not None and attr != ALLOWED_ATTR


def offences(source: str) -> list[int]:
    """The line of every write of the ``Context`` in ``source``."""
    lines: list[int] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Assign):
            hit = any(_written(target) for target in node.targets)
        elif isinstance(node, ast.AugAssign | ast.AnnAssign):
            hit = _written(node.target)
        elif isinstance(node, ast.Delete):
            hit = any(_written(target) for target in node.targets)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            attr = _context_attr(node.func.value)
            hit = node.func.attr in MUTATORS and attr is not None and attr != ALLOWED_ATTR
        else:
            continue
        if hit:
            lines.append(node.lineno)
    return sorted(lines)


GUARD_CASES = [
    ("ctx.elements = {}", 1),
    ("ctx.elements[k] = v", 1),
    ("ctx.classified.elements[k] = v", 1),
    ("ctx.slot_aliases[i][n] = v", 1),
    ("ctx.count += 1", 1),
    ("del ctx.elements[k]", 1),
    ("ctx.tags.setdefault(k, []).append(v)", 1),
    ("ctx.names.add(n)", 1),
    ("ctx.left_out.update(x)", 1),
    ("e.is_abstract_root = True", 1),
    ("e.is_root = False", 1),
    ("ctx.findings.append(f)", 0),
    ("ctx.findings.x[k] = v", 0),
    ("ctx.findings = []", 0),
    ("x = ctx.elements.get(k)", 0),
    ("ctx.elements.items()", 0),
    ("other.elements[k] = v", 0),
    ("local.append(v)", 0),
]


@pytest.mark.parametrize(("source", "count"), GUARD_CASES)
def test_the_guard_flags_a_write_of_the_context_and_only_that(source: str, count: int) -> None:
    assert len(offences(source)) == count, f"{source!r} should give {count} offence(s)"


def _modules(root: Path) -> list[str]:
    """The path of every module below ``root``, relative to it."""
    return sorted(path.relative_to(root).as_posix() for path in root.rglob("*.py"))


@pytest.mark.spec(none="design decision S6")
def test_the_collector_sees_a_module_below_a_sub_package(tmp_path: Path) -> None:
    (tmp_path / "pkg" / "sub").mkdir(parents=True)
    (tmp_path / "pkg" / "sub" / "x.py").write_text("", encoding="utf-8")
    assert _modules(tmp_path / "pkg") == ["sub/x.py"], "the collector skips a sub-package"


def _context_parameters(source: str) -> list[str]:
    """The name of every function parameter annotated ``Context`` in ``source``, but ``ctx``."""
    return [
        arg.arg
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        for arg in [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
        if isinstance(arg.annotation, ast.Name | ast.Constant)
        and ast.unparse(arg.annotation).strip("'\"") == "Context"
        and arg.arg != CONTEXT_NAME
    ]


@pytest.mark.spec(none="design decision S3")
@pytest.mark.parametrize(
    ("source", "count"),
    [("def f(ctx: Context): ...", 0), ("def f(c: Context): ...", 1)],
)
def test_the_name_check_flags_a_context_parameter_not_named_ctx(source: str, count: int) -> None:
    assert len(_context_parameters(source)) == count, f"{source!r} should give {count} offence(s)"


@pytest.mark.spec(none="design decision S3")
def test_every_context_parameter_is_named_ctx() -> None:
    found = [
        f"{name}: {arg}"
        for name in _modules(UML_DIR)
        for arg in _context_parameters((UML_DIR / name).read_text(encoding="utf-8"))
    ]
    assert not found, "a Context parameter is not named ctx (S3): " + ", ".join(found)


def test_no_pass_writes_the_context() -> None:
    found = [
        f"{name}:{line}"
        for name in _modules(UML_DIR)
        if name not in EXEMPT
        for line in offences((UML_DIR / name).read_text(encoding="utf-8"))
    ]
    assert not found, "a pass writes the Context (PD-9): " + ", ".join(found)
