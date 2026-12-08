from collections.abc import Iterable
from dataclasses import dataclass

from .bus import Bus, Response
from .cache import Cache, Config, State
from .memory import Memory
from .metrics import Metrics
from .protocols import Message, Protocol
from .trace import Access, Operation
from .verifier import Verifier


@dataclass(frozen=True, slots=True)
class Step:
    number: int
    access: Access
    hit: bool
    message: Message | None
    before: tuple[State, ...]
    after: tuple[State, ...]
    source: str
    transferred: int
    value: int
    invalidations: int
    memory_updates: int
    evicted_base: int | None
    writeback: bool


class Simulator:
    def __init__(self, config: Config, protocol: str) -> None:
        self.config = config
        self.protocol = Protocol(protocol)
        self.caches = [Cache(config) for _ in range(config.processors)]
        self.memory = Memory(config.block_bytes)
        self.bus = Bus(self.caches, self.memory, self.protocol)
        self.verifier = Verifier(self.caches, self.memory)
        self.metrics = Metrics(config.processors, config.block_bytes)
        self.number = 0

    def states(self, base: int) -> tuple[State, ...]:
        return tuple(line.state if (line := cache.find(base)) else State.I for cache in self.caches)

    def step(self, access: Access, detail: bool = True) -> Step | None:
        access.validate(self.config.processors)
        self.number += 1
        cache = self.caches[access.processor]
        location = cache.locate(access.address)
        line = cache.lines[location.index]
        hit = line.state != State.I and line.tag == location.tag
        before = self.states(location.base) if detail else ()
        evicted_base = None
        writeback = False
        if not hit and line.state != State.I:
            evicted_base = cache.base(location.index)
            if line.state in (State.M, State.O):
                self.memory.write_block(evicted_base, line.data)
                self.metrics.writebacks += 1
                writeback = True
            line.state = State.I
        message = self.protocol.request(line.state if hit else State.I, access.operation)
        response = Response()
        if message is not None:
            try:
                response = self.bus.transact(access.processor, location.base, message)
            except ValueError as error:
                self.verifier.fail(self.number, location.base, str(error))
        if not hit:
            if response.data is None:
                self.verifier.fail(self.number, location.base, "fallo sin respuesta de datos")
            else:
                line.data = response.data.copy()
            line.tag = location.tag
            line.state = self.protocol.fill(access.operation, response.shared)
        transferred = line.data[location.word]
        if access.operation == Operation.WRITE:
            if access.value is None:
                raise ValueError("escritura sin valor")
            line.data[location.word] = access.value
            line.state = State.M
            self.verifier.reference[access.address] = access.value
        else:
            self.verifier.check_read(self.number, access.address, transferred)
        self.verifier.check(self.number, location.base)
        if evicted_base is not None:
            self.verifier.check(self.number, evicted_base)
        self.metrics.record(access.processor, hit, message, response)
        if not detail:
            return None
        source = (
            f"caché P{response.provider}"
            if response.provider is not None
            else "local"
            if hit
            else "memoria"
        )
        return Step(
            self.number,
            access,
            hit,
            message,
            before,
            self.states(location.base),
            source,
            transferred,
            line.data[location.word],
            response.invalidations,
            response.memory_updates,
            evicted_base,
            writeback,
        )

    def run(self, accesses: Iterable[Access], capture: bool = False) -> list[Step]:
        results = []
        for access in accesses:
            result = self.step(access, detail=capture)
            if result is not None:
                results.append(result)
        return results
