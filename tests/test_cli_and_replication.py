from pathlib import Path

import pytest

from qnet import Exponential, Network, Route, ServiceSystem, Source, replicate
from qnet.cli import main

MODELS = Path(__file__).parents[1] / "models"


def test_cli_prints_report(capsys):
    main(
        [
            str(MODELS / "trace_blocking.toml"),
            "--until",
            "10",
            "--runs",
            "2",
            "--workers",
            "1",
        ]
    )
    output = capsys.readouterr().out
    assert "Протокол блокування" in output
    assert "СМО D1" in output


def test_cli_reports_missing_file():
    with pytest.raises(SystemExit):
        main(["no-such-model.toml", "--until", "10"])


def test_parallel_and_sequential_replications_agree():
    network = Network(
        "M/M/1",
        (Source("S", Exponential(2.0), [Route("D")]),),
        (ServiceSystem("D", Exponential(1.0), [Route("out")]),),
    )
    sequential = replicate(network, until=200, runs=3, seed=1, workers=1)
    parallel = replicate(network, until=200, runs=3, seed=1, workers=2)
    assert sequential == parallel


def test_cli_reports_runs_without_finished_requests(capsys):
    main([str(MODELS / "conveyor.toml"), "--until=0.3", "--runs=2", "--workers=1"])
    assert "nan" in capsys.readouterr().out


def test_cli_prints_event_protocol(capsys):
    main([str(MODELS / "trace_blocking.toml"), "--until=1", "--trace"])
    lines = capsys.readouterr().out.splitlines()
    assert lines[0] == "t = 0: S.Надходження (вихід); S → D1 | N = 1"
    assert lines[1].startswith("t = 1: ")
