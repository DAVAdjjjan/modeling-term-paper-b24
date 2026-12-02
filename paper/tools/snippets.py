"""Фрагменти коду для розділу 3: беруться з програми, тож завжди збігаються з нею."""

from __future__ import annotations

import ast
import textwrap
from pathlib import Path

from tools.style import GENERATED, ROOT

SOURCE = ROOT / "src"

SNIPPETS = {
    "choose": ("petri/objects.py", ["PetriObject.choose"]),
    "advance": ("petri/model.py", ["PetriObjectModel.advance"]),
    "step": (
        "petri/model.py",
        [
            "PetriObjectModel._step",
            "PetriObjectModel._start_candidates",
        ],
    ),
    "settle": ("qnet/simulation.py", ["Simulation._settle"]),
    "construct": ("qnet/construction.py", ["construct.for"]),
    "time_weighted": ("petri/accumulators.py", ["TimeWeighted.update"]),
}


def extract(path: Path, qualified_name: str) -> str:
    """``C.f`` — метод класу, ``f`` — функція, ``f.for`` — перший цикл функції f."""
    source = path.read_text()
    owner, _, name = qualified_name.rpartition(".")
    for node in ast.walk(ast.parse(source)):
        if name == "for" and _is(node, ast.FunctionDef, owner):
            loop = next(item for item in node.body if isinstance(item, ast.For))
            return _segment(source, loop)
        if not owner and _is(node, ast.FunctionDef, name):
            return _segment(source, node)
        if owner and _is(node, ast.ClassDef, owner):
            for item in node.body:
                if _is(item, ast.FunctionDef, name):
                    return _segment(source, item)
    raise LookupError(f"{qualified_name} не знайдено в {path}")


def _is(node: ast.AST, kind: type, name: str) -> bool:
    return isinstance(node, kind) and node.name == name


def _segment(source: str, node: ast.AST) -> str:
    return textwrap.dedent(ast.get_source_segment(source, node, padded=True) or "")


def main() -> None:
    GENERATED.mkdir(parents=True, exist_ok=True)
    for name, (file, qualified_names) in SNIPPETS.items():
        parts = [extract(SOURCE / file, qualified) for qualified in qualified_names]
        (GENERATED / f"snippet_{name}.py").write_text("\n\n".join(parts))
    print(f"фрагменти коду записано в {GENERATED}")


if __name__ == "__main__":
    main()
