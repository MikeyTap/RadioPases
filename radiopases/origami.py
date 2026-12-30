# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""FO-126 (OrigamiSat-2): baliza CW con telemetria, leida desde la IQ.

La baliza es una portadora que se enciende y se apaga (A1A): en el audio FM no suena, asi que se necesita la IQ con el
Doppler ya corregido. Cada trama es 'JS1YRU ORIGAMI2' seguido de 28 bytes en hexadecimal y no trae suma de comprobacion.
El mapa de bytes NO es el oficial: se dedujo comparando con un ejemplo decodificado que publico otro radioaficionado en
el foro Libre Space. La comprobacion independiente es la hora Unix que viaja en la trama: debe coincidir con la hora de
recepcion. Una trama solo se acepta si trae el encabezado o supera esa comprobacion."""
import collections
import csv
import datetime as dt
import numpy as np
from scipy.signal import firwin, fftconvolve, resample_poly
from scipy.ndimage import median_filter, maximum_filter1d, minimum_filter1d
from . import cw
from .audio import leer_iq

FS = 48000
FS_B = 2000                                     # banda estrecha alrededor de la portadora
FS_E = 500                                      # muestreo de la envolvente
SATELITES = {68795: {"nombre": "FO-126 (OrigamiSat-2)", "alias": ("FO126", "ORIGAMISAT2")}}
N_BYTES = 28
ANCHOS_HZ, UMBRALES = (18, 25, 35, 50), (0.40, 0.47, 0.54, 0.62)
BUSCA_HZ = 1500.0                               # la IQ llega con el Doppler corregido
TOL_HORA_S = 120
MORSE = {'.-': 'A', '-...': 'B', '-.-.': 'C', '-..': 'D', '.': 'E', '..-.': 'F', '--.': 'G', '....': 'H', '..': 'I', '.---': 'J',
         '-.-': 'K', '.-..': 'L', '--': 'M', '-.': 'N', '---': 'O', '.--.': 'P', '--.-': 'Q', '.-.': 'R', '...': 'S', '-': 'T',
         '..-': 'U', '...-': 'V', '.--': 'W', '-..-': 'X', '-.--': 'Y', '--..': 'Z', '-----': '0', '.----': '1', '..---': '2',
         '...--': '3', '....-': '4', '.....': '5', '-....': '6', '--...': '7', '---..': '8', '----.': '9'}


def es_origami(norad, nombre=""):
    if int(norad) in SATELITES:
        return int(norad)
    limpio = "".join(c for c in str(nombre).upper() if c.isalnum())
    return next((n for n, s in SATELITES.items() if any(a in limpio for a in s["alias"])), None)


def _portadoras(z, maximo=3):
    """Frecuencias (Hz) de las lineas estrechas que se ENCIENDEN Y APAGAN cerca del centro."""
    n, paso = 16384, 8192
    f = np.fft.fftfreq(n, 1 / FS); banda = np.flatnonzero(np.abs(f) <= BUSCA_HZ); banda = banda[np.argsort(f[banda])]
    ven = np.hanning(n)
    M = np.array([np.abs(np.fft.fft(z[k:k + n] * ven)[banda]) ** 2 for k in range(0, len(z) - n, paso)])
    if not len(M):
        return []
    rel = M / (np.median(M, axis=1, keepdims=True) + 1e-9)
    fuerte = (rel > 25).mean(axis=0)                            # fraccion del tiempo con pico claro en cada frecuencia
    puntos = fuerte * (1 - fuerte * 0.5)                        # una portadora fija (siempre encendida) puntua menos
    out = []
    for i in np.argsort(puntos)[::-1]:
        if puntos[i] < 0.03 or len(out) >= maximo:
            break
        hz = float(f[banda][i])
        if all(abs(hz - o) > 60 for o in out):
            out.append(hz)
    return out


def _banda_base(z, hz):
    """Baja la portadora a 0 Hz (siguiendo su deriva lenta) y reduce el muestreo a FS_B."""
    n = np.arange(len(z))
    y = resample_poly(z * np.exp(-2j * np.pi * hz * (n / FS)).astype(np.complex64), 1, FS // FS_B).astype(np.complex64)
    N, H = 2048, 500
    f = np.fft.fftfreq(8192, 1 / FS_B); idx = np.flatnonzero(np.abs(f) < 50)
    tc, ft = [], []
    for k in range(0, len(y) - N, H):
        s = np.abs(np.fft.fft(y[k:k + N] * np.hanning(N), 8192))
        tc.append((k + N / 2) / FS_B); ft.append(f[idx[s[idx].argmax()]])
    if not ft:
        return y
    t = np.arange(len(y)) / FS_B
    traza = np.interp(t, tc, median_filter(np.array(ft), 21))
    return y * np.exp(-2j * np.pi * np.cumsum(traza) / FS_B)


def _tramos(on):
    i = np.r_[0, np.flatnonzero(np.diff(on.astype(np.int8))) + 1, len(on)]
    return list(zip(i[:-1], i[1:]))


def _palabras(on):
    """[(segundo en que termina, palabra)] de una senal encendido/apagado a FS_E."""
    on = on.copy()
    for v in (True, False):                                     # chispas y huecos de menos de 22 ms
        for a, b in _tramos(on):
            if on[a] == v and b - a < 11:
                on[a:b] = not v
    letras, sim, out = "", "", []
    for a, b in _tramos(on):
        d = (b - a) / FS_E
        if on[a]:
            sim += "." if d < 0.115 else "-"
            continue
        if d > 0.12 and sim:
            letras += MORSE.get(sim, "*"); sim = ""
        if d > 0.3 and letras:
            out.append((a / FS_E, letras)); letras = ""
    if sim:
        letras += MORSE.get(sim, "*")
    if letras:
        out.append((len(on) / FS_E, letras))
    return out


def _leer(b):
    """Palabras por voto entre 16 ajustes, separadas en tramos por los silencios largos."""
    lecturas, activos = [], None
    for ancho in ANCHOS_HZ:
        env = np.abs(fftconvolve(b, firwin(401, ancho, fs=FS_B), "same"))[::FS_B // FS_E]
        suave = median_filter(env, 9)
        alto = maximum_filter1d(suave, 1500); bajo = minimum_filter1d(suave, 1500)
        for k in UMBRALES:
            on = suave > bajo + k * (alto - bajo)
            lecturas.append(_palabras(on))
            if ancho == 25 and k == 0.47:
                activos = on
    huecos = [(a + b_) / 2 / FS_E for a, b_ in _tramos(activos) if not activos[a] and (b_ - a) / FS_E >= 1.3]
    cortes = [0.0] + huecos + [len(b) / FS_B + 1]
    casillas = []                                               # [segundo, [palabras]]
    for t, w in sorted(p for lec in lecturas for p in lec):
        if casillas and t - casillas[-1][0] < 0.45:
            casillas[-1][1].append(w)
        else:
            casillas.append([t, [w]])
    voto = []
    for t, ws in casillas:
        if len(ws) < 6:
            continue
        w, c = collections.Counter(ws).most_common(1)[0]
        voto.append((t, w if c >= 6 else "??"))
    return [seg for a, b_ in zip(cortes[:-1], cortes[1:]) if (seg := [(t, w) for t, w in voto if a <= t < b_])]


def _parecido(a, b):
    return len(a) == len(b) and sum(x == y for x, y in zip(a, b)) >= len(b) - 2


def _byte(w):
    return w if len(w) == 2 and all(c in "0123456789ABCDEF" for c in w) else "??"


def _alinear(resto):
    """Deja exactamente 28 posiciones. Si sobran o faltan y no se sabe donde, solo conserva el principio (hasta la primera
    duda) y el final (desde la ultima), con ?? en medio."""
    if len(resto) != N_BYTES:                                   # un byte perdido suele salir como dos '??' seguidos
        junto = []
        for w in resto:
            if w == "??" and junto and junto[-1] == "??*":
                junto[-1] = "??"; continue
            junto.append("??*" if w == "??" else w)
        junto = ["??" if w == "??*" else w for w in junto]
        if len(junto) == N_BYTES:
            return junto
    while len(resto) > N_BYTES and resto[-1] == "??":           # chispas despues de la trama
        resto = resto[:-1]
    if len(resto) == N_BYTES:
        return resto
    dudas = [k for k, w in enumerate(resto) if w == "??"]
    if not dudas:
        return ["??"] * N_BYTES
    ini = resto[:dudas[0]][:N_BYTES]
    fin = resto[dudas[-1] + 1:]
    fin = fin[-(N_BYTES - len(ini)):] if len(ini) < N_BYTES else []
    return ini + ["??"] * (N_BYTES - len(ini) - len(fin)) + fin


def _armar(seg):
    """(bytes[28] como texto, tiene_encabezado) de un tramo, o None. Si no se puede alinear con seguridad, None."""
    palabras = [w for _, w in seg]
    i = next((k for k, w in enumerate(palabras) if _parecido(w, "ORIGAMI2")), None)
    if i is not None:
        return _alinear([_byte(w) for w in palabras[i + 1:]]), True
    resto = list(palabras)
    while resto and len(resto[-1]) == 1:
        resto = resto[:-1]
    if len(resto) < 24:
        return None
    resto = resto[-N_BYTES:]
    return ["??"] * (N_BYTES - len(resto)) + [_byte(w) for w in resto], False


def _num(by, i):
    return None if by[i] == "??" else int(by[i], 16)


def traducir(by):
    """Campos deducidos (no oficiales) de los 28 bytes; None donde falta algun byte."""
    v = lambda i, f: None if _num(by, i) is None else f(_num(by, i))
    hora = None
    if all(by[i] != "??" for i in range(19, 23)):
        hora = (dt.datetime(1970, 1, 1) + dt.timedelta(seconds=int("".join(by[19:23]), 16))).isoformat()
    giro = [v(i, lambda x: round((x - 127) / 10, 1)) for i in (7, 8, 9)]
    return {"bateria_v": v(1, lambda x: round(x / 16, 2)), "temp_bateria_c": v(4, lambda x: x - 128),
            "temp_transceptor_c": v(15, lambda x: x - 128), "temp_banda_c_c": v(16, lambda x: x - 128),
            "giro_x": giro[0], "giro_y": giro[1], "giro_z": giro[2], "hora_satelite_utc": hora,
            "umbrales_v": [v(i, lambda x: x / 10) for i in range(23, 27)]}


def tramas_de(segmentos, inicio_utc=None):
    """Tramas aceptadas: con encabezado, o cuya hora interna coincide con la de recepcion."""
    out = []
    for seg in segmentos:
        r = _armar(seg)
        if not r:
            continue
        by, cabeza = r
        campos = traducir(by); t0 = seg[0][0]; desfase = None
        if campos["hora_satelite_utc"] and inicio_utc:
            desfase = (dt.datetime.fromisoformat(campos["hora_satelite_utc"]) - inicio_utc - dt.timedelta(seconds=t0)).total_seconds()
        hora_ok = desfase is not None and abs(desfase) <= TOL_HORA_S
        if not (cabeza or hora_ok) or sum(b != "??" for b in by) < 8:
            continue
        if desfase is not None and not hora_ok:
            campos["hora_satelite_utc"] = None
        out.append({"segundo": round(t0), "t_inicio": round(max(0.0, t0 - 2.0), 1), "palabras": [[round(t, 2), w] for t, w in seg],
                    "bytes": " ".join(by), "bytes_leidos": sum(b != "??" for b in by),
                    "encabezado": cabeza, "hora_coincide": hora_ok, "campos": campos})
    return out


def analizar(num, ruta_iq, utc0, carpeta, log=print, progreso=lambda p: None):
    nom = SATELITES[num]["nombre"]
    out = {"nombre": nom, "modo": "CW (A1A) desde la IQ", "n_tramas": 0, "tramas": [], "avisos": []}
    iq = leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != FS:
        out["avisos"].append(f"{nom}: su baliza CW no suena en el audio FM. Hace falta la grabación IQ (banda base, 48 kHz): carga ese WAV (48 kHz, con el nombre terminado en _IQ) o un ZIP que lo incluya.")
        return out
    z = np.asarray(iq[1], np.complex64)
    inicio = utc0.replace(tzinfo=None) if utc0 else None
    mejor = None
    portadoras = _portadoras(z)
    for k, hz in enumerate(portadoras):
        progreso(k / len(portadoras))
        b = _banda_base(z, hz)
        tramas = tramas_de(_leer(b), inicio)
        if tramas and (mejor is None or sum(t["bytes_leidos"] for t in tramas) > sum(t["bytes_leidos"] for t in mejor[1])):
            mejor = (hz, tramas, b)
            break                                               # las portadoras vienen de la mas probable a la menos
    if not mejor:
        out["avisos"].append(f"{nom}: no se leyó ninguna trama CW con el encabezado o la hora correctos. Eso no demuestra que no transmitiera: conserva la grabación.")
        return out
    hz, tramas, b = mejor
    carpeta.mkdir(parents=True, exist_ok=True)
    a = resample_poly(fftconvolve(b, firwin(401, 80, fs=FS_B), "same"), 4, 1)
    tono = np.real(a * np.exp(2j * np.pi * 700 * np.arange(len(a)) / 8000))
    activo = np.abs(a) > 0.3 * np.percentile(np.abs(a), 95)
    tono *= 0.6 / (np.percentile(np.abs(tono[activo]), 99.5) + 1e-9)
    wav = carpeta / "cw_limpio.wav"
    from scipy.io import wavfile
    wavfile.write(str(wav), 8000, (np.clip(tono, -0.95, 0.95) * 32767).astype(np.int16))
    tabla = carpeta / "tramas_cw.csv"
    claves = ["bateria_v", "temp_bateria_c", "temp_transceptor_c", "temp_banda_c_c", "giro_x", "giro_y", "giro_z", "hora_satelite_utc"]
    with open(tabla, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["segundo", "bytes"] + claves)
        for t in tramas:
            w.writerow([t["segundo"], t["bytes"]] + [t["campos"][c] for c in claves])
    out.update({"n_tramas": len(tramas), "tramas": tramas, "portadora_hz": round(hz), "archivos": {"audio_cw": wav, "csv": tabla},
                "n_hora_ok": sum(t["hora_coincide"] for t in tramas)})
    out["avisos"].append(f"{nom}: {len(tramas)} trama(s) CW. No traen suma de comprobación y el significado de los bytes es deducido, no oficial; "
                         f"{out['n_hora_ok']} llevan una hora que coincide con la de recepción.")
    log(f"{nom}: {len(tramas)} trama(s) CW en la portadora {hz:+.0f} Hz")
    return out
