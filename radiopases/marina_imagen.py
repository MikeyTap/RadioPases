# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Imagen de MARINA: junta los fragmentos «IMG» de uno o varios pases y dibuja la parte que se puede leer.

Cada fragmento es «IMG,<fecha>,<identificador>,<número>,<total>,<base64>», con trozos de 128 bytes de un PNG o un JPEG
(formato tomado de sm-ham-image-reconstruct, de Spacemanic; código propio). Los fragmentos recibidos se guardan en
datos/marina_fragmentos.json para completarlos en pases siguientes. La imagen va comprimida: solo se puede mostrar
desde el principio hasta el primer fragmento que falte. Nada de lo que no llegó se rellena."""
import base64
import binascii
import io
import json
import struct
import zlib

from PIL import Image, ImageDraw, ImageFile

from . import config as C

PNG = b"\x89PNG\r\n\x1a\n"
TROZO = 128
GRIS = ((60, 60, 60), (80, 80, 80))


def _almacen():
    return C.DATOS / "marina_fragmentos.json"


def leer_fragmento(texto):
    """(clave, número, fecha, base64) de una línea IMG válida, o None."""
    v = str(texto).split(",")
    if len(v) != 6 or v[0] != "IMG":
        return None
    try:
        int(v[2], 16)
        n, total = int(v[3]), int(v[4])
        datos = base64.b64decode(v[5], validate=True)
    except (ValueError, binascii.Error):
        return None
    if not (1 <= n <= total <= 2000 and 0 < len(datos) <= TROZO):
        return None
    return f"{v[2].upper()}_{total}", n, v[1], v[5]


def guardar(textos):
    """Suma los fragmentos de este pase a los ya guardados. Devuelve (almacén, claves vistas en este pase, avisos)."""
    ruta = _almacen()
    try:
        alm = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        alm = {}
    vistas, avisos = set(), []
    for f in filter(None, map(leer_fragmento, textos)):
        clave, n, fecha, b64 = f
        vistas.add(clave)
        antes = alm.setdefault(clave, {}).get(str(n))
        if antes and antes[1] != b64:
            avisos.append(f"MARINA: el fragmento {n} de la imagen {clave.split('_')[0]} cambió respecto a un pase anterior; se usa el nuevo (puede ser otra imagen con el mismo identificador).")
        alm[clave][str(n)] = [fecha, b64]
    if vistas:
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(json.dumps(alm, indent=1), encoding="utf-8")
    return alm, vistas, avisos


def _seguidos(partes):
    datos, n = b"", 1
    while n in partes:
        datos += partes[n]
        n += 1
    return datos


def _filas_png(datos):
    """(imagen con la parte legible, filas leídas, alto) de un PNG cortado. Solo el formato de paleta, sin entrelazado."""
    i, cab, paleta, comprimido = 8, None, None, b""
    while i + 8 <= len(datos):
        largo, tipo = struct.unpack(">I4s", datos[i:i + 8])
        cuerpo = datos[i + 8:i + 8 + largo]
        if tipo == b"IDAT":
            comprimido += cuerpo
        else:
            fin = datos[i + 8 + largo:i + 12 + largo]
            if len(cuerpo) < largo or len(fin) < 4 or zlib.crc32(tipo + cuerpo) != struct.unpack(">I", fin)[0]:
                break
            if tipo == b"IHDR":
                cab = struct.unpack(">IIBBBBB", cuerpo)
            elif tipo == b"PLTE":
                paleta = [tuple(cuerpo[k:k + 3]) for k in range(0, largo - 2, 3)]
        i += 12 + largo
    if not cab or not paleta:
        return None
    w, h, bits, color, _, _, entrelazado = cab
    if color != 3 or bits not in (1, 2, 4, 8) or entrelazado or not (0 < w <= 2048 and 0 < h <= 2048):
        return None
    try:
        crudo = zlib.decompressobj().decompress(comprimido, (w + 1) * h)
    except zlib.error:
        return None
    ancho = (w * bits + 7) // 8
    im = Image.new("RGB", (w, h), GRIS[0])
    d = ImageDraw.Draw(im)
    for y in range(0, h, 8):
        for x in range(0, w, 8):
            if (x // 8 + y // 8) % 2:
                d.rectangle((x, y, x + 7, y + 7), fill=GRIS[1])
    previa, k, y = bytearray(ancho), 0, 0
    while y < h and k + 1 + ancho <= len(crudo):
        filtro, f = crudo[k], bytearray(crudo[k + 1:k + 1 + ancho])
        k += 1 + ancho
        for x in range(ancho):
            a, b, c = (f[x - 1] if x else 0), previa[x], (previa[x - 1] if x else 0)
            if filtro == 1:
                f[x] = (f[x] + a) & 255
            elif filtro == 2:
                f[x] = (f[x] + b) & 255
            elif filtro == 3:
                f[x] = (f[x] + (a + b) // 2) & 255
            elif filtro == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                f[x] = (f[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        for x in range(w):
            idx = (f[x * bits // 8] >> (8 - bits - (x * bits) % 8)) & ((1 << bits) - 1)
            if idx < len(paleta):
                im.putpixel((x, y), paleta[idx])
        previa, y = f, y + 1
    return (im, y, h) if y else None


def dibujar(partes, total):
    """(imagen, filas, alto, completa) con lo que se puede leer, o None."""
    if len(partes) == total:
        try:
            im = Image.open(io.BytesIO(_seguidos(partes))).convert("RGB")
            return im, im.height, im.height, True
        except (OSError, SyntaxError, ValueError):
            pass
    datos = _seguidos(partes)
    if datos.startswith(PNG):
        r = _filas_png(datos)
        return (*r, False) if r else None
    if datos.startswith(b"\xff\xd8\xff"):
        antes = ImageFile.LOAD_TRUNCATED_IMAGES
        ImageFile.LOAD_TRUNCATED_IMAGES = True
        try:
            im = Image.open(io.BytesIO(datos + b"\xff\xd9")).convert("RGB")
            return im, None, im.height, False              # en JPEG no se sabe hasta qué fila llegó
        except (OSError, SyntaxError, ValueError):
            return None
        finally:
            ImageFile.LOAD_TRUNCATED_IMAGES = antes
    return None


def armar(textos, carpeta):
    """Imágenes de las que este pase trajo algún fragmento, sumando lo guardado. Devuelve (lista, avisos)."""
    alm, vistas, avisos = guardar(textos)
    out = []
    for clave in sorted(vistas):
        iden, total = clave.split("_")
        total = int(total)
        partes = {int(n): base64.b64decode(v[1]) for n, v in alm[clave].items()}
        d = {"id": iden, "total": total, "tengo": sorted(partes), "faltan": [n for n in range(1, total + 1) if n not in partes],
             "filas": None, "alto": None, "completa": False, "archivo": None}
        r = dibujar(partes, total)
        if r:
            im, d["filas"], d["alto"], d["completa"] = r
            carpeta.mkdir(parents=True, exist_ok=True)
            d["archivo"] = carpeta / f"MARINA_imagen_{iden}.png"
            im.save(d["archivo"])
        out.append(d)
    return out, avisos


def guardada(carpeta, solo):
    """La imagen más leída entre las que este pase trajo (solo = sus identificadores), con lo guardado. None si no trajo ninguna."""
    try:
        alm = json.loads(_almacen().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    mejor = None
    for clave, frags in alm.items():
        iden, total = clave.split("_")
        if iden not in solo:
            continue
        total = int(total)
        r = dibujar({int(n): base64.b64decode(v[1]) for n, v in frags.items()}, total)
        if r and (mejor is None or (r[1] or 0) > mejor["filas"]):
            im, filas, alto, completa = r
            carpeta.mkdir(parents=True, exist_ok=True)
            ruta = carpeta / f"MARINA_imagen_{clave.split('_')[0]}.png"
            im.save(ruta)
            mejor = {"archivo": ruta, "tengo": len(frags), "total": total, "filas": filas or 0, "alto": alto, "completa": completa}
    return mejor
