# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
# Formato adaptado de AMSAT EA (CC BY 4.0), modificado, y de HADESx-Decoder de N6RFM (MIT). Ver CREDITOS.md.
"""Voz CODEC2 700C de SO-127 (HADES-SA).

Cada paquete dura 0,4 s: sincronia, largo 0x25, tipo 0xB3, numero y 35 bytes mezclados con una clave fija (del
decodificador de AMSAT EA, CC BY 4.0). Trae 10 tramas de 28 bits. NO tiene suma de comprobacion: los errores de
recepcion se oyen como ruido o palabras deformadas. Se decodifica con c2dec (viene con radioconda)."""
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path
import numpy as np

CLAVE = bytes.fromhex("ed15d53b3470e0fded8390dbaa2e25d65e814186bd67795d70a113ce500c19cafb440d")
DUR_PAQUETE = 0.4
MUESTRAS = 3200                                  # 0,4 s a 8000 Hz


def c2dec():
    """Ruta de c2dec o None."""
    for p in (Path(sys.base_prefix) / "Library" / "bin" / "c2dec.exe", Path(r"C:\ProgramData\radioconda\Library\bin\c2dec.exe")):
        if p.is_file():
            return str(p)
    return shutil.which("c2dec")


def tramas(carga):
    """Los 35 bytes de un paquete -> 40 bytes (10 tramas de 28 bits, cada una en 4 bytes) como las pide c2dec."""
    bits = np.unpackbits(np.frombuffer(bytes(a ^ b for a, b in zip(carga, CLAVE)), np.uint8))
    return b"".join(np.packbits(np.r_[bits[i * 28:(i + 1) * 28], np.zeros(4, np.uint8)]).tobytes() for i in range(10))


def a_wav(grupos, ruta):
    """grupos = [[carga de 35 bytes o None (paquete perdido), ...], ...]. Devuelve segundos escritos, o 0 sin c2dec."""
    prog = c2dec()
    if not prog or not grupos:
        return 0.0
    pcm = []
    with tempfile.TemporaryDirectory(prefix="rp_voz_") as tmp:
        ent, sal = Path(tmp) / "v.bin", Path(tmp) / "v.raw"
        for g in grupos:
            ent.write_bytes(b"".join(tramas(c if c is not None else bytes(35)) for c in g))
            subprocess.run([prog, "700C", str(ent), str(sal)], check=True, capture_output=True, timeout=120)
            y = np.frombuffer(sal.read_bytes(), np.int16).copy()
            for i, c in enumerate(g):
                if c is None:                    # lo que no llego se deja en silencio
                    y[i * MUESTRAS:(i + 1) * MUESTRAS] = 0
            pcm += [y, np.zeros(8000, np.int16)]
    y = np.concatenate(pcm[:-1])
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(y.tobytes())
    return round(len(y) / 8000, 1)
