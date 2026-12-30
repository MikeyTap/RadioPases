# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""UVSQ-SAT NG (NORAD 63251, LATMOS): paquetes AX.25 G3RUH por BPSK a unos 9600 baudios, desde la grabacion IQ.

gr-satellites pide 9600 baudios exactos y este satelite transmite a unos 9570: en la primera grabacion sacaba 1 trama
de 3. Aqui se prueban varias velocidades. Demodulacion propia: filtro adaptado, portadora en coherente y, en cada
rafaga, varios tiempos de muestreo. Una trama solo se acepta si su CRC-16 cuadra; no se corrigen bits."""
import csv
import datetime as dt
import itertools

import numpy as np
from scipy.signal import fftconvolve, firwin, resample_poly

from . import config as C, sat
from .audio import leer_iq

FS = 48000
NORAD, F_HZ = 63251, 401_850_000
U = 4
BAUDIOS = (9570, 9573, 9567, 9600)
BANDERA = bytes([0, 1, 1, 1, 1, 1, 1, 0])
CABECERA = bytes.fromhex("8286a4924040e2aaaca6a240406103f0")   # destino ACRI, origen UVSQ, UI
MAX_RAFAGAS = 60


def es_uvsq(norad, nombre):
    n = "".join(ch for ch in str(nombre or "").upper() if ch.isalnum())
    return int(norad or 0) == NORAD or n in ("UVSQSATNG", "UVSQNG")


def rafagas(z):
    """[(segundo, duracion, fuerza)] de las rafagas de 0,2 a 1,5 s cerca del centro de la IQ."""
    n = 480; m = len(z) // n
    if m < 50:
        return []
    dentro = np.abs(np.fft.fftfreq(n, 1 / FS)) < 6000; v = np.hanning(n)
    e = np.concatenate([(np.abs(np.fft.fft(z[a * n:min(a + 1000, m) * n].reshape(-1, n) * v, axis=1)[:, dentro]) ** 2).sum(1)
                        for a in range(0, m, 1000)])
    e = np.convolve(e, np.ones(9) / 9, "same"); med = np.median(e)
    umbral = med + 5 * 1.48 * np.median(np.abs(e - med)); out = []; i = 1
    while i < m:
        if e[i] > umbral:
            j = i
            while j < m and (e[j:j + 5] > umbral).any():
                j += 1
            if 20 <= j - i <= 150:
                out.append((i * 0.01, (j - i) * 0.01, float(e[i:j].mean() / med)))
            i = j
        i += 1
    return sorted(sorted(out, key=lambda r: -r[2])[:MAX_RAFAGAS])


def _rrc(a, sps, span=8):
    t = np.arange(-span * sps, span * sps + 1) / sps
    with np.errstate(divide="ignore", invalid="ignore"):
        h = (np.sin(np.pi * t * (1 - a)) + 4 * a * t * np.cos(np.pi * t * (1 + a))) / (np.pi * t * (1 - (4 * a * t) ** 2))
    h[np.abs(t) < 1e-9] = 1 - a + 4 * a / np.pi
    h[~np.isfinite(h)] = a / np.sqrt(2) * ((1 + 2 / np.pi) * np.sin(np.pi / (4 * a)) + (1 - 2 / np.pi) * np.cos(np.pi / (4 * a)))
    return h / np.sqrt(np.sum(h * h))


_TABLA = []
for _x in range(256):
    _c = _x
    for _ in range(8):
        _c = (_c >> 1) ^ 0x8408 if _c & 1 else _c >> 1
    _TABLA.append(_c)


def crc_ok(b):
    c = 0xFFFF
    for x in b[:-2]:
        c = (c >> 8) ^ _TABLA[(c ^ x) & 255]
    return (c ^ 0xFFFF) == (b[-2] | b[-1] << 8)


def tramas(simbolos):
    """Tramas HDLC con CRC correcto en una fila de simbolos blandos (desaleatorizado G3RUH y NRZI)."""
    b = (simbolos > 0).astype(np.uint8)
    if len(b) < 200:
        return []
    d = b.copy(); d[12:] ^= b[:-12]; d[17:] ^= b[:-17]
    s = (d[1:] ^ d[:-1] ^ 1).astype(np.uint8).tobytes()
    pos = []; k = s.find(BANDERA)
    while k >= 0:
        pos.append(k); k = s.find(BANDERA, k + 1)
    banderas = set(pos); out = []
    for i, a in enumerate(pos):
        if a + 8 in banderas:                       # relleno de banderas: la trama empieza tras la ultima
            continue
        for c in pos[i + 1:]:
            largo = c - a - 8
            if largo < 140:
                continue
            if largo > 2600:
                break
            bits = []; unos = 0; mal = False
            for bit in s[a + 8:c]:
                if bit:
                    unos += 1; bits.append(1); mal = unos > 5
                else:
                    if unos != 5:
                        bits.append(0)
                    unos = 0
                if mal:
                    break
            if mal:
                break
            if len(bits) % 8:
                continue
            by = np.packbits(np.array(bits, np.uint8), bitorder="little").tobytes()
            if len(by) >= 18 and crc_ok(by):
                out.append(by[:-2])
    return out


def leer_rafaga(z, t, dur):
    """Tramas distintas de una rafaga; vacio si ninguna pasa el CRC."""
    a = max(0, int((t - 0.08) * FS)); seg = np.asarray(z[a:int((t + dur + 0.1) * FS)], np.complex128)
    nucleo = np.asarray(z[int(t * FS):int((t + dur) * FS)], np.complex128)
    if len(nucleo) < 2000:
        return []
    seg = fftconvolve(seg, firwin(129, 9000, fs=FS), "same")
    # portadora: el cuadrado de una BPSK deja una raya en el doble de su frecuencia
    N = 1 << 18; espectro = np.abs(np.fft.fft(nucleo ** 2, N)); f = np.fft.fftfreq(N, 1 / FS); m = np.abs(f) < 6000
    portadoras = []
    for c in f[m][np.argsort(espectro[m])[::-1]]:
        if all(abs(c / 2 - q) > 40 for q in portadoras):
            portadoras.append(c / 2)
        if len(portadoras) == 2:
            break
    arriba = resample_poly(seg, U, 1); n = np.arange(len(arriba)); indices = n.astype(float)
    for f0 in portadoras:
        y = fftconvolve(arriba * np.exp(-2j * np.pi * f0 * n / (FS * U)), _rrc(0.6, 20), "same")
        for baudios, fase in itertools.product(BAUDIOS, range(0, 20, 2)):
            p = np.arange(fase, len(y) - 1, FS * U / baudios)
            s = np.interp(p, indices, y.real) + 1j * np.interp(p, indices, y.imag)
            for ventana in (64, 200):
                angulo = np.unwrap(np.angle(np.convolve(s ** 2, np.hanning(ventana), "same"))) / 2
                halladas = tramas(np.real(s * np.exp(-1j * angulo)))
                if halladas:
                    return list(dict.fromkeys(halladas))
    return []


def _indicativo(c):
    return "".join(chr(x >> 1) for x in c[:6]).strip()


def analizar(ruta_iq, utc0, tle, perfil, f_sintonia, carpeta, rx=None, log=print, progreso=lambda p: None):
    out = {"nombre": "UVSQ-SAT NG", "modo": "BPSK 9600 AX.25", "n_tramas": 0, "n_rafagas": 0, "tramas": [], "avisos": []}
    iq = leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != FS:
        out["avisos"].append("UVSQ-SAT NG: sus paquetes se leen desde la grabación IQ (banda base, 48 kHz) del SDR: carga ese WAV o un ZIP que lo incluya.")
        return out
    rx = rx or {}
    z = np.asarray(iq[1], np.complex64)
    sintonia = float(rx.get("nominal_hz") or f_sintonia)
    n = np.arange(len(z)) / FS
    fase = (F_HZ - sintonia if abs(F_HZ - sintonia) <= 12000 else 0) * n
    if rx.get("doppler_correction") is False:
        tabla, _, _ = sat.tabla_orbita(tle, utc0, len(z) / FS, F_HZ, F_HZ, perfil, paso_s=5)
        fase = fase + np.cumsum(np.interp(n, [f["t"] for f in tabla], [f["doppler_khz"] * 1e3 for f in tabla])) / FS
    z = (z * np.exp(-2j * np.pi * fase)).astype(np.complex64)
    z /= np.sqrt(np.mean(np.abs(z) ** 2)) + 1e-20

    lista = rafagas(z); out["n_rafagas"] = len(lista)
    log(f"UVSQ-SAT NG: {len(lista)} ráfaga(s)")
    halladas = []
    for k, (t, dur, _) in enumerate(lista, 1):
        for d in leer_rafaga(z, t, dur):
            halladas.append((t, d))
        progreso(k / len(lista))
        log(f"UVSQ-SAT NG: ráfaga {k}/{len(lista)}, {len(halladas)} trama(s)")
    for k, (t, d) in enumerate(halladas, 1):
        reloj = ""
        if d.startswith(CABECERA) and len(d) > 33:                  # hora Unix del satelite, comprobada contra la grabacion
            u = int.from_bytes(d[29:33], "big")
            if 1_600_000_000 < u < 2_500_000_000:
                reloj = dt.datetime.fromtimestamp(u, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        out["tramas"].append({"n": k, "segundo": round(float(t), 2), "bytes": len(d), "indicativos": f"{_indicativo(d[7:14])}>{_indicativo(d[:7])}",
                              "reloj_utc": reloj, "hex": d.hex()})
    out["n_tramas"] = len(halladas)
    if not halladas:
        out["avisos"].append("UVSQ-SAT NG: ningún paquete pasó el CRC. Eso no demuestra que no transmitiera: conserva la grabación.")
        return out
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / "UVSQ-SAT-NG_tramas.csv"
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.DictWriter(fh, list(out["tramas"][0])); wr.writeheader()
        wr.writerows({k: C.celda_csv(v) for k, v in f.items()} for f in out["tramas"])
    kiss = carpeta / "UVSQ-SAT-NG_tramas.kss"
    kiss.write_bytes(b"".join(b"\xc0\x00" + d.replace(b"\xdb", b"\xdb\xdd").replace(b"\xc0", b"\xdb\xdc") + b"\xc0" for _, d in halladas))
    out["archivos"] = {"csv": ruta, "kiss": kiss}
    return out
