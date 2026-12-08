from dataclasses import dataclass, field
from enum import StrEnum


class State(StrEnum):
    M = "M"
    O = "O"  # noqa: E741
    E = "E"
    S = "S"
    I = "I"  # noqa: E741


@dataclass(frozen=True, slots=True)
class Config:
    processors: int = 4
    cache_bytes: int = 8192
    block_bytes: int = 32

    def __post_init__(self) -> None:
        if not 2 <= self.processors <= 16:
            raise ValueError("el número de procesadores debe estar entre 2 y 16")
        if self.block_bytes <= 0 or self.block_bytes % 4:
            raise ValueError("el bloque debe ser positivo y múltiplo de 4 bytes")
        if self.cache_bytes < self.block_bytes or self.cache_bytes % self.block_bytes:
            raise ValueError("la caché debe contener un número entero positivo de bloques")

    @property
    def sets(self) -> int:
        return self.cache_bytes // self.block_bytes


@dataclass(frozen=True, slots=True)
class Location:
    block: int
    index: int
    tag: int
    offset: int
    word: int
    base: int


@dataclass(slots=True)
class Line:
    state: State = State.I
    tag: int = 0
    data: list[int] = field(default_factory=list)


class Cache:
    def __init__(self, config: Config) -> None:
        self.config = config
        self.lines = [Line(data=[0] * (config.block_bytes // 4)) for _ in range(config.sets)]

    def locate(self, address: int) -> Location:
        if address < 0 or address % 4:
            raise ValueError("dirección no negativa y alineada a 4 bytes requerida")
        block, offset = divmod(address, self.config.block_bytes)
        tag, index = divmod(block, self.config.sets)
        return Location(block, index, tag, offset, offset // 4, block * self.config.block_bytes)

    def find(self, address: int) -> Line | None:
        if address < 0 or address % 4:
            raise ValueError("dirección no negativa y alineada a 4 bytes requerida")
        block = address // self.config.block_bytes
        tag, index = divmod(block, self.config.sets)
        line = self.lines[index]
        return line if line.state != State.I and line.tag == tag else None

    def base(self, index: int) -> int:
        return (self.lines[index].tag * self.config.sets + index) * self.config.block_bytes
