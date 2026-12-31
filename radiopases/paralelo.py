# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Reparte entre los nucleos del computador un trabajo hecho de piezas independientes.

La funcion debe estar a nivel de modulo y cada tarea debe llevar solo su trozo de señal. Si no se pueden abrir
procesos, lo que falte se hace en este, uno por uno: el resultado es el mismo, solo mas lento."""
import os
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool

NUCLEOS = max(1, min(8, (os.cpu_count() or 2) - 2))       # se dejan libres para la app y el sistema


def repartir(funcion, tareas):
    """Entrega funcion(*tarea) de cada tarea, en el mismo orden."""
    tareas = list(tareas)
    hechas = 0
    if NUCLEOS > 1 and len(tareas) > 1:
        try:
            with ProcessPoolExecutor(min(NUCLEOS, len(tareas))) as procesos:
                for r in procesos.map(funcion, *zip(*tareas)):
                    hechas += 1
                    yield r
        except (BrokenProcessPool, OSError):
            pass
    for t in tareas[hechas:]:
        yield funcion(*t)
