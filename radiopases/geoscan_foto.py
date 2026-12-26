# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Fotos Geoscan con señal débil: tandas largas de tramas de 72 bytes que el demodulador normal casi no lee.

El FSK de 9600 baudios con desviación de 4,8 kHz deja dos rayas fijas separadas 9600 Hz; con su fase se demodula de forma
coherente. Las tramas de una tanda van seguidas y cada una lleva el siguiente trozo de 54 bytes de la foto, así que la
cabecera, la posición y los tres ceros finales se saben de antemano. Una trama solo se entrega si pasa el CRC-16: tal como
llegó, o tras poner esos campos conocidos y, como mucho, cambiar un bit dudoso (se cuenta aparte como corregida)."""
import collections
import numpy as np
from scipy.signal import fftconvolve, firwin, resample_poly
from .geoscan_debil import crc, pn9

FI = 48000
UP = 4
FS = FI * UP
RB = 9600.0
SPB = FS / RB                                  # muestras por bit
TAM = 74                                       # 72 bytes mas el CRC
TROZO = 54
PERIODO = 0.07573                              # segundos entre tramas seguidas, si no se puede medir
VENTANAS = (0.02, 0.012, 0.06)                 # cuanto se promedia la fase de las rayas
_SINC = np.unpackbits(np.frombuffer(bytes.fromhex("AAAA930B51DE"), np.uint8)).astype(float) * 2 - 1
_MEZCLA = pn9(TAM)


def tramos(z, minimo=0.4, maximo=2.5):
    """[(a, b)] en muestras: ratos de señal continua de al menos 0,4 s (una baliza suelta dura mucho menos)."""
    n = 2400                                                        # 50 ms
    m = len(z) // n
    if m < 20:
        return []
    f = np.abs(np.fft.fftfreq(n, 1 / FI)) < 10000
    p = np.array([np.sum(np.abs(np.fft.fft(z[k * n:(k + 1) * n])[f]) ** 2) for k in range(m)])
    on = p > 1.25 * np.percentile(p, 10)
    out = []; i = 0
    while i < m:
        if on[i]:
            j = i
            while j < m and on[j:j + 2].any():
                j += 1
            dur = (j - i) * n / FI
            if dur >= minimo:
                paso = int(maximo * FI)                             # los ratos muy largos se parten
                for a in range(i * n, j * n, paso):
                    out.append((max(0, a - FI // 10), min(len(z), min(j * n, a + paso) + FI // 10)))
            i = j
        i += 1
    return out


def demodular(s, ventana):
    """Señal suave (positiva = 1) de un tramo de IQ, usando como referencia la fase de las dos rayas."""
    n = 1 << 20
    e = np.abs(np.fft.fft(s, n)) ** 2; f = np.fft.fftfreq(n, 1 / FI)
    k = int(round(RB / (FI / n)))
    par = np.roll(e, k // 2) + np.roll(e, -(k - k // 2))
    c0 = f[np.where(np.abs(f) < 8000, par, 0).argmax()]             # centro entre las dos rayas
    up = resample_poly(s, UP, 1); t = np.arange(len(up)) / FS
    h = firwin(UP * 40 + 1, 9000, fs=FS); w = np.hanning(int(ventana * FS)); d = np.zeros(len(up))
    for signo in (1, -1):
        y = fftconvolve(up * np.exp(-2j * np.pi * (c0 + signo * RB / 2) * t), h, "same")
        ref = fftconvolve(y, w, "same")
        d += signo * np.real(y * np.conj(ref) / (np.abs(ref) + 1e-12))
    return d


def sincronias(d):
    """[(muestra, valores suaves de los 592 bits)] de cada trama que empieza en la señal demodulada."""
    ancho = int(SPB)
    caja = fftconvolve(d, np.ones(ancho) / ancho, "same")
    idx = np.round((np.arange(len(_SINC)) + 0.5) * SPB).astype(int)
    k = np.zeros(idx[-1] + 1); k[idx] = _SINC
    if len(caja) <= len(k):
        return []
    c = fftconvolve(caja, k[::-1], "valid")
    c /= np.sqrt(np.maximum(fftconvolve(caja ** 2, np.abs(k[::-1]), "valid"), 1e-9) * len(_SINC))
    cand = np.where(c > 0.6)[0]; picos = []
    for i in cand[np.argsort(-c[cand])]:
        if all(abs(i - j) > 600 * SPB for j in picos):
            picos.append(int(i))
    out = []
    for i in sorted(picos):
        pos = np.round(i + (len(_SINC) + np.arange(TAM * 8) + 0.5) * SPB).astype(int)
        if pos[-1] < len(caja):
            out.append((i, caja[pos]))
    return out


def _bytes(suave):
    return bytes(np.packbits(suave > 0) ^ _MEZCLA)


def _vale(f):
    return crc(f[:72]) == (f[72] << 8 | f[73])


def _con_campos(f, cabecera, ident, pos):
    g = bytearray(f)
    g[:9] = cabecera; g[9:13] = int(pos).to_bytes(4, "little"); g[13:15] = ident; g[69:72] = b"\0\0\0"
    return bytes(g)


def comprobar(suave, cabecera, ident, pos, dudosos=10):
    """(trama de 72 bytes, corregida) si pasa el CRC; si no, None. pos None: solo se prueba tal como llego."""
    f = _bytes(suave)
    if _vale(f):
        return f[:72], False
    if pos is None:
        return None
    g = _con_campos(f, cabecera, ident, pos)
    if _vale(g):
        return g[:72], True
    base = np.unpackbits(np.frombuffer(g, np.uint8) ^ _MEZCLA)
    libres = [q for q in np.argsort(np.abs(suave)) if 120 <= q < 552 or q >= 576][:dudosos]
    for q in libres:
        base[q] ^= 1
        h = bytes(np.packbits(base) ^ _MEZCLA)
        base[q] ^= 1
        if _vale(h):
            return h[:72], True
    return None


def _mayoria(filas):
    return bytes(collections.Counter(c).most_common(1)[0][0] for c in zip(*filas))


def buscar(z, log=print):
    """z: IQ a 48 kHz ya corregida de Doppler. None si no hay una foto en camino; si la hay, un dict con las tramas
    comprobadas [(segundo, bytes, corregida)], los trozos oidos {posicion: (datos, crc correcto)} y el resumen."""
    z = np.asarray(z, np.complex64)
    lista = tramos(z)
    leidos = []                                                     # por tramo: [(segundo, ranura, [suaves])]
    for k, (a, b) in enumerate(lista, 1):
        ventanas = []
        for v in VENTANAS:
            ventanas.append([(a / FI + i / FS, sv) for i, sv in sincronias(demodular(z[a:b], v))])
            if v == VENTANAS[0] and len(ventanas[0]) < 4:           # sin tramas seguidas no es una tanda
                break
        if len(ventanas[0]) >= 4:
            t = [x for x, _ in ventanas[0]]
            pasos = [q - p for p, q in zip(t, t[1:]) if 0.07 < q - p < 0.085]
            periodo = float(np.median(pasos)) if pasos else PERIODO
            ranuras = {}
            for vent in ventanas:
                for seg, sv in vent:
                    r = int(round((seg - t[0]) / periodo))
                    ranuras.setdefault(r, (seg, []))[1].append(sv)
            grupo = []                                              # cada rafaga: tramas seguidas, sin huecos
            for r, (seg, sv) in sorted(ranuras.items()):
                if grupo and seg - grupo[-1][0] > 1.6 * periodo:    # en el hueco la foto no avanza
                    leidos.append(grupo); grupo = []
                grupo.append((seg, r, sv))
            leidos.append(grupo)
        log(f"Geoscan (foto): tramo {k}/{len(lista)}")
    # los trozos de foto acaban en tres ceros: se quedan solo las tandas donde casi siempre es asi
    leidos = [t for t in leidos if np.mean([b == 0 for _, _, sv in t for b in _bytes(sv[0])[69:72]]) >= 0.55]
    crudas = [_bytes(sv[0]) for tramo in leidos for _, _, sv in tramo]
    if len(crudas) < 20:
        return None
    cabecera = _mayoria([f[:9] for f in crudas]); ident = _mayoria([f[13:15] for f in crudas])
    tramas = {}; trozos = {}
    for tramo in leidos:
        primera = tramo[0][1]
        tramo = [(seg, r - primera, sv) for seg, r, sv in tramo]
        votos = collections.Counter()
        for _, r, sv in tramo:
            pos = int.from_bytes(_bytes(sv[0])[9:13], "little") - TROZO * r
            if 0 <= pos + TROZO * r < 4_000_000 and pos % TROZO == 0:
                votos[pos] += 1
        base, apoyos = votos.most_common(1)[0] if votos else (None, 0)
        fiable = apoyos >= 3 and apoyos >= 0.25 * len(tramo)
        for seg, r, suaves in tramo:
            pos = base + TROZO * r if fiable and base + TROZO * r >= 0 else None
            listas = suaves + ([np.mean(suaves, 0)] if len(suaves) > 1 else [])
            ok = next((x for x in (comprobar(sv, cabecera, ident, pos) for sv in listas) if x), None)
            if ok:
                d, corregida = ok
                tramas.setdefault(d, (round(seg, 2), corregida))
                p = int.from_bytes(d[9:13], "little")
                if d[:9] == cabecera and p % TROZO == 0 and p < 4_000_000:
                    trozos[p] = (d[15:69], True)
            elif pos is not None:
                trozos.setdefault(pos, (_bytes(suaves[0])[15:69], False))
    if len(trozos) < 10:
        return None
    segs = [seg for tramo in leidos for seg, _, _ in tramo]
    return {"tramas": [(s, d, c) for d, (s, c) in tramas.items()], "trozos": trozos, "desde_s": round(min(segs)),
            "hasta_s": round(max(segs)), "hasta_byte": max(trozos) + TROZO, "con_crc": sum(ok for _, ok in trozos.values()),
            "oidos": len(trozos), "con_inicio": 0 in trozos}
