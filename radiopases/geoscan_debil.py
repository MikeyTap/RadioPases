# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Lector de señal debil para la trama Geoscan (FSK 9600, desviacion 4,8 kHz), rafaga por rafaga desde la IQ a 48 kHz.

Cuando las rafagas llegan demasiado debiles para el demodulador de gr_satellites, aqui se busca cada una, se prueban
varias sintonias, tiempos y filtros, y si hace falta se corrigen los bits mas dudosos. Con tantos intentos un CRC de
16 bits puede acertar por azar, asi que una trama solo se acepta si ademas su cabecera es de Geoscan y la hora que
trae dentro coincide con la de la grabacion. Lo que no cumple las tres cosas se descarta."""
import datetime as dt
import itertools
import numpy as np
from scipy.signal import fftconvolve, resample_poly

FS_IQ = 48000
UP = 4; FS = FS_IQ * UP; T = 20                     # 20 muestras por bit
MARGEN_HORA_S = 300                                 # los relojes de a bordo pueden ir algo desfasados
MAX_RAFAGAS = 40
BALIZA = bytes.fromhex("848a")                      # baliza: hora Unix (s) en los bytes 17 a 20
OTRO = bytes.fromhex("0c984605bd42")                # segundo paquete: hora Unix (ms) en los bytes 6 a 13


def _bits(h):
    return np.unpackbits(np.frombuffer(bytes.fromhex(h), np.uint8))


def pn9(n):
    reg = 0x1FF; out = bytearray()
    for _ in range(n):
        out.append(reg & 0xFF)
        for _ in range(8):
            reg = (reg >> 1) | (((reg ^ (reg >> 5)) & 1) << 8)
    return np.frombuffer(bytes(out), np.uint8)


_TABLA = []
for _x in range(256):
    _c = _x << 8
    for _ in range(8):
        _c = ((_c << 1) ^ 0x8005) & 0xFFFF if _c & 0x8000 else (_c << 1) & 0xFFFF
    _TABLA.append(_c)


def crc(datos):
    c = 0xFFFF
    for x in datos:
        c = ((c << 8) & 0xFFFF) ^ _TABLA[(c >> 8) ^ x]
    return c


def hora_coherente(trama, utc):
    """utc: momento de la rafaga (segundos Unix)."""
    if trama[:2] == BALIZA:
        h = int.from_bytes(trama[17:21], "little")
    elif trama[:6] == OTRO:
        h = int.from_bytes(trama[6:14], "little") / 1000
    else:
        return False
    return abs(h - utc) <= MARGEN_HORA_S


def rafagas(z):
    """[(segundo, duracion, nivel)] de las rafagas cortas, en cualquier punto de la banda."""
    n = 480; bloque = 1000; e = []
    for a in range(0, len(z) // n, bloque):                        # por bloques de 10 s, para no llenar la memoria
        m = min(bloque, len(z) // n - a)
        S = np.abs(np.fft.fft(np.asarray(z[a * n:(a + m) * n], np.complex64).reshape(m, n) * np.hanning(n), 512, axis=1)) ** 2
        e.append(np.fft.fftshift(S, axes=1).astype(np.float32))
    if not e:
        return []
    S = np.concatenate(e); S /= np.median(S[::7], axis=0) + 1e-9
    ancho = 150                                                     # unos 14 kHz
    c = np.cumsum(np.pad(S, ((0, 0), (1, 0))), axis=1); v = (c[:, ancho:] - c[:, :-ancho]) / ancho
    s = np.convolve(v.max(axis=1), np.ones(5) / 5, "same")
    med = np.median(s); umbral = med + 6 * 1.4826 * np.median(np.abs(s - med))
    on = s > umbral; out = []; i = 0
    while i < len(s):
        if on[i]:
            j = i
            while j < len(s) and on[j:j + 4].any():
                j += 1
            if 5 <= j - i <= 60:
                out.append((i * 0.01, (j - i) * 0.01, float(s[i:j].mean())))
            i = j
        i += 1
    return sorted(sorted(out, key=lambda r: -r[2])[:MAX_RAFAGAS])


def _plantillas(dev, bt):
    t = np.arange(-T, T + 1) / (T * 9600)
    g = np.exp(-2 * (np.pi * bt * 9600) ** 2 * t ** 2 / np.log(2)); g /= g.sum()
    out = []
    for p, c, n in itertools.product((0, 1), repeat=3):
        nrz = np.repeat([2 * p - 1, 2 * c - 1, 2 * n - 1], T).astype(float)
        fr = np.convolve(np.r_[[nrz[0]] * T, nrz, [nrz[-1]] * T], g, "same")[T:-T]
        ph = np.cumsum(2 * np.pi * dev * fr / FS); ph -= ph[T] - np.pi * dev * (2 * c - 1) / FS
        out.append(np.exp(1j * ph[T:2 * T]))
    return np.array(out).T.conj()


UNOS = [i for i in range(8) if i & 2]; CEROS = [i for i in range(8) if not i & 2]


def _suaves(cor, modo, ancho):
    """Valor suave de cada bit a partir de las correlaciones con las 8 combinaciones de tres bits."""
    if modo == "nc":
        m = np.abs(cor)
        return m[:, UNOS].max(1) - m[:, CEROS].max(1)
    r = np.arange(len(cor)); pick = cor[r, np.argmax(np.abs(cor), 1)]
    for _ in range(3):
        th = np.unwrap(np.angle(np.convolve(pick ** 2, np.hanning(ancho), "same"))) / 2
        m = np.real(cor * np.exp(-1j * th)[:, None])
        if np.median(m[r, np.argmax(np.abs(m), 1)]) < 0:
            m = -m
        pick = cor[r, np.argmax(m, 1)]
    return m[:, UNOS].max(1) - m[:, CEROS].max(1)


def _leer_rafaga(z, t, dur, utc, tam, plantillas):
    """(trama, bits corregidos) o None."""
    seg = np.asarray(z[max(0, int((t - 0.03) * FS_IQ)):int((t + dur + 0.05) * FS_IQ)], np.complex128)
    if len(seg) < 2000:
        return None
    # portadora: con desviacion 4,8 kHz quedan dos rayas separadas 9600 Hz
    n = 1 << 18; espectro = np.abs(np.fft.fftshift(np.fft.fft(seg, n))) ** 2; f = np.fft.fftshift(np.fft.fftfreq(n, 1 / FS_IQ))
    k = int(round(9600 / (FS_IQ / n))); par = espectro[:-k] + espectro[k:]; m = np.abs(f[:-k] + 4800) < 20000
    c0 = f[np.flatnonzero(m)[np.argmax(par[m])]] + 4800
    up = resample_poly(seg, UP, 1); nn = np.arange(len(up))
    sinc = _bits("AAAA930B51DE"); ns = len(sinc); total = ns + tam * 8; mezcla = pn9(tam)
    x = up * np.exp(-2j * np.pi * c0 * nn / FS)
    tono = lambda s: np.convolve(x * np.exp(-2j * np.pi * s * 4800 * nn / FS), np.ones(T), "valid")
    dif = np.abs(tono(1)) - np.abs(tono(-1))
    tpl = np.zeros((ns - 1) * T + 1); tpl[::T] = sinc * 2.0 - 1
    cor = fftconvolve(dif, tpl[::-1], "valid") / np.sqrt(np.maximum(fftconvolve(dif ** 2, np.abs(tpl[::-1]), "valid"), 1e-9) * ns)
    picos = []
    for i in np.argsort(cor)[::-1]:
        if i + (total + 2) * T < len(x) and all(abs(i - j) > 3 * T for j in picos):
            picos.append(int(i))
        if len(picos) == 2:
            break

    cabeceras = [_bits(h)[:len(_bits(h))] ^ np.unpackbits(mezcla)[:len(_bits(h))]
                 for h in ("848a82869e9c60a4a67264a664e103f0", "0c984605bd42")]

    def vale(bits):
        p = np.packbits(bits) ^ mezcla
        d = bytes(p[:tam - 2])
        if crc(d) == (int(p[tam - 2]) << 8 | int(p[tam - 1])) and hora_coherente(d, utc):
            return d
        return None

    lecturas = []
    for dc in (0, -25, 25, -60, 60):
        x = up * np.exp(-2j * np.pi * (c0 + dc) * nn / FS)
        for i0 in picos:
            for desfase in (0, -2, 2, -4, 4, -1, 1, -3, 3, -5, 5):
                j = i0 + desfase
                if j < 0 or j + total * T > len(x):
                    continue
                bloques = x[j:j + total * T].reshape(total, T)
                for tp in plantillas:
                    c = (bloques @ tp) * ((-1.0) ** np.arange(total))[:, None]
                    for modo, ancho in (("nc", 0), ("co", 41), ("co", 121)):
                        sv = _suaves(c, modo, ancho); duro = (sv > 0).astype(np.uint8)
                        fallos = int(np.sum(duro[16:ns] != sinc[16:]))
                        if fallos > 8:
                            continue
                        datos = duro[ns:]
                        d = vale(datos)
                        if d:
                            return d, 0
                        parecido = max(float(np.mean(datos[:len(h)] == h)) for h in cabeceras)
                        lecturas.append((parecido - 0.01 * fallos, parecido, datos, sv[ns:]))
    if not lecturas or max(e[1] for e in lecturas) < 0.85:          # solo se corrigen rafagas con buena cabecera
        return None
    lecturas.sort(key=lambda e: -e[0])
    media = np.mean([e[3] / (np.median(np.abs(e[3])) + 1e-9) for e in lecturas[:40]], 0)
    for datos, suave in [((media > 0).astype(np.uint8), media)] + [(e[2], e[3]) for e in lecturas[:12]]:
        d = vale(datos)
        if d:
            return d, 0
        dudosos = np.argsort(np.abs(suave))[:32]
        for cambio in itertools.chain(((i,) for i in dudosos), itertools.combinations(dudosos, 2), itertools.combinations(dudosos[:18], 3)):
            prueba = datos.copy(); prueba[list(cambio)] ^= 1
            d = vale(prueba)
            if d:
                return d, len(cambio)
    return None


def buscar(z, utc0, tam=74, log=print):
    """z: IQ a 48 kHz tal como llego; utc0: inicio de la grabacion (UTC, sin zona). Devuelve [(segundo, trama, corregidos)]."""
    u0 = utc0.replace(tzinfo=dt.timezone.utc).timestamp() if utc0.tzinfo is None else utc0.timestamp()
    lista = rafagas(z)
    if not lista:
        return []
    plantillas = [_plantillas(d, b) for d, b in ((4800, 0.5), (4800, 1.0), (4800, 2.0), (4400, 0.5), (5200, 0.5))]
    out = []
    for k, (t, dur, _) in enumerate(lista, 1):
        r = _leer_rafaga(z, t, dur, u0 + t, tam, plantillas)
        if r:
            out.append((round(t, 2), r[0], r[1]))
        log(f"Geoscan (señal débil): ráfaga {k}/{len(lista)}, {len(out)} trama(s)")
    return out
