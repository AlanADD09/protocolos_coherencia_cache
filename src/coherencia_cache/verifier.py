from .cache import Cache, State
from .memory import Memory


class CoherenceError(ValueError):
    pass


class Verifier:
    def __init__(self, caches: list[Cache], memory: Memory) -> None:
        self.caches = caches
        self.memory = memory
        self.reference: dict[int, int] = {}

    def fail(self, number: int, base: int, invariant: str) -> None:
        states = " · ".join(
            f"P{p}: {line.state if (line := cache.find(base)) else State.I}"
            for p, cache in enumerate(self.caches)
        )
        raise CoherenceError(f"Acceso {number}, bloque 0x{base:04X}: {invariant}. {states}")

    def check(self, number: int, base: int) -> None:
        copies = [line for cache in self.caches if (line := cache.find(base)) is not None]
        if any(line.state in (State.M, State.E) for line in copies) and len(copies) != 1:
            self.fail(number, base, "invariante de un solo escritor")
        owners = [line for line in copies if line.state == State.O]
        if len(owners) > 1 or (
            owners and any(line.state not in (State.O, State.S) for line in copies)
        ):
            self.fail(number, base, "invariante de un solo dueño")
        expected = [
            self.reference.get(base + offset, 0) for offset in range(0, self.memory.block_bytes, 4)
        ]
        if any(line.data != expected for line in copies):
            self.fail(number, base, "invariante de copias al día")
        if not any(line.state in (State.M, State.O) for line in copies):
            if self.memory.block(base) != expected:
                self.fail(number, base, "invariante de memoria al día sin dueño")

    def check_read(self, number: int, address: int, value: int) -> None:
        if value != self.reference.get(address, 0):
            base = address // self.memory.block_bytes * self.memory.block_bytes
            self.fail(number, base, "invariante de lectura correcta")
