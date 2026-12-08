import pytest

from coherencia_cache.trace import Operation, parse_trace


def test_comments_and_accesses():
    accesses = list(parse_trace(["# comentario", "", "P0 R 0x40", "P1 W 0x44 -25"], 2))
    assert len(accesses) == 2
    assert accesses[0].operation == Operation.READ
    assert accesses[1].value == -25


@pytest.mark.parametrize(
    "line",
    [
        "P0 W 0x40",
        "P0 X 0x40",
        "P2 R 0x40",
        "P0 R 0x41",
        "P0 R 64",
        "P0 R 0x40 1",
        "P0 W 0x40 abc",
        "P-1 R 0x40",
    ],
)
def test_invalid_line_reports_number(line):
    with pytest.raises(ValueError, match="Línea 2"):
        list(parse_trace(["# cabecera", line], 2))
