# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Diagnostico para radios FM (equipos portatiles) que no corrigen el Doppler:
1) ventana de sintonia: en que tramo de la grabacion el satelite estuvo realmente dentro del filtro del radio (|desfase| pequeño);
2) portadoras FM: tramos donde una senal fuerte "aplasta" el ruido de fondo (silenciamiento del ruido FM), con su tono fijo si lo tiene.
Sirve para explicar por que no se oyo algo y para no decir 'SIN RESULTADOS' cuando si hubo una senal en el audio."""
import numpy as np
from scipy.signal import stft
from scipy.ndimage import uniform_filter1d

FS = 48000


def ventana_sintonia(orbita, ancho_khz=5.0):
    """orbita = tabla de analyze (t, elev, desfase_khz cada 30 s). Devuelve [(t0, t1, elev_max)] con elevacion > 0 y |desfase| < ancho."""
    if not orbita:
        return []
    t = np.array([r["t"] for r in orbita], float); el = np.array([r["elev"] for r in orbita], float); de = np.array([r["desfase_khz"] for r in orbita], float)
    tt = np.arange(0, t[-1] + 1, 1.0); e = np.interp(tt, t, el); d = np.interp(tt, t, de)
    ok = (e > 0) & (np.abs(d) < ancho_khz)
    i = np.flatnonzero(np.diff(np.r_[0, ok.astype(int), 0])); out = []
    for a, b in zip(i[::2], i[1::2]):
        if b - a >= 5:
            out.append((float(tt[a]), float(tt[b - 1]), round(float(e[a:b].max()), 1)))
    return out


def episodios(x, min_s=8.0, caida_db=3.0, hueco_s=3.0):
    """Tramos de >= min_s segundos donde la potencia de 4-8 kHz cae > caida_db bajo su mediana (portadora FM presente; el ruido FM
    sube con la frecuencia y desaparece cuando una senal fuerte captura el discriminador). No aplica a audio de SDR ya filtrado a <3 kHz.
    Para cada uno busca un tono fijo (300-1500 Hz) y sus armonicos. [{t0, t1, caida_db, tono_hz, tono_db, armonicos}]"""
    f, t, Z = stft(x.astype(np.float32), FS, nperseg=FS // 2, noverlap=0, padded=False)     # ventanas de 0,5 s
    P = np.abs(Z) ** 2 + 1e-18; b = (f >= 4000) & (f <= 8000)
    hi = 10 * np.log10(P[b].mean(axis=0)); ref = np.median(hi)
    if ref < -85:                                  # audio sin ruido FM en 4-8 kHz (SDR/CW filtrado): el metodo no sirve
        return []
    ok = uniform_filter1d((hi < ref - caida_db).astype(float), 3) > 0.5
    i = np.flatnonzero(np.diff(np.r_[0, ok.astype(int), 0])); tr = [[a, b_] for a, b_ in zip(i[::2], i[1::2])]
    fus = []
    for a, b_ in tr:
        if fus and (a - fus[-1][1]) * 0.5 <= hueco_s:
            fus[-1][1] = b_
        else:
            fus.append([a, b_])
    out = []
    for a, b_ in fus:
        if (b_ - a) * 0.5 < min_s:
            continue
        seg = P[:, a:b_]; caida = float(ref - hi[a:b_].mean())
        espec = seg.mean(axis=1); m = (f >= 300) & (f <= 1500); fb = f[m]; loc = np.convolve(espec[m], np.ones(41) / 41, "same")
        k = int(np.argmax(espec[m] / loc)); ratio = float(espec[m][k] / loc[k]); f0 = float(fb[k])
        tono = f0 if ratio > 6 else None; arm = 0
        if tono:
            for h in (2, 3, 4, 5):
                mm = (f > tono * h - 40) & (f < tono * h + 40)
                if mm.any():
                    cl = (f > tono * h - 300) & (f < tono * h + 300)
                    if espec[mm].max() / np.median(espec[cl]) > 4:
                        arm += 1
        out.append({"t0": round(a * 0.5, 1), "t1": round(b_ * 0.5, 1), "caida_db": round(caida, 1), "tono_hz": round(tono) if tono else None,
                    "tono_db": round(10 * np.log10(ratio), 1) if tono else None, "armonicos": arm})
    return out
