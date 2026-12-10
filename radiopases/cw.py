# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Deteccion de balizas CW (morse): tono estrecho que se enciende y apaga. Limpieza del audio y lectura tentativa."""
import wave
import numpy as np
from scipy.signal import butter, hilbert, sosfiltfilt, spectrogram

FS = 48000
MORSE = {".-": "A", "-...": "B", "-.-.": "C", "-..": "D", ".": "E", "..-.": "F", "--.": "G", "....": "H", "..": "I", ".---": "J", "-.-": "K",
         ".-..": "L", "--": "M", "-.": "N", "---": "O", ".--.": "P", "--.-": "Q", ".-.": "R", "...": "S", "-": "T", "..-": "U", "...-": "V",
         ".--": "W", "-..-": "X", "-.--": "Y", "--..": "Z", "-----": "0", ".----": "1", "..---": "2", "...--": "3", "....-": "4",
         ".....": "5", "-....": "6", "--...": "7", "---..": "8", "----.": "9", "/": "/", "-..-.": "/", "..--..": "?"}


def detectar(x, fmin=300, fmax=3200, umbral=16.0, min_seg=15.0):
    """Busca un tono que aparece a rafagas. Devuelve lista de {freq, razon, duty, t0, t1}. Los ruidos de banda ancha
    y las lineas fijas del equipo (siempre encendidas) no cuentan: se exige que el tono se destaque solo a ratos."""
    if len(x) < FS * 8:
        return []
    f, t, S = spectrogram(x, FS, nperseg=8192, noverlap=6144, mode="psd")
    b = (f >= fmin) & (f <= fmax); f = f[b]; S = S[b].T + 1e-20
    med = np.median(S, 0); p99 = np.percentile(S, 99, 0)
    r = p99 / med
    # contraste local: el pico debe superar a sus vecinos
    k = 12; vec = np.array([np.median(np.r_[r[max(0, i - k):max(0, i - 2)], r[i + 3:i + k + 1]]) if i > 2 else np.median(r[3:k]) for i in range(len(r))])
    puntaje = r / np.maximum(vec, 1e-9)
    out = []
    for i in np.argsort(-puntaje)[:6]:
        if r[i] < umbral or puntaje[i] < 2.0:
            continue
        if any(abs(f[i] - o["freq"]) < 60 for o in out):
            continue
        # la rafaga debe estar encendida solo una parte del tiempo (no portadora continua)
        on = S[:, i] > med[i] * 8
        duty = float(on.mean())
        if not (0.01 <= duty <= 0.7):
            continue
        # afinar frecuencia
        fi = int(np.argmax(S[:, max(0, i - 2):i + 3].sum(0))) + max(0, i - 2)
        out.append({"freq": float(round(f[fi], 1)), "razon": float(round(r[i], 1)), "duty": round(duty, 3)})
    return out[:3]


def envolvente(x, f0, ancho=18, ms=10):
    y = sosfiltfilt(butter(4, [f0 - ancho, f0 + ancho], "band", fs=FS, output="sos"), x)
    h = int(FS * 0.022); e = np.convolve(np.abs(hilbert(y)), np.ones(h) / h, "same")
    return y, e


def _refer(x, f0, desp):
    s = sosfiltfilt(butter(4, [f0 + desp - 15, f0 + desp + 15], "band", fs=FS, output="sos"), x)
    h = int(FS * 0.022); return np.convolve(np.abs(hilbert(s)), np.ones(h) / h, "same")


def compuerta(x, f0, k=1.6):
    """Filtro estrecho + compuerta de ruido. Conserva la senal real (no sintetiza). Devuelve (audio, puerta, d, umbral)."""
    y, e = envolvente(x, f0)
    ruido = (_refer(x, f0, 75) + _refer(x, f0, -75)) / 2
    d = np.clip(e - ruido, 0, None); th = k * np.percentile(d, 90) * 0.6
    h = int(FS * 0.006); g = np.clip((d - th) / (th * 0.8 + 1e-12), 0, 1); g = np.convolve(g, np.ones(h) / h, "same")
    out = y * g
    pico = np.percentile(np.abs(out), 99.9)
    out = np.clip(out * 0.9 / (pico + 1e-12), -0.95, 0.95)
    return out, g, d, th


