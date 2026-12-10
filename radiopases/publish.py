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
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from . import audio, config as C

BG = "#0b1020"; FG = "#e8ecf4"; AC = "#38bdf8"; MU = "#94a3b8"; GR = "#4ade80"; AM = "#fbbf24"
DEST = {"ISS": 25544}


def _cargar(cid):
    return C.leer_captura(cid)


def _tarjeta(ruta, titulo, sub, kicker, datos, panel, pie_t, pie_1, pie_2, ok=True, tags="", ind="", grid=""):
    """Tarjeta 1080x1350. panel = ('img', rgb_array) o ('traza', marcas, t0, t1). Devuelve la geometria del panel."""
    fig = plt.figure(figsize=(10.8, 13.5), dpi=100, facecolor=BG)
    T = lambda x, y, s, **k: fig.text(x, y, s, color=k.pop("c", FG), **k)
    T(.06, .955, kicker, size=17, c=AC, weight="bold"); T(.06, .912, titulo, size=38 if len(titulo) < 22 else 31, weight="bold"); T(.06, .882, sub, size=14.5, c=MU)
    y = .845
    for k, v in datos:
        T(.06, y, k.upper(), size=11.5, c=MU); T(.33, y, v, size=14, weight="bold" if k == "Operador" else None); y -= .0325
    top = y - .02
    if panel[0] == "img":
        h = .70 * 0.75 * 10.8 / 13.5; T(.15, top, "Imagen decodificada del audio recibido", size=11.5)
        ax = fig.add_axes([.15, top - .015 - h, .70, h]); ax.imshow(panel[1], aspect="auto", interpolation="bilinear"); ax.axis("off")
    else:
        h = .30; ax = fig.add_axes([.09, top - .03 - h, .84, h]); ax.set_facecolor("black")
        for a, d in panel[1]:
            ax.axvspan(a, a + max(d, .03), color=AC, lw=0)
        ax.set_xlim(panel[2], panel[3]); ax.set_ylim(0, 1); ax.set_yticks([]); ax.tick_params(colors=MU); [s.set_color(MU) for s in ax.spines.values()]
        ax.set_xlabel("segundos", color=MU); ax.set_title("Cada barra es un punto (corta) o una raya (larga) del morse recibido", color=FG, size=11)
    fig.canvas.draw(); e = ax.get_window_extent(); geo = {"x0": round(e.x0), "w": round(e.width), "y_top": round(13.5 * 100 - e.y1), "h": round(e.height)}
    fig.patches.append(FancyBboxPatch((.06, .062), .88, .075, boxstyle="round,pad=.008", transform=fig.transFigure, fc="#1e293b", ec=GR if ok else AM, lw=1.5))
    T(.08, .115, pie_t, size=12.5, c=GR if ok else AM, weight="bold"); T(.08, .09, pie_1, size=11); T(.08, .068, pie_2, size=11)
    T(.06, .025, f"{ind} · {grid}", size=13, c=AC, weight="bold"); T(.94, .025, tags, size=10.5, c=MU, ha="right")
    fig.savefig(ruta, facecolor=BG); plt.close(fig); return geo


