import argparse
import sys
from pathlib import Path

from .cache import Config
from .generator import generar_traza
from .simulator import Simulator, Step
from .trace import read_trace


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Simulador de coherencia MSI, MESI y MOESI")
    result.add_argument("--procs", type=int, default=4)
    result.add_argument("--cache", type=int, default=8192)
    result.add_argument("--bloque", type=int, default=32)
    result.add_argument("--protocolo", choices=("MSI", "MESI", "MOESI"), default="MESI")
    result.add_argument("--modo", choices=("paso", "resumen"), default="resumen")
    result.add_argument("--pausa", action="store_true")
    result.add_argument("--csv", default="resultados.csv")
    result.add_argument("--semilla", type=int)
    result.add_argument("traza")
    return result


def show_step(step: Step) -> None:
    access = step.access
    value = f" = {access.value}" if access.operation == "W" else ""
    print(
        f"[{step.number}] P{access.processor} {access.operation} 0x{access.address:04X}{value} "
        f"{'ACIERTO' if step.hit else 'FALLO'} bus: {step.message or '—'}"
    )
    print(
        "   "
        + " · ".join(
            f"P{p}: {old} → {new}" if old != new else f"P{p}: {old}"
            for p, (old, new) in enumerate(zip(step.before, step.after, strict=True))
        )
    )
    print(f"   dato desde {step.source} = {step.transferred}")
    if step.invalidations:
        print(f"   {step.invalidations} copias invalidadas")
    if step.memory_updates:
        print("   memoria actualizada durante intervención")
    if step.evicted_base is not None:
        action = "writeback" if step.writeback else "descarte"
        print(f"   {action} por reemplazo de 0x{step.evicted_base:04X}")


def show_summary(simulator: Simulator, trace: str) -> None:
    print(f"RESUMEN — {simulator.protocol.name}, traza {trace}")
    totals = simulator.metrics.totals()
    for key, value in totals.items():
        print(f"{key}: {value}" + (" bytes" if key == "trafico_bytes" else ""))
    for p, (hits, misses) in enumerate(
        zip(simulator.metrics.hits, simulator.metrics.misses, strict=True)
    ):
        print(f"P{p}: {hits} aciertos, {misses} fallos, {hits + misses} accesos")
    print(f"Autoverificación: invariantes cumplidas en {totals['accesos']} accesos.")


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if arguments and arguments[0] == "generar":
        return generate(arguments[1:])
    args = parser().parse_args(arguments)
    try:
        if args.pausa and (args.modo != "paso" or not sys.stdin.isatty()):
            raise ValueError("--pausa requiere modo paso y una terminal interactiva")
        simulator = Simulator(Config(args.procs, args.cache, args.bloque), args.protocolo)
        trace = Path(args.traza)
        if args.modo == "paso":
            print(f"Simulador de coherencia · {args.protocolo} · {args.procs} procesadores")
            print(f"Caché: {args.cache} B, bloque {args.bloque} B, correspondencia directa")
            for access in read_trace(trace, args.procs):
                step = simulator.step(access)
                if step is not None:
                    show_step(step)
                if args.pausa:
                    input("Enter para continuar: ")
        else:
            simulator.run(read_trace(trace, args.procs))
            simulator.metrics.append_csv(Path(args.csv), args.protocolo, trace.stem, args.semilla)
        show_summary(simulator, trace.stem)
        return 0
    except (ValueError, OSError, EOFError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Simulación interrumpida por el usuario.", file=sys.stderr)
        return 130


def generate(argv: list[str]) -> int:
    command = argparse.ArgumentParser(description="Generar una traza sintética reproducible")
    command.add_argument("--procs", type=int, default=4)
    command.add_argument("--accesos", type=int, required=True)
    command.add_argument("--escrituras", type=float, default=0.30)
    command.add_argument("--compartidos", type=float, default=0.20)
    command.add_argument("--semilla", type=int, required=True)
    command.add_argument("--bloque", type=int, default=32)
    command.add_argument("--salida", type=Path, required=True)
    args = command.parse_args(argv)
    try:
        generar_traza(
            args.salida,
            args.procs,
            args.accesos,
            args.escrituras,
            args.compartidos,
            args.semilla,
            bloque=args.bloque,
        )
        print(f"Traza generada: {args.salida}; semilla={args.semilla}; accesos={args.accesos}")
        return 0
    except (ValueError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
