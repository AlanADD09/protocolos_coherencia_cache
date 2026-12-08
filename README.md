# Simulador de coherencia de caché

Simulador funcional MSI, MESI y MOESI con cachés privadas de correspondencia
directa, bus atómico, valores de palabras y autoverificación después de cada
acceso. No simula tiempos de ejecución.

## 1. Instalar

Requiere Python 3.11 o posterior. La entrega se ejecutó con Python 3.14.4.
El simulador solo usa biblioteca estándar; pruebas y gráficas son extras.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev,experiments]"
simulador --help
```

Para reproducir las versiones exactas usadas en la entrega, con Python 3.14.4:

```bash
python -m pip install -r results/dependencias.txt
```

Para usar únicamente el simulador basta `python -m pip install -e .`.
No requiere compilar código nativo del proyecto. También se puede invocar
como `python -m coherencia_cache`.

## 2. Ejecutar una traza

```bash
simulador --procs 3 --cache 1024 --bloque 32 --protocolo MESI --modo paso tests/traces/t1.txt
simulador --procs 3 --cache 1024 --bloque 32 --protocolo MOESI --modo resumen --csv resultados.csv tests/traces/t1.txt
```

Paso imprime cada acceso sin pausa y no escribe CSV. Para avanzar con Enter,
agregar `--pausa`; requiere terminal interactiva. Resumen agrega una fila por
ejecución y escribe el encabezado solo al crear el CSV. Por defecto usa
`resultados.csv`. Un encabezado incompatible provoca error.

Parámetros en bytes: caché positiva, múltiplo del bloque; bloque positivo,
múltiplo de 4; entre 2 y 16 procesadores. No se exige potencia de dos.

Formato de entrada:

```text
# procesador operación dirección [valor]
P0 R 0x0040
P1 W 0x0040 25
P2 R 0x0044
```

R no lleva valor; W requiere entero decimal. Las direcciones son hexadecimales
no negativas y alineadas a 4 bytes. Se ignoran comentarios que empiezan con
`#` y líneas vacías. La traza se procesa en orden; no se vacían las cachés al
terminar. Una lectura se compara contra el último valor escrito, no contra
una memoria que puede estar desactualizada en M/O.

Los errores muestran la línea o el acceso y terminan con código 2.
Una ejecución fallida no agrega una fila CSV. Interrupción de teclado termina
con código 130.

## 3. Generar una traza

```bash
simulador generar --procs 8 --accesos 100000 --escrituras 0.30 --compartidos 0.20 --semilla 42 --salida e3.txt
simulador --procs 8 --protocolo MOESI --semilla 42 --csv resultados.csv e3.txt
```

Las proporciones se expresan entre 0 y 1. La misma semilla y parámetros producen
los mismos accesos. En una ejecución sintética se debe pasar `--semilla` al
simulador para registrarla en el CSV; sin esa opción queda `-`.

Regiones del ejemplo: 64 palabras compartidas desde `0x1000` y 256 palabras
privadas por procesador desde `0x10000 * (p + 1)`. `--bloque` en el generador
valida que las regiones no compartan bloques; debe coincidir con el simulador.

## 4. Validar y reproducir experimentos

```bash
python -m pytest -q
ruff check src tests experiments
ruff format --check src tests experiments
python experiments/run.py --config experiments/configuracion.json --salida results/reproduccion
python experiments/plot.py --entrada results/reproduccion/experimentos.csv
```

La configuración ejecuta 132 corridas: E1 (60), E2 (12), E3 (60), siempre con
autoverificación. E1/E3 usan 100 000 accesos y semillas 11, 22, 33, 44 y 55.
E2 usa 1 000 escrituras por cada uno de cuatro procesadores y no es aleatorio.
Cada traza se reutiliza para MSI/MESI/MOESI.

El directorio de salida debe ser nuevo: el ejecutor rechaza archivos existentes
para evitar mezclar corridas. Las trazas sintéticas se generan temporalmente y se
eliminan al finalizar; sus parámetros y SHA-256 se conservan en metadatos.
Se pueden regenerar exactamente. Los resultados de entrega no se sobrescriben.

En cada directorio de resultados se guardan:

| Archivo | Contenido |
|---|---|
| `experimentos.csv` | Una fila por ejecución, encabezado de 14 campos del enunciado |
| `metadatos.json` | Configuración, semillas, hashes de trazas/código y métricas por procesador |
| `estadisticas.csv` | Promedio y desviación estándar muestral por configuración |
| `dependencias.txt` | Versiones del entorno de ejecución |
| `figuras/` | Ocho gráficas derivadas directamente del CSV |

Si una ejecución se interrumpe, el CSV parcial no representa una entrega completa;
se debe repetir en un directorio nuevo. El graficador rechaza duplicados,
ejecuciones faltantes y semillas incompatibles.

Tráfico:

```text
(4 + bloque_bytes) * (busrd + busrdx + writebacks) + 4 * busupgr
```

Las intervenciones no suman otra transferencia; S/O con escritura es acierto,
aunque envíe BusUpgr. Los desalojos no son invalidaciones.