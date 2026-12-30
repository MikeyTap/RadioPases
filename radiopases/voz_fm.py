# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Voces de un repetidor FM de satélite: localiza las transmisiones, vuelve a demodular desde la IQ y quita el ruido.

1) Con portadora, el discriminador FM se «silencia»: el ruido de 5 a 8 kHz cae. Ese es el detector de transmisiones.
2) Cada transmisión se demodula otra vez desde la IQ, centrada en su portadora y con el filtro ajustado.
3) Se quitan los chasquidos del FM débil, el tono subaudible y lo que queda fuera de la voz, y se resta el ruido de fondo.
4) Solo se conservan las que suenan a voz (tono de voz que cambia); las portadoras mudas y los paquetes de datos, no.
No añade sonidos ni reconstruye palabras: recorta, filtra y nivela."""
import wave

import numpy as np
from scipy.ndimage import binary_closing, binary_opening, median_filter, uniform_filter1d
from scipy.signal import butter, fftconvolve, firwin, istft, sosfiltfilt, stft
from scipy.special import exp1

from . import config as C
from .audio import leer_iq

FS = 48000
PASO = 2400                       # 50 ms
CAIDA_MIN = 3.5                   # dB de silenciamiento que debe alcanzar un tramo para darlo por portadora
CAIDA_BORDE = 2.0                 # una vez alcanzado, el tramo se extiende mientras no baje de aquí


def es_repetidor(s, freq_mhz):
    """True si lo sintonizado es un repetidor de voz FM según la ficha del pase o la base de satélites."""
    t = " ".join(str(s.get(k, "")) for k in ("kind", "format", "detail")).upper() if isinstance(s, dict) else str(s).upper()
    return "FM" in t and ("VOZ" in t or "VOICE" in t or "REPETIDOR" in t or "REPEATER" in t or "TRANSPONDER" in t)


def _discriminador(z):
    d = np.zeros(len(z), np.float32)
    d[1:] = np.angle(z[1:] * np.conj(z[:-1])) * (FS / (2 * np.pi))
    return d


def transmisiones(z):
    """[{t0, t1, caida_db, portadora_hz}] de los tramos con portadora FM."""
    d = _discriminador(fftconvolve(z, firwin(255, 8000, fs=FS).astype(np.float32), "same"))
    m = len(d) // PASO
    b = d[:m * PASO].reshape(m, PASO)
    f = np.fft.rfftfreq(PASO, 1 / FS)
    banda = (f >= 5000) & (f < 8000)
    ventana = np.hanning(PASO).astype(np.float32)
    ruido = np.concatenate([10 * np.log10((np.abs(np.fft.rfft(b[i:i + 512] * ventana, axis=1))[:, banda] ** 2).mean(1) + 1)
                            for i in range(0, m, 512)])
    suelo = np.percentile(ruido, 80)
    caida = suelo - ruido
    suave = uniform_filter1d(caida, 3)
    on = binary_opening(binary_closing(suave > CAIDA_BORDE, np.ones(7), border_value=0), np.ones(5))
    lim = np.flatnonzero(np.diff(np.r_[0, on.astype(np.int8), 0]))
    centro = np.median(b, axis=1)
    return [{"t0": round(a * PASO / FS, 2), "t1": round(e * PASO / FS, 2), "caida_db": round(float(np.median(caida[a:e])), 1),
             "portadora_hz": round(float(np.median(centro[a:e])))} for a, e in zip(lim[::2], lim[1::2])
            if (e - a) * PASO >= .4 * FS and np.percentile(suave[a:e], 95) >= CAIDA_MIN]


def demodular(z, t0, t1, portadora_hz):
    """Audio de voz (300-3000 Hz) de un tramo, sin chasquidos."""
    a, b = int(t0 * FS), int(t1 * FS)
    x = z[a:b] * np.exp(-2j * np.pi * portadora_hz * np.arange(b - a) / FS)
    x = fftconvolve(x, firwin(511, 5000, fs=FS), "same")
    # discriminador ponderado por la amplitud: los instantes en que la señal casi se apaga pesan menos (menos chasquidos)
    h = np.hanning(15)
    d = np.angle(fftconvolve(np.r_[0, x[1:] * np.conj(x[:-1])], h / h.sum(), "same")) * (FS / (2 * np.pi))
    malos = np.abs(d - median_filter(d, 97)) > 5500                    # chasquidos del FM en el umbral
    if malos.any() and (~malos).any():
        i = np.arange(len(d))
        d[malos] = np.interp(i[malos], i[~malos], d[~malos])
    d = sosfiltfilt(butter(6, [300, 3000], "band", fs=FS, output="sos"), d)
    return d / 5000


def reducir_ruido(y, suelo_db=-20):
    """Estimador de amplitud logarítmica (Ephraim-Malah); el ruido sale de los instantes más callados de cada frecuencia."""
    f, t, Z = stft(y, FS, nperseg=1024, noverlap=768)
    P = np.abs(Z) ** 2 + 1e-20
    ruido = np.maximum(np.percentile(uniform_filter1d(P, 3, axis=1), 15, axis=1) * 1.8, 1e-20)[:, None]
    g_min = 10 ** (suelo_db / 20)
    G = np.ones_like(P)
    previo = np.ones(len(f))
    for k in range(P.shape[1]):
        post = np.minimum(P[:, k] / ruido[:, 0], 1000)
        prior = np.maximum(.96 * previo + .04 * np.maximum(post - 1, 0), .03)
        v = np.maximum(prior / (1 + prior) * post, 1e-8)
        g = np.clip(prior / (1 + prior) * np.exp(.5 * exp1(v)), g_min, 1)
        G[:, k] = g
        previo = g ** 2 * post
    y2 = istft(Z * G, FS, nperseg=1024, noverlap=768)[1]
    return y2[:len(y)]


def medir_voz(y):
    """(fracción de instantes con tono de voz, cuánto cambia ese tono en Hz)."""
    n, paso = 1536, 768
    tonos, total = [], 0
    for i in range(0, len(y) - n, paso):
        s = y[i:i + n] - y[i:i + n].mean()
        e = np.dot(s, s)
        total += 1
        if e < 1e-9:
            continue
        F = np.fft.rfft(s, 4096)
        ac = np.fft.irfft(np.abs(F) ** 2)[:700]
        lo, hi = FS // 350, FS // 80
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] / e * n / (n - k) > .5:
            tonos.append(FS / k)
    if not total or len(tonos) < 2:
        return 0.0, 0.0
    return len(tonos) / total, float(np.std(tonos))


def nivelar(y, objetivo=.16):
    """Iguala el volumen de quien llega fuerte y quien llega débil, sin pasar del tope."""
    env = np.sqrt(uniform_filter1d(y ** 2, FS // 10) + 1e-12)
    ref = np.percentile(env, 85) + 1e-9
    y = y * objetivo / np.sqrt(uniform_filter1d(np.maximum(env, ref * .5) ** 2, FS // 4))
    y = np.tanh(y * 1.4) / 1.4
    r = min(int(.02 * FS), len(y) // 2)
    y[:r] *= np.linspace(0, 1, r)
    y[-r:] *= np.linspace(1, 0, r)
    return y


def _guardar(ruta, y):
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(FS)
        w.writeframes((np.clip(y, -.98, .98) * 32767).astype(np.int16).tobytes())


def analizar(ruta_iq, carpeta, log=print, progreso=lambda p: None):
    out = {"nombre": "Repetidor FM", "transmisiones": [], "n_voces": 0, "segundos_voz": 0, "otras": 0, "avisos": []}
    iq = leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != FS:
        out["avisos"].append("Voces del repetidor: se limpian desde la grabación IQ (banda base, 48 kHz) del SDR: carga ese WAV o un ZIP que lo incluya.")
        return out
    z = np.asarray(iq[1], np.complex64)
    lista = transmisiones(z)
    log(f"Repetidor FM: {len(lista)} transmisión(es) con portadora")
    audios = []
    for k, t in enumerate(lista, 1):
        y = demodular(z, max(t["t0"] - .1, 0), min(t["t1"] + .1, len(z) / FS), t["portadora_hz"])
        limpio = reducir_ruido(y)
        voz, cambia = medir_voz(limpio)
        t.update(tono=round(voz, 2), cambio_hz=round(cambia), es_voz=bool(voz >= .15 and cambia >= 12 and t["t1"] - t["t0"] >= .6),
                 calidad="clara" if t["caida_db"] >= 14 else "débil")
        audios.append(limpio)
        progreso(k / len(lista))
    # Con voces ya confirmadas en el pase, un tramo débil y largo donde el tono de voz asoma a ratos es otra intervención
    # que llega apenas: se incluye, marcada como débil, para que la juzgue quien escucha.
    if any(t["es_voz"] for t in lista):
        for t in lista:
            if not t["es_voz"] and t["caida_db"] < 6 and t["t1"] - t["t0"] >= 2 and t["tono"] >= .05 and t["cambio_hz"] >= 12:
                t["es_voz"] = True
    partes = [nivelar(a) for a, t in zip(audios, lista) if t["es_voz"]]
    out["transmisiones"] = lista
    voces = [t for t in lista if t["es_voz"]]
    out["n_voces"] = len(voces)
    out["otras"] = len(lista) - len(voces)
    out["segundos_voz"] = round(sum(len(p) for p in partes) / FS, 1)
    if not voces:
        out["avisos"].append("Repetidor FM: no se reconoció ninguna voz en la grabación.")
        return out
    carpeta.mkdir(parents=True, exist_ok=True)
    pausa = np.zeros(int(.35 * FS))
    ruta = carpeta / "voces_limpias.wav"
    _guardar(ruta, np.concatenate([x for p in partes for x in (p, pausa)][:-1]))
    csv_ = carpeta / "transmisiones.csv"
    with open(csv_, "w", encoding="utf-8-sig") as fh:
        fh.write("inicio_s;fin_s;voz;calidad;silenciamiento_db\n")
        for t in lista:
            fh.write(f"{t['t0']};{t['t1']};{'sí' if t['es_voz'] else 'no'};{t['calidad']};{t['caida_db']}\n")
    out["archivos"] = {"voz": ruta, "csv": csv_}
    log(f"Repetidor FM: {len(voces)} intervención(es) de voz, {out['segundos_voz']:.0f} s limpios")
    return out
