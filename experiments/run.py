import argparse
import csv
import hashlib
import json
import platform
import sys
import tempfile
from dataclasses import asdict, dataclass
from importlib.metadata import distributions
from pathlib import Path

from coherencia_cache.cache import Config
from coherencia_cache.generator import generar_traza, generar_turnos
from coherencia_cache.metrics import CSV_FIELDS
from coherencia_cache.simulator import Simulator
from coherencia_cache.trace import read_trace

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    semillas: list[int]
    accesos: int
    procesadores_base: int
    cache_bytes: int
    bloque_bytes: int
    escrituras: float
    compartidos_base: float
    compartidos: list[float]
    separaciones: list[int]
    procesadores: list[int]
    escrituras_por_procesador: int

    def validate(self) -> None:
        Config(self.procesadores_base, self.cache_bytes, self.bloque_bytes)
        if len(set(self.semillas)) < 5 or len(set(self.semillas)) != len(self.semillas):
            raise ValueError("se requieren al menos cinco semillas distintas")
        if self.accesos <= 0 or self.escrituras_por_procesador <= 0:
            raise ValueError("la cantidad de accesos debe ser positiva")
        if not self.compartidos or not self.procesadores or not self.separaciones:
            raise ValueError("los ejes de los experimentos no pueden estar vacíos")
        for value in [self.escrituras, self.compartidos_base, *self.compartidos]:
            if not 0 <= value <= 1:
                raise ValueError("las proporciones deben estar entre 0 y 1")
        for processors in self.procesadores:
            Config(processors, self.cache_bytes, self.bloque_bytes)
        if any(value <= 0 or value % 4 for value in self.separaciones):
            raise ValueError("las separaciones deben ser positivas y múltiplos de 4")


@dataclass(frozen=True)
class Job:
    experiment: str
    level: float | int
    seed: int | None
    processors: int
    shared: float

    @property
    def trace_id(self) -> str:
        level = format(self.level, "g")
        seed = "-" if self.seed is None else str(self.seed)
        return f"{self.experiment}_{level}_{seed}"


def jobs(settings: Settings) -> list[Job]:
    return [
        *[
            Job("E1", shared, seed, settings.procesadores_base, shared)
            for shared in settings.compartidos
            for seed in settings.semillas
        ],
        *[
            Job("E2", separation, None, settings.procesadores_base, 0)
            for separation in settings.separaciones
        ],
        *[
            Job("E3", processors, seed, processors, settings.compartidos_base)
            for processors in settings.procesadores
            for seed in settings.semillas
        ],
    ]


def execute(settings: Settings, output: Path) -> None:
    settings.validate()
    output.mkdir(parents=True, exist_ok=True)
    csv_path = output / "experimentos.csv"
    metadata_path = output / "metadatos.json"
    for path in (csv_path, metadata_path, output / "dependencias.txt"):
        if path.exists():
            raise ValueError(f"salida ya existente: {path}; use otro directorio para reproducir")
    source_hashes = {
        str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
        for folder in (ROOT / "src/coherencia_cache", ROOT / "experiments")
        for path in sorted(folder.glob("*.py"))
    }
    metadata: dict[str, object] = {
        "python": platform.python_version(),
        "configuracion": asdict(settings),
        "fuentes_sha256": source_hashes,
    }
    traces = {}
    with tempfile.TemporaryDirectory(prefix="coherencia-trazas-") as temporary:
        for number, job in enumerate(jobs(settings), 1):
            path = Path(temporary) / "traza.txt"
            if job.experiment == "E2":
                generar_turnos(
                    path, job.processors, settings.escrituras_por_procesador, int(job.level)
                )
            else:
                if job.seed is None:
                    raise ValueError("experimento sintético sin semilla")
                generar_traza(
                    path,
                    job.processors,
                    settings.accesos,
                    settings.escrituras,
                    job.shared,
                    job.seed,
                    bloque=settings.bloque_bytes,
                )
            trace_hash = hashlib.sha256(path.read_bytes()).hexdigest()
            accesses = list(read_trace(path, job.processors))
            per_processor = {}
            for protocol in ("MSI", "MESI", "MOESI"):
                simulator = Simulator(
                    Config(job.processors, settings.cache_bytes, settings.bloque_bytes), protocol
                )
                simulator.run(accesses)
                simulator.metrics.append_csv(csv_path, protocol, job.trace_id, job.seed)
                per_processor[protocol] = {
                    "aciertos": simulator.metrics.hits,
                    "fallos": simulator.metrics.misses,
                }
            traces[job.trace_id] = {
                **asdict(job),
                "sha256": trace_hash,
                "accesos": len(accesses),
                "por_procesador": per_processor,
            }
            print(
                f"[{number}/{len(jobs(settings))}] {job.trace_id}: MSI/MESI/MOESI verificados",
                flush=True,
            )
    with csv_path.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    expected = len(jobs(settings)) * 3
    if len(rows) != expected or list(rows[0]) != CSV_FIELDS:
        raise ValueError("el CSV no contiene todas las ejecuciones esperadas")
    metadata["trazas"] = traces
    metadata["ejecuciones"] = expected
    metadata_path.write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    dependencies = sorted(
        f"{dist.metadata['Name']}=={dist.version}"
        for dist in distributions()
        if dist.metadata["Name"] != "coherencia-cache"
    )
    (output / "dependencias.txt").write_text("\n".join(dependencies) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ejecutar los tres experimentos")
    parser.add_argument("--config", type=Path, default=ROOT / "experiments/configuracion.json")
    parser.add_argument("--salida", type=Path, default=ROOT / "results")
    args = parser.parse_args(argv)
    try:
        raw = json.loads(args.config.read_text(encoding="utf-8"))
        execute(Settings(**raw), args.salida)
        return 0
    except (ValueError, OSError, TypeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
