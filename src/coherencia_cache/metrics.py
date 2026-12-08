import csv
from pathlib import Path

from .bus import Response
from .protocols import Message

CSV_FIELDS = [
    "protocolo",
    "traza",
    "semilla",
    "accesos",
    "aciertos",
    "fallos",
    "busrd",
    "busrdx",
    "busupgr",
    "intervenciones",
    "invalidaciones",
    "act_memoria",
    "writebacks",
    "trafico_bytes",
]


class Metrics:
    def __init__(self, processors: int, block_bytes: int) -> None:
        self.block_bytes = block_bytes
        self.hits = [0] * processors
        self.misses = [0] * processors
        self.busrd = 0
        self.busrdx = 0
        self.busupgr = 0
        self.interventions = 0
        self.invalidations = 0
        self.memory_updates = 0
        self.writebacks = 0

    def record(
        self, processor: int, hit: bool, message: Message | None, response: Response
    ) -> None:
        (self.hits if hit else self.misses)[processor] += 1
        if message == Message.RD:
            self.busrd += 1
        elif message == Message.RDX:
            self.busrdx += 1
        elif message == Message.UPGR:
            self.busupgr += 1
        self.interventions += int(response.provider is not None)
        self.invalidations += response.invalidations
        self.memory_updates += response.memory_updates

    def totals(self) -> dict[str, int]:
        hits, misses = sum(self.hits), sum(self.misses)
        return {
            "accesos": hits + misses,
            "aciertos": hits,
            "fallos": misses,
            "busrd": self.busrd,
            "busrdx": self.busrdx,
            "busupgr": self.busupgr,
            "intervenciones": self.interventions,
            "invalidaciones": self.invalidations,
            "act_memoria": self.memory_updates,
            "writebacks": self.writebacks,
            "trafico_bytes": (
                (4 + self.block_bytes) * (self.busrd + self.busrdx + self.writebacks)
                + 4 * self.busupgr
            ),
        }

    def row(self, protocol: str, trace: str, seed: int | None) -> dict[str, str | int]:
        return {
            "protocolo": protocol,
            "traza": trace,
            "semilla": "-" if seed is None else seed,
            **self.totals(),
        }

    def append_csv(self, path: Path, protocol: str, trace: str, seed: int | None) -> None:
        populated = path.exists() and path.stat().st_size > 0
        if populated:
            with path.open(newline="", encoding="utf-8") as source:
                if next(csv.reader(source)) != CSV_FIELDS:
                    raise ValueError(f"encabezado CSV incompatible en {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", newline="", encoding="utf-8") as target:
            writer = csv.DictWriter(target, CSV_FIELDS)
            if not populated:
                writer.writeheader()
            writer.writerow(self.row(protocol, trace, seed))