def guardar_wav(audio, ruta):
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(FS); w.writeframes((audio * 32767).astype("<i2").tobytes())


def marcas(g, d, th, fs_env=FS):
    """Marcas (inicio_s, duracion_s) a partir de la compuerta."""
    on = g > 0.5; res = []; i = 0; n = len(on)
    paso = 100; sub = on[::fs_env // paso]
    while i < len(sub):
        if sub[i]:
            j = i
            while j < len(sub) and sub[j]:
                j += 1
            if (j - i) >= 5:                    # >= 50 ms
                res.append((i / paso, (j - i) / paso))
            i = j
        else:
            i += 1
    return res


def leer_morse(ms):
    """Lectura TENTATIVA: agrupa las marcas en puntos y rayas. Devuelve dict con texto, wpm y confianza."""
    if len(ms) < 6:
        return {"texto": "", "wpm": None, "confianza": 0.0, "marcas": len(ms), "puntos_ms": None}
    dur = np.array([d for _, d in ms])
    cortas = dur[dur <= np.percentile(dur, 60)]
    punto = float(np.median(cortas)) if len(cortas) else float(np.median(dur))
    punto = min(max(punto, 0.06), 0.25)
    texto = []; letra = ""; claras = 0
    for i, (t, d) in enumerate(ms):
        r = d / punto
        if r < 1.8:
            letra += "."; claras += abs(r - 1) < 0.5
        else:
            letra += "-"; claras += abs(r - 3) < 0.9
        gap = (ms[i + 1][0] - (t + d)) / punto if i + 1 < len(ms) else 99
        if gap > 2.2:
            texto.append(MORSE.get(letra, "?")); letra = ""
            if gap > 5.5:
                texto.append(" ")
    letras = "".join(texto).strip()
    reconocidas = sum(c not in "? " for c in letras) / max(len([c for c in letras if c != " "]), 1)
    ls = [c for c in letras if c not in " ?"]
    comunes = sum(c in "ETI" for c in ls) / max(len(ls), 1)          # el ruido da casi solo E, T, I
    diversidad = min(1.0, len(set(ls)) / max(len(ls), 1) * 1.6) * (1.0 if comunes < 0.4 else 0.4)
    conf = float(claras / len(ms) * reconocidas) * diversidad
    return {"texto": letras, "wpm": round(1.2 / punto, 1), "confianza": round(conf, 2),
            "marcas": len(ms), "puntos_ms": round(punto * 1000)}


def analizar(x, f0):
    audio, g, d, th = compuerta(x, f0)
    ms = marcas(g, d, th)
    r = leer_morse(ms)
    r.update({"freq": f0, "apertura_pct": round(float((g > 0.5).mean() * 100), 1), "lista_marcas": [(round(a, 2), round(b, 2)) for a, b in ms][:400]})
    return audio, r


def buscar(x, forzar_freq=None):
    """Detecta candidatos y los puntua con la regularidad del manipulado (marcas de 50-600 ms, una mayoria de puntos).
    Devuelve [(puntaje, audio_limpio, resultado)] ordenado. Con forzar_freq analiza solo esa frecuencia."""
    cands = [{"freq": float(forzar_freq), "razon": 0, "duty": 0}] if forzar_freq else detectar(x)
    out = []
    for c in cands:
        a, r = analizar(x, c["freq"]); ms = r["lista_marcas"]
        if len(ms) < (6 if forzar_freq else 8):
            continue
        dur = np.array([d for _, d in ms]); plaus = float(((dur >= 0.05) & (dur <= 0.6)).mean())
        gaps = np.array([ms[i + 1][0] - (ms[i][0] + ms[i][1]) for i in range(len(ms) - 1)]) if len(ms) > 1 else np.array([1.0])
        cortos = float((gaps < 0.35).mean())          # en morse real hay muchos huecos de 1 unidad
        puntaje = len(ms) * plaus * (0.3 + cortos) * (0.3 + r["confianza"])
        r.update({"razon": c["razon"], "duty": c["duty"], "plausibles": round(plaus, 2), "huecos_cortos": round(cortos, 2), "puntaje": round(puntaje, 1)})
        out.append((puntaje, a, r))
    out.sort(key=lambda t: -t[0])
    return out
