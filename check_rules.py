"""Scan the app's Python files for banned built-ins, methods and syntax.
(This checker is a development tool, so it is not itself bound by the rule.)"""
import ast
import pathlib
import sys

BANNED_CALLS = {"len", "sum", "min", "max", "sorted", "filter", "map", "any", "all",
                "enumerate", "zip", "set", "frozenset", "dict", "list", "reversed",
                "range", "int", "float", "str", "abs", "round"}
BANNED_METHODS = {"append", "extend", "sort", "reverse", "split", "rsplit", "join",
                  "strip", "lstrip", "rstrip", "lower", "upper", "find", "rfind",
                  "index", "count", "replace", "startswith", "endswith", "keys",
                  "values", "items", "isdigit", "isalnum", "format"}
BANNED_MODULES = {"heapq", "bisect", "collections", "itertools", "functools", "re", "json"}

root = pathlib.Path(__file__).resolve().parent.parent
problems = []
for path in root.rglob("*.py"):
    if path.parent.name in ("tools", "tests"):
        continue
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        found = None
        if isinstance(node, ast.Call):
            target = node.func
            if isinstance(target, ast.Name) and target.id in BANNED_CALLS:
                found = target.id + "()"
            if isinstance(target, ast.Attribute) and target.attr in BANNED_METHODS:
                found = "." + target.attr + "()"
        elif isinstance(node, (ast.Dict, ast.Set, ast.DictComp, ast.SetComp, ast.ListComp)):
            found = type(node).__name__
        elif isinstance(node, ast.Compare) and any(isinstance(o, (ast.In, ast.NotIn)) for o in node.ops):
            found = "'in' search"
        elif isinstance(node, ast.Import):
            found = next((a.name for a in node.names if a.name in BANNED_MODULES), None)
        elif isinstance(node, ast.ImportFrom) and node.module in BANNED_MODULES:
            found = node.module
        if found:
            problems.append(f"{path.relative_to(root)}:{node.lineno}: {found}")

print("\n".join(problems) if problems else "OK: no banned built-ins found.")
sys.exit(1 if problems else 0)
