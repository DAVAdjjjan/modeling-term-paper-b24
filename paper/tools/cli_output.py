"""Вивід командного рядка програми для розділу 3 (команда з підрозділу 3.6)."""

from __future__ import annotations

import io
from contextlib import redirect_stdout

from qnet.cli import main as run_cli
from study.common import MODELS, load_conditions
from tools.style import GENERATED

LINES = 10
"""Кількість рядків звіту, наведених у записці: мережа в цілому та перша СМО."""


def main() -> None:
    conditions = load_conditions()
    output = io.StringIO()
    with redirect_stdout(output):
        run_cli(
            [
                str(MODELS / "conveyor.toml"),
                f"--until={conditions.until:g}",
                f"--warmup={conditions.warmup:g}",
                f"--runs={conditions.runs}",
            ]
        )
    shown = output.getvalue().splitlines()[:LINES]
    (GENERATED / "cli_output.txt").write_text("\n".join([*shown, "..."]) + "\n")


if __name__ == "__main__":
    main()
