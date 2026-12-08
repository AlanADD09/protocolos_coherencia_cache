from dataclasses import dataclass
from enum import StrEnum

from .cache import State
from .trace import Operation


class Message(StrEnum):
    RD = "BusRd"
    RDX = "BusRdX"
    UPGR = "BusUpgr"


@dataclass(frozen=True, slots=True)
class Protocol:
    name: str

    def __post_init__(self) -> None:
        if self.name not in ("MSI", "MESI", "MOESI"):
            raise ValueError(f"protocolo no implementado: {self.name}")

    def request(self, state: State, operation: Operation) -> Message | None:
        if state == State.I:
            return Message.RD if operation == Operation.READ else Message.RDX
        if operation == Operation.WRITE and state in (State.S, State.O):
            return Message.UPGR
        return None

    def fill(self, operation: Operation, shared: bool) -> State:
        if operation == Operation.WRITE:
            return State.M
        return State.E if self.name != "MSI" and not shared else State.S

    def snoop(self, state: State, message: Message) -> State:
        if message == Message.UPGR and state in (State.M, State.E):
            raise ValueError(f"BusUpgr observado sobre copia exclusiva {state}")
        if message in (Message.RDX, Message.UPGR):
            return State.I
        if self.name == "MOESI" and state in (State.M, State.O):
            return State.O
        return State.S

    @property
    def updates_memory(self) -> bool:
        return self.name != "MOESI"