def _video(tarjeta, geo, audio_ruta, salida, dur, fps, anim):
    """Compone el video cuadro a cuadro: anim(t) devuelve la imagen a pegar en el panel o None."""
    card = Image.open(tarjeta).convert("RGB"); blank = card.copy()
    blank.paste((0, 0, 0), (geo["x0"], geo["y_top"], geo["x0"] + geo["w"], geo["y_top"] + geo["h"]))
    p = subprocess.Popen([C.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1350", "-r", str(fps), "-i", "-", "-i", str(audio_ruta),
                          "-t", str(dur), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-c:a", "aac", "-b:a", "160k", str(salida)], stdin=subprocess.PIPE)
    for i in range(int(fps * dur)):
        p.stdin.write(anim(i / fps, card, blank).tobytes())
    p.stdin.close(); p.wait()


def _sha(carpeta):
    L = []
    for f in sorted(Path(carpeta).rglob("*")):
        if f.is_file() and f.name != "sha256.txt":
            L.append(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.relative_to(carpeta).as_posix()}")
    (Path(carpeta) / "05_datos").mkdir(exist_ok=True); (Path(carpeta) / "05_datos" / "sha256.txt").write_text("\n".join(L), encoding="utf-8")


def _fmt_utc(iso):
    return dt.datetime.fromisoformat(iso).strftime("%H:%M:%S")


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
    datos = [("Operador", ind), ("Locator", f"{grid} · {perfil.get('ciudad', '')}"), ("Fecha", f"{loc:%d/%m/%Y} (hora local {loc:%H:%M})"),
             ("Hora de la imagen", f"{_fmt_utc(s['utc_ini'])} – {_fmt_utc(s['utc_fin'])} UTC"), ("Satélite en ese momento", f"elev {s['elev_ini']}° → {s['elev_fin']}° · {s['dist_fin_km']}–{s['dist_ini_km']} km"),
             ("Frecuencia", f"{r['freq_mhz']:.3f} MHz FM · SSTV Robot 36"), ("Equipo", f"{r['estacion']['radio']} + {r['estacion']['antena']}"[:58])]
    tarj = P / "02_imagenes" / "tarjeta_1080x1350.png"
    geo = _tarjeta(tarj, r["nombre"], f"NORAD {r['norad']} · recepción SSTV desde {perfil.get('ciudad', '')}", "RECEPCIÓN SSTV · ROBOT 36", datos, ("img", img), pie[0], pie[1], "Decodificado con software propio (RadioPases).", ok,
                   f"#SSTV #hamradio #{r['nombre'].replace('-', '').replace(' ', '')} #radioaficion", ind, grid)
    for k, f in s["archivos"].items():
        if k in ("original_640", "color", "gris", "mejorada_640"):
            (P / "02_imagenes" / Path(f).name).write_bytes((C.DATOS / f).read_bytes())
    clip = C.DATOS / s["audio_mejorado"]; (P / "01_audio" / clip.name).write_bytes(clip.read_bytes())
    audio.a_flac(C.DATOS / r["audio"], P / "01_audio" / (Path(r["audio"]).stem + ".flac"))
    dur = s["t_fin"] - s["t_inicio"] + 12; t0 = 6.0; t1 = t0 + 36.0; g = geo

    def anim(t, card, blank):
        pr = min(1, max(0, (t - t0) / (t1 - t0))); h = int(g["h"] * pr); f = blank.copy()
        if h > 0:
            f.paste(card.crop((g["x0"], g["y_top"], g["x0"] + g["w"], g["y_top"] + h)), (g["x0"], g["y_top"]))
        return f
    _video(tarj, geo, clip, P / "03_instagram" / f"{ind}_{r['nombre']}_SSTV_instagram_1080x1350.mp4", dur, 12, anim)
    frase = {"casi completa": "una imagen casi completa", "parcial": "una imagen parcial", "debil": "una señal SSTV débil, con una imagen muy ruidosa"}[clase]
    lineas_nota = {"casi completa": "Algunas franjas quedaron con ruido (arreglé el color con un filtro, sin cambiar el dibujo).",
                   "parcial": "Se perdieron líneas por el ruido; lo mostrado es lo que llegó.", "debil": "La estación estaba baja: se reconoce el marco y los logos, pero el detalle se perdió en el ruido."}[clase]
    texto = f"""🛰️ ¡Recibí {frase} de {r['nombre']}!

El {loc:%d/%m/%Y} a las {loc:%H:%M} (hora local, {_fmt_utc(s['utc_ini'])} UTC) capté desde {perfil.get('ciudad', grid)} la transmisión SSTV (modo Robot 36) con {r['estacion']['radio']} y {r['estacion']['antena']}. 📡

El satélite estaba a {s['elev_ini']}°–{s['elev_fin']}° de elevación, a unos {s['dist_fin_km']}–{s['dist_ini_km']} km. {lineas_nota}

🔊 Sube el volumen: ese chirrido es la imagen viajando desde el espacio.

📻 {r['freq_mhz']:.3f} MHz FM · decodificado con software propio en Python

73 de {ind} · {grid}

{C.hashtags(r['nombre'])}"""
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


def publicar_cw(cid, correo_op=""):
    r = _cargar(cid); perfil = C.cargar_perfil(); a = r["cw"]["analisis"]
    if not a:
        raise ValueError("Primero analiza el CW indicando la frecuencia del tono (boton 'Analizar CW').")
    ind, grid = perfil["indicativo"], C.grid_publico(perfil); loc = dt.datetime.fromisoformat(r["inicio_local"])
    P = C.PUBLICACIONES / f"{loc:%Y-%m-%d}_{r['nombre']}_CW_{loc:%H%M}"; [(P / d).mkdir(parents=True, exist_ok=True) for d in ("01_audio", "02_imagenes", "03_instagram", "05_datos")]
    ms = a["lista_marcas"]; w0 = max(0, ms[0][0] - 2); w1 = min(r["niveles"]["duracion_s"], max(ms[-1][0] + ms[-1][1] + 2, w0 + 20), w0 + 60)
    ms_v = [(t, d) for t, d in ms if w0 <= t <= w1]
    datos = [("Operador", ind), ("Locator", f"{grid} · {perfil.get('ciudad', '')}"), ("Fecha", f"{loc:%d/%m/%Y} (hora local {loc:%H:%M})"),
             ("Baliza", f"CW (morse) · {r['freq_mhz']:.3f} MHz"), ("Tono recibido", f"{a['freq']:.0f} Hz · ≈{a['wpm']} ppm"), ("Equipo", f"{r['estacion']['radio']} + {r['estacion']['antena']}"[:58])]
    tarj = P / "02_imagenes" / "tarjeta_CW_1080x1350.png"
    geo = _tarjeta(tarj, r["nombre"], f"NORAD {r['norad']} · baliza CW recibida desde {perfil.get('ciudad', '')}", "BALIZA CW · MORSE DESDE EL ESPACIO", datos, ("traza", [(t - w0, d) for t, d in ms_v], 0, w1 - w0),
                   "CAPTURA PROPIA · AUDIO FILTRADO", "Audio con filtro estrecho y compuerta de ruido; no se añadió ninguna señal.", "Lectura del mensaje: no confirmada.", True, f"#CW #morse #hamradio #{r['nombre'].replace('-', '')}", ind, grid)
    clip = P / "01_audio" / f"{ind}_{r['nombre']}_CW_limpio.wav"; audio.exportar_filtrado(C.DATOS / r["archivos"]["cw_limpio"], clip, hp=300, lp=3500, ss=w0, dur=w1 - w0)
    audio.a_flac(C.DATOS / r["audio"], P / "01_audio" / (Path(r["audio"]).stem + ".flac")); g = geo; dur = w1 - w0

    def anim(t, card, blank):
        f = card.copy(); x = int(g["x0"] + g["w"] * min(t / dur, 1)); f.paste((255, 255, 255), (x, g["y_top"], x + 3, g["y_top"] + g["h"])); return f
    _video(tarj, geo, clip, P / "03_instagram" / f"{ind}_{r['nombre']}_CW_instagram_1080x1350.mp4", dur, 12, anim)
    texto = f"""🛰️ Morse desde el espacio: la baliza CW de {r['nombre']}

El {loc:%d/%m/%Y} a las {loc:%H:%M} (hora local) capté desde {perfil.get('ciudad', grid)} una señal en telegrafía (CW) de {r['nombre']} con {r['estacion']['radio']} y {r['estacion']['antena']}. 📡

🔊 Sube el volumen: es un tono de {a['freq']:.0f} Hz en puntos y rayas (~{a['wpm']} palabras por minuto). Lo filtré con un filtro estrecho y una compuerta de ruido para oírlo mejor, sin añadir nada. Cada barra del gráfico es una marca real del morse.

La señal es débil y con desvanecimientos: aún no he leído el mensaje completo.

📻 {r['freq_mhz']:.3f} MHz · análisis con software propio en Python

73 de {ind} · {grid}

{C.hashtags(r['nombre'])}"""
    (P / "03_instagram" / "texto_publicacion_instagram.txt").write_text(texto + "\n\nANTES DE PUBLICAR: confirma que el tono es del satelite (hora del pase y frecuencia).\n", encoding="utf-8")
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
    W, H = 1080, 1350; x0, x1, y0, y1 = 60, 1020, 340, 1000
    spec = Image.fromarray((cm.magma(D)[:, :, :3] * 255).astype(np.uint8)).resize((x1 - x0, y1 - y0))

    def fnt(s):
        for nme in ("arial.ttf", "C:/Windows/Fonts/arial.ttf", "DejaVuSans.ttf"):
            try: return ImageFont.truetype(nme, s)
            except Exception: pass
        return ImageFont.load_default()
    base = Image.new("RGB", (W, H), (14, 12, 18)); d = ImageDraw.Draw(base)
    d.text((60, 70), r["nombre"].upper(), font=fnt(76), fill=(255, 214, 120))
    del_iq = m.get("origen") == "iq"
    d.text((60, 170), "Melodía de baliza recibida con SDR" if del_iq else "Melodía de baliza recibida con radio de mano", font=fnt(36), fill=(235, 235, 235))
    d.text((60, 225), f"{r['freq_mhz']:.3f} MHz FM · {lm:%d-%m-%Y %H:%M} hora local · elevación {m['elev']}°", font=fnt(30), fill=(180, 180, 190))
    base.paste(spec, (x0, y0)); d.rectangle((x0, y0, x1, y1), outline=(255, 214, 120), width=2)
    for hz in (500, 1000, 1500):
        yy = y1 - int(hz / 2000 * (y1 - y0)); d.text((x0 + 6, yy - 30), f"{hz} Hz", font=fnt(24), fill=(255, 255, 255))
    d.text((60, 1030), f"Audio: filtro 280–{min(2200, max(h for *_, h in m['notas']) * 1.25 + 50):.0f} Hz + resta de ruido. Sin notas sintetizadas.", font=fnt(28), fill=(210, 210, 215))
    d.text((60, 1080), f"{ind} · {grid} · {perfil.get('ciudad', '')}", font=fnt(40), fill=(255, 214, 120))
    d.text((60, 1140), f"{r['estacion']['radio']} · {r['estacion']['antena']}"[:70], font=fnt(28), fill=(180, 180, 190))
    tarj = P / "02_imagenes" / "tarjeta_melodia_1080x1350.png"; base.save(tarj)
    fps = 25; salida = P / "03_instagram" / f"{ind}_{r['nombre']}_melodia_instagram_1080x1350.mp4"
    pr = subprocess.Popen([C.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-i", str(src), "-c:v", "libx264",
                           "-pix_fmt", "yuv420p", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(salida)], stdin=subprocess.PIPE)
    for i in range(int(dur * fps)):
        fr = base.copy(); dd = ImageDraw.Draw(fr); cx = x0 + int(i / (dur * fps) * (x1 - x0)); dd.line((cx, y0, cx, y1), fill=(120, 255, 160), width=3)
        pr.stdin.write(fr.tobytes())
    pr.stdin.close(); pr.wait()
    import shutil
    shutil.copy2(C.DATOS / m["archivos"]["limpia_mp3"], P / "01_audio" / f"{ind}_{r['nombre']}_melodia_limpia.mp3"); shutil.copy2(C.DATOS / m["archivos"]["filtrada_wav"], P / "01_audio" / f"{ind}_{r['nombre']}_melodia_filtrada.wav")
    texto = f"""🛰️🎶 {r['nombre']} suena en {'mi receptor SDR' if del_iq else 'mi radio de mano'}

El {lm:%d de %m de %Y} a las {lm:%H:%M} (hora de {perfil.get('ciudad', grid)}), el satélite {r['nombre']} me envió su melodía de baliza en {r['freq_mhz']:.3f} MHz FM, con el pase a unos {m['elev']}° de elevación.

Entre el ruido se distinguen {m['n_notas']} notas durante ~{m['t1'] - m['t0']:.0f} segundos. En el video ves el espectrograma y escuchas el audio con filtro y resta de ruido; no hay ninguna nota sintetizada.

📻 {r['estacion']['radio']}
📡 {r['estacion']['antena']}
📍 {perfil.get('ciudad', '')} · {grid} · {ind}

{'Se recuperó demodulando la grabación IQ.' if del_iq else 'Recibir un satélite con un equipo de mano es posible. ¡Anímate!'}

{C.hashtags(r['nombre'])}"""
    (P / "03_instagram" / "texto_publicacion_instagram.txt").write_text(texto + "\n\nANTES DE PUBLICAR: confirma la hora del pase y que reconoces la melodía.\n", encoding="utf-8")
    _sha(P)
    return str(P.relative_to(C.DATOS)).replace("\\", "/")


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
    spec = Image.fromarray((cm.magma(D)[:, :, :3] * 255).astype(np.uint8)).resize((x1 - x0, y1 - y0))

    def fnt(s):
        for nme in ("arial.ttf", "C:/Windows/Fonts/arial.ttf", "DejaVuSans.ttf"):
            try: return ImageFont.truetype(nme, s)
            except Exception: pass
        return ImageFont.load_default()
    base = Image.new("RGB", (W, H), (14, 12, 18)); d = ImageDraw.Draw(base)
    d.text((60, 70), r["nombre"].upper(), font=fnt(76), fill=(255, 214, 120))
    d.text((60, 170), "Baliza CW (morse) recibida con radio de mano", font=fnt(36), fill=(235, 235, 235))
    d.text((60, 225), f"{r['freq_mhz']:.3f} MHz · {lm:%d-%m-%Y %H:%M} hora local · elevación {g['elev']}°", font=fnt(30), fill=(180, 180, 190))
    d.text((60, 275), "El tono se desplaza por el Doppler; el audio del video está bajado a tono fijo", font=fnt(24), fill=(180, 180, 190))
    base.paste(spec, (x0, y0)); d.rectangle((x0, y0, x1, y1), outline=(255, 214, 120), width=2)
    for hz in (500, 1000, 1500):
        yy = y1 - int((hz - 300) / 1700 * (y1 - y0)); d.text((x0 + 6, yy - 30), f"{hz} Hz", font=fnt(24), fill=(255, 255, 255))
    d.text((60, 1030), "Audio: solo se desplaza la frecuencia del tono y se filtra. Nada sintetizado.", font=fnt(26), fill=(210, 210, 215))
    d.text((60, 1080), f"{ind} · {grid} · {perfil.get('ciudad', '')}", font=fnt(40), fill=(255, 214, 120))
    d.text((60, 1140), f"{r['estacion']['radio']} · {r['estacion']['antena']}"[:70], font=fnt(28), fill=(180, 180, 190))
    tarj = P / "02_imagenes" / "tarjeta_CW_deriva_1080x1350.png"; base.save(tarj)
    fps = 25; salida = P / "03_instagram" / f"{ind}_{r['nombre']}_CW_deriva_instagram_1080x1350.mp4"
    pr = subprocess.Popen([C.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-i", str(src), "-c:v", "libx264",
                           "-pix_fmt", "yuv420p", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(salida)], stdin=subprocess.PIPE)
    for i in range(int(dur * fps)):
        fr = base.copy(); dd = ImageDraw.Draw(fr); cx = x0 + int(i / (dur * fps) * (x1 - x0)); dd.line((cx, y0, cx, y1), fill=(120, 255, 160), width=3)
        pr.stdin.write(fr.tobytes())
    pr.stdin.close(); pr.wait()
    shutil.copy2(C.DATOS / g["archivos"]["tono_fijo_mp3"], P / "01_audio" / f"{ind}_{r['nombre']}_CW_tono_fijo.mp3"); shutil.copy2(src, P / "01_audio" / f"{ind}_{r['nombre']}_CW_tono_fijo.wav")
    lect = g["texto"]; tiene = "OK0KST" in lect
    texto = f"""🛰️ Morse desde el espacio: la baliza CW de {r['nombre']}

El {lm:%d/%m/%Y} a las {lm:%H:%M} (hora de {perfil.get('ciudad', grid)}) capté la baliza en telegrafía (CW) de {r['nombre']} en {r['freq_mhz']:.3f} MHz con {r['estacion']['radio']} y {r['estacion']['antena']}, con el pase a unos {g['elev']}° de elevación. 📡

🔊 Sube el volumen: puntos y rayas a ~{g['wpm']} palabras por minuto. Por el efecto Doppler el tono se va desplazando por el audio; para oírlo mejor lo bajé a una frecuencia fija (solo cambio de frecuencia y filtro, nada añadido). En el espectrograma se ve la rampa del tono.

{'Se lee el indicativo OK0KST (el de KOSTKA) en el mensaje. ' if tiene else ''}Lectura automática (tentativa, con errores): {lect}

📻 {r['freq_mhz']:.3f} MHz · análisis con software propio en Python

73 de {ind} · {grid}

{C.hashtags(r['nombre'])}"""
    (P / "03_instagram" / "texto_publicacion_instagram.txt").write_text(texto + "\n\nANTES DE PUBLICAR: la lectura es automatica y tentativa; verificala de oido.\n", encoding="utf-8")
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
                  "cap": f"{s['clase'].capitalize()} · elevación {s['elev_ini']}°–{s['elev_fin']}°", "tag": "SSTV"})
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
    FS = 48000; W, H = 1080, 1350; X0, X1, Y0, Y1 = 60, 1020, 380, 800; B0, B1 = 840, 1010

    def fnt(s, b=False):
        for nme in (("arialbd.ttf" if b else "arial.ttf"), "C:/Windows/Fonts/arial.ttf", "DejaVuSans.ttf"):
            try: return ImageFont.truetype(nme, s)
            except Exception: pass
        return ImageFont.load_default()

    def espec(y, fmax):
        f, t, Z = stft(y, FS, nperseg=2048, noverlap=2048 - 512); k = f <= fmax
        D = 20 * np.log10(np.abs(Z[k]) + 1e-6); D = np.clip((D - np.percentile(D, 40)) / (np.percentile(D, 99.8) - np.percentile(D, 40) + 1e-9), 0, 1)[::-1]
        return Image.fromarray((cm.magma(D)[:, :, :3] * 255).astype(np.uint8)).resize((X1 - X0, Y1 - Y0))

    def barras(y):
        env = np.abs(hilbert(y)); h = int(0.01 * FS); env = np.convolve(env, np.ones(h) / h, "same")[::240]
        le = 20 * np.log10(env + 1e-9); lo, hi = np.percentile(le, 30), np.percentile(le, 92); return le > lo + 0.5 * (hi - lo)
    gap = np.zeros(int(0.5 * FS)); A = np.concatenate([np.concatenate([e["y"], gap]) for e in E])
    wav = P / "01_audio" / f"{ind}_{r['nombre']}_pase_audio_video.wav"; cwm.guardar_wav(A, wav)
    subprocess.run([C.FFMPEG, "-y", "-loglevel", "error", "-i", str(wav), "-b:a", "160k", str(wav.with_suffix(".mp3"))])
    salida = P / "03_instagram" / f"{ind}_{r['nombre']}_pase_instagram_1080x1350.mp4"
    pr = subprocess.Popen([C.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "20", "-i", "-", "-i", str(wav), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                           "-crf", "21", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(salida)], stdin=subprocess.PIPE)
    ep = (r.get("paso") or {}).get("max_el", r.get("elev_max"))
    for k, e in enumerate(E):
        b = Image.new("RGB", (W, H), (14, 12, 18)); d = ImageDraw.Draw(b)
        d.text((60, 50), r["nombre"], font=fnt(78 if len(r["nombre"]) < 14 else 58, True), fill=(255, 214, 120))
        d.text((60, 150), f"NORAD {r['norad']} · {r['freq_mhz']:.3f} MHz", font=fnt(32), fill=(235, 235, 235))
        d.text((60, 198), f"{loc:%d-%m-%Y} {loc:%H:%M} hora local · elev. máx. {float(ep):.0f}°", font=fnt(28), fill=(180, 180, 190))
        d.text((60, 252), f"{k + 1}/{len(E)} · " + e["t"], font=fnt(31 if len(e["t"]) > 44 else 35, True), fill=(120, 255, 160)); d.text((60, 312), e["m"], font=fnt(26), fill=(200, 200, 205))
        if e.get("img"):
            im = Image.open(e["img"]).convert("RGB"); im.thumbnail((X1 - X0, Y1 - Y0)); b.paste(im, (X0 + (X1 - X0 - im.width) // 2, Y0 + (Y1 - Y0 - im.height) // 2))
        else:
            b.paste(espec(e["esp"], e["fmax"]), (X0, Y0))
            for hz in range(500, e["fmax"], 500 if e["fmax"] <= 3500 else 1000):
                yy = Y1 - int(hz / e["fmax"] * (Y1 - Y0)); d.text((X0 + 6, yy - 26), f"{hz} Hz", font=fnt(20), fill=(255, 255, 255))
        d.rectangle((X0, Y0, X1, Y1), outline=(255, 214, 120), width=2)
        bar = None
        if e["bars"]:
            bar = barras(e["y"]); im = Image.new("RGB", (X1 - X0, B1 - B0), (0, 0, 0)); dd = ImageDraw.Draw(im); N = len(bar)
            for i in range(N):
                if bar[i]: xx = int(i / N * (X1 - X0)); dd.rectangle((xx, 20, xx + int((X1 - X0) / N) + 1, B1 - B0 - 20), fill=(56, 189, 248))
            b.paste(im, (X0, B0)); d.rectangle((X0, B0, X1, B1), outline=(120, 120, 130)); d.text((X0, B1 + 6), "Envolvente del tono: cada barra = punto o raya", font=fnt(20), fill=(150, 150, 160))
        d.text((60, 1070), e["cap"], font=fnt(30, True), fill=(255, 214, 120))
        d.text((60, 1200), f"{ind} · {grid} · {perfil.get('ciudad', '').split(',')[0]}", font=fnt(38, True), fill=(255, 214, 120))
        d.text((60, 1255), f"{r['estacion']['radio']} · audio sin sintetizar"[:70], font=fnt(24), fill=(180, 180, 190))
        dur = len(e["y"]) / FS
        for i in range(int((dur + 0.5) * 20)):
            fr = b.copy(); dd = ImageDraw.Draw(fr)
            if not e.get("img"):
                cx = X0 + int(min(i / 20 / dur, 1) * (X1 - X0)); dd.line((cx, Y0, cx, Y1), fill=(120, 255, 160), width=3)
                if bar is not None: dd.line((cx, B0, cx, B1), fill=(120, 255, 160), width=3)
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
    L = [f"🛰️ {r['nombre']} desde {perfil.get('ciudad', grid).split(',')[0]}: todo lo que captó mi estación, en un solo video", "",
         f"El {loc:%d/%m/%Y} a las {loc:%H:%M} (hora local) capté a {r['nombre']} en {r['freq_mhz']:.3f} MHz con {r['estacion']['radio']} y {r['estacion']['antena']}, en un pase de unos {float(ep):.0f}° de elevación. 📡", "",
         f"En este audio encontré: {', '.join(hallado)}. 🔊 Sube el volumen: el video muestra cada hallazgo con su espectrograma" + (", y el morse con el tono bajado a frecuencia fija para oír los puntos y rayas." if (cd or an) else ".")]
    if lect: L += ["", "🔢 Lectura automática, tentativa: " + " / ".join(lect)]
    if km and km["campos"]:
        L += ["", "🔢 Lo que dice la baliza (lectura con ayuda del formato):"]
        L += [f"• {t}: {km['campos'][c]}{u}" + ("" if km["detalle"][c]["literales"] else " (dudoso)")
              for c, t, u in (("uptime_min", "Tiempo encendido", " min"), ("reinicios", "Reinicios del radio", ""), ("temp_mcu_c", "Temperatura del microcontrolador", " °C"), ("temp_pa_c", "Temperatura del amplificador", " °C")) if c in km["campos"]]
    if sin_dig: L += ["", "❌ No encontré tramas digitales fiables en este audio."]
    L += ["", "📊 La imagen informativa trae la foto del satélite, su órbita, lo que transmite y la geometría de este pase.", "",
          "📻 Análisis con software propio en Python. Audio: solo recorte, filtro, cambio de frecuencia del tono y nivel; nada sintetizado.", "", f"73 de {ind} · {grid}", "",
          C.hashtags(r['nombre'])]
    (P / "03_instagram" / "texto_publicacion_instagram.txt").write_text("\n".join(L) + "\n\nANTES DE PUBLICAR: las lecturas de morse son automáticas y tentativas; verifícalas de oído.\n", encoding="utf-8")
    _sha(P)
    return str(P.relative_to(C.DATOS)).replace("\\", "/")
