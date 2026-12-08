import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class Operation(StrEnum):
    READ = "R"
    WRITE = "W"


@dataclass(frozen=True, slots=True)
class Access:
    processor: int
    operation: Operation
    address: int
    value: int | None = None

    def validate(self, processors: int) -> None:
        if not 0 <= self.processor < processors:
            raise ValueError(f"procesador P{self.processor} inexistente")
        if self.address < 0 or self.address % 4:
            raise ValueError("dirección no negativa y alineada a 4 bytes requerida")
        if self.operation not in (Operation.READ, Operation.WRITE):
            raise ValueError("operación debe ser R o W")
        if (self.operation == Operation.WRITE) != (self.value is not None):
            raise ValueError("solo las escrituras requieren un valor entero")


def parse_trace(lines: Iterable[str], processors: int) -> Iterator[Access]:
    for number, line in enumerate(lines, 1):
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        try:
            fields = text.split()
            if len(fields) not in (3, 4):
                raise ValueError(
                    "se requieren procesador, operación, dirección y valor solo para W"
                )
            if re.fullmatch(r"P[0-9]+", fields[0]) is None:
                raise ValueError("procesador debe tener formato P0, P1, ...")
            if fields[1] not in ("R", "W"):
                raise ValueError("operación debe ser R o W")
            if re.fullmatch(r"0[xX][0-9a-fA-F]+", fields[2]) is None:
                raise ValueError("dirección debe ser hexadecimal con prefijo 0x")
            if len(fields) == 4 and re.fullmatch(r"[+-]?[0-9]+", fields[3]) is None:
                raise ValueError("valor debe ser un entero decimal")
            access = Access(
                int(fields[0][1:]),
                Operation(fields[1]),
                int(fields[2], 16),
                int(fields[3]) if len(fields) == 4 else None,
            )
            access.validate(processors)
        except ValueError as error:
            raise ValueError(f"Línea {number}: {error}") from error
        yield access


def read_trace(path: Path, processors: int) -> Iterator[Access]:
    with path.open(encoding="utf-8") as source:
        yield from parse_trace(source, processors)
