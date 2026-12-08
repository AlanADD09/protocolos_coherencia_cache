import argparse
import csv
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from coherencia_cache.metrics import CSV_FIELDS  # noqa: E402

PROTOCOLS = ("MSI", "MESI", "MOESI")
METRICS = (
    "aciertos",
    "fallos",
    "busrd",
    "busrdx",
    "busupgr",
    "mensajes",
    "intervenciones",
    "invalidaciones",
    "act_memoria",
    "writebacks",
    "trafico_bytes",
    "mensajes_por_1000",
    "invalidaciones_por_1000",
)
STAT_FIELDS = ["experimento", "nivel", "protocolo", "metrica", "n", "promedio", "desviacion"]


def aggregate(path: Path, metadata_path: Path) -> list[dict[str, str | float | int]]:
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    traces = metadata["trazas"]
    groups: dict[tuple[str, float, str, str], list[float]] = defaultdict(list)
    seen = set()
    with path.open(encoding="utf-8", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != CSV_FIELDS:
            raise ValueError("encabezado CSV incompatible")
        for row in reader:
            trace_id, protocol = row["traza"], row["protocolo"]
            if trace_id not in traces or protocol not in PROTOCOLS:
                raise ValueError("traza o protocolo desconocido en CSV")
            key = (trace_id, protocol)
            if key in seen:
                raise ValueError("ejecución duplicada en CSV")
            seen.add(key)
            info = traces[trace_id]
            totals = {field: int(row[field]) for field in CSV_FIELDS[3:]}
            if totals["accesos"] != info["accesos"] or totals["accesos"] <= 0:
                raise ValueError("cantidad de accesos incompatible con metadatos")
            expected_seed = "-" if info["seed"] is None else str(info["seed"])
            if row["semilla"] != expected_seed:
                raise ValueError("semilla incompatible con metadatos")
            totals["mensajes"] = totals["busrd"] + totals["busrdx"] + totals["busupgr"]
            values: dict[str, float | int] = dict(totals)
            values["mensajes_por_1000"] = totals["mensajes"] * 1000 / totals["accesos"]
            values["invalidaciones_por_1000"] = totals["invalidaciones"] * 1000 / totals["accesos"]
            for metric in METRICS:
                groups[(info["experiment"], info["level"], protocol, metric)].append(values[metric])
    if seen != {(trace, protocol) for trace in traces for protocol in PROTOCOLS}:
        raise ValueError("faltan ejecuciones en CSV")
    result = []
    for (experiment, level, protocol, metric), values in sorted(groups.items()):
        expected_n = 1 if experiment == "E2" else len(metadata["configuracion"]["semillas"])
        if len(values) != expected_n:
            raise ValueError("número de repeticiones incorrecto")
        result.append(
            {
                "experimento": experiment,
                "nivel": level,
                "protocolo": protocol,
                "metrica": metric,
                "n": len(values),
                "promedio": statistics.mean(values),
                "desviacion": statistics.stdev(values) if len(values) > 1 else 0.0,
            }
        )
    return result


def plots(path: Path) -> None:
    metadata_path = path.parent / "metadatos.json"
    rows = aggregate(path, metadata_path)
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    config = metadata["configuracion"]
    with (path.parent / "estadisticas.csv").open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, STAT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    figures = path.parent / "figuras"
    figures.mkdir(exist_ok=True)
    specifications = [
        ("E1", "mensajes", "Mensajes en el bus", "mensajes"),
        ("E1", "trafico_bytes", "Tráfico total", "bytes"),
        ("E2", "fallos", "Fallos de escritura", "fallos"),
        ("E2", "invalidaciones", "Copias invalidadas", "invalidaciones"),
        ("E2", "intervenciones", "Intervenciones", "intervenciones"),
        ("E2", "trafico_bytes", "Tráfico total", "bytes"),
        ("E3", "mensajes_por_1000", "Mensajes por 1 000 accesos", "mensajes / 1 000 accesos"),
        (
            "E3",
            "invalidaciones_por_1000",
            "Invalidaciones por 1 000 accesos",
            "invalidaciones / 1 000 accesos",
        ),
    ]
    for experiment, metric, title, unit in specifications:
        fig, ax = plt.subplots(figsize=(10, 6))
        levels = sorted({float(row["nivel"]) for row in rows if row["experimento"] == experiment})
        for p, protocol in enumerate(PROTOCOLS):
            selected = sorted(
                (
                    row
                    for row in rows
                    if row["experimento"] == experiment
                    and row["metrica"] == metric
                    and row["protocolo"] == protocol
                ),
                key=lambda row: float(row["nivel"]),
            )
            means = [float(row["promedio"]) for row in selected]
            errors = [float(row["desviacion"]) for row in selected]
            if experiment == "E3":
                ax.errorbar(levels, means, yerr=errors, marker="o", capsize=4, label=protocol)
            else:
                positions = [index + (p - 1) * 0.25 for index in range(len(levels))]
                ax.bar(
                    positions,
                    means,
                    width=0.25,
                    label=protocol,
                    yerr=errors if experiment == "E1" else None,
                    capsize=3,
                )
        if experiment != "E3":
            labels = [
                f"{level * 100:g} %" if experiment == "E1" else f"{level:g}" for level in levels
            ]
            ax.set_xticks(range(len(levels)), labels)
        else:
            ax.set_xticks(levels)
        ax.set_xlabel(
            {
                "E1": "Accesos a datos compartidos (%)",
                "E2": "Separación entre variables (bytes)",
                "E3": "Procesadores",
            }[experiment]
        )
        ax.set_ylabel(unit)
        ax.set_title(f"{experiment}: {title}")
        ax.legend()
        ax.grid(axis="y", alpha=0.2)
        footer = f"Caché {config['cache_bytes']} B; bloque {config['bloque_bytes']} B; " + (
            f"{config['escrituras_por_procesador']} escrituras/procesador; sin azar."
            if experiment == "E2"
            else f"{config['accesos']} accesos; escrituras {config['escrituras']:.0%}; "
            f"semillas {config['semillas']}; barras: desviación estándar muestral."
        )
        if experiment in ("E1", "E2"):
            footer += f"\nProcesadores: {config['procesadores_base']}."
        else:
            footer += f"\nCompartidos: {config['compartidos_base']:.0%}."
        fig.text(0.5, 0.025, footer, ha="center", fontsize=8)
        fig.tight_layout(rect=(0, 0.10, 1, 1))
        fig.savefig(figures / f"{experiment.lower()}_{metric}.png", dpi=150)
        plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generar estadísticas y gráficas desde CSV")
    parser.add_argument("--entrada", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        plots(args.entrada)
        return 0
    except (ValueError, OSError, KeyError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
