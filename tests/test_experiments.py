import csv
import json
import statistics
from pathlib import Path

import pytest

from experiments.plot import aggregate
from experiments.run import Settings, execute, jobs

ROOT = Path(__file__).resolve().parents[1]


def settings():
    values = json.loads((ROOT / "experiments/configuracion.json").read_text())
    values["accesos"] = 25
    values["escrituras_por_procesador"] = 3
    values["compartidos"] = [0.20]
    values["separaciones"] = [4, 32]
    values["procesadores"] = [2]
    return Settings(**values)


def test_experiment_matrix_has_required_run_count():
    full = Settings(**json.loads((ROOT / "experiments/configuracion.json").read_text()))
    full.validate()
    assert len(jobs(full)) * 3 == 132


def test_small_matrix_reproducible_and_statistics_are_sample_based(tmp_path):
    x, y = tmp_path / "x", tmp_path / "y"
    execute(settings(), x)
    execute(settings(), y)
    assert (x / "experimentos.csv").read_bytes() == (y / "experimentos.csv").read_bytes()
    assert json.loads((x / "metadatos.json").read_text()) == json.loads(
        (y / "metadatos.json").read_text()
    )
    stats = aggregate(x / "experimentos.csv", x / "metadatos.json")
    target = next(
        row
        for row in stats
        if row["experimento"] == "E1"
        and row["protocolo"] == "MSI"
        and row["metrica"] == "trafico_bytes"
    )
    with (x / "experimentos.csv").open() as source:
        values = [
            int(row["trafico_bytes"])
            for row in csv.DictReader(source)
            if row["traza"].startswith("E1") and row["protocolo"] == "MSI"
        ]
    assert target["n"] == 5
    assert target["promedio"] == statistics.mean(values)
    assert target["desviacion"] == statistics.stdev(values)
    assert all(
        row["n"] == 1 and row["desviacion"] == 0 for row in stats if row["experimento"] == "E2"
    )
    with pytest.raises(ValueError, match="existente"):
        execute(settings(), x)


def test_duplicate_runs_rejected(tmp_path):
    execute(settings(), tmp_path)
    path = tmp_path / "experimentos.csv"
    lines = path.read_text().splitlines()
    with path.open("a") as target:
        target.write(lines[1] + "\n")
    with pytest.raises(ValueError, match="duplicada"):
        aggregate(path, tmp_path / "metadatos.json")
