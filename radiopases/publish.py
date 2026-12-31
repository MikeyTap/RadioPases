# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Paquetes de publicacion: Instagram (tarjeta + video + texto), reporte ARISS, correo al operador y reporte para la comunidad."""
import datetime as dt, hashlib, json, subprocess
from pathlib import Path
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use("Agg")
from . import audio, config as C, plantilla as T

DEST = {"ISS": 25544}


def _cargar(cid):
    return C.leer_captura(cid)


def _sha(carpeta):
    L = []
    for f in sorted(Path(carpeta).rglob("*")):
        if f.is_file() and f.name != "sha256.txt":
            L.append(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.relative_to(carpeta).as_posix()}")
    (Path(carpeta) / "05_datos").mkdir(exist_ok=True); (Path(carpeta) / "05_datos" / "sha256.txt").write_text("\n".join(L), encoding="utf-8")


def _fmt_utc(iso):
    return dt.datetime.fromisoformat(iso).strftime("%H:%M:%S")


@T.con_pase
def publicar_sstv(cid, n=1, correo_op=""):
    r = _cargar(cid); perfil = C.cargar_perfil(); s = next((q for q in r["sstv"] if q["n"] == n), None)
    if not s:
        raise ValueError("Esa imagen SSTV no existe en la captura.")
    ind, grid = perfil["indicativo"], C.grid_publico(perfil); loc = dt.datetime.fromisoformat(s["utc_ini"]) + dt.timedelta(hours=float(perfil["utc_offset_h"]))
    P = C.PUBLICACIONES / f"{loc:%Y-%m-%d}_{r['nombre']}_SSTV_{loc:%H%M}"; [(P / d).mkdir(parents=True, exist_ok=True) for d in ("01_audio", "02_imagenes", "03_instagram", "04_reporte_ARISS", "05_datos")]
    img = np.array(Image.open(C.DATOS / s["archivos"]["publicar"]).convert("RGB")); clase = s["clase"]; ok = clase != "debil"
    pie = {"casi completa": ("IMAGEN CASI COMPLETA, RECIBIDA DIRECTAMENTE DEL ESPACIO", "Recepción propia: 240 líneas, con algunas franjas ruidosas."),
           "parcial": ("IMAGEN PARCIAL, RECIBIDA DIRECTAMENTE DEL ESPACIO", "Recepción propia: parte de las líneas se perdió en el ruido."),
           "debil": ("RECEPCIÓN DÉBIL, PERO DIRECTA", "La señal llegó muy baja; se reconoce la estructura, no el detalle.")}[clase]
    tarj = P / "02_imagenes" / "tarjeta_1080x1350.png"
    foto = Image.open(C.DATOS / s["archivos"]["publicar"]).convert("RGB")
    base = T.pantalla(perfil, r, r["nombre"], f"Imagen SSTV recibida del espacio con {T.con_que(r)}", f"{T.mhz(r['freq_mhz'])} · {T.fecha(r)} · SSTV Robot 36",
                      f"{s['clase'].capitalize().replace('Debil', 'Débil')}: {s['lineas_ok']} de 240 líneas {'con señal' if s.get('metodo') == 'iq' else 'claras'}", pie[1])
    llena = base.copy(); T.pon(llena, foto, ajuste="encajar"); llena.save(tarj)
    for k, f in s["archivos"].items():
        if k in ("original_640", "color", "gris", "mejorada_640"):
            (P / "02_imagenes" / Path(f).name).write_bytes((C.DATOS / f).read_bytes())
    clip = C.DATOS / s["audio_mejorado"]; (P / "01_audio" / clip.name).write_bytes(clip.read_bytes())
    audio.a_flac(C.DATOS / r["audio"], P / "01_audio" / (Path(r["audio"]).stem + ".flac"))
    dur = s["t_fin"] - s["t_inicio"] + 12; t0 = 6.0; t1 = t0 + 36.0

    def cuadro(t):
        avance = min(1.0, max(0.0, (t - t0) / (t1 - t0)))
        f = base.copy(); T.pon(f, T.revelado(foto, avance), ajuste="encajar"); return f
    T.video(P / "03_instagram" / f"{ind}_{r['nombre']}_SSTV_instagram_1080x1350.mp4", cuadro, dur, clip)
    frase = {"casi completa": "una imagen casi completa", "parcial": "una imagen parcial", "debil": "una señal SSTV débil, con una imagen muy ruidosa"}[clase]
    lineas_nota = {"casi completa": "Algunas franjas quedaron con ruido (arreglé el color con un filtro, sin cambiar el dibujo).",
                   "parcial": "Se perdieron líneas por el ruido; lo mostrado es lo que llegó.", "debil": "La estación estaba baja: se reconoce el marco y los logos, pero el detalle se perdió en el ruido."}[clase]
    if s.get("metodo") == "iq":
        lineas_nota = "La señal llegó demasiado débil para el decodificador normal: reconstruí la imagen desde la grabación. Se ven formas grandes; el detalle fino y el texto pequeño pueden no leerse."
    texto = T.texto(perfil, f"🛰️ Una imagen desde el espacio: {r['nombre']}",
                    [f"El {loc:%d/%m/%Y} capté la transmisión SSTV (modo Robot 36) de {r['nombre']} y recibí {frase}, con {T.equipo(r)}. 📡",
                     "🔊 Sube el volumen: ese chirrido es la imagen viajando desde el espacio. En el video se va armando mientras suena.", lineas_nota],
                    r["freq_mhz"], r["nombre"], "decodificado con software propio en Python")
    (P / "03_instagram" / "texto_publicacion_instagram.txt").write_text(texto, encoding="utf-8")
    if r["norad"] == 25544:
        _ariss(P, r, s, perfil, loc)
        (P / "04_reporte_ARISS" / "HJ_imagen_limpia_640x480.png".replace("HJ", ind)).write_bytes((C.DATOS / s["archivos"]["original_640"]).read_bytes())
    _comunidad(P, r, s, perfil, loc, correo_op)
    (P / "05_datos" / "informe.json").write_text(json.dumps({"captura": cid, "imagen": s, "estacion": r["estacion"], "pase": r["paso"]}, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    _sha(P)
    return str(P.relative_to(C.DATOS)).replace("\\", "/")


def _ariss(P, r, s, perfil, loc):
    ind = perfil["indicativo"]; f = f"{ind}_imagen_limpia_640x480.png"
    t = f"""REPORTE A ARISS · GALERIA SSTV
Formulario: https://ariss-usa.org/ARISS_SSTV/submit.php   (ARISS no recibe estos reportes por correo)
Galeria: https://ariss-usa.org/ARISS_SSTV/    Eventos: https://www.ariss.org/upcoming-sstv-events.html

REGLAS: gif/jpg/png, max 800 kB y 800x800 px. Imagen LIMPIA (sin textos ni montajes). Sube: 04_reporte_ARISS/{f}
{"AVISO: esta imagen es DEBIL; ARISS prefiere imagenes legibles. Considera subir otra mejor." if s["clase"] == "debil" else ""}
CAMPOS
  Name ................ {perfil.get('nombre') or '[TU NOMBRE]'}
  Callsign ............ {ind}
  Email ............... {perfil.get('correo') or '[TU CORREO]'}
  General location .... (tu continente)      Grid square ... {C.grid_publico(perfil)}
  Campaign ............ la del evento activo (confirmala en la pagina del formulario)
  Date captured ....... {loc:%Y/%m/%d} (UTC: {dt.datetime.fromisoformat(s['utc_ini']):%Y/%m/%d})    UTC time ... {_fmt_utc(s['utc_ini'])[:5]}

COMENTARIO (ingles)
  {s['clase'].capitalize()} image ({s['lineas_ok']}/240 clean lines), Robot 36, received {_fmt_utc(s['utc_ini'])}-{_fmt_utc(s['utc_fin'])} UTC with the ISS at
  {s['elev_ini']}-{s['elev_fin']} deg elevation, range {s['dist_fin_km']}-{s['dist_ini_km']} km. Station: {r['estacion']['radio']}, {r['estacion']['antena']},
  cable {perfil.get('cable_m') or '[X]'} m, preamp: {perfil.get('preamplificador', 'no')}. Audio recorded on a phone and decoded afterwards with my own software.
  Locator {C.grid_publico(perfil)}, {perfil.get('ciudad', '')}, {perfil.get('altitud_m', '')} m ASL.
"""
    (P / "04_reporte_ARISS" / "formulario_ARISS.txt").write_text(t, encoding="utf-8")


def _comunidad(P, r, s, perfil, loc, correo_op):
    t = f"""# Reporte de recepcion · {r['nombre']} (NORAD {r['norad']})
Operador {perfil['indicativo']} · {C.grid_publico(perfil)} · {perfil.get('ciudad', '')}

- Hora: {s['utc_ini'][:19]}Z a {s['utc_fin'][:19]}Z · elevacion {s['elev_ini']}-{s['elev_fin']} deg · {r['freq_mhz']:.3f} MHz FM
- Modo: SSTV Robot 36 · {s['lineas_ok']}/240 lineas claras ({s['clase']})
- Equipo: {r['estacion']['radio']} · {r['estacion']['antena']} · cable {perfil.get('cable_m') or '?'} m
- Audio original (FLAC) y sumas SHA-256 incluidos para que cualquiera pueda verificar la recepcion.

Donde compartirlo: ARISS SSTV gallery (si es la ISS) · https://db.satnogs.org (comunidad SatNOGS) · https://www.amsat.org/status (reporte de actividad de satelites).

---
Reception report: {r['nombre']} (NORAD {r['norad']}), {s['utc_ini'][:19]}Z-{s['utc_fin'][:19]}Z, elevation {s['elev_ini']}-{s['elev_fin']} deg, {r['freq_mhz']:.3f} MHz FM,
SSTV Robot 36, {s['lineas_ok']}/240 clean lines. Station {perfil['indicativo']} ({C.grid_publico(perfil)}), {r['estacion']['radio']}, {r['estacion']['antena']}.
Audio (FLAC) and SHA-256 sums attached.
"""
    (P / "05_datos" / "reporte_comunidad.md").write_text(t, encoding="utf-8")


@T.con_pase
def publicar_cw(cid, correo_op=""):
    r = _cargar(cid); perfil = C.cargar_perfil(); a = r["cw"]["analisis"]
    if not a:
        raise ValueError("Primero analiza el CW indicando la frecuencia del tono (boton 'Analizar CW').")
    ind, grid = perfil["indicativo"], C.grid_publico(perfil); loc = dt.datetime.fromisoformat(r["inicio_local"])
    P = C.PUBLICACIONES / f"{loc:%Y-%m-%d}_{r['nombre']}_CW_{loc:%H%M}"; [(P / d).mkdir(parents=True, exist_ok=True) for d in ("01_audio", "02_imagenes", "03_instagram", "05_datos")]
    ms = a["lista_marcas"]; w0 = max(0, ms[0][0] - 2); w1 = min(r["niveles"]["duracion_s"], max(ms[-1][0] + ms[-1][1] + 2, w0 + 20), w0 + 60)
    clip = P / "01_audio" / f"{ind}_{r['nombre']}_CW_limpio.wav"; audio.exportar_filtrado(C.DATOS / r["archivos"]["cw_limpio"], clip, hp=300, lp=3500, ss=w0, dur=w1 - w0)
    audio.a_flac(C.DATOS / r["audio"], P / "01_audio" / (Path(r["audio"]).stem + ".flac")); dur = w1 - w0
    fmin, fmax = max(0.0, a["freq"] - 500), a["freq"] + 500; x = audio.leer(clip)
    base = T.pantalla(perfil, r, r["nombre"], f"Baliza CW (morse) recibida con {T.con_que(r)}", f"{T.mhz(r['freq_mhz'])} · {T.fecha(r)} · tono de {a['freq']:.0f} Hz",
                      "Cada trazo es un punto o una raya del morse", "Audio: filtro estrecho y compuerta de ruido. Nada sintetizado.",
                      T.espectrograma(x, audio.FS, fmin, fmax))
    T.ejes(base, fmin, fmax); tarj = P / "02_imagenes" / "tarjeta_CW_1080x1350.png"; base.save(tarj)
    T.video(P / "03_instagram" / f"{ind}_{r['nombre']}_CW_instagram_1080x1350.mp4", lambda t: T.cursor(base, t / dur), dur, clip)
    texto = T.texto(perfil, f"🛰️ Morse desde el espacio: la baliza CW de {r['nombre']}",
                    [f"El {loc:%d/%m/%Y} capté una señal en telegrafía (CW) de {r['nombre']} con {T.equipo(r)}. 📡",
                     f"🔊 Sube el volumen: es un tono de {a['freq']:.0f} Hz en puntos y rayas (~{a['wpm']} palabras por minuto). Lo filtré para oírlo mejor, sin añadir nada.",
                     "La señal es débil y con desvanecimientos: aún no he leído el mensaje completo."], r["freq_mhz"], r["nombre"])
    (P / "03_instagram" / "texto_publicacion_instagram.txt").write_text(texto + "\nANTES DE PUBLICAR: confirma que el tono es del satelite (hora del pase y frecuencia).\n", encoding="utf-8")
    cor = correo_op or "[CORREO DEL OPERADOR]"
    (P / "05_datos" / "correo_al_operador.txt").write_text(f"""Para: {cor}
Asunto: Reception report / Reporte de recepcion · {r['nombre']} · {ind}

Hello,

I am {perfil.get('nombre') or '[YOUR NAME]'} ({ind}, grid {grid}, {perfil.get('ciudad', '')}). I received what appears to be the CW beacon of {r['nombre']} (NORAD {r['norad']}) on {loc:%Y-%m-%d} at {r['inicio_utc'][11:16]} UTC
(recording start), tone {a['freq']:.0f} Hz, ~{a['wpm']} wpm, {r['freq_mhz']:.3f} MHz. Station: {r['estacion']['radio']}, {r['estacion']['antena']}. Elevation during recording up to {r['elev_max']} deg.
The signal is weak; I could not read the full message. Audio (FLAC) and SHA-256 sums attached. Could you confirm the beacon schedule/message?
73, {ind}

Hola, soy {perfil.get('nombre') or '[TU NOMBRE]'} ({ind}, {grid}). Recibi lo que parece la baliza CW de {r['nombre']} el {loc:%d/%m/%Y}. Adjunto el audio. Gracias.
""", encoding="utf-8")
    _sha(P)
    return str(P.relative_to(C.DATOS)).replace("\\", "/")


@T.con_pase
def publicar_melodia(cid, n=1, correo_op=""):
    """Tarjeta + video (espectrograma con cursor) + texto para una melodia de baliza."""
    import wave
    from PIL import ImageDraw, ImageFont
    from scipy.signal import stft
    from matplotlib import cm
    from . import melodia as M
    r = _cargar(cid); perfil = C.cargar_perfil(); m = next((q for q in r.get("melodias", []) if q["n"] == n), None)
    if not m:
        raise ValueError("Melodia no encontrada")
    ind, grid = perfil["indicativo"], C.grid_publico(perfil); loc = dt.datetime.fromisoformat(r["inicio_local"]); lm = loc + dt.timedelta(seconds=m["t0"])
    P = C.PUBLICACIONES / f"{loc:%Y-%m-%d}_{r['nombre']}_melodia_{lm:%H%M}"; [(P / d).mkdir(parents=True, exist_ok=True) for d in ("01_audio", "02_imagenes", "03_instagram")]
    src = C.DATOS / m["archivos"]["limpia_wav"]
    with wave.open(str(src)) as w:
        sr = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float)
    dur = len(x) / sr; f, t, Z = stft(x, sr, nperseg=M.NPERSEG, noverlap=M.NPERSEG - 512); k = f < 2000
    D = 20 * np.log10(np.abs(Z[k]) + 1e-6); D = np.clip((D - np.percentile(D, 20)) / (np.percentile(D, 99.8) - np.percentile(D, 20)), 0, 1)[::-1]
    spec = Image.fromarray((cm.magma(D)[:, :, :3] * 255).astype(np.uint8))
    del_iq = m.get("origen") == "iq"
    base = T.pantalla(perfil, r, r["nombre"], f"Melodía de baliza recibida con {T.con_que(r)}", f"{T.mhz(r['freq_mhz'])} FM · {T.fecha(r, m['t0'])}",
                      f"{m['n_notas']} notas que el satélite repite para que lo reconozcan",
                      f"Audio: filtro 280–{min(2200, max(h for *_, h in m['notas']) * 1.25 + 50):.0f} Hz y resta de ruido. Sin notas sintetizadas.", spec)
    T.ejes(base, 0, 2000)
    tarj = P / "02_imagenes" / "tarjeta_melodia_1080x1350.png"; base.save(tarj)
    T.video(P / "03_instagram" / f"{ind}_{r['nombre']}_melodia_instagram_1080x1350.mp4", lambda t: T.cursor(base, t / dur), dur, src)
    import shutil
    shutil.copy2(C.DATOS / m["archivos"]["limpia_mp3"], P / "01_audio" / f"{ind}_{r['nombre']}_melodia_limpia.mp3"); shutil.copy2(C.DATOS / m["archivos"]["filtrada_wav"], P / "01_audio" / f"{ind}_{r['nombre']}_melodia_filtrada.wav")
    texto = T.texto(perfil, f"🛰️🎶 Música desde el espacio: así suena {r['nombre']}",
                    [f"El {lm:%d/%m/%Y} el satélite {r['nombre']} me envió su melodía de baliza. La recibí con {T.equipo(r)}. 📡",
                     f"🔊 Sube el volumen: entre el ruido se distinguen {m['n_notas']} notas durante ~{m['t1'] - m['t0']:.0f} segundos. Solo filtro y resta de ruido; no hay ninguna nota sintetizada.",
                     "Se recuperó demodulando la grabación IQ." if del_iq else "Recibir un satélite con un equipo de mano es posible. ¡Anímate!"], r["freq_mhz"], r["nombre"])
    (P / "03_instagram" / "texto_publicacion_instagram.txt").write_text(texto + "\nANTES DE PUBLICAR: confirma que reconoces la melodía.\n", encoding="utf-8")
    _sha(P)
    return str(P.relative_to(C.DATOS)).replace("\\", "/")


@T.con_pase
def publicar_cw_deriva(cid, n=1, correo_op=""):
    """Tarjeta + video (espectrograma original con la rampa del tono y cursor; audio a tono fijo) + texto para una baliza CW con deriva."""
    import shutil, wave
    from PIL import ImageDraw, ImageFont
    from scipy.signal import stft
    from scipy.io import wavfile
    from matplotlib import cm
    r = _cargar(cid); perfil = C.cargar_perfil(); g = next((q for q in r.get("cw_deriva", []) if q["n"] == n), None)
    if not g:
        raise ValueError("Baliza CW con deriva no encontrada")
    ind, grid = perfil["indicativo"], C.grid_publico(perfil); loc = dt.datetime.fromisoformat(r["inicio_local"]); lm = loc + dt.timedelta(seconds=g["t0"])
    P = C.PUBLICACIONES / f"{loc:%Y-%m-%d}_{r['nombre']}_CW_deriva_{lm:%H%M}"; [(P / d).mkdir(parents=True, exist_ok=True) for d in ("01_audio", "02_imagenes", "03_instagram")]
    src = C.DATOS / g["archivos"]["tono_fijo_wav"]
    with wave.open(str(src)) as w:
        dur = w.getnframes() / w.getframerate()
    a0 = max(0.0, g["t0"] - 2)
    import warnings; warnings.simplefilter("ignore")
    sr, xo = wavfile.read(str(C.DATOS / r["audio"])); xo = xo.astype(float); xo = xo[:, 0] if xo.ndim > 1 else xo
    xo = xo[int(a0 * sr):int((a0 + dur) * sr)]
    f, t, Z = stft(xo, sr, nperseg=2048, noverlap=2048 - 512); k = (f >= 300) & (f <= 2000)
    D = 20 * np.log10(np.abs(Z[k]) + 1e-6); D = np.clip((D - np.percentile(D, 40)) / (np.percentile(D, 99.9) - np.percentile(D, 40)), 0, 1)[::-1]
    W, H = 1080, 1350; x0, x1, y0, y1 = 60, 1020, 340, 1000
    base = T.pantalla(perfil, r, r["nombre"], f"Baliza CW (morse) recibida con {T.con_que(r)}", f"{T.mhz(r['freq_mhz'])} · {T.fecha(r, g['t0'])}",
                      "El tono se desplaza por el Doppler; el audio del video está bajado a tono fijo",
                      "Audio: solo se desplaza la frecuencia del tono y se filtra. Nada sintetizado.", Image.fromarray((cm.magma(D)[:, :, :3] * 255).astype(np.uint8)))
    T.ejes(base, 300, 2000)
    tarj = P / "02_imagenes" / "tarjeta_CW_deriva_1080x1350.png"; base.save(tarj)
    T.video(P / "03_instagram" / f"{ind}_{r['nombre']}_CW_deriva_instagram_1080x1350.mp4", lambda t: T.cursor(base, t / dur), dur, src)
    shutil.copy2(C.DATOS / g["archivos"]["tono_fijo_mp3"], P / "01_audio" / f"{ind}_{r['nombre']}_CW_tono_fijo.mp3"); shutil.copy2(src, P / "01_audio" / f"{ind}_{r['nombre']}_CW_tono_fijo.wav")
    lect = g["texto"]; tiene = "OK0KST" in lect
    texto = T.texto(perfil, f"🛰️ Morse desde el espacio: la baliza CW de {r['nombre']}",
                    [f"El {lm:%d/%m/%Y} capté la baliza en telegrafía (CW) de {r['nombre']} con {T.equipo(r)}. 📡",
                     f"🔊 Sube el volumen: puntos y rayas a ~{g['wpm']} palabras por minuto. Por el efecto Doppler el tono se va desplazando; para oírlo mejor lo bajé a una frecuencia fija (solo cambio de frecuencia y filtro, nada añadido). En el espectrograma se ve la rampa del tono.",
                     ('Se lee el indicativo OK0KST (el de KOSTKA) en el mensaje. ' if tiene else '') + f"Lectura automática (tentativa, con errores): {lect}"], r["freq_mhz"], r["nombre"])
    (P / "03_instagram" / "texto_publicacion_instagram.txt").write_text(texto + "\nANTES DE PUBLICAR: la lectura es automatica y tentativa; verificala de oido.\n", encoding="utf-8")
    _sha(P)
    return str(P.relative_to(C.DATOS)).replace("\\", "/")


def _escenas_pase(r):
    """Escenas del video unico: cada dato hallado en el audio (SSTV, melodias, CW fijo, CW con deriva) aporta una escena de <=18 s."""
    import wave
    from scipy.signal import butter, sosfiltfilt
    FS = 48000; MAX = 18.0

    def wavf(rel):
        with wave.open(str(C.DATOS / rel)) as w:
            y = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768
        return y

    def norm(y):
        return np.clip(y / (np.percentile(np.abs(y), 99.7) + 1e-12) * 0.85, -0.95, 0.95)
    cache = {}

    def original(a, b):
        if "x" not in cache: cache["x"] = audio.leer(C.DATOS / r["audio"])
        y = cache["x"][int(max(a, 0) * FS):int(b * FS)]
        return norm(sosfiltfilt(butter(4, [150, 3500], "band", fs=FS, output="sos"), y))
    E = []
    for s in sorted(r.get("sstv", []), key=lambda q: -q["pct"])[:1]:
        y = wavf(s["audio_mejorado"])[:int(MAX * FS)]
        E.append({"t": f"Imagen SSTV recibida ({s['lineas_ok']}/240 líneas)", "m": "El chirrido del audio es la imagen viajando desde el espacio.", "y": norm(y), "img": C.DATOS / s["archivos"]["publicar"], "bars": False,
                  "cap": f"{s['clase'].capitalize()} · {s['lineas_ok']}/240 líneas", "tag": "SSTV"})
    for m in r.get("melodias", [])[:2]:
        y = wavf(m["archivos"]["limpia_wav"])[:int(MAX * FS)]
        E.append({"t": f"Melodía de baliza #{m['n']} ({m['n_notas']} notas)", "m": "Audio limpio: solo filtro, resta de ruido y nivel.", "y": norm(y), "esp": norm(y), "fmax": 4000, "bars": False,
                  "cap": f"{m['n_notas']} notas · {m['alturas']} alturas distintas", "tag": "melodía"})
    an = (r.get("cw") or {}).get("analisis")
    if an and r.get("archivos", {}).get("cw_limpio"):
        y = wavf(r["archivos"]["cw_limpio"])[:int(MAX * FS)]
        E.append({"t": f"Baliza CW a {an['freq']:.0f} Hz", "m": "Filtro estrecho + compuerta de ruido; nada sintetizado.", "y": norm(y), "esp": norm(y), "fmax": 3200, "bars": True,
                  "cap": "Lectura automática TENTATIVA: " + (an.get("texto") or "—")[:44], "tag": "CW"})
    for m in [m for m in (r.get("kostka") or {}).get("cw", []) if m.get("audio")][:2]:
        y = wavf(m["audio"])[:int(30 * FS)]; v = m["campos"]
        letras = " ".join(f"{l}{v[c]}" for c, l in (("uptime_min", "U"), ("reinicios", "R"), ("temp_mcu_c", "T"), ("temp_pa_c", "P")) if c in v)
        E.append({"t": "Baliza CW de KOSTKA (OK0KST)", "m": "Solo filtro y nivel; nada sintetizado.", "y": norm(y), "esp": norm(y), "fmax": 3200, "bars": True,
                  "cap": "Lectura con ayuda del formato: " + letras, "tag": "CW"})
    cd = sorted(r.get("cw_deriva", []), key=lambda g: -g.get("contraste_db", 0))[:3]
    for i, g in enumerate(cd):
        a0 = max(0.0, g["t0"] - 2); yf = wavf(g["archivos"]["tono_fijo_wav"])[:int(MAX * FS)]; b0 = a0 + len(yf) / FS
        yo = original(a0, b0)
        if i == 0:
            E.append({"t": "CW: así llegó, con el tono desplazándose por el Doppler", "m": "Audio original del pase (sin procesar el tono).", "y": yo, "esp": yo, "fmax": 3200, "bars": False,
                      "cap": f"Tono de {g['f_ini']} a {g['f_fin']} Hz · ~{g['wpm']} ppm", "tag": "CW"})
        E.append({"t": f"CW bajado a tono fijo · tramo {g['n']}", "m": "Solo se desplaza la frecuencia del tono y se filtra.", "y": norm(yf), "esp": yo[:len(yf)], "fmax": 3200, "bars": True,
                  "cap": "Lectura automática TENTATIVA: " + (g.get("texto") or "—")[:44], "tag": "CW"})
    tot = 0.0; out = []
    for e in E:
        d = len(e["y"]) / FS
        if tot + d > 88 and out: break
        out.append(e); tot += d + 0.5
    return out


@T.con_pase
def publicar_pase(cid, n=1, correo_op=""):
    """UN SOLO video para Instagram con todo lo hallado en el audio + imagen informativa del satelite (con foto) + texto."""
    import shutil
    from PIL import ImageDraw, ImageFont
    from scipy.signal import stft, hilbert
    from matplotlib import cm
    from . import ficha, cw as cwm
    r = _cargar(cid); perfil = C.cargar_perfil(); E = _escenas_pase(r)
    if not E:
        raise ValueError("No hay datos publicables en esta captura (SSTV, melodía o CW).")
    ind, grid = perfil["indicativo"], C.grid_publico(perfil); loc = dt.datetime.fromisoformat(r["inicio_local"])
    P = C.PUBLICACIONES / f"{loc:%Y-%m-%d}_{r['nombre']}_pase_{loc:%H%M}"; [(P / d).mkdir(parents=True, exist_ok=True) for d in ("01_audio", "02_imagenes", "03_instagram", "05_datos")]
    FS = 48000; X0, X1, Y0, Y1 = 60, 1020, 340, 820; B0, B1 = 850, 1000

    def espec(y, fmax):
        f, t, Z = stft(y, FS, nperseg=2048, noverlap=2048 - 512); k = f <= fmax
        D = 20 * np.log10(np.abs(Z[k]) + 1e-6); D = np.clip((D - np.percentile(D, 40)) / (np.percentile(D, 99.8) - np.percentile(D, 40) + 1e-9), 0, 1)[::-1]
        return Image.fromarray((cm.magma(D)[:, :, :3] * 255).astype(np.uint8))

    def barras(y):
        env = np.abs(hilbert(y)); h = int(0.01 * FS); env = np.convolve(env, np.ones(h) / h, "same")[::240]
        le = 20 * np.log10(env + 1e-9); lo, hi = np.percentile(le, 30), np.percentile(le, 92); return le > lo + 0.5 * (hi - lo)
    gap = np.zeros(int(0.5 * FS)); A = np.concatenate([np.concatenate([e["y"], gap]) for e in E])
    wav = P / "01_audio" / f"{ind}_{r['nombre']}_pase_audio_video.wav"; cwm.guardar_wav(A, wav)
    subprocess.run([C.FFMPEG, "-y", "-loglevel", "error", "-i", str(wav), "-b:a", "160k", str(wav.with_suffix(".mp3"))])
    salida = P / "03_instagram" / f"{ind}_{r['nombre']}_pase_instagram_1080x1350.mp4"
    pr = subprocess.Popen([C.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{T.W}x{T.H}", "-r", "20", "-i", "-", "-i", str(wav), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                           "-crf", "21", "-c:a", "aac", "-b:a", "192k", "-shortest", "-map_metadata", "-1", "-movflags", "+faststart", str(salida)], stdin=subprocess.PIPE)
    for k, e in enumerate(E):
        caja = (X0, Y0, X1, Y1 if e["bars"] else B1)
        vis = Image.open(e["img"]).convert("RGB") if e.get("img") else espec(e["esp"], e["fmax"])
        b = T.pantalla(perfil, r, r["nombre"], e["t"], f"{T.mhz(r['freq_mhz'])} · {T.fecha(r)}", f"{k + 1}/{len(E)} · {e['m']}", e["cap"], vis,
                       "encajar" if e.get("img") else "estirar", caja)
        if not e.get("img"):
            T.ejes(b, 0, e["fmax"], caja)
        bar = None
        if e["bars"]:
            d = ImageDraw.Draw(b); bar = barras(e["y"]); im = Image.new("RGB", (X1 - X0, B1 - B0), (0, 0, 0)); dd = ImageDraw.Draw(im); N = len(bar)
            for i in range(N):
                if bar[i]: xx = int(i / N * (X1 - X0)); dd.rectangle((xx, 20, xx + int((X1 - X0) / N) + 1, B1 - B0 - 20), fill=(56, 189, 248))
            b.paste(im, (X0, B0)); d.rectangle((X0, B0, X1, B1), outline=(120, 120, 130))
        dur = len(e["y"]) / FS
        for i in range(int((dur + 0.5) * 20)):
            fr = b.copy(); dd = ImageDraw.Draw(fr)
            if not e.get("img"):
                cx = X0 + int(min(i / 20 / dur, 1) * (X1 - X0)); dd.line((cx, caja[1], cx, caja[3]), fill=T.CURSOR, width=3)
                if bar is not None: dd.line((cx, B0, cx, B1), fill=T.CURSOR, width=3)
            pr.stdin.write(fr.tobytes())
    pr.stdin.close(); pr.wait()
    ficha.crear(r, P / "02_imagenes" / f"ficha_{r['nombre']}_1080x1350.png")
    esp = C.DATOS / r["archivos"]["espectrograma"]
    if esp.exists(): shutil.copy2(esp, P / "02_imagenes" / "espectrograma_pase_completo.png")
    tags = {e["tag"] for e in E}; cd = r.get("cw_deriva") or []; an = (r.get("cw") or {}).get("analisis")
    hallado = []
    if r.get("sstv"): hallado.append("una imagen SSTV")
    if r.get("melodias"): hallado.append(f"{len(r['melodias'])} melodía(s) de baliza")
    if cd: hallado.append(f"{len(cd)} tramo(s) de baliza CW (el tono se desplaza por el Doppler)")
    if an: hallado.append(f"baliza CW a {an['freq']:.0f} Hz")
    kos = r.get("kostka") or {}; km = max(kos.get("cw", []), key=lambda m: len(m["campos"]), default=None)
    if km: hallado.append("la baliza CW de KOSTKA (OK0KST)")
    if kos.get("tramas"): hallado.append(f"{len(kos['tramas'])} trama(s) de telemetría AX.25")
    elif (kos.get("debil") or {}).get("rafagas"): hallado.append(f"{len(kos['debil']['rafagas'])} baliza(s) 9600 de KOSTKA leída(s) con señal débil (sin CRC verificado, por confirmar)")
    nu = (r.get("usp") or {}).get("n_tramas")
    if nu: hallado.append(f"{nu} trama(s) de telemetría USP 9600")
    lect = [g["texto"] for g in sorted(cd, key=lambda g: -g.get("contraste_db", 0))[:2] if g.get("texto")]
    dig = r.get("digital") or {}; sin_dig = bool(dig) and not nu and not any(v.get("fuertes") for v in dig.values())
    L = [f"🛰️ Desde el espacio: todo lo que me envió {r['nombre']}", "",
         f"El {loc:%d/%m/%Y} capté a {r['nombre']} con {T.equipo(r)}. 📡", "",
         f"En este audio encontré: {', '.join(hallado)}. 🔊 Sube el volumen: el video muestra cada hallazgo con su espectrograma" + (", y el morse con el tono bajado a frecuencia fija para oír los puntos y rayas." if (cd or an) else ".")]
    if lect: L += ["", "🔢 Lectura automática, tentativa: " + " / ".join(lect)]
    if km and km["campos"]:
        L += ["", "🔢 Lo que dice la baliza (lectura con ayuda del formato):"]
        L += [f"• {t}: {km['campos'][c]}{u}" + ("" if km["detalle"][c]["literales"] else " (dudoso)")
              for c, t, u in (("uptime_min", "Tiempo encendido", " min"), ("reinicios", "Reinicios del radio", ""), ("temp_mcu_c", "Temperatura del microcontrolador", " °C"), ("temp_pa_c", "Temperatura del amplificador", " °C")) if c in km["campos"]]
    if sin_dig: L += ["", "❌ No encontré tramas digitales fiables en este audio."]
    L += ["", "📊 La imagen informativa trae la foto del satélite, su órbita y lo que transmite.", "",
          *([T.texto_pase(), ""] if T.texto_pase() else []), f"📻 {T.mhz(r['freq_mhz'])} · análisis con software propio en Python. Audio: solo recorte, filtro, cambio de frecuencia del tono y nivel; nada sintetizado.", "", f"73 de {T.firma(perfil)}", "",
          C.hashtags(r['nombre'])]
    (P / "03_instagram" / "texto_publicacion_instagram.txt").write_text("\n".join(L) + "\n\nANTES DE PUBLICAR: las lecturas de morse son automáticas y tentativas; verifícalas de oído.\n", encoding="utf-8")
    _sha(P)
    return str(P.relative_to(C.DATOS)).replace("\\", "/")
