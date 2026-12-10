# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Melodias de baliza (secuencias de notas cortas, p. ej. Replicator-2): deteccion, recorte, limpieza y espectrograma.
No sintetiza nada: solo filtra, resta ruido y amplifica el audio recibido."""
import subprocess, wave
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.ndimage import uniform_filter, uniform_filter1d, median_filter
from scipy.signal import stft, istft, butter, sosfiltfilt
from . import config as C

FS = 48000
FMIN, FMAX = 280, 2600
NPERSEG, HOP = 4096, 512          # 85 ms de ventana, 10,7 ms de paso


def _picos(x):
    """Por cuadro: frecuencia del pico mas prominente en FMIN..FMAX y su prominencia (dB sobre la mediana local)."""
    f, t, Z = stft(x, FS, nperseg=NPERSEG, noverlap=NPERSEG - HOP, padded=False)
    P = np.abs(Z) ** 2 + 1e-18; b = (f >= FMIN) & (f <= FMAX); fb = f[b]; Pb = 10 * np.log10(P[b])
    fondo = median_filter(Pb, size=(61, 1))          # ~ +-1,3 kHz... (61 bins * 11,7 Hz = 715 Hz)
    prom = Pb - fondo; k = prom.argmax(0)
    return t, fb[k], prom[k, np.arange(len(t))]


def _artefacto(g):
    """True si el grupo de notas NO es una melodia: barrido monotono (tono que sube o baja, p. ej. una portadora fija vista a traves de
    la correccion Doppler), escalones periodicos (Doppler por software cada 2 s) o una sola altura dominante (portadora con parpadeo)."""
    hz = [h for *_, h in g]; n = len(hz)
    if 12 * np.log2(max(hz) / min(hz)) < 4.5:                  # una melodia recorre al menos ~4-5 semitonos; una portadora con deriva no
        return True
    pasos = [np.sign(hz[i + 1] - hz[i]) for i in range(n - 1) if hz[i + 1] != hz[i]]
    if len(pasos) >= 3 and abs(sum(pasos)) >= 0.8 * len(pasos):
        return True
    if n >= 6 and max(hz.count(h) for h in set(hz)) >= 0.6 * n:
        return True
    ini = np.array([a for a, _, _ in g]); cuentas = np.histogram(np.mod(ini, 2.0), bins=20, range=(0, 2.0))[0]
    cuentas = np.r_[cuentas, cuentas[:1]]; juntas = max(cuentas[i] + cuentas[i + 1] for i in range(20))
    if n >= 8 and juntas >= 5 and juntas >= 0.15 * n:          # varias notas que empiezan siempre en la misma fase de un ciclo de 2 s
        return True
    return False


def detectar(x, umbral_db=14.0, min_nota=0.10, hueco=2.0, min_notas=4, min_alturas=3, relajar=True):
    """Melodias de baliza. Primero con el umbral normal; si no hay ninguna, repite con un umbral mas bajo (senal debil o al borde del
    filtro del radio) pero con 6 notas minimo. Siempre descarta barridos, escalones periodicos y tonos con una sola altura."""
    out = _detectar(x, umbral_db, min_nota, hueco, min_notas, min_alturas)
    for m in out:
        m["sensibilidad"] = "normal"
    if not out and relajar:
        out = _detectar(x, 10.0, min_nota, hueco, 6, min_alturas)
        for m in out:
            m["sensibilidad"] = "alta (senal debil)"
    return out


def _detectar(x, umbral_db, min_nota, hueco, min_notas, min_alturas):
    """Devuelve [{t0,t1,notas:[(t0,t1,hz)], alturas}] ordenadas en el tiempo."""
    t, hz, prom = _picos(x); fuerte = prom > umbral_db
    notas = []; i = 0; n = len(t)
    while i < n:
        if not fuerte[i]:
            i += 1; continue
        j = i
        while j + 1 < n and fuerte[j + 1] and abs(np.log2(hz[j + 1] / hz[i])) < 0.05:   # misma altura (< ~3 %)
            j += 1
        dur = t[j] - t[i] + HOP / FS
        if min_nota <= dur <= 2.5:                       # tonos fijos > 2,5 s son portadoras/equipo, no notas
            notas.append((float(t[i]), float(t[j] + HOP / FS), float(np.median(hz[i:j + 1]))))
        i = j + 1
    grupos = []; cur = []
    for nt in notas:
        if cur and nt[0] - cur[-1][1] > hueco:
            grupos.append(cur); cur = []
        cur.append(nt)
    if cur:
        grupos.append(cur)
    out = []
    for g in grupos:
        bajas = [n_ for n_ in g if n_[2] <= 1300]      # pitidos agudos sueltos (restos de otra senal) no deben tumbar una melodia
        if len(bajas) >= 0.75 * len(g) and bajas:      # si los agudos son pocos se descartan; si son muchos (voz, datos, SSTV) el grupo se rechaza
            g = bajas
        alturas = len({int(round(12 * np.log2(h / 440.0))) for _, _, h in g})
        dur_n = [b - a for a, b, _ in g]; ritmo = sum(dur_n) / max(g[-1][1] - g[0][0], 1e-6)
        # una melodia de baliza: notas sostenidas (>= 0,2 s), poco silencio entre ellas y graves/medias (voz, SSTV y datos dan notas cortas, dispersas o agudas)
        if len(g) >= min_notas and alturas >= min_alturas and np.median(dur_n) >= 0.2 and ritmo >= 0.5 and max(h for *_, h in g) <= 1300 and not _artefacto(g):
            out.append({"t0": round(g[0][0], 2), "t1": round(g[-1][1], 2), "n_notas": len(g), "alturas": alturas,
                        "notas": [(round(a, 2), round(b, 2), round(h)) for a, b, h in g]})
    return out


IQ_VENTANA, IQ_PASO, IQ_UMBRAL = 12000, 960, 20.0      # 0,25 s de ventana, 20 ms de paso, pico/mediana minimo


def detectar_iq(y, min_nota=0.2, hueco=2.0, min_notas=4, min_alturas=3):
    """Melodia debil en audio demodulado del IQ (300-900 Hz). Ventana larga: gana sensibilidad frente a detectar().
    El umbral se fijo con grabaciones sin melodia (T.MicroSat-1, AO-73, KOSTKA y frecuencias vacias): alli no forma grupos."""
    n, nf = IQ_VENTANA, 65536; df = FS / nf; ban = slice(int(150 / df), int(1400 / df)); bus = np.arange(int(300 / df), int(900 / df))
    w = np.hanning(n); tramos = []; cur = []
    def cerrar():
        if cur and cur[-1][0] - cur[0][0] + IQ_PASO / FS >= min_nota:
            tramos.append((cur[0][0], cur[-1][0] + IQ_PASO / FS, float(np.median([c[1] for c in cur]))))
    for i in range(0, len(y) - n, IQ_PASO):
        S = np.abs(np.fft.rfft(y[i:i + n] * w, nf)) ** 2; j = bus[np.argmax(S[bus])]
        if S[j] < IQ_UMBRAL * (np.median(S[ban]) + 1e-20):
            continue
        t, f = (i + n / 2) / FS, j * df
        if cur and t - cur[-1][0] <= 0.07 and abs(12 * np.log2(f / np.median([c[1] for c in cur]))) < 0.5:
            cur.append((t, f))
        else:
            cerrar(); cur = [(t, f)]
    cerrar()
    grupos = []
    for nt in tramos:
        if grupos and nt[0] - grupos[-1][-1][1] <= hueco:
            grupos[-1].append(nt)
        else:
            grupos.append([nt])
    out = []
    for g in grupos:
        alturas = len({int(round(12 * np.log2(h / 440.0))) for *_, h in g})
        if len(g) >= min_notas and alturas >= min_alturas and not _artefacto(g):
            out.append({"t0": round(float(g[0][0]), 2), "t1": round(float(g[-1][1]), 2), "n_notas": len(g), "alturas": alturas, "sensibilidad": "IQ",
                        "notas": [(round(float(a), 2), round(float(b), 2), round(h)) for a, b, h in g]})
    return out


def _limpiar(seg, fmax=2200):
    """Filtro paso banda + resta espectral de ruido (percentil bajo por frecuencia) + compuerta suave."""
    seg = sosfiltfilt(butter(6, [FMIN, fmax], "band", fs=FS, output="sos"), seg)
    _, _, Z = stft(seg, FS, nperseg=NPERSEG, noverlap=NPERSEG - HOP)
    mag = np.abs(Z); nivel = uniform_filter1d(np.median(mag, axis=0), 5) + 1e-12        # nivel de ruido de cada instante
    ruido = np.percentile(mag / nivel, 50, axis=1, keepdims=True) * nivel                # sigue los saltos (portadora que silencia y se va)
    g = uniform_filter(np.clip((mag - 2.5 * ruido) / (mag + 1e-12), 0, 1), (1, 3))
    _, y = istft(Z * g, FS, nperseg=NPERSEG, noverlap=NPERSEG - HOP)
    return y / (np.max(np.abs(y)) + 1e-12) * 0.9, seg / (np.max(np.abs(seg)) + 1e-12) * 0.9


def _wav(ruta, y):
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(FS); w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def procesar(x, m, res_dir, pref="melodia", margen=6.0):
    """Recorta la melodia m con margen, genera limpia/filtrada (wav + mp3) y su espectrograma. Devuelve {archivos, t_ini, t_fin}."""
    a = max(0.0, m["t0"] - margen); b = min(len(x) / FS, m["t1"] + margen)
    tope = min(2200.0, max(h for *_, h in m["notas"]) * 1.25 + 50)          # paso banda ajustado a las notas: mucho menos soplido
    limpia, filtrada = _limpiar(x[int(a * FS):int(b * FS)], tope)
    res_dir.mkdir(parents=True, exist_ok=True)
    wl, wf, ml = res_dir / f"{pref}_limpia.wav", res_dir / f"{pref}_filtrada.wav", res_dir / f"{pref}_limpia.mp3"
    _wav(wl, limpia); _wav(wf, filtrada)
    subprocess.run([C.FFMPEG, "-y", "-loglevel", "error", "-i", str(wl), "-b:a", "192k", str(ml)])
    fig, ax = plt.subplots(2, 1, figsize=(12, 6), sharex=True)
    for q, y, nom in zip(ax, (filtrada, limpia), ("Filtrada y amplificada", "Limpia (resta de ruido)")):
        f, t, Z = stft(y, FS, nperseg=NPERSEG, noverlap=NPERSEG - 1024); k = f < 2000
        db = 20 * np.log10(np.abs(Z[k]) + 1e-6)
        q.pcolormesh(t + a, f[k], db, shading="auto", vmin=np.percentile(db, 20), vmax=np.percentile(db, 99.8), cmap="magma"); q.set_title(nom); q.set_ylabel("Hz")
    ax[1].set_xlabel("segundos desde el inicio de la grabacion"); plt.tight_layout()
    png = res_dir / f"{pref}_espectrograma.png"; plt.savefig(png, dpi=80); plt.close()
    return {"t_ini": round(a, 1), "t_fin": round(b, 1), "limpia_wav": wl, "limpia_mp3": ml, "filtrada_wav": wf, "espectrograma": png}
