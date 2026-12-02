"""Командний рядок: імітація мережі, описаної у файлі TOML."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from qnet.description import load_network
from qnet.network import Network
from qnet.protocol import step_protocol
from qnet.replication import replicate
from qnet.report import report


def main(argv: Sequence[str] | None = None) -> None:
    parser = _parser()
    args = parser.parse_args(argv)
    if not 0 <= args.warmup < args.until:
        parser.error("потрібно 0 ≤ --warmup < --until")
    try:
        network = load_network(args.model)
        if args.trace:
            _print_protocol(network, args.until, args.seed)
            return
        results = replicate(
            network,
            until=args.until,
            warmup=args.warmup,
            runs=args.runs,
            seed=args.seed,
            workers=args.workers,
        )
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(report(network, results, until=args.until, warmup=args.warmup))


def _print_protocol(network: Network, until: float, seed: int) -> None:
    rows = step_protocol(
        network, until, lambda sim: {"inside": sim.requests_inside}, seed=seed
    )
    for row in rows:
        print(
            f"t = {row['time']:.4g}: {'; '.join(row['events'])} | N = {row['inside']}"
        )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="qnet", description="Імітація мережі масового обслуговування"
    )
    parser.add_argument("model", help="файл TOML з описом мережі")
    parser.add_argument("--until", type=float, required=True, help="час моделювання")
    parser.add_argument("--warmup", type=float, default=0.0, help="перехідний період")
    parser.add_argument(
        "--runs", type=_positive_int, default=1, help="кількість прогонів"
    )
    parser.add_argument("--seed", type=int, default=1, help="зерно генератора")
    parser.add_argument("--workers", type=_positive_int, help="кількість процесів")
    parser.add_argument(
        "--trace", action="store_true", help="вивести протокол подій одного прогону"
    )
    return parser


def _positive_int(text: str) -> int:
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("потрібне ціле число ≥ 1")
    return value
