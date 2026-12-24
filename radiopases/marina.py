# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
# Orden y nombres de los campos segun marina.ksy de satnogs-decoders (Libre Space Foundation), AGPL-3.0. Ver CREDITOS.md.
"""MARINA (OM9MAR, NORAD 69920, Universidad Técnica de Košice): baliza en Morse y telemetría AX.25, desde la IQ.

La baliza es «DE OM9MAR = U<s>R<n>T<t>P<t> AR»: tiempo encendido, reinicios y temperaturas del microcontrolador y del
amplificador. La telemetría son líneas de texto separadas por comas (OBC, PSU, SOL, LOD...) en tramas AX.25 G3RUH de
9600 baudios. El orden de los campos sigue marina.ksy de satnogs-decoders, que no indica unidades: las que se muestran
son una suposición y van marcadas. Una trama solo se acepta si su CRC-16 cierra y lleva el indicativo del satélite; el
Morse no tiene suma de comprobación y solo se acepta entero si dos demodulaciones coinciden."""
import base64
import binascii
import collections
import csv
import re

import numpy as np
from scipy.ndimage import maximum_filter1d
from scipy.signal import fftconvolve, firwin, resample_poly

from . import config as C, kostka_pase as KP, marina_imagen

NORAD = 69920
FS = 48000
INDICATIVO = "OM9MAR"
MORSE = {".-": "A", "-...": "B", "-.-.": "C", "-..": "D", ".": "E", "..-.": "F", "--.": "G", "....": "H", "..": "I", ".---": "J",
         "-.-": "K", ".-..": "L", "--": "M", "-.": "N", "---": "O", ".--.": "P", "--.-": "Q", ".-.": "R", "...": "S", "-": "T",
         "..-": "U", "...-": "V", ".--": "W", "-..-": "X", "-.--": "Y", "--..": "Z", "-----": "0", ".----": "1", "..---": "2",
         "...--": "3", "....-": "4", ".....": "5", "-....": "6", "--...": "7", "---..": "8", "----.": "9", "-...-": "=", ".-.-.": "+"}
BALIZA = re.compile(r"DE OM9MAR = U(\d+)R(\d+)T(\d+)P(\d+) AR")


def es_marina(norad, nombre=""):
    n = "".join(ch for ch in str(nombre or "").upper() if ch.isalnum())
    return int(norad or 0) == NORAD or n in ("MARINA", "OM9MAR")


