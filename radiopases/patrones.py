# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Búsqueda estadística en las tramas comprobadas de cualquier satélite: campos, textos escondidos y archivos.

Junta las tramas de este pase y las de pases anteriores del mismo satélite (cuantas más, más fiable) y busca:
- qué es cada byte: fijo, contador, reloj, suma de comprobación, texto, pocos estados, medida que varía o aleatorio;
- texto escondido tras transformaciones simples (XOR, inversión, rotación de letras, bits corridos, Base64...);
- archivos dentro de los datos (fotos JPEG o PNG, comprimidos) y un mapa de bytes para ver patrones a ojo.
Un texto solo se informa si puntúa más que todo lo que aparece en los mismos datos desordenados al azar."""
import base64
import binascii
import datetime as dt
import io
import json
import math
import re
import zlib
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageFile

from . import config as C, geoscan, mensajes

MAX_PASES = 40                      # pases anteriores del mismo satélite que se suman
MIN_TRAMAS = 6                      # con menos no se puede decir nada de un campo
PISO = 10.0                         # evidencia mínima (en nats) para hablar de texto
CONTROLES = 3                       # veces que se repite la búsqueda sobre los datos desordenados
CANDIDATO = re.compile(rb"[A-Za-z][A-Za-z ,.'!?:-]{8,}[A-Za-z.!?]")
FIRMAS = {"JPEG": b"\xff\xd8\xff", "PNG": b"\x89PNG\r\n\x1a\n", "GIF": b"GIF89a", "WEBP": b"WEBPVP8", "GZIP": b"\x1f\x8b\x08",
          "ZIP": b"PK\x03\x04"}
_ALFA = "abcdefghijklmnopqrstuvwxyz "


# ---------------------------------------------------------------- tramas
def tramas_de(res):
    """[(instante_utc, bytes, sección)] de las tramas comprobadas de un resultado."""
    try:
        base = dt.datetime.fromisoformat(res["inicio_utc"]).timestamp()
    except (KeyError, ValueError):
        base = 0.0
    out = []
    for seccion in mensajes.SECCIONES:
        if seccion in mensajes.DE_TERCEROS:
            continue
        for f in mensajes._tramas(res.get(seccion) or {}):
            if f.get("debil"):
                continue
            try:
                d = bytes.fromhex(f["hex"])
            except ValueError:
                continue
            if len(d) >= 4:
                out.append((base + float(f.get("segundo") or f.get("n") or len(out)), d, seccion))
    return out


def reunir(res, historial=True):
    """Tramas de este pase más las guardadas del mismo satélite, ordenadas en el tiempo y sin repetir."""
    todas, pases = tramas_de(res), 1 if tramas_de(res) else 0
    if historial:
        otros = sorted((p for p in C.CAPTURAS.glob("*/resultado.json") if p.parent.name != res.get("id")), reverse=True)
        for p in otros:
            if pases >= MAX_PASES:
                break
            try:
                r = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if r.get("norad") == res.get("norad"):
                nuevas = tramas_de(r)
                todas += nuevas
                pases += bool(nuevas)
    vistas, unicas = set(), []
    for t, d, s in sorted(todas, key=lambda x: x[0]):
        if (round(t), d) not in vistas:
            vistas.add((round(t), d))
            unicas.append((t, d, s))
    return unicas, pases


def grupos(tramas):
    """Separa por clase de trama: mismo decodificador, mismo largo y mismo tipo."""
    g = {}
    for t, d, s in tramas:
        tipo = d[16:18].hex() if s == "usp" and len(d) > 18 else ""
        g.setdefault((s, len(d), tipo), []).append((t, d))
    return g


# ---------------------------------------------------------------- campos
def _crc16(d, poli, ini, reflejado, final=0):
    c = ini
    for b in d:
        if reflejado:
            c ^= b
            for _ in range(8):
                c = (c >> 1) ^ (poli if c & 1 else 0)
        else:
            c ^= b << 8
            for _ in range(8):
                c = ((c << 1) ^ poli if c & 0x8000 else c << 1) & 0xFFFF
    return c ^ final


SUMAS = {
    "suma de 8 bits": (1, "big", lambda d: sum(d) & 255),
    "XOR de 8 bits": (1, "big", lambda d: int(np.bitwise_xor.reduce(np.frombuffer(d, np.uint8)))),
    "suma de 16 bits": (2, "both", lambda d: sum(d) & 0xFFFF),
    "CRC-16 CCITT": (2, "both", lambda d: _crc16(d, 0x1021, 0xFFFF, False)),
    "CRC-16 XModem": (2, "both", lambda d: _crc16(d, 0x1021, 0, False)),
    "CRC-16 X.25": (2, "both", lambda d: _crc16(d, 0x8408, 0xFFFF, True, 0xFFFF)),
    "CRC-16 Modbus": (2, "both", lambda d: _crc16(d, 0xA001, 0xFFFF, True)),
    "CRC-32": (4, "both", lambda d: binascii.crc32(d)),
}


def sumas_finales(datos):
    """[(nombre, desde)] de las comprobaciones que cuadran en TODAS las tramas."""
    out = []
    if len(datos) < 4 or len({bytes(d) for d in datos}) < 3:
        return out
    for nombre, (n, orden, f) in SUMAS.items():
        for desde in (0, 16):
            if len(datos[0]) - n - desde < 4:
                continue
            for o in (("big", "little") if orden == "both" else ("big",)):
                if all(f(d[desde:-n]) == int.from_bytes(d[-n:], o) for d in datos):
                    out.append((nombre, desde))
                    break
            if out:
                return out
    return out


def campos(tramas):
    """Qué es cada tramo de bytes de un grupo de tramas del mismo largo. Devuelve [{desde, largo, clase, detalle}]."""
    t = np.array([x[0] for x in tramas], float)
    m = np.array([np.frombuffer(x[1], np.uint8) for x in tramas])
    n, largo = m.shape
    out, usado = [], np.zeros(largo, bool)

    def poner(desde, ancho, clase, detalle=""):
        usado[desde:desde + ancho] = True
        out.append({"desde": int(desde), "largo": int(ancho), "clase": clase, "detalle": detalle})

    for nombre, desde in sumas_finales([x[1] for x in tramas]):
        ancho = SUMAS[nombre][0]
        poner(largo - ancho, ancho, "comprobación", f"{nombre} desde el byte {desde}")
    fijo = (m == m[0]).all(axis=0)
    # relojes y contadores: se prueban primero los anchos grandes
    if n >= MIN_TRAMAS and np.ptp(t) > 0:
        for ancho, orden in ((4, "little"), (4, "big"), (2, "little"), (2, "big"), (1, "big")):
            for i in range(largo - ancho + 1):
                if usado[i:i + ancho].any() or fijo[i:i + ancho].all():
                    continue
                menor = i if orden == "little" else i + ancho - 1
                if fijo[menor]:                                   # el byte menor de un contador siempre cambia
                    continue
                pesos = 256.0 ** (np.arange(ancho) if orden == "little" else np.arange(ancho)[::-1])
                v = m[:, i:i + ancho] @ pesos
                if len(np.unique(v)) < max(5, n // 3):
                    continue
                if ancho == 4 and np.all(np.abs(v - t) < 3 * 86400):
                    poner(i, ancho, "reloj", f"hora Unix ({orden}), se aparta {np.median(v - t):+.0f} s de la grabación")
                    continue
                a, b = np.polyfit(t, v, 1)
                error = np.std(v - (a * t + b))
                if a > 0 and error <= max(1.5, 2 * a) and np.ptp(v) > 8 * max(1.0, error):
                    paso = next((p for p in (0.1, 1, 10, 100, 1000) if abs(a - p) < 0.02 * p), None)
                    if paso:
                        poner(i, ancho, "reloj", f"cuenta {paso:g} por segundo ({orden})")
                        continue
                if n >= 10 and np.all(np.diff(v) >= 0) and np.mean(np.diff(v) > 0) > 0.6:
                    desde, w = i, ancho                    # sobran los bytes bajos si sin ellos sigue subiendo igual
                    while w > 1 and len(np.unique(v // 256)) == len(np.unique(v)) and np.all(np.diff(v // 256) >= 0):
                        v, w = v // 256, w - 1
                        desde += orden == "little"
                    poner(desde, w, "contador", f"solo sube ({orden}): {int(v[0])} → {int(v[-1])}")
    azar = np.random.default_rng(1)
    i = 0
    while i < largo:
        if usado[i]:
            i += 1
            continue
        imprimible = (m >= 32) & (m < 127)
        j = i
        while j < largo and not usado[j] and imprimible[:, j].all():
            j += 1
        if j - i >= 6 and len(set(m[0, i:j].tolist())) >= 4:
            poner(i, j - i, "texto", repr(bytes(m[0, i:j]).decode("ascii"))[1:-1] + ("" if fijo[i:j].all() else " (cambia)"))
            i = j
            continue
        col = m[:, i].astype(float)
        if fijo[i]:
            j = i
            while j < largo and not usado[j] and fijo[j]:
                j += 1
            poner(i, j - i, "fijo", bytes(m[0, i:min(j, i + 8)]).hex() + ("…" if j - i > 8 else ""))
            i = j
            continue
        valores = np.unique(col)
        if n >= MIN_TRAMAS and len(valores) <= 4:
            poner(i, 1, "estados", ", ".join(f"{int(v):02x}" for v in valores))
        elif n >= MIN_TRAMAS:
            salto = np.mean(np.abs(np.diff(col)))
            barajado = [np.mean(np.abs(np.diff(azar.permutation(col)))) for _ in range(200)]
            if salto < np.quantile(barajado, 0.01):
                poner(i, 1, "medida", f"varía suave entre {int(col.min())} y {int(col.max())}")
            else:
                p = np.unique(col, return_counts=True)[1] / n
                h = float(-(p * np.log2(p)).sum() / min(8.0, math.log2(n)))
                poner(i, 1, "parece aleatorio" if h > 0.85 else "cambia", f"{len(valores)} valores")
        else:
            poner(i, 1, "cambia", f"{len(valores)} valores")
        i += 1
    out.sort(key=lambda c: c["desde"])
    unidos = []
    for c in out:                                            # junta los vecinos de la misma clase sin detalle propio
        u = unidos[-1] if unidos else None
        if u and c["clase"] in ("parece aleatorio", "cambia") and u["clase"] == c["clase"] and u["desde"] + u["largo"] == c["desde"]:
            u["largo"] += c["largo"]
            u["detalle"] = ""
        else:
            unidos.append(dict(c))
    return unidos


# ---------------------------------------------------------------- texto escondido
@lru_cache(maxsize=1)
def _modelo():
    """Probabilidad de cada par de letras, aprendida de textos en inglés (Python) y en español (el wiki)."""
    import argparse, collections, email, logging, subprocess, threading
    texto = " ".join((o.__doc__ or "") for mod in (argparse, collections, email, logging, subprocess, threading)
                     for o in [mod, *vars(mod).values()] if isinstance(getattr(o, "__doc__", None), str))
    for p in sorted((C.RAIZ / "wiki" / "fuente").glob("*.md"))[:12]:
        texto += " " + p.read_text(encoding="utf-8", errors="replace")
    limpio = re.sub(r"[^a-z ]+", " ", texto.lower().translate(str.maketrans("áéíóúñü", "aeiounu")))
    limpio = re.sub(r" +", " ", limpio)
    n = np.ones((27, 27))
    codigo = {c: i for i, c in enumerate(_ALFA)}
    for a, b in zip(limpio, limpio[1:]):
        n[codigo[a], codigo[b]] += 1
    return np.log(n / n.sum(axis=1, keepdims=True)), codigo


def evidencia(texto):
    """Cuánto más probable es que sea lenguaje que letras al azar (nats). Negativo o bajo = no es texto."""
    logp, codigo = _modelo()
    s = re.sub(r"[^a-z]+", " ", texto.lower()).strip()
    letras = [c for c in s if c != " "]
    if len(letras) < 8 or len(set(letras)) < 6 or len(letras) < 0.7 * len(texto):
        return 0.0
    mejor = max(_cuentas(letras)) / len(letras)
    if mejor > 0.45:
        return 0.0
    return float(sum(logp[codigo[a], codigo[b]] - math.log(1 / 27) for a, b in zip(s, s[1:])))


def _cuentas(letras):
    return [letras.count(c) for c in set(letras)]


def _prbs(n, taps, estado, ancho):
    out = bytearray()
    for _ in range(n):
        v = 0
        for _ in range(8):
            v = (v << 1) | (estado & 1)
            nuevo = 0
            for k in taps:
                nuevo ^= (estado >> k) & 1
            estado = (estado >> 1) | (nuevo << (ancho - 1))
        out.append(v)
    return bytes(out)


def transformaciones(d):
    """(nombre, bytes) de las maneras sencillas de esconder o desordenar un texto."""
    yield "tal cual", d
    for k in range(1, 256):
        yield f"XOR 0x{k:02X}", d.translate(bytes(b ^ k for b in range(256)))
    yield "invertido (de atrás hacia delante)", d[::-1]
    yield "bits de cada byte al revés", d.translate(bytes(int(f"{b:08b}"[::-1], 2) for b in range(256)))
    for k in range(1, 26):
        tabla = bytearray(range(256))
        for base in (65, 97):
            for i in range(26):
                tabla[base + i] = base + (i + k) % 26
        yield f"letras rotadas {k}", d.translate(bytes(tabla))
    entero = int.from_bytes(d, "big")
    for k in range(1, 8):
        yield f"bits corridos {k}", ((entero << k) & ((1 << (8 * len(d))) - 1)).to_bytes(len(d), "big")
    yield "dos mitades de byte cambiadas", d.translate(bytes(((b << 4) | (b >> 4)) & 255 for b in range(256)))
    for nombre, taps, ancho in (("aleatorizador CCSDS", (0, 3, 5, 7), 8), ("aleatorizador PN9", (0, 5), 9)):
        p = _prbs(len(d), taps, (1 << ancho) - 1, ancho)
        for desde in (0, 16):
            if desde < len(d):
                yield f"{nombre} desde el byte {desde}", d[:desde] + bytes(a ^ b for a, b in zip(d[desde:], p))


def _envueltos(d):
    """Textos metidos en Base64, hexadecimal o compresión."""
    for m in re.finditer(rb"[A-Za-z0-9+/]{16,}={0,2}", d):
        try:
            yield "Base64", base64.b64decode(m.group()[:len(m.group()) // 4 * 4], validate=True)
        except (binascii.Error, ValueError):
            pass
    for m in re.finditer(rb"(?:[0-9A-Fa-f]{2}){8,}", d):
        yield "hexadecimal escrito", bytes.fromhex(m.group().decode())
    for m in re.finditer(rb"\x78[\x01\x5e\x9c\xda]|\x1f\x8b\x08", d):
        try:
            yield "comprimido", zlib.decompressobj(47).decompress(d[m.start():], 4096)
        except zlib.error:
            pass


def _hallazgos(datos):
    """{texto en minúsculas: (evidencia, texto, cómo)} de una lista de tramas."""
    out = {}

    def mirar(nombre, x):
        for m in CANDIDATO.finditer(x):
            s = m.group().decode("ascii")
            e = evidencia(s)
            if e > 0 and e > out.get(s.lower(), (0,))[0]:
                out[s.lower()] = (e, s, nombre)

    for d in datos:
        for nombre, x in transformaciones(d):
            mirar(nombre, x)
        for nombre, x in _envueltos(d):
            mirar(nombre, x)
    return out


def _parecidos(a, b):
    """¿Son el mismo texto con algún carácter de más en los bordes?"""
    a, b = (re.sub(r"[^a-z]", "", x.lower()) for x in (a, b))
    comun = SequenceMatcher(None, a, b, autojunk=False).find_longest_match(0, len(a), 0, len(b)).size
    return comun >= 0.6 * min(len(a), len(b))


def textos_ocultos(datos, controles=CONTROLES):
    """(hallazgos, umbral). El umbral es lo máximo que da el azar con los mismos bytes desordenados."""
    datos = list(dict.fromkeys(datos))[:600]
    if not datos:
        return [], PISO
    azar = np.random.default_rng(7)
    umbral = PISO
    bolsa = np.frombuffer(b"".join(datos), np.uint8)
    for _ in range(controles):
        mezcla = azar.permutation(bolsa).tobytes()
        falsos, i = [], 0
        for d in datos:
            falsos.append(mezcla[i:i + len(d)])
            i += len(d)
        umbral = max([umbral] + [1.15 * e for e, _, _ in _hallazgos(falsos).values()])
    reales = sorted((h for h in _hallazgos(datos).values() if h[0] > umbral), reverse=True)
    out = []
    for e, s, como in reales:                                # se quitan las copias del mismo texto
        if not any(_parecidos(s, x["texto"]) for x in out):
            out.append({"texto": s, "como": como, "evidencia": round(e, 1), "oculto": como != "tal cual"})
    return out[:20], round(umbral, 1)


# ---------------------------------------------------------------- archivos dentro de los datos
def archivos_dentro(tramas, carpeta=None):
    """Firmas de archivo halladas en las tramas (sueltas o unidas en orden). Guarda las imágenes que abren."""
    out, vistos = [], set()
    partidas = geoscan.armar_fotos([(d, None) for d in dict.fromkeys(d for _, d in tramas)])
    for foto in partidas:                                    # fotos Geoscan: cada trama trae su posición en el archivo
        total, faltan = foto["total"], len(foto["faltan"])
        h = {"clase": "JPEG", "donde": f"trozos de foto Geoscan ({total - faltan} de {total})", "byte": 0, "abre": False}
        try:
            im = Image.open(io.BytesIO(foto["jpg"]))
            ImageFile.LOAD_TRUNCATED_IMAGES = True
            try:
                im.load()
            finally:
                ImageFile.LOAD_TRUNCATED_IMAGES = False
            h["abre"], h["tamano"] = True, f"{im.width}×{im.height}"
            if carpeta:
                carpeta.mkdir(parents=True, exist_ok=True)
                h["archivo"] = carpeta / f"foto_hallada_{len(out) + 1}.jpg"
                h["archivo"].write_bytes(foto["jpg"])
        except (OSError, SyntaxError, ValueError):
            pass
        out.append(h)
    fuentes = []                                             # primero las unidas: ahí la foto puede estar entera
    for (s, largo, tipo), g in grupos([(t, d, "g") for t, d in tramas]).items():
        if len(g) > 1:
            fuentes.append((f"{len(g)} tramas de {largo} bytes unidas", b"".join(d[16:] for _, d in g)))
    fuentes += [("una trama", d) for _, d in tramas]
    for origen, x in fuentes:
        for clase, firma in FIRMAS.items():
            i = x.find(firma)
            if i < 0 or (clase, x[i:i + 32]) in vistos or (partidas and clase == "JPEG"):
                continue
            vistos.add((clase, x[i:i + 32]))
            h = {"clase": clase, "donde": origen, "byte": i, "abre": False}
            if clase in ("JPEG", "PNG", "GIF", "WEBP"):
                try:
                    im = Image.open(io.BytesIO(x[i - 8 if clase == "WEBP" else i:]))
                    im.load()
                    h["abre"], h["tamano"] = True, f"{im.width}×{im.height}"
                    if carpeta:
                        carpeta.mkdir(parents=True, exist_ok=True)
                        ruta = carpeta / f"imagen_hallada_{len(out) + 1}.png"
                        im.convert("RGB").save(ruta)
                        h["archivo"] = ruta
                except Exception:
                    pass
            out.append(h)
    return out


def mapa(tramas, ruta):
    """Dibuja una fila por trama y una columna por byte: lo fijo se ve como rayas y lo que cambia como grano."""
    m = np.array([np.frombuffer(d, np.uint8) for _, d in tramas])
    rgb = np.zeros((*m.shape, 3), np.uint8)
    rgb[...] = m[..., None]                                   # gris: el valor del byte
    letra = (m >= 32) & (m < 127)
    rgb[letra] = np.stack([m[letra] // 3, m[letra], m[letra] // 3], axis=1) + np.array([0, 90, 0], np.uint8)
    rgb[m == 0] = (25, 25, 60)
    ancho = max(2, min(10, 1600 // m.shape[1]))
    alto = max(2, min(10, 900 // m.shape[0]))
    ruta.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgb).resize((m.shape[1] * ancho, m.shape[0] * alto), Image.NEAREST).save(ruta)
    return ruta


# ---------------------------------------------------------------- todo junto
def analizar(res, carpeta=None, historial=True, log=print):
    """Busca en las tramas del satélite de este resultado. None si no hay tramas propias en este pase."""
    if not tramas_de(res):
        return None
    tramas, pases = reunir(res, historial)
    datos = [d for _, d, _ in tramas]
    ocultos, umbral = textos_ocultos(datos)
    for d in dict.fromkeys(datos):                           # los mensajes a la vista, aunque sean cortos
        t = mensajes.extraer(d)
        if t and not any(_parecidos(t, x["texto"]) for x in ocultos):
            ocultos.append({"texto": t, "como": "tal cual", "evidencia": round(evidencia(t), 1), "oculto": False})
    out = {"n_tramas": len(tramas), "n_distintas": len(set(datos)), "n_pases": pases, "umbral": umbral, "textos": ocultos,
           "ocultos": sum(x["oculto"] for x in ocultos), "grupos": [], "archivos": []}
    propios = [(t, d) for t, d, _ in tramas]
    out["archivos"] = archivos_dentro(propios, carpeta)
    for k, ((seccion, largo, tipo), g) in enumerate(sorted(grupos(tramas).items(), key=lambda x: -len(x[1]))[:6], 1):
        if len(g) < 3:
            continue
        item = {"origen": seccion, "bytes": largo, "tipo": tipo, "tramas": len(g), "campos": campos(g)}
        if carpeta and len(g) >= MIN_TRAMAS:
            item["mapa"] = mapa(g, carpeta / f"mapa_{k}_{seccion}_{largo}B.png")
        out["grupos"].append(item)
    log(f"Patrones: {out['n_tramas']} tramas de {pases} pase(s); {out['ocultos']} texto(s) escondido(s), {len(out['archivos'])} archivo(s)")
    return out


def informe(p, nombre):
    """El resultado, en Markdown."""
    L = [f"# Patrones en la telemetría de {nombre}", "",
         f"{p['n_tramas']} tramas comprobadas ({p['n_distintas']} distintas) de {p['n_pases']} pase(s).", "", "## Texto"]
    L += [f"- {'**Escondido** (' + x['como'] + ', evidencia ' + str(x['evidencia']) + ')' if x['oculto'] else 'A la vista'}: `{" ".join(x['texto'].split())}`" for x in p["textos"]] or \
         [f"- Ninguno supera lo que da el azar (umbral {p['umbral']})."]
    L += ["", "## Archivos dentro de los datos"]
    L += [f"- {a['clase']} en {a['donde']} (byte {a['byte']}): " + (f"abre, {a['tamano']}" if a["abre"] else "solo la firma; no abre entero") for a in p["archivos"]] or ["- Ninguno."]
    for g in p["grupos"]:
        L += ["", f"## Tramas de {g['bytes']} bytes · {g['origen']}{' tipo ' + g['tipo'] if g['tipo'] else ''} · {g['tramas']} tramas", "",
              "| byte | largo | qué parece | detalle |", "|---|---|---|---|"]
        L += [f"| {c['desde']} | {c['largo']} | {c['clase']} | {c['detalle'].replace('|', '/')} |" for c in g["campos"]]
    L += ["", "Lo que dice «parece» es una deducción estadística, no un dato del fabricante del satélite."]
    return "\n".join(L) + "\n"
