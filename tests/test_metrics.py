import csv

import pytest

from coherencia_cache.cache import Config
from coherencia_cache.simulator import Simulator
from coherencia_cache.trace import Access, Operation


def test_csv_append_header_and_exact_traffic(tmp_path):
    simulator = Simulator(Config(2, 1024, 32), "MSI")
    simulator.run([Access(0, Operation.READ, 0x40), Access(0, Operation.WRITE, 0x40, 8)])
    path = tmp_path / "resultados.csv"
    for protocol in ("MSI", "MESI"):
        simulator.metrics.append_csv(path, protocol, "t2", None)
    with path.open() as source:
        rows = list(csv.DictReader(source))
    assert len(rows) == 2 and len(rows[0]) == 14
    assert rows[0]["trafico_bytes"] == "40"
    assert rows[0]["semilla"] == "-"


def test_incompatible_csv_not_modified(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("no,compatible\n")
    simulator = Simulator(Config(), "MESI")
    with pytest.raises(ValueError, match="incompatible"):
        simulator.metrics.append_csv(path, "MESI", "t1", None)
    assert path.read_text() == "no,compatible\n"