# ---------------------------------------------------------------- Morse
def portadoras_cw(z):
    """[(inicio_s, fin_s, desfase_hz)] de los tramos con una portadora estrecha cerca de 0 Hz que se enciende y apaga."""
    n = FS // 10
    f = np.fft.fftfreq(16384, 1 / FS)
    banda = np.flatnonzero(np.abs(f) < 1500)
    v = np.hanning(n)
    puntos = []
    for i in range(len(z) // n):
        p = np.abs(np.fft.fft(z[i * n:(i + 1) * n] * v, 16384)) ** 2
        j = banda[p[banda].argmax()]
        if p[j] / (np.median(p[np.abs(f) < 6000]) + 1e-20) > 25:
            puntos.append((i, float(f[j])))
    # se agrupa por frecuencia primero: los puntos sueltos de ruido no parten una transmisión
    restantes, out = puntos, []
    while len(restantes) >= 25:
        frs = np.array([x[1] for x in restantes])
        centro = frs[np.argmax([(np.abs(frs - x) < 40).sum() for x in frs])]
        mios = [x for x in restantes if abs(x[1] - centro) < 40]
        restantes = [x for x in restantes if abs(x[1] - centro) >= 40]
        grupos = [[mios[0]]]
        for x in mios[1:]:
            if x[0] - grupos[-1][-1][0] <= 40:
                grupos[-1].append(x)
            else:
                grupos.append([x])
        out += [(max(g[0][0] / 10 - .5, 0), min(g[-1][0] / 10 + 2.5, len(z) / FS), float(np.median([x[1] for x in g])))
                for g in grupos if len(g) >= 25 and g[-1][0] - g[0][0] >= 50]
    return sorted(out)


def _morse(z, desfase, corte, umbral):
    """Texto de un tramo por umbral y duraciones."""
    bb = z * np.exp(-2j * np.pi * desfase * np.arange(len(z)) / FS)
    env = np.abs(fftconvolve(bb, firwin(2401 if corte >= 40 else 4801, corte, fs=FS), "same"))[::48]     # 1000 muestras/s
    on = env > np.maximum(maximum_filter1d(env, 1500) * umbral, np.percentile(env, 97) * .25)
    cambios = np.flatnonzero(np.diff(on.astype(np.int8))) + 1
    lim = np.r_[0, cambios, len(on)]
    tramos = [(bool(on[a]), b - a) for a, b in zip(lim[:-1], lim[1:])]
    marcas = np.array([n for v, n in tramos if v and n > 15])
    if len(marcas) < 8:
        return ""
    punto = float(np.median(marcas[marcas < 2 * np.percentile(marcas, 20)]))
    texto, letra = "", ""
    for v, n in tramos:
        if v:
            if n > punto * .4:
                letra += "." if n < 2 * punto else "-"
        elif n > 2 * punto:
            if letra:
                texto += MORSE.get(letra, "?")
                letra = ""
            if n > 5 * punto:
                texto += " "
    return " ".join((texto + MORSE.get(letra, "")).split())


def baliza(z):
    """(lecturas completas, parciales) de la baliza en Morse de toda la grabación."""
    completas, parciales = [], []
    for a, b, desfase in portadoras_cw(z):
        tramo = z[int(a * FS):int(min(b, a + 40) * FS)]
        lecturas = [_morse(tramo, desfase, c, u) for c in (18, 30, 45) for u in (.4, .5)]
        buenas = collections.Counter(m.group(0) for t in lecturas if (m := BALIZA.search(t)))
        if buenas and buenas.most_common(1)[0][1] >= 2:
            texto = buenas.most_common(1)[0][0]
            u, r, t, p = BALIZA.search(texto).groups()
            completas.append({"segundo": round(a, 2), "fin": round(b, 2), "desfase_hz": round(desfase), "texto": texto,
                              "campos": [("Radio encendida", _dur(int(u))), ("Reinicios de la radio", r),
                                         ("Temperatura del microcontrolador", f"{t} °C (supuesto)"),
                                         ("Temperatura del amplificador", f"{p} °C (supuesto)")]})
        else:
            mejor = max(lecturas, key=lambda t: (INDICATIVO in t, -t.count("?"), len(t)))
            parciales.append({"segundo": round(a, 2), "fin": round(b, 2), "lectura": mejor[:80] if INDICATIVO in mejor else ""})
    return completas, parciales


# ---------------------------------------------------------------- AX.25 9600 G3RUH
def _crc(b):
    c = 0xFFFF
    for v in b:
        c ^= v
        for _ in range(8):
            c = (c >> 1) ^ 0x8408 if c & 1 else c >> 1
    return c ^ 0xFFFF


def _indicativos(trama):
    out = []
    for i in range(0, min(len(trama) - 6, 70), 7):
        out.append("".join(chr(x >> 1) for x in trama[i:i + 6]).strip())
        if trama[i + 6] & 1:
            break
    return out


def _tramas_de_bits(bits):
    pos = 0
    for trozo in "".join(map(str, bits)).split("01111110"):
        ini = pos
        pos += len(trozo) + 8
        if len(trozo) < 136 or len(trozo) > 2800 or "1111111" in trozo:
            continue
        t = trozo.replace("111110", "11111")
        if len(t) % 8:
            continue
        by = bytes(int(t[j:j + 8][::-1], 2) for j in range(0, len(t), 8))
        if _crc(by[:-2]) == (by[-2] | by[-1] << 8):
            yield by[:-2], ini


def _rafagas(z):
    """Tramos (s) con más potencia en ±6 kHz que justo fuera: candidatos a paquetes."""
    n = 1024
    f = np.fft.fftfreq(n, 1 / FS)
    m = len(z) // n
    p = np.abs(np.fft.fft(z[:m * n].reshape(m, n), axis=1)) ** 2
    r = 10 * np.log10(p[:, np.abs(f) < 6000].mean(1) / np.maximum(p[:, (np.abs(f) > 8000) & (np.abs(f) < 10500)].mean(1), 1e-20))
    r = np.convolve(r, np.ones(9) / 9, "same")
    out = []
    for i in np.flatnonzero(r > 2.5):
        t = i * n / FS
        if out and t - out[-1][1] < 1.5:
            out[-1][1] = t
        else:
            out.append([t, t])
    dur = len(z) / FS
    return sorted([(max(a - .4, 0), min(b + .6, dur)) for a, b in out if b - a > .02], key=lambda x: -r[int(x[0] * FS / n):int(x[1] * FS / n) + 1].max())


def paquetes(z, max_segundos=90, progreso=lambda p: None):
    """{trama_sin_CRC: segundo} con CRC correcto y el indicativo del satélite, probando varios filtros y fases."""
    hall, gastado, lista = {}, 0.0, _rafagas(z)
    for k, (a, b) in enumerate(lista, 1):
        if gastado >= max_segundos:
            break
        b = min(b, a + 15)
        gastado += b - a
        s = z[int(a * FS):int(b * FS)]
        for corte in (4800, 5500, 6500, 7500, 9000):
            h = firwin(161, corte, fs=FS)
            for df in (-600, -300, -87, 0, 200):
                y = fftconvolve(s * np.exp(-2j * np.pi * df * np.arange(len(s)) / FS), h, "same")
                d = resample_poly(np.angle(y[1:] * np.conj(y[:-1])), 2, 1)
                for bw in (4800, 6000):
                    e = fftconvolve(d, firwin(41, bw, fs=2 * FS), "same")
                    e -= fftconvolve(e, np.ones(2000) / 2000, "same")
                    for fase in range(10):
                        nrzi = (e[fase::10] > 0).astype(np.uint8)
                        desc = nrzi.copy()
                        desc[12:] ^= nrzi[:-12]
                        desc[17:] ^= nrzi[:-17]
                        for tr, bit in _tramas_de_bits(1 ^ (desc[1:] ^ desc[:-1])):
                            if tr not in hall and INDICATIVO in _indicativos(tr):
                                hall[tr] = round(a + bit / 9600, 2)
        progreso(k / len(lista))
    return hall


# ---------------------------------------------------------------- campos
def _dur(s):
    d, r = divmod(int(s), 86400)
    h, r = divmod(r, 3600)
    return (f"{d} días y {h} h" if d else f"{h} h y {r // 60} min")


def _n(x, dec):
    return f"{x:.{dec}f}".replace(".", ",")


def _temp(v):
    return "sin lectura" if v == "nan" else _n(int(v) / 100, 1) + " °C (supuesto)"


def _ejes(v):
    return " · ".join(v) + " (sin unidad)"


def campos(linea):
    """(nombre del paquete, [(campo, valor)]) de una línea de telemetría; lista vacía si no se reconoce."""
    tag, *v = linea.split(",")
    try:
        if tag == "OBC" and len(v) == 9:
            import datetime as dt
            hora = dt.datetime.fromtimestamp(int(v[2]), dt.timezone.utc).strftime("%d/%m/%Y %H:%M:%S UTC")
            return "Computador de a bordo", [("Computador: desde el último arranque", _dur(int(v[0]))), ("Computador: encendido total", _dur(int(v[1]))),
                                             ("Hora de a bordo", hora), ("Memoria libre", v[3]), ("Mínimo de memoria libre", v[4]),
                                             ("Arranques en total", v[7]), ("Causa del último reinicio", v[8])]
        if tag == "PSU" and len(v) == 11:
            canales = int(v[7], 16)
            return "Energía", [("Reinicios del sistema de energía", v[0]), ("Energía: desde el último reinicio", _dur(int(v[1]))), ("Energía: encendido total", _dur(int(v[2]))),
                               ("Batería", _n(int(v[3]) / 1000, 2) + " V (supuesto)"), ("Temperatura de la batería", _temp(v[4])),
                               ("Corriente de entrada", v[5] + " (sin unidad)"), ("Corriente de salida", v[6] + " (sin unidad)"),
                               ("Canales encendidos", ", ".join(str(i) for i in range(7) if canales >> i & 1) or "ninguno")]
        if tag == "SOL" and len(v) == 12:
            caras = ("-Y", "+X", "+Z", "-Z", "-X", "+Y")
            return "Paneles solares", ([(f"Temperatura de la cara {c}", _temp(x)) for c, x in zip(caras, v[:6])]
                                       + [(f"Diodo de la cara {c}", x + " (sin unidad)") for c, x in zip(caras, v[6:])])
        if tag == "LOD" and len(v) == 11:
            return "Sensores de movimiento", [("Temperatura de la placa", _temp(v[0])), ("Campo magnético X, Y, Z", _ejes(v[1:4])),
                                              ("Temperatura del sensor", _temp(v[4])), ("Aceleración X, Y, Z", _ejes(v[5:8])),
                                              ("Giro X, Y, Z", _ejes(v[8:11]))]
        if tag == "IMG" and len(v) >= 5:
            try:
                n = len(base64.b64decode(v[4].split("=")[0] + "=" * (-len(v[4].split("=")[0]) % 4)))
            except (ValueError, binascii.Error):
                n = 0
            return "Fragmento de imagen", [("Fecha", v[0]), ("Identificador", v[1]), ("Fragmento", f"{v[2]} de {v[3]} (supuesto)"),
                                           ("Tamaño", f"{n} bytes"), ("Contenido", "trozo de una imagen: se arma en el apartado «Imagen»")]
    except (ValueError, OverflowError, OSError):
        pass
    return "", []


def es_mensaje(texto):
    """Dice si un paquete es un texto para personas (un saludo, un aviso) y no una línea de telemetría."""
    t = str(texto).strip()
    if len(t) < 12 or t.count(" ") < 2 or "://" in t or re.match(r"[A-Z]{1,4},", t):
        return False
    return sum(c.isalpha() or c == " " for c in t) / len(t) >= .7


# ---------------------------------------------------------------- análisis
def analizar(ruta_iq, carpeta, log=print, progreso=lambda p: None):
    out = {"nombre": "MARINA", "modo": "CW (Morse) y GFSK 9600 AX.25", "n_tramas": 0, "balizas": [], "parciales": [], "paquetes": [],
           "avisos": []}
    iq = KP.leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != FS:
        out["avisos"].append("MARINA: su baliza y su telemetría se leen desde la grabación IQ (banda base, 48 kHz) del SDR: carga ese WAV o un ZIP que lo incluya.")
        return out
    z = np.asarray(iq[1], np.complex64)
    out["balizas"], out["parciales"] = baliza(z)
    log(f"MARINA: {len(out['balizas'])} baliza(s) en Morse leídas")
    progreso(.15)
    for tr, seg in sorted(paquetes(z, progreso=lambda p: progreso(.15 + .85 * p)).items(), key=lambda a: a[1]):
        ind = _indicativos(tr)
        info = tr[7 * len(ind) + 2:]
        texto = info.split(b"\x00")[0].decode("latin1")
        nombre, cs = campos(texto)
        out["paquetes"].append({"segundo": seg, "bytes": len(tr), "indicativos": ">".join(reversed(ind[:2])), "texto": texto,
                                "nombre": nombre or ("Mensaje de texto" if es_mensaje(texto) else "Mensaje"), "campos": cs, "hex": tr.hex()})
    out["imagenes"], avisos_img = marina_imagen.armar([p["texto"] for p in out["paquetes"]], carpeta)
    out["avisos"] += avisos_img
    for d in out["imagenes"]:
        log(f"MARINA: imagen {d['id']}: {len(d['tengo'])} de {d['total']} fragmentos")
    out["n_tramas"] = len(out["balizas"]) + len(out["paquetes"])
    log(f"MARINA: {len(out['paquetes'])} paquete(s) AX.25 con CRC")
    if not out["n_tramas"]:
        out["avisos"].append("MARINA: no se leyó ninguna baliza ni paquete. Eso no demuestra que no transmitiera: conserva la grabación.")
        return out
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / "MARINA_telemetria.csv"
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.writer(fh)
        wr.writerow(["segundo", "origen", "texto", "campo", "valor"])
        for origen, lista in (("Morse", out["balizas"]), ("AX.25", out["paquetes"])):
            for x in lista:
                for campo, valor in x["campos"] or [("", "")]:
                    wr.writerow([C.celda_csv(c) for c in (x["segundo"], origen, x["texto"], campo, valor)])
    out["archivos"] = {"csv": ruta}
    return out
