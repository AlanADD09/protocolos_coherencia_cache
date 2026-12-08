from dataclasses import dataclass

from .cache import Cache, State
from .memory import Memory
from .protocols import Message, Protocol


@dataclass(slots=True)
class Response:
    shared: bool = False
    data: list[int] | None = None
    provider: int | None = None
    invalidations: int = 0
    memory_updates: int = 0


class Bus:
    def __init__(self, caches: list[Cache], memory: Memory, protocol: Protocol) -> None:
        self.caches = caches
        self.memory = memory
        self.protocol = protocol

    def transact(self, sender: int, base: int, message: Message) -> Response:
        copies = [
            (p, line)
            for p, cache in enumerate(self.caches)
            if p != sender and (line := cache.find(base)) is not None
        ]
        owners = [(p, line) for p, line in copies if line.state in (State.M, State.O)]
        if len(owners) > 1:
            raise ValueError("el bus encontró más de un proveedor de datos")
        response = Response(shared=bool(copies))
        if message != Message.UPGR:
            if owners:
                response.provider, owner = owners[0]
                response.data = owner.data.copy()
                if self.protocol.updates_memory:
                    self.memory.write_block(base, response.data)
                    response.memory_updates = 1
            else:
                response.data = self.memory.block(base)
        for _, line in copies:
            new_state = self.protocol.snoop(line.state, message)
            if new_state == State.I:
                response.invalidations += 1
            line.state = new_state
        return response
