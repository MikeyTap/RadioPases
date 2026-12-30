# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Out of the Box (NORAD 68428): telemetria GMSK 9600 con trama EnduroSat, desde la grabacion IQ.

Trama (la misma que describe gr-satellites en endurosat_deframer): AA x5, 7E, longitud, datos, CRC-16/CCITT-FALSE
sobre longitud y datos. La demodulacion es propia: la senal se trata como MSK y se demodula en coherente, porque con
un discriminador FM las rafagas de este satelite salen con errores y no pasan el CRC.

Una trama solo se acepta si el CRC cuadra. Si para cuadrar hizo falta cambiar un simbolo dudoso, ademas debe empezar
con la cabecera conocida del satelite y salir de al menos MIN_VARIANTES demodulaciones distintas."""
import binascii
import csv

import numpy as np
from scipy.signal import fftconvolve, resample_poly

from . import config as C, sat
from .audio import leer_iq

FS = 48000
NORAD, F_HZ = 68428, 402_360_000
U = 4                                      # sobremuestreo para el demodulador (20 muestras por simbolo)
BAUDIOS = 9600
DESFASE_TIPICO = -2800.0                   # valor observado; solo se usa si no hay ninguna rafaga clara
CABECERA = bytes.fromhex("fef16e90a0bca56afad1c37f")       # bytes fijos que siguen a la longitud (observados en los paquetes recibidos)
SINCRO = np.array([int(c) for c in "10101010" * 3 + "01111110"], np.float64) * 2 - 1
MIN_VARIANTES = 3
DUDOSOS = 10                               # simbolos que se prueban a invertir, de uno en uno
MAX_RAFAGAS = 60
NOTAS = (392.0, 440.0, 493.9, 523.3, 587.3)   # sol4 a re5: las de la "Oda a la alegria" en sol mayor


def es_ootb(norad, nombre):
    n = "".join(ch for ch in str(nombre or "").upper() if ch.isalnum())
    return int(norad or 0) == NORAD or n in ("OOTB", "OUTOFTHEBOX")


def melodias(y):
    """Fragmentos de la melodia del satelite en el audio demodulado del IQ. Sustituye al detector general para este satelite:
    ese exige 4,5 semitonos de recorrido y un trozo sol-la-si solo tiene 4. A cambio aqui las notas deben ser notas exactas."""
    n, paso, nf = 12000, 960, 65536
    df = FS / nf; voz = slice(int(150 / df), int(1400 / df)); busca = np.arange(int(370 / df), int(620 / df)); ventana = np.hanning(n)
    tramos, actual = [], []                     # actual: [(t, indice_de_nota, hz)]

    def cerrar():
        if actual and actual[-1][0] - actual[0][0] + paso / FS >= 0.2:
            tramos.append((actual[0][0], actual[-1][0] + paso / FS, float(np.median([c[2] for c in actual]))))

    for i in range(0, len(y) - n, paso):
        s = np.abs(np.fft.rfft(y[i:i + n] * ventana, nf)) ** 2
        j = busca[np.argmax(s[busca])]
        if s[j] < 40 * (np.median(s[voz]) + 1e-20):
            continue
        t, hz = (i + n / 2) / FS, float(j * df)
        k = int(np.argmin([abs(hz / f - 1) for f in NOTAS]))
        if abs(hz / NOTAS[k] - 1) > 0.012:
            continue
        if actual and t - actual[-1][0] <= 0.07 and k == actual[-1][1]:
            actual.append((t, k, hz))
        else:
            cerrar(); actual = [(t, k, hz)]
    cerrar()
    grupos = []
    for nota in tramos:
        if grupos and nota[0] - grupos[-1][-1][1] <= 0.6:
            grupos[-1].append(nota)
        else:
            grupos.append([nota])
    out = []
    for g in grupos:
        alturas = len({round(h / 10) for *_, h in g})
        if len(g) >= 4 and alturas >= 3:
            out.append({"t0": round(float(g[0][0]), 2), "t1": round(float(g[-1][1]), 2), "n_notas": len(g), "alturas": alturas,
                        "sensibilidad": "IQ", "notas": [(round(float(a), 2), round(float(b), 2), round(h)) for a, b, h in g]})
    return out


def rafagas(z):
    """[(inicio_s, fin_s, fuerza, desfase_hz)]. El cuadrado de una senal MSK deja dos lineas en 2*portadora +- 4800 Hz."""
    n, salto, nf = 1440, 240, 4096
    m = (len(z) - n) // salto
    if m < 1:
        return []
    paso = FS / nf; sep = int(round(BAUDIOS / 2 / paso))
    centros = np.arange(int(-16000 / paso), int(16000 / paso))
    fuerza = np.zeros(m); desf = np.zeros(m); ventana = np.hanning(n)
    for s0 in range(0, m, 1000):
        ii = np.arange(s0, min(m, s0 + 1000))
        x = np.stack([z[i * salto:i * salto + n] for i in ii])
        p = np.abs(np.fft.fft((x ** 2) * ventana, nf, axis=1)) ** 2
        p /= np.median(p, axis=1, keepdims=True) + 1e-20
        par = np.minimum(p[:, (centros - sep) % nf], p[:, (centros + sep) % nf])
        fuerza[ii] = par.max(1); desf[ii] = centros[par.argmax(1)] * paso / 2
    grupos = []
    for i in np.flatnonzero(fuerza > 10):
        if grupos and i - grupos[-1][-1] <= 8 and abs(desf[i] - desf[grupos[-1][-1]]) < 500:
            grupos[-1].append(i)
        else:
            grupos.append([i])
    out = []
    for g in grupos:
        j = g[int(np.argmax(fuerza[g]))]
        if fuerza[j] >= 20 and len(g) >= 3:
            out.append((g[0] * salto / FS, (g[-1] * salto + n) / FS, float(fuerza[j]), float(desf[j])))
    return out


def _demodular(x, portadora):
    """Candidatas (segundo_relativo, parecido_con_la_sincronia, simbolos_blandos, polaridad) de un tramo."""
    F = FS * U
    x = resample_poly(x, U, 1); t = np.arange(len(x)) / F
    periodo0 = F / BAUDIOS
    pulso = np.cos(np.pi * np.arange(-int(periodo0) + 1, int(periodo0)) / (2 * periodo0))
    out = []
    for df in range(-30, 31, 6):
        m = fftconvolve(x * np.exp(-2j * np.pi * (portadora + df) * t), pulso, "same")
        for rb in (9598, 9600, 9602):
            periodo = F / rb
            for tau in np.arange(0, periodo, 2.0):
                pos = tau + np.arange(int((len(m) - tau - 2) / periodo)) * periodo
                i = pos.astype(int); fr = pos - i
                if len(i) < 200:
                    continue
                s = (m[i] * (1 - fr) + m[i + 1] * fr) * ((-1j) ** (np.arange(len(i)) % 4))
                fase = np.unwrap(np.angle(np.convolve(s * s, np.ones(160) / 160, "same"))) / 2
                a = np.real(s * np.exp(-1j * fase))
                h = np.where(a > 0, 1.0, -1.0)
                bits = h[1:] * h[:-1]
                c = np.correlate(bits, SINCRO, "valid")
                for j in np.flatnonzero(np.abs(c) >= len(SINCRO) - 4):
                    blandos = a[j + len(SINCRO):j + len(SINCRO) + 1 + 8 * 134]
                    if len(blandos) < 60:
                        continue
                    blandos = (blandos / (np.mean(np.abs(blandos[:200])) + 1e-12)).astype(np.float32)
                    out.append((pos[j] / F, int(abs(c[j])), blandos, 1.0 if c[j] > 0 else -1.0))
    return out


def _bytes(blandos, pol):
    h = np.where(blandos > 0, 1.0, -1.0)
    return np.packbits(h[1:] * h[:-1] * pol > 0).tobytes()


def _valida(b):
    """Longitud + datos + CRC (bytes) si la trama que empieza en b cuadra; None si no."""
    if len(b) < 7 or not 4 <= b[0] <= 128 or len(b) < b[0] + 3:
        return None
    n = b[0]
    return b[:n + 3] if binascii.crc_hqx(b[:n + 1], 0xFFFF) == int.from_bytes(b[n + 1:n + 3], "big") else None


def _leer_grupo(grupo):
    """(trama, simbolos_cambiados, demodulaciones) de las candidatas que empiezan en el mismo instante, o None."""
    directas = {}
    for _, _, blandos, pol in grupo:
        t = _valida(_bytes(blandos, pol))
        if t:
            directas[t] = directas.get(t, 0) + 1
    if directas:
        t, v = max(directas.items(), key=lambda kv: kv[1])
        return t, 0, v
    corregidas = {}
    orden = sorted(grupo, key=lambda c: (-c[1], -float(np.mean(np.abs(c[2][:400])) / (np.std(np.abs(c[2][:400])) + 1e-9))))
    for _, _, blandos, pol in orden[:80]:
        largo = _bytes(blandos, pol)[0]
        if not 14 <= largo <= 128 or len(blandos) < (largo + 3) * 8 + 1:
            continue
        s = blandos[:(largo + 3) * 8 + 1].copy()
        for j in np.argsort(np.abs(s))[:DUDOSOS]:
            s[j] = -s[j]
            t = _valida(_bytes(s, pol))
            s[j] = -s[j]
            if t and t[1:1 + len(CABECERA)] == CABECERA:
                corregidas[t] = corregidas.get(t, 0) + 1
                break
    if corregidas:
        t, v = max(corregidas.items(), key=lambda kv: kv[1])
        if v >= MIN_VARIANTES:
            return t, 1, v
    return None


def _leer_rafaga(z, a, b, portadora):
    """[(segundo, trama, cambiados, demodulaciones)] de una rafaga (puede llevar varios paquetes seguidos)."""
    ini = max(int((a - 0.05) * FS), 0); fin = min(int((b + 0.08) * FS), ini + int(1.2 * FS))
    cand = sorted(_demodular(z[ini:fin], portadora), key=lambda c: c[0])
    grupos = []
    for c in cand:
        if grupos and c[0] - grupos[-1][-1][0] < 0.004:
            grupos[-1].append(c)
        else:
            grupos.append([c])
    out = []
    for g in grupos:
        if len(g) < 5:
            continue
        r = _leer_grupo(g)
        if r:
            out.append((ini / FS + g[0][0], r[0], r[1], r[2]))
    return out


def analizar(ruta_iq, utc0, tle, perfil, f_sintonia, carpeta, rx=None, log=print, progreso=lambda p: None):
    out = {"nombre": "Out of the Box", "modo": "GMSK 9600, trama EnduroSat", "n_tramas": 0, "corregidas": 0, "n_rafagas": 0,
           "desfase_hz": None, "tramas": [], "avisos": []}
    iq = leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != FS:
        out["avisos"].append("Out of the Box: sus paquetes se leen desde la grabación IQ (banda base, 48 kHz) del SDR: carga ese WAV o un ZIP que lo incluya.")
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

    todas = rafagas(z)
    claras = [r for r in todas if r[2] >= 40 and abs(r[3]) <= 9000]
    portadora = max(claras, key=lambda r: r[2])[3] if claras else DESFASE_TIPICO
    lista = [r for r in todas if abs(r[3] - portadora) <= 600]
    lista = sorted(sorted(lista, key=lambda r: -r[2])[:MAX_RAFAGAS])
    out["n_rafagas"] = len(lista); out["desfase_hz"] = round(portadora)
    log(f"Out of the Box: {len(lista)} ráfaga(s) a {portadora:+.0f} Hz de la frecuencia nominal")
    halladas = []
    for k, (a, b, _, f) in enumerate(lista, 1):
        for h in _leer_rafaga(z, a, b, f):
            if not any(h[1] == x[1] and abs(h[0] - x[0]) < 0.3 for x in halladas):
                halladas.append(h)
        progreso(k / len(lista))
    halladas.sort()
    out["n_tramas"] = len(halladas)
    out["corregidas"] = sum(1 for h in halladas if h[2])
    out["tramas"] = [{"n": k, "segundo": round(float(t), 2), "bytes": int(d[0]), "corregidos": c, "variantes": v, "hex": d.hex()}
                     for k, (t, d, c, v) in enumerate(halladas, 1)]
    if not halladas:
        out["avisos"].append("Out of the Box: ningún paquete pasó el CRC. Eso no demuestra que no transmitiera: conserva la grabación.")
        log("Out of the Box: sin paquetes con CRC")
        return out
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / "OOTB_tramas.csv"
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.DictWriter(fh, list(out["tramas"][0])); wr.writeheader()
        wr.writerows({k: C.celda_csv(v) for k, v in f.items()} for f in out["tramas"])
    out["archivos"] = {"csv": ruta}
    log(f"Out of the Box: {out['n_tramas']} paquete(s) con CRC")
    return out
