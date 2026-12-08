import pytest

from coherencia_cache.cli import main
from coherencia_cache.generator import generar_traza, generar_turnos
from coherencia_cache.trace import read_trace


def test_deterministic_trace_and_private_regions(tmp_path):
    x, y = tmp_path / "x.txt", tmp_path / "y.txt"
    for path in (x, y):
        generar_traza(path, 4, 100, 0.30, 0, 42)
    assert x.read_bytes() == y.read_bytes()
    accesses = list(read_trace(x, 4))
    assert len(accesses) == 100
    assert all(access.address // 0x10000 == access.processor + 1 for access in accesses)


@pytest.mark.parametrize("writes,shared,block", [(1.1, 0.2, 32), (0.3, -1, 32), (0.3, 0.2, 131072)])
def test_invalid_generator_parameters(tmp_path, writes, shared, block):
    with pytest.raises(ValueError):
        generar_traza(tmp_path / "bad.txt", 4, 10, writes, shared, 42, bloque=block)
    assert not (tmp_path / "bad.txt").exists()


def test_turn_order_and_generation_cli(tmp_path, capsys):
    path = tmp_path / "turnos.txt"
    generar_turnos(path, 4, 3, 32)
    accesses = list(read_trace(path, 4))
    assert len(accesses) == 12
    assert [access.processor for access in accesses] == [0, 1, 2, 3] * 3
    assert [access.address for access in accesses[:4]] == [0x100, 0x120, 0x140, 0x160]
    assert (
        main(
            ["generar", "--accesos", "10", "--semilla", "42", "--salida", str(tmp_path / "cli.txt")]
        )
        == 0
    )
    assert "semilla=42" in capsys.readouterr().out
