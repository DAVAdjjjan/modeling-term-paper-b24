"""Спільне для експериментів: зерна, умови прогонів, файли результатів."""

from __future__ import annotations

import json
import math
import os
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from qnet import Estimate

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "models"
RESULTS = ROOT / "results"


class Seeds:
    """Зерна різних експериментів, зокрема похідні (``ANOVA + k``), не збігаються."""

    VERIFICATION = 1026
    RECHECK = 1126
    PILOT = 2026
    ENSEMBLE = 2027
    REPLICATION_PILOT = 2028
    ANOVA = 2036
    REGRESSION_WIDE = 2126
    REGRESSION_MAIN = 2226
    OPTIMIZATION = 3026
    PROPOSALS = 7026
    PERFORMANCE = 5026


@dataclass(frozen=True)
class RunConditions:
    until: float
    warmup: float
    runs: int

    @property
    def observation(self) -> float:
        return self.until - self.warmup


def load_conditions() -> RunConditions:
    return RunConditions(**load("conditions")["chosen"])


def save(name: str, data: Any) -> Path:
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / f"{name}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    return path


def load(name: str) -> Any:
    path = RESULTS / f"{name}.json"
    if not path.exists():
        raise FileNotFoundError(f"{path} ще не створено: спершу запустіть експеримент")
    return json.loads(path.read_text())


def estimate_record(value: Estimate) -> dict[str, float]:
    return {"mean": value.mean, "half_width": value.half_width, "std": value.std}


def round_up(value: float, step: float) -> float:
    return math.ceil(value / step) * step


def parallel_map[T, R](function: Callable[[T], R], items: Sequence[T]) -> list[R]:
    workers = min(len(items), os.cpu_count() or 1)
    chunk = max(1, len(items) // (8 * workers))  # близько восьми порцій на процес
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(function, items, chunksize=chunk))
