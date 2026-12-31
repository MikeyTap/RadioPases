# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Imagenes que llegan a trozos y no caben en un pase: suma los trozos comprobados de pases cercanos.

Solo se suma cuando el pase analizado trajo trozos de esa imagen. Otro pase cuenta si es del mismo satelite, esta a
menos de DIAS dias y los trozos que comparten son identicos. Lo guardado va por captura: reanalizar no duplica nada."""
import base64
import datetime as dt
import json
from pathlib import Path

from . import config as C

DIAS = 7


def _captura(carpeta):
    """Identificador de la captura a la que pertenece una carpeta de resultados, o None."""
    try:
        return Path(carpeta).resolve().relative_to(C.CAPTURAS.resolve()).parts[0]
    except (ValueError, IndexError):
        return None


def _dia(cid):
    return dt.date.fromisoformat(cid[:10])


def sumar(carpeta, clave, trozos):
    """trozos = {numero: bytes} de UNA imagen en este pase. Devuelve ({numero: bytes} con lo sumado, pases que aportan)."""
    cid = _captura(carpeta)
    if not cid or not trozos:
        return dict(trozos), 1
    ruta = C.DATOS / "imagenes_trozos.json"
    try:
        alm = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        alm = {}
    pases = alm.setdefault(cid.split("_", 2)[-1].upper() + "|" + clave, {})
    pases[cid] = {str(n): base64.b64encode(d).decode() for n, d in trozos.items()}
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(alm), encoding="utf-8")
    union, n_pases = dict(trozos), 1
    for otro in sorted(pases, reverse=True):
        if otro == cid or abs((_dia(otro) - _dia(cid)).days) > DIAS:
            continue
        suyos = {int(n): base64.b64decode(v) for n, v in pases[otro].items()}
        if any(union.get(n, d) != d for n, d in suyos.items()):
            continue
        nuevos = {n: d for n, d in suyos.items() if n not in union}
        if nuevos:
            union.update(nuevos); n_pases += 1
    return union, n_pases
