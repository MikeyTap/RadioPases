# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""CAS-2T: baliza CW de telemetria (CAMSAT), leida desde la IQ.

La portadora llega desplazada y deriva decenas de hercios, asi que el lector CW de audio (filtro fijo) no la sigue.
Trama observada en un pase: 'CAS2T FT FT', 13 grupos de 3 caracteres y 'CAMSAT CAMSAT', cada 42 s aprox. No trae suma
de comprobacion y no se conoce el documento de formato de CAS-2T: no se sabe que mide cada grupo. Cada posicion se
decide por voto entre varios ajustes del lector y entre las repeticiones; no se rellena nada con una trama esperada."""
import collections
import csv
import numpy as np
from scipy.signal import firwin, fftconvolve, resample_poly
from scipy.ndimage import median_filter, percentile_filter
from . import origami
from .audio import leer_iq

FS = 48000
FS_B = 2000                                     # banda estrecha alrededor de la portadora
FS_E = 500                                      # muestreo de la envolvente
SATELITES = {41847: {"nombre": "CAS-2T", "alias": ("CAS2T",)}}
N_GRUPOS = 13
AJUSTES = ((25, .50), (35, .45), (30, .50), (20, .55), (45, .50), (25, .40), (30, .35), (35, .38))     # (muestras de suavizado, umbral)
CORTE_RAYA, CORTE_LETRA, CORTE_PALABRA, SILENCIO_TRAMA = 0.14, 0.14, 0.32, 3.0       # segundos
ABREVIADOS = {"T": "0", "A": "1", "U": "2", "V": "3", "4": "4", "E": "5", "6": "6", "B": "7", "D": "8", "N": "9"}


def es_camsat(norad, nombre=""):
    if int(norad) in SATELITES:
        return int(norad)
    limpio = "".join(c for c in str(nombre).upper() if c.isalnum())
    return next((n for n, s in SATELITES.items() if any(a in limpio for a in s["alias"])), None)


def _seguir(z, hz):
    """Baja la portadora a 0 Hz siguiendo su deriva (ventanas de 4 s, hasta ±120 Hz del punto de partida)."""
    n = np.arange(len(z))
    y = resample_poly(z * np.exp(-2j * np.pi * hz * (n / FS)).astype(np.complex64), 1, FS // FS_B).astype(np.complex64)
    N, H, L = 4 * FS_B, FS_B, 8 * FS_B
    f = np.fft.fftfreq(L, 1 / FS_B); idx = np.flatnonzero(np.abs(f) <= 120)
    tc, ft = [], []
    for k in range(0, len(y) - N, H):
        s = np.abs(np.fft.fft(y[k:k + N] * np.hanning(N), L)) ** 2
        i = idx[s[idx].argmax()]
        if s[i] > 40 * np.median(s[idx]):                      # solo ventanas donde la linea se ve clara
            tc.append((k + N / 2) / FS_B); ft.append(f[i])
    if len(ft) < 3:
        return y, hz, (hz, hz)
    ft = median_filter(np.array(ft), 7, mode="nearest")
    traza = np.interp(np.arange(len(y)) / FS_B, tc, ft)
    y = y * np.exp(-2j * np.pi * np.cumsum(traza) / FS_B)
    return y.astype(np.complex64), hz + float(np.median(ft)), (hz + float(ft.min()), hz + float(ft.max()))


def _transmisiones(b, ancho, umbral):
    """[(segundo de inicio, [palabras])] para un ajuste del lector."""
    z = fftconvolve(b, firwin(401, 40, fs=FS_B), "same")[::FS_B // FS_E]
    env = np.abs(np.convolve(z, np.ones(ancho) / ancho, "same"))
    ruido = np.median(np.abs(np.convolve(z * np.exp(-2j * np.pi * 30 * np.arange(len(z)) / FS_E), np.ones(ancho) / ancho, "same")))
    paso = env[::10]
    alto = np.repeat(percentile_filter(paso, 92, size=300), 10)[:len(env)]
    bajo = np.repeat(percentile_filter(paso, 20, size=300), 10)[:len(env)]
    on = (env > bajo + (alto - bajo) * umbral) & (alto > 2.7 * ruido)
    tramos = []
    for a, b_ in origami._tramos(on):
        v, d = bool(on[a]), int(b_ - a)
        if tramos and (d < 14 or v == tramos[-1][0]):          # chispas y huecos de menos de 28 ms
            tramos[-1][2] += d
        else:
            tramos.append([v, int(a), d])
    out, palabras, letras, sim, ini = [], [], "", "", None
    for v, a, d in tramos + [[False, len(env), int(10 * FS_E)]]:
        s = d / FS_E
        if v:
            ini = a / FS_E if ini is None else ini
            sim += "." if s < CORTE_RAYA else "-"
            continue
        if s > CORTE_LETRA and sim:
            letras += origami.MORSE.get(sim, "*"); sim = ""
        if s > CORTE_PALABRA and letras:
            palabras.append(letras); letras = ""
        if s > SILENCIO_TRAMA and palabras:
            out.append((ini, palabras)); palabras, ini = [], None
    return out


def _grupos(palabras):
    """{posicion 0..12: grupo} anclado en 'CAS2T' (desde el principio) y en 'CAMSAT' (desde el final). Se corta en la primera
    palabra que no tiene 3 caracteres, porque a partir de ahi la posicion ya no es segura."""
    out = {}
    if "CAS2T" in palabras:
        i = palabras.index("CAS2T")
        if palabras[i + 1:i + 3] == ["FT", "FT"]:
            for k, w in enumerate(palabras[i + 3:i + 3 + N_GRUPOS]):
                if len(w) != 3:
                    break
                out[k] = w
    if "CAMSAT" in palabras:
        j = palabras.index("CAMSAT")
        for k, w in enumerate(reversed(palabras[max(0, j - N_GRUPOS):j])):
            if len(w) != 3:
                break
            out.setdefault(N_GRUPOS - 1 - k, w)
    return out


def leer(b):
    """(transmisiones identificadas, consenso por posicion) a partir de la banda base ya centrada."""
    lecturas = [(t, p) for ancho, um in AJUSTES for t, p in _transmisiones(b, ancho, um)]
    casillas = []                                                 # lecturas de una misma transmision
    for t, p in sorted(lecturas, key=lambda r: r[0]):
        if casillas and t - casillas[-1][0][0] < 8:
            casillas[-1].append((t, p))
        else:
            casillas.append([(t, p)])
    trans, votos = [], [collections.Counter() for _ in range(N_GRUPOS)]
    ciclos = [collections.defaultdict(set) for _ in range(N_GRUPOS)]
    for n, c in enumerate(casillas):
        ident = {w for _, p in c for w in p if w in ("CAS2T", "CAMSAT")}
        if not ident:
            continue
        for _, p in c:
            for k, w in _grupos(p).items():
                if "*" not in w or w.count("*") == 1:
                    votos[k][w] += 1; ciclos[k][w].add(n)
        t, p = max(c, key=lambda r: (len(r[1]) <= 26, sum(w in ("CAS2T", "CAMSAT") for w in r[1]), sum(len(w) == 3 for w in r[1])))
        trans.append({"segundo": round(t), "texto": " ".join(p), "identificadores": sorted(ident), "n_grupos": len(_grupos(p))})
    consenso = []
    for k in range(N_GRUPOS):
        if not votos[k]:
            consenso.append({"grupo": k + 1, "valor": "???", "ciclos": 0}); continue
        w = max(votos[k], key=lambda x: (len(ciclos[k][x]), votos[k][x]))
        consenso.append({"grupo": k + 1, "valor": w, "ciclos": len(ciclos[k][w])})
    return trans, consenso


def numero(grupo):
    """Lectura con las abreviaturas morse habituales (hipotesis); '?' donde no aplica."""
    return "".join(ABREVIADOS.get(c, "?") for c in grupo)


def analizar(num, ruta_iq, utc0, carpeta, log=print, progreso=lambda p: None):
    nom = SATELITES[num]["nombre"]
    out = {"nombre": nom, "modo": "CW (A1A) desde la IQ", "n_tramas": 0, "transmisiones": [], "consenso": [], "avisos": []}
    iq = leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != FS:
        out["avisos"].append(f"{nom}: para leer su baliza CW hace falta la grabación IQ (banda base, 48 kHz): carga ese WAV (48 kHz, con el nombre terminado en _IQ) o un ZIP que lo incluya.")
        return out
    z = np.asarray(iq[1], np.complex64)
    mejor = None
    portadoras = origami._portadoras(z)
    for k, hz in enumerate(portadoras):
        progreso(k / len(portadoras))
        b, centro, margen = _seguir(z, hz)
        trans, consenso = leer(b)
        if trans:
            mejor = (centro, margen, trans, consenso, b)
            break
    if not mejor:
        out["avisos"].append(f"{nom}: no se leyó 'CAS2T' ni 'CAMSAT' en la IQ. Eso no demuestra que no transmitiera: conserva la grabación.")
        return out
    centro, margen, trans, consenso, b = mejor
    carpeta.mkdir(parents=True, exist_ok=True)
    a = resample_poly(fftconvolve(b, firwin(401, 60, fs=FS_B), "same"), 4, 1)
    tono = np.real(a * np.exp(2j * np.pi * 700 * np.arange(len(a)) / 8000))
    tono *= 0.6 / (np.percentile(np.abs(tono), 99.5) + 1e-9)
    wav = carpeta / "cw_limpio.wav"
    from scipy.io import wavfile
    wavfile.write(str(wav), 8000, (np.clip(tono, -0.95, 0.95) * 32767).astype(np.int16))
    tabla = carpeta / "telemetria_cw.csv"
    with open(tabla, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["segundo", "texto_leido"])
        w.writerows([t["segundo"], t["texto"]] for t in trans)
        w.writerow([])
        w.writerow(["grupo", "valor_por_voto", "ciclos_que_lo_apoyan", "numero_hipotesis"])
        w.writerows([c["grupo"], c["valor"], c["ciclos"], numero(c["valor"])] for c in consenso)
    out.update({"n_tramas": len(trans), "transmisiones": trans, "consenso": consenso, "portadora_hz": round(centro),
                "deriva_hz": [round(margen[0]), round(margen[1])], "n_grupos_repetidos": sum(c["ciclos"] >= 2 for c in consenso),
                "archivos": {"audio_cw": wav, "csv": tabla}})
    out["avisos"].append(f"{nom}: {len(trans)} transmisión(es) CW identificadas. No traen suma de comprobación y no se conoce qué mide cada grupo; "
                         f"{out['n_grupos_repetidos']} de {N_GRUPOS} grupos se repiten en al menos 2 transmisiones.")
    log(f"{nom}: {len(trans)} transmisión(es) CW en la portadora {centro:+.0f} Hz")
    return out
