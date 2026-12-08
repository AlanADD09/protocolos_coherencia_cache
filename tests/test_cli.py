import csv
from pathlib import Path

from coherencia_cache.cli import main

TRACES = Path(__file__).parent / "traces"


def test_step_and_summary_agree_without_pause(tmp_path, capsys):
    base = ["--procs", "3", "--cache", "1024", "--protocolo", "MESI"]
    assert main([*base, "--modo", "paso", str(TRACES / "t1.txt")]) == 0
    step_output = capsys.readouterr().out
    assert "[8]" in step_output and "P0: I → E" in step_output
    output = tmp_path / "resultados.csv"
    assert main([*base, "--csv", str(output), str(TRACES / "t1.txt")]) == 0
    summary = capsys.readouterr().out
    assert step_output.split("RESUMEN")[1] == summary.split("RESUMEN")[1]
    with output.open() as source:
        assert list(csv.DictReader(source))[0]["trafico_bytes"] == "220"


def test_bad_trace_does_not_write_success(tmp_path, capsys):
    trace, output = tmp_path / "bad.txt", tmp_path / "result.csv"
    trace.write_text("P0 R 0x40\nP0 W 0x40\n")
    assert main(["--csv", str(output), str(trace)]) == 2
    assert not output.exists()
    assert "Línea 2" in capsys.readouterr().err


def test_pause_requires_interactive_step(capsys):
    assert main(["--pausa", str(TRACES / "t1.txt")]) == 2
    assert "terminal interactiva" in capsys.readouterr().err
