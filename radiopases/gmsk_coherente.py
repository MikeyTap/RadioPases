# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Segundo lector de FSK/GMSK AX.25 con G3RUH (9600 y 4800 Bd) desde la IQ: demodulacion coherente.

El lector normal (iq_generico) demodula en FM. Con señales de prueba, este saca rafagas unos 5 dB mas debiles.
Trata la señal como MSK (indice 0,5): portadora por las dos rayas del cuadrado, fase seguida con ventanas cortas.
- Una trama se acepta solo con FCS correcto e indicativos legibles; no se cambia ningun bit.
- Aparte se anota si se leyo la cabecera AX.25 (indicativos) en rafagas sin FCS correcto: sirve para saber de quien era
  la señal, pero no es un paquete recibido."""
import collections
import re
import numpy as np
from scipy.signal import fftconvolve, firwin, oaconvolve, resample_poly

FS = 48000
U = 4                                   # sobremuestreo para el reloj de simbolo
FC_MAX = 8000.0                         # desfase de portadora que se busca (Hz)
MAX_CANDIDATAS = 90
BANDERA = bytes([0, 1, 1, 1, 1, 1, 1, 0])


def fcs(datos):
    c = 0xFFFF
    for v in datos:
        c ^= v
        for _ in range(8):
            c = (c >> 1) ^ 0x8408 if c & 1 else c >> 1
    return c ^ 0xFFFF


def _destuff(p):
    """Bits (bytes 0/1) sin el relleno HDLC, hasta el primer error de trama."""
    q = bytearray(); unos = 0
    for b in p:
        if unos == 5:
            unos = 0
            if b == 0:
                continue
            break
        q.append(b); unos = unos + 1 if b else 0
    return np.packbits(np.frombuffer(bytes(q[:len(q) // 8 * 8]), np.uint8), bitorder="little").tobytes()


def _indicativo(b):
    if any(v & 1 for v in b[:6]):
        return None
    c = bytes(v >> 1 for v in b[:6]).decode("ascii", "replace").rstrip()
    if not re.fullmatch(r"[A-Z0-9]{3,6}", c):
        return None
    s = (b[6] >> 1) & 15
    return c + (f"-{s}" if s else "")


def direccion(trama):
    """'ORIGEN>DESTINO' si la cabecera AX.25 es legible, o None."""
    if len(trama) < 16 or trama[13] & 1 == 0 or trama[14] != 0x03:
        return None
    d, o = _indicativo(trama[0:7]), _indicativo(trama[7:14])
    return f"{o}>{d}" if d and o else None


def tramas(bits):
    """G3RUH + NRZI + HDLC. ([tramas con FCS correcto], {cabeceras legibles tras una bandera})."""
    d = bits.copy(); d[12:] ^= bits[:-12]; d[17:] ^= bits[:-17]
    s = (1 ^ d[1:] ^ d[:-1]).astype(np.uint8).tobytes()
    partes = s.split(BANDERA)
    buenas, cabeceras = [], set()
    for p in partes[1:]:
        if len(p) < 130:
            continue
        by = _destuff(p[:2700])
        cab = direccion(by)
        if cab:
            cabeceras.add(cab)
            for n in (len(by),):
                if n >= 18 and fcs(by[:n - 2]) == by[n - 2] | by[n - 1] << 8:
                    buenas.append(by[:n - 2])
    return buenas, cabeceras


def candidatas(z, baud, progreso=lambda p: None):
    """[(puntaje, centro_s, portadora_hz)] de las posibles rafagas: las dos rayas de la señal al cuadrado a la vez."""
    y = oaconvolve(z, firwin(255, min(FC_MAX + 0.8 * baud, 20000), fs=FS).astype(np.float32), "same")
    y = y / (np.std(y) + 1e-20)
    largo, salto, n = int(0.06 * FS), int(0.03 * FS), 1 << 14
    df = FS / n
    fcs_hz = np.arange(-FC_MAX, FC_MAX + 1, df)
    alta = np.round((2 * fcs_hz + baud / 2) / df).astype(int) % n
    baja = np.round((2 * fcs_hz - baud / 2) / df).astype(int) % n
    banda = np.abs(np.fft.fftfreq(n, 1 / FS)) < 20000
    todas = []
    inicios = range(0, max(1, len(y) - largo), salto)
    for k, i in enumerate(inicios):
        p = np.abs(np.fft.fft(y[i:i + largo] ** 2, n)) ** 2
        s = np.sqrt(p[alta] * p[baja]) / (np.median(p[banda]) + 1e-20)
        j = int(np.argmax(s))
        todas.append((float(s[j]), (i + largo / 2) / FS, float(fcs_hz[j])))
        if k % 1000 == 0:
            progreso(k / len(inicios))
    elegidas = []
    for c in sorted(todas, reverse=True):
        if all(abs(c[1] - e[1]) >= 0.2 for e in elegidas):
            elegidas.append(c)
            if len(elegidas) >= MAX_CANDIDATAS:
                break
    return elegidas


def _portadora(x, baud):
    """Portadora de un trozo, con la suma de las dos rayas."""
    n = 1 << 16
    s = np.abs(np.fft.fft(x ** 2, n)) ** 2; df = FS / n
    fcs_hz = np.arange(-FC_MAX, FC_MAX + 1, df / 2)
    puntos = s[np.round((2 * fcs_hz + baud / 2) / df).astype(int) % n] + s[np.round((2 * fcs_hz - baud / 2) / df).astype(int) % n]
    return float(fcs_hz[int(np.argmax(puntos))])


def demodular(x, baud, portadoras):
    """Todas las lecturas de un trozo de IQ a 48 kS/s: (tramas con FCS, cabeceras legibles)."""
    F = FS * U; T = F / baud
    y = resample_poly(x, U, 1); t = np.arange(len(y)) / F
    k1 = np.arange(-int(T), int(T) + 1); k2 = np.arange(-int(1.3 * T), int(1.3 * T) + 1)
    formas = (np.cos(np.pi * k1 / (2 * T)), np.cos(np.pi * k2 / (2.6 * T)) ** 2)
    buenas, cabeceras = set(), set()
    for fc in portadoras:
        base = y * np.exp(-2j * np.pi * fc * t)
        for h in formas:
            m = fftconvolve(base, h, "same")
            for tau in np.arange(0.0, T, T / 10):
                pos = tau + np.arange(int((len(m) - tau - 2) / T)) * T
                i = pos.astype(int); f = pos - i
                r = (m[i] * (1 - f) + m[i + 1] * f) * ((-1j) ** (np.arange(len(i)) % 4))
                r2 = r * r
                for memoria in (48, 96, 200, 400):
                    fase = np.unwrap(np.angle(fftconvolve(r2, np.ones(memoria) / memoria, "same"))) / 2
                    a = np.real(r * np.exp(-1j * fase))
                    b, c = tramas((a[1:] * a[:-1] > 0).astype(np.uint8))
                    buenas.update(b); cabeceras.update(c)
    return buenas, cabeceras


def buscar(z, baud, log=print, progreso=lambda p: None, nombre=""):
    """(z: IQ a 48 kS/s ya sin Doppler) -> ({trama: segundo}, {cabecera: [segundos de rafagas distintas]})."""
    z = np.asarray(z, np.complex64)
    cands = candidatas(z, baud, progreso=lambda p: progreso(0.15 * p))
    if not cands:
        return {}, {}
    comun = float(np.median([c[2] for c in cands[:12]]))        # sin Doppler, el desfase es casi el mismo en todo el pase
    halladas, cabeceras = {}, collections.defaultdict(list)
    for k, (_, centro, fc) in enumerate(sorted(cands, key=lambda c: c[1]), 1):
        a = int(max(0.0, centro - 0.25) * FS); x = z[a:a + int(0.55 * FS)]
        if len(x) < int(0.1 * FS):
            continue
        x = x / (np.std(x) + 1e-20)
        fina = _portadora(x[int(0.15 * FS):int(0.35 * FS)] if len(x) > int(0.35 * FS) else x, baud)
        portadoras = [comun, comun - 15, comun + 15] + ([fina] if abs(fina - comun) > 20 else [])
        buenas, cabs = demodular(x, baud, portadoras)
        for d in buenas:
            halladas.setdefault(d, round(a / FS, 2))
        for c in cabs:
            if not cabeceras[c] or centro - cabeceras[c][-1] > 0.6:
                cabeceras[c].append(round(centro, 2))
        progreso(0.15 + 0.85 * k / len(cands))
        if k % 10 == 0 or k == len(cands):
            log(f"{nombre}: lector coherente {k}/{len(cands)} ráfagas, {len(halladas)} trama(s) con CRC")
    return halladas, dict(cabeceras)
