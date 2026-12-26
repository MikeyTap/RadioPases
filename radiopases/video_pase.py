# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Video del recorrido de un pase: hora, altitud, longitud y latitud del satélite mientras suena lo grabado.

Une las capturas del mismo pase (si el SDR se desconectó quedan varias) y marca el hueco. La posición sale de la órbita y,
si la grabación I/Q tiene una portadora continua, se corrige el adelanto o atraso del TLE comparando el Doppler.

Privacidad: solo se muestran datos del satélite. No salen elevación, azimut, distancia ni el lugar de la estación."""
import datetime as dt, json, re, wave
from pathlib import Path
import ephem
import numpy as np
from PIL import Image, ImageDraw
from scipy import signal
from . import audio, config as C, plantilla as T, sat, voz_fm

FS = 48000
FPS = 5
MAX_HUECO = 15 * 60            # dos grabaciones separadas menos que esto son el mismo pase
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
FONDO, PANEL, GRIS, BLANCO = (9, 14, 28), (19, 28, 50), (140, 156, 188), (238, 243, 255)
AZUL, AMBAR, ROJO, VERDE = (70, 190, 255), (255, 196, 60), (255, 88, 88), (80, 220, 140)


def _iq_de_captura(au):
    """I/Q a 48 kHz que acompaña al audio de una captura (en su carpeta o en la de entrada), o None."""
    pref = re.sub(r"_(audio_raw|audio_clean|audio_desde_IQ)$", "", au.stem, flags=re.I)
    for f in sorted(au.parent.glob("*IQ.wav")) + sorted(C.ENTRADA.rglob("*IQ.wav")):
        if f.stem.startswith(pref + "_") and "desde_IQ" not in f.stem:
            try:
                with wave.open(str(f)) as w:
                    if w.getframerate() == FS and w.getnchannels() == 2 and w.getsampwidth() == 2:
                        return f
            except (wave.Error, EOFError, OSError):
                pass
    return None


def _tramo(r):
    """Lo necesario de una captura: audio, I/Q, pass.json y el instante UTC (epoch) de la primera muestra."""
    au = C.DATOS / r["audio"]; pj = audio.datos_pase(au); s = pj.get("summary") or {}
    t0 = s["first_sample_ms"] / 1000 if isinstance(s.get("first_sample_ms"), (int, float)) else \
        dt.datetime.fromisoformat(r["inicio_utc"]).replace(tzinfo=dt.timezone.utc).timestamp()
    return {"r": r, "au": au, "iq": _iq_de_captura(au), "pj": pj, "t0": t0, "dur": float(r["niveles"]["duracion_s"])}


def tramos_del_pase(cid):
    """La captura pedida y las del mismo satélite que continúan su pase, en orden de hora y sin solaparse."""
    base = _tramo(C.leer_captura(cid)); otros = []
    for f in C.CAPTURAS.glob("*/resultado.json"):
        if f.parent.name == cid:
            continue
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
            if r["norad"] == base["r"]["norad"] and (C.DATOS / r["audio"]).is_file():
                otros.append(_tramo(r))
        except (OSError, ValueError, KeyError):
            continue
    elegidos = [base]
    while True:
        cerca = [o for o in otros if all(o["t0"] > e["t0"] + e["dur"] - 5 or o["t0"] + o["dur"] < e["t0"] + 5 for e in elegidos)
                 and any(max(o["t0"] - e["t0"] - e["dur"], e["t0"] - o["t0"] - o["dur"]) < MAX_HUECO for e in elegidos)]
        if not cerca:
            return sorted(elegidos, key=lambda t: t["t0"])
        o = min(cerca, key=lambda t: abs(t["t0"] - base["t0"])); elegidos.append(o); otros.remove(o)


def posiciones(tle, instantes):
    """(latitud, longitud, altitud_km) bajo el satélite en cada instante UTC (epoch)."""
    s = ephem.readtle(*tle); out = []
    for t in instantes:
        s.compute(dt.datetime.utcfromtimestamp(float(t)))
        out.append((np.degrees(s.sublat), np.degrees(s.sublong), s.elevation / 1000))
    return np.array(out).T


def _doppler(tle, perfil, f_hz, desde, hasta):
    """Función D(t) del Doppler previsto en Hz, tabulado cada segundo entre dos instantes UTC (epoch)."""
    o, _, _ = sat.observador(perfil); s = ephem.readtle(*tle); ts = np.arange(desde, hasta + 1.0); d = []
    for t in ts:
        o.date = dt.datetime.utcfromtimestamp(float(t)); s.compute(o)
        d.append(-s.range_velocity / 299792458 * f_hz)
    return lambda x: np.interp(x, ts, d)


def portadora(iq, t0):
    """Cada segundo con una raya clara: (instante UTC, Hz respecto al centro de la I/Q)."""
    f = np.fft.fftfreq(FS, 1 / FS); sel = (np.abs(f) < 7000) & (np.abs(f) > 30); orden = np.argsort(f[sel]); fv = f[sel][orden]
    ventana = np.hanning(FS); ts, fr = [], []
    with wave.open(str(iq)) as w:
        for i in range(w.getnframes() // FS):
            x = np.frombuffer(w.readframes(FS), np.int16).reshape(-1, 2).astype(float)
            p = np.abs(np.fft.fft((x[:, 0] + 1j * x[:, 1]) * ventana)) ** 2
            v = np.convolve(p[sel][orden], np.ones(15) / 15, "same"); k = int(np.argmax(v))
            if v[k] > 12 * np.median(v):
                ts.append(t0 + i + 0.5); fr.append(fv[k])
    return np.array(ts), np.array(fr)


def ajustar_hora_tle(ts, fr, previsto, aplicado):
    """Segundos que el satélite va adelantado respecto al TLE, o None si los datos no bastan para asegurarlo.

    previsto(t) es el Doppler del TLE usado para la posición; aplicado(t), el que el receptor ya descontó de la I/Q."""
    if len(ts) < 60 or np.std(aplicado(ts)) < 1000:
        return None
    mejor = None
    for d in np.arange(-150, 150.1, 0.5):
        m = previsto(ts + d) - aplicado(ts); f0 = np.median(fr - m); e = fr - m - f0
        coste = np.mean(np.minimum(np.abs(e), 300))
        if mejor is None or coste < mejor[0]:
            mejor = (coste, float(d), e)
    _, d, e = mejor; bien = np.abs(e) < 300
    if abs(d) > 149 or bien.mean() < 0.7 or np.sqrt(np.mean(e[bien] ** 2)) > 150:
        return None
    return d


def _voces(x):
    """Para audio FM sin filtrar: True en cada décima de segundo en la que el ruido agudo cae (hay portadora)."""
    sos = signal.butter(6, [4000, 7500], "bandpass", fs=FS, output="sos"); paso = FS // 10; m = len(x) // paso
    agudo = signal.sosfilt(sos, x)[:m * paso].reshape(m, paso)
    nivel = np.sqrt((agudo ** 2).mean(1))
    return signal.medfilt((nivel < 0.55 * np.percentile(nivel, 97)).astype(float), 7) > 0.5


def _pista(tramos, inicio, total, es_fm):
    """Audio unido (con silencio en los huecos) y, por décima de segundo, si había grabación y si había señal."""
    pista = np.zeros(int(total * FS)); n10 = int(total * 10) + 2
    grabado, hay = np.zeros(n10, bool), np.zeros(n10, bool)
    for t in tramos:
        crudo = audio.leer(t["au"]); mejor = t["r"].get("archivos", {}).get("mejorado_completo")
        limpio = audio.leer(C.DATOS / mejor) if mejor and (C.DATOS / mejor).is_file() else signal.sosfilt(
            signal.butter(4, [250, 3400], "bandpass", fs=FS, output="sos"), crudo)
        limpio = limpio * 0.7 / (np.percentile(np.abs(limpio), 99.5) + 1e-9)
        o = int(round((t["t0"] - inicio) * 10)); m = len(crudo) // (FS // 10)
        grabado[o:o + m] = True
        if es_fm:
            v = _voces(crudo); hay[o:o + m] = v[:len(hay[o:o + m])]
            abierto = (np.convolve(v.astype(float), np.ones(7), "same") > 0).astype(float)
            ganancia = np.interp(np.arange(len(limpio)) / (FS // 10), np.arange(m) + 0.5, 0.12 + 0.88 * abierto)
            limpio = limpio * ganancia
        a = int(round((t["t0"] - inicio) * FS)); n = max(0, min(len(limpio), len(pista) - a)); pista[a:a + n] = limpio[:n]
    return np.clip(pista, -0.97, 0.97), grabado, hay


def _cascada(tramos, inicio, total, ancho, alto):
    """Imagen de todo el pase: I/Q (±8,5 kHz) si la hay en todos los tramos; si no, el audio (0 a 4 kHz)."""
    usa_iq = all(t["iq"] for t in tramos); col = np.full((alto, ancho), np.nan)
    for t in tramos:
        if usa_iq:
            with wave.open(str(t["iq"])) as w:
                x = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, 2)
        else:
            x = audio.leer(t["au"])
        for c in range(ancho):
            a = int((c * total / ancho - (t["t0"] - inicio)) * FS); b = int(((c + 1) * total / ancho - (t["t0"] - inicio)) * FS)
            if a < 0 or b > len(x) or b - a < 1024:
                continue
            trozo = x[a:b]
            if usa_iq:
                trozo = trozo[:, 0].astype(float) + 1j * trozo[:, 1]
            f, p = signal.welch(trozo, FS, nperseg=1024, return_onesided=not usa_iq)
            o = np.argsort(f); f, p = f[o], p[o]
            quiero = np.linspace(8500, -8500, alto) if usa_iq else np.linspace(4000, 0, alto)
            col[:, c] = np.interp(quiero, f, 10 * np.log10(p + 1e-12))
    bien = ~np.isnan(col); lo, hi = np.percentile(col[bien], [8, 99.3])
    v = np.clip((np.nan_to_num(col, nan=lo) - lo) / (hi - lo + 1e-9), 0, 1)
    tonos = np.array([[10, 16, 40], [30, 60, 140], [40, 160, 190], [250, 220, 90], [255, 255, 235]])
    img = np.stack([np.interp(v, [0, .3, .55, .82, 1], tonos[:, k]) for k in range(3)], 2)
    img[~bien] = (70, 22, 30)
    return Image.fromarray(img.astype(np.uint8))


def _paso(rango):
    """Separación cómoda entre líneas de la cuadrícula para un rango en grados."""
    return next(p for p in (5, 10, 20, 30, 60, 90) if rango / p <= 6)


def _texto(d, x, y, s, tam, color, negrita=False, ancla="mm"):
    """Texto centrado (o anclado) con la tipografía de las publicaciones."""
    d.text((x, y), s, font=T.fnt(tam, negrita), fill=color, anchor=ancla)


def _utc(t):
    """Hora UTC HH:MM:SS de un instante epoch."""
    return dt.datetime.utcfromtimestamp(float(t)).strftime("%H:%M:%S")


def publicar_video_pase(cid):
    """Crea el video del pase que incluye esta captura y devuelve la carpeta del paquete."""
    if not C.FFMPEG:
        raise ValueError("No encuentro ffmpeg: no se puede crear el video.")
    tramos = tramos_del_pase(cid); base = next(t for t in tramos if t["r"]["id"] == cid); r = base["r"]
    perfil = C.cargar_perfil(); s, _, tle_ref = sat.buscar_satelite(int(r["norad"])); norads = {int(r["norad"]), *sat.norads_de(s)}
    inicio = tramos[0]["t0"]; total = max(t["t0"] + t["dur"] for t in tramos) - inicio
    tle, _ = sat.elegir_tle(tle_ref, base["pj"], norads, dt.datetime.utcfromtimestamp(inicio))
    if not tle:
        raise ValueError("No hay datos orbitales (TLE) de este satélite.")
    f_hz = float(r["freq_mhz"]) * 1e6

    # adelanto del TLE medido con la portadora (solo I/Q con el Doppler ya descontado por el receptor)
    previsto = _doppler(tle, perfil, f_hz, inicio - 200, inicio + total + 200); ts, fr, ap = [], [], []
    for t in tramos:
        tle_pase = sat.tle_de_pase(t["pj"], norads)
        if not (t["iq"] and tle_pase and (t["pj"].get("receiver") or {}).get("doppler_correction")):
            continue
        a, b = portadora(t["iq"], t["t0"])
        if len(a):
            ts.append(a); fr.append(b); ap.append(_doppler(tle_pase, perfil, f_hz, t["t0"] - 1, t["t0"] + t["dur"] + 1)(a))
    adelanto = None
    if ts:
        ts, fr, ap = np.concatenate(ts), np.concatenate(fr), np.concatenate(ap)
        adelanto = ajustar_hora_tle(ts, fr, previsto, lambda x: np.interp(x, ts, ap))

    seg = np.arange(0, total + 1.0); lat, lon, alt = posiciones(tle, inicio + seg + (adelanto or 0))
    lon = np.degrees(np.unwrap(np.radians(lon)))
    es_fm = any(voz_fm.es_repetidor(t["pj"].get("captured_signal") or t["pj"].get("selected_signal") or {}, r["freq_mhz"]) or t["r"].get("voz_fm") for t in tramos)
    pista, grabado, hay = _pista(tramos, inicio, total, es_fm)
    huecos = [(a["t0"] + a["dur"] - inicio, b["t0"] - inicio, (a["pj"].get("summary") or {}).get("stop_reason") == "usb_lost")
              for a, b in zip(tramos, tramos[1:]) if b["t0"] - a["t0"] - a["dur"] > 1]

    W, H = T.W, T.H
    base_img = Image.new("RGB", (W, H), FONDO); d = ImageDraw.Draw(base_img)
    dia = dt.datetime.utcfromtimestamp(inicio)
    T.texto_ajustado(d, (W / 2, 58), r["nombre"], 58, BLANCO, negrita=True, anchor="mm")
    _texto(d, W / 2, 115, f"{T.mhz(r['freq_mhz'])} · {dia.day} de {MESES[dia.month - 1]} de {dia.year}", 30, GRIS)
    for j, nombre in enumerate(("ALTITUD", "LONGITUD", "LATITUD")):
        x = 40 + j * 340; d.rounded_rectangle([x, 330, x + 320, 480], 18, fill=PANEL); _texto(d, x + 160, 362, nombre, 26, GRIS, True)
    # mapa
    d.rounded_rectangle([40, 505, 1040, 860], 18, fill=PANEL)
    _texto(d, 64, 533, "Recorrido del satélite (punto bajo él)", 26, GRIS, True, "lm")
    lo0, lo1 = lon.min() - 4, lon.max() + 4; medio = (lat.min() + lat.max()) / 2; alto = max(20.0, lat.max() - lat.min() + 6)
    la0, la1 = medio - alto / 2, medio + alto / 2

    def xy(la, lo):
        return 140 + (lo - lo0) / (lo1 - lo0) * 870, 565 + (la1 - la) / (la1 - la0) * 245

    p = _paso(lo1 - lo0)
    for o in np.arange(np.ceil(lo0 / p) * p, lo1, p):
        x = xy(la0, o)[0]; g = (o + 180) % 360 - 180
        d.line([x, 565, x, 810], fill=(40, 54, 86)); _texto(d, x, 832, f"{abs(g):.0f}° " + ("O" if g < 0 else "E"), 22, GRIS)
    p = _paso(la1 - la0)
    for a in np.arange(np.ceil(la0 / p) * p, la1, p):
        y = xy(a, lo0)[1]; d.line([140, y, 1010, y], fill=(80, 100, 140) if a == 0 else (40, 54, 86))
        _texto(d, 128, y, "Ecuador" if a == 0 else f"{abs(a):.0f}° " + ("N" if a > 0 else "S"), 19, GRIS, ancla="rm")
    for i in range(len(seg) - 1):
        fuera = any(a <= seg[i] < b for a, b, _ in huecos)
        d.line([xy(lat[i], lon[i]), xy(lat[i + 1], lon[i + 1])], fill=ROJO if fuera else AZUL, width=8 if fuera else 4)
    # cascada
    px0, px1, py0, py1 = 64, 1016, 940, 1190
    d.rounded_rectangle([40, 885, 1040, 1235], 18, fill=PANEL)
    _texto(d, 64, 913, "Señal grabada (cascada)", 26, GRIS, True, "lm")
    base_img.paste(_cascada(tramos, inicio, total, px1 - px0, py1 - py0), (px0, py0))
    for a, b, usb in huecos:
        x0, x1 = px0 + a / total * (px1 - px0), px0 + b / total * (px1 - px0)
        d.rectangle([x0 - 1, py0, x1 + 1, py1], outline=ROJO, width=2)
        _texto(d, min(max((x0 + x1) / 2, 250), 830), 1212, "SDR desconectado" if usb else "Sin grabación", 22, ROJO, True)
    _texto(d, px0, 1212, _utc(inicio), 22, GRIS, ancla="lm"); _texto(d, px1, 1212, _utc(inicio + total), 22, GRIS, ancla="rm")
    indicativo = perfil.get("indicativo", "")
    if indicativo:
        _texto(d, W / 2, 1275, f"Recibido por {indicativo}", 30, BLANCO, True)
    _texto(d, W / 2, 1318, "Posición calculada de la órbita" + (", ajustada con la señal recibida" if adelanto is not None else "") + " · hora UTC", 22, GRIS)

    def cuadro(t):
        im = base_img.copy(); d = ImageDraw.Draw(im); i = min(int(t), len(seg) - 1)
        _texto(d, W / 2, 200, _utc(inicio + t) + " UTC", 96, BLANCO, True)
        k = min(int(t * 10), len(grabado) - 1); hueco = next((h for h in huecos if h[0] <= t < h[1]), None)
        if hueco:
            estado, color = f"{'SDR DESCONECTADO · ' if hueco[2] else ''}sin grabación ({hueco[1] - t:.0f} s)", ROJO
        elif not es_fm:
            estado, color = "Grabando", VERDE
        elif hay[max(0, k - 15):k + 15].any():
            estado, color = "Recibiendo el repetidor", VERDE
        else:
            estado, color = "Grabando · solo ruido", AMBAR
        d.rounded_rectangle([140, 262, 940, 314], 26, fill=color); _texto(d, W / 2, 287, estado, 30, FONDO, True)
        g = (lon[i] + 180) % 360 - 180
        for j, (v, u) in enumerate(((f"{alt[i]:.0f}", "km"), (f"{abs(g):.2f}°", "Oeste" if g < 0 else "Este"),
                                    (f"{abs(lat[i]):.2f}°", "Norte" if lat[i] > 0 else "Sur"))):
            x = 200 + j * 340; _texto(d, x, 415, v, 58, AZUL, True); _texto(d, x, 458, u, 24, GRIS)
        X, Y = xy(lat[i], lon[i]); d.ellipse([X - 13, Y - 13, X + 13, Y + 13], fill=ROJO if hueco else AMBAR, outline=BLANCO, width=3)
        cx = px0 + min(t / total, 1) * (px1 - px0); d.line([cx, py0 - 6, cx, py1 + 4], fill=BLANCO, width=3)
        return im

    local = dt.datetime.fromisoformat(tramos[0]["r"]["inicio_local"]).replace(tzinfo=None)
    seguro = re.sub(r"[^A-Za-z0-9._-]+", "-", r["nombre"])
    carpeta = C.PUBLICACIONES / f"{local:%Y-%m-%d}_{seguro}_recorrido_{local:%H%M}"; carpeta.mkdir(parents=True, exist_ok=True)
    wav = carpeta / "pista.tmp.wav"
    try:
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(FS); w.writeframes((pista * 32767).astype("<i2").tobytes())
        T.video(carpeta / "video_recorrido.mp4", cuadro, total, wav, fps=FPS)
    finally:
        wav.unlink(missing_ok=True)
    return str(carpeta)
