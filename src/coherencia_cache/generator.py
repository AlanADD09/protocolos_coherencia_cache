import random
from pathlib import Path

from .cache import Config


def generar_traza(
    archivo: Path,
    procs: int,
    accesos: int,
    p_escritura: float,
    p_compartido: float,
    semilla: int,
    palabras_compartidas: int = 64,
    palabras_privadas: int = 256,
    bloque: int = 32,
) -> None:
    Config(procs, bloque, bloque)
    if accesos <= 0 or palabras_compartidas <= 0 or palabras_privadas <= 0:
        raise ValueError("accesos y tamaños de regiones deben ser positivos")
    if not 0 <= p_escritura <= 1 or not 0 <= p_compartido <= 1:
        raise ValueError("las proporciones de escritura y compartición deben estar entre 0 y 1")
    compartidas = [0x1000 + 4 * i for i in range(palabras_compartidas)]
    privadas = {
        p: [0x10000 * (p + 1) + 4 * i for i in range(palabras_privadas)] for p in range(procs)
    }
    occupied = {address // bloque for address in compartidas}
    for region in privadas.values():
        blocks = {address // bloque for address in region}
        if occupied & blocks:
            raise ValueError(
                "las regiones se solapan en bloques; reduzca región o tamaño de bloque"
            )
        occupied.update(blocks)
    rnd = random.Random(semilla)
    archivo.parent.mkdir(parents=True, exist_ok=True)
    with archivo.open("w", encoding="utf-8") as target:
        target.write(
            f"# procs={procs} accesos={accesos} escrituras={p_escritura} "
            f"compartidos={p_compartido} semilla={semilla}\n"
        )
        for _ in range(accesos):
            processor = rnd.randrange(procs)
            region = compartidas if rnd.random() < p_compartido else privadas[processor]
            address = rnd.choice(region)
            if rnd.random() < p_escritura:
                value = rnd.randint(1, 999)
                target.write(f"P{processor} W 0x{address:04X} {value}\n")
            else:
                target.write(f"P{processor} R 0x{address:04X}\n")


def generar_turnos(archivo: Path, procs: int, escrituras: int, separacion: int) -> None:
    if not 2 <= procs <= 16 or escrituras <= 0 or separacion <= 0 or separacion % 4:
        raise ValueError("procesadores, escrituras o separación inválidos")
    archivo.parent.mkdir(parents=True, exist_ok=True)
    with archivo.open("w", encoding="utf-8") as target:
        target.write(f"# turnos procs={procs} escrituras={escrituras} separacion={separacion}\n")
        for turn in range(escrituras):
            for processor in range(procs):
                address = 0x100 + processor * separacion
                target.write(f"P{processor} W 0x{address:04X} {turn * procs + processor + 1}\n")
