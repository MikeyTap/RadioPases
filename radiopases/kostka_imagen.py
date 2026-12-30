# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Imagenes SSDV de KOSTKA (9600 Bd G3RUH): paquetes de 196 bytes, Reed-Solomon + CRC32.

El lector es el general (ssdv.py); aqui solo se dice su indicativo y su largo, que ayudan con señal debil."""
from . import ssdv

FORMATO = ssdv.Formato(b"\x55\x66\xce\x63\xfa\x1c", 196)          # SSDV, indicativo OK0KST


def analizar(z, carpeta, rel, log=print, progreso=lambda p: None):
    """Busca, verifica y guarda las imagenes. None si no hay ninguna."""
    paquetes, detectados = ssdv.buscar_paquetes(z, FORMATO, log=log, progreso=progreso, nombre="KOSTKA imagen")
    if not paquetes:
        return {"imagenes": [], "detectados": detectados} if detectados else None
    return ssdv.guardar(paquetes, detectados, carpeta, rel, log=log, nombre="KOSTKA imagen")
