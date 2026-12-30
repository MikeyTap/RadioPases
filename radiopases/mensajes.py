# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Busca mensajes de texto dentro de las tramas ya comprobadas de cualquier satélite.

Solo mira tramas de decodificadores que verifican CRC o corrección de errores: lo que no pasó la comprobación no se
presenta como recibido. MARINA tiene su propio lector de mensajes y no se repite aquí."""
import re
import struct

SECCIONES = ("usp", "geoscan", "iqfsk", "tmicrosat", "nightjar", "cubebel", "ootb", "canvas", "uvsq", "funcube",
             "optisat", "so127", "kostka", "grsat")
DE_TERCEROS = ("kostka",)                 # repetidores: el texto lo escribe otra estación, no el satélite
TROZO = re.compile(r"[\x20-\x7e\r\n\t¡-ÿЀ-ӿ]{16,}")
# traducciones revisadas de los mensajes que ya se han recibido; uno nuevo sale solo en su idioma
TRADUCCIONES = {"HAPPYBIRTHDAYTOME": "¡Feliz cumpleaños para mí!", "HELLOTHISISNIGHTJAR": "Hola, soy Nightjar."}


def _limpiar(t):
    """Quita las líneas vacías de los extremos y los espacios finales, sin tocar el sangrado (hay dibujos de texto)."""
    lineas = [x.rstrip() for x in t.replace("\r\n", "\n").replace("\r", "\n").expandtabs(4).split("\n")]
    while lineas and not lineas[0]:
        lineas.pop(0)
    while lineas and not lineas[-1]:
        lineas.pop()
    return "\n".join(lineas)


def _parece_texto(t):
    """¿Es algo escrito para leer? Pide letras variadas, espacios y al menos una palabra."""
    letras = [c for c in t.lower() if c.isalpha()]
    return (len(letras) >= 8 and len(set(letras)) >= 6 and " " in t.strip()
            and re.search(r"[^\W\d_]{3,}", t) is not None and len(letras) >= 0.25 * len("".join(t.split())))


def extraer(d):
    """Texto legible dentro de una trama (bytes), o None."""
    if len(d) > 24 and d[16:18] == b"\xba\xab":              # trama USP de SPUTNIX con bloque de texto
        largo = struct.unpack_from("<H", d, 22)[0]
        t = _limpiar(d[24:24 + largo].decode("utf-8", "replace"))
        return t or None
    partes = [_limpiar(m) for m in TROZO.findall(d.decode("utf-8", "replace"))]
    partes = [p for p in partes if _parece_texto(p)]
    return "\n".join(partes) or None


def traduccion(texto):
    return TRADUCCIONES.get("".join(c for c in texto.upper() if c.isalpha()), "")


def _tramas(o):
    if isinstance(o, dict):
        if isinstance(o.get("hex"), str):
            yield o
        for v in o.values():
            yield from _tramas(v)
    elif isinstance(o, list):
        for v in o:
            yield from _tramas(v)


def buscar(res):
    """[{segundo, texto, traduccion, origen, terceros, veces}] con los mensajes distintos del pase."""
    hallados = {}
    for seccion in SECCIONES:
        for f in _tramas(res.get(seccion) or {}):
            if f.get("debil"):
                continue
            try:
                t = extraer(bytes.fromhex(f["hex"]))
            except ValueError:
                continue
            if not t:
                continue
            if t in hallados:
                hallados[t]["veces"] += 1
            else:
                hallados[t] = {"segundo": f.get("segundo"), "texto": t, "traduccion": traduccion(t), "origen": seccion,
                               "terceros": seccion in DE_TERCEROS, "veces": 1}
    return sorted(hallados.values(), key=lambda m: (m["segundo"] is None, m["segundo"] or 0))
