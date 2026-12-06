#!/usr/bin/env python3
"""Fail when two tools define the same function body (copy-paste helpers).

Compares top-level functions by their AST, ignoring names of the function
itself, docstrings and line numbers. Move the shared helper into common.py
and import it.
"""
import ast
import sys
from collections import defaultdict
from pathlib import Path

TOOLS = Path(__file__).resolve().parent


def key(fn: ast.FunctionDef) -> str:
    body = fn.body[1:] if fn.body and isinstance(fn.body[0], ast.Expr) and isinstance(getattr(fn.body[0], "value", None), ast.Constant) else fn.body
    return ast.dump(ast.Module(body=[ast.FunctionDef(name="_", args=fn.args, body=body, decorator_list=[], returns=None, type_params=[])], type_ignores=[]))


def main() -> int:
    seen = defaultdict(list)
    for path in sorted(TOOLS.glob("*.py")):
        tree = ast.parse(path.read_text(), filename=str(path))
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                seen[key(node)].append(f"{path.name}:{node.lineno} {node.name}()")
    dupes = [v for v in seen.values() if len({s.split(':')[0] for s in v}) > 1]
    for group in dupes:
        print("error: same function in several tools; move it to common.py and import it: " + ", ".join(group), file=sys.stderr)
    return 1 if dupes else 0


if __name__ == "__main__":
    sys.exit(main())
