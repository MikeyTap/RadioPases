# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Diseño unico de las publicaciones de Instagram (1080x1350).

Sigue el formato del reel que mejor funciono (baliza CW de KOSTKA): una sola pantalla con el nombre grande, una frase
que dice que es, una linea tecnica, la señal a la vista con un cursor que avanza mientras suena la grabacion real, una
nota honesta de lo que se le hizo al audio o a la imagen, y la firma.

Privacidad: la firma es «indicativo · ciudad · locator de 4 caracteres». No se escriben horas del pase, elevacion,
distancia ni Doppler."""
import contextvars
import functools
import datetime as dt, re
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.signal import spectrogram
from matplotlib import cm
from . import config as C

W, H, FPS = 1080, 1350, 25
BG = (14, 12, 18); ORO = (255, 214, 120); TXT = (235, 235, 235); GRIS = (180, 180, 190); CURSOR = (120, 255, 160); CAJA = (30, 27, 38)
CAJA_VISUAL = (60, 340, 1020, 1000)


def fnt(s, b=False):
    for n in (("arialbd.ttf" if b else "arial.ttf"), "C:/Windows/Fonts/arialbd.ttf" if b else "C:/Windows/Fonts/arial.ttf", "DejaVuSans.ttf"):
        try: return ImageFont.truetype(n, s)
        except Exception: pass
    return ImageFont.load_default()


_PASE = contextvars.ContextVar("pase", default=None)      # la captura que se está publicando
_PUNTOS = ("N", "NE", "E", "SE", "S", "SO", "O", "NO")


def con_pase(funcion):
    """Decorador de las publicaciones: deja a mano la captura (dict o id) para que láminas y texto digan cómo fue el pase."""
    @functools.wraps(funcion)
    def envuelta(captura, *a, **k):
        marca = _PASE.set(captura if isinstance(captura, dict) else C.leer_captura(captura))
        try:
            return funcion(captura, *a, **k)
        finally:
            _PASE.reset(marca)
    return envuelta


def geometria(r=None):
    """Altura máxima, distancia mínima y rumbo del satélite durante la grabación, o None si no hay órbita.
    Va redondeado a propósito (grados, 50 km, ocho rumbos) para que no sirva para ubicar la estación."""
    orbita = ((r or _PASE.get()) or {}).get("orbita") or []
    if not orbita:
        return None
    alto = max(orbita, key=lambda p: p["elev"])
    rumbos = []
    for p in (orbita[0], alto, orbita[-1]):
        punto = _PUNTOS[int((p["az"] + 22.5) // 45) % 8]
        if not rumbos or rumbos[-1] != punto:
            rumbos.append(punto)
    elev = max(0, round(alto["elev"]))
    return {"elev": elev, "dist_km": 50 * round(min(p["dist_km"] for p in orbita) / 50), "rumbo": " → ".join(rumbos),
            "dificultad": "difícil" if elev < 15 else "intermedia" if elev < 35 else "favorable"}


def linea_pase(r=None):
    """La línea corta para láminas y tarjetas."""
    g = geometria(r)
    return f"Captura {g['dificultad']} · hasta {g['elev']}° de altura · a {g['dist_km']} km · {g['rumbo']}" if g else ""


def texto_pase(r=None):
    """La frase para el texto de Instagram."""
    g = geometria(r)
    if not g:
        return ""
    por = {"difícil": "bajo sobre el horizonte y lejos", "intermedia": "a media altura", "favorable": "alto y cerca"}[g["dificultad"]]
    return (f"📐 Captura {g['dificultad']} ({por}): el satélite llegó a {g['elev']}° sobre el horizonte, "
            f"a unos {g['dist_km']} km en su punto más cercano, rumbo {g['rumbo']}.")


def texto_ajustado(d, xy, texto, tam, color, ancho=W - 120, negrita=False, anchor="la"):
    """Escribe en una linea, reduciendo la letra hasta que quepa."""
    while tam > 16 and d.textlength(texto, font=fnt(tam, negrita)) > ancho:
        tam -= 1
    d.text(xy, texto, font=fnt(tam, negrita), fill=color, anchor=anchor)


def lugar(perfil):
    """«Ciudad · AA00»: nunca la region, el pais ni mas de 4 caracteres de locator."""
    return " · ".join(x for x in ((perfil.get("ciudad") or "").split(",")[0].strip(), C.grid_publico(perfil)) if x)


def firma(perfil):
    return " · ".join(x for x in (perfil.get("indicativo", ""), lugar(perfil)) if x)


def radio(r):
    return re.sub(r"\s*\([^)]*\)\s*$", "", ((r.get("estacion") or {}).get("radio") or "").strip())      # sin el modo entre parentesis


def antena(r):
    """La antena solo sale si esta descrita: «V» es el valor por defecto de la app del celular y suele estar sin actualizar."""
    a = ((r.get("estacion") or {}).get("antena") or "").strip()
    return a if len(a) > 3 else ""


def equipo(r):
    return " · ".join(x for x in (radio(r), antena(r)) if x)


def con_que(r):
    return "un receptor SDR" if "SDR" in radio(r).upper() else "radio de mano"


def fecha(r, seg=0.0):
    return (dt.datetime.fromisoformat(r["inicio_local"]).replace(tzinfo=None) + dt.timedelta(seconds=seg)).strftime("%d-%m-%Y")


def mhz(f):
    return f"{f:.3f} MHz".replace(".", ",")


def pantalla(perfil, r, nombre, que, tecnica, explica="", nota="", visual=None, ajuste="estirar", caja=CAJA_VISUAL):
    """La pantalla estandar. Devuelve la imagen; el recuadro de la señal queda en 'caja'."""
    b = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(b)
    texto_ajustado(d, (60, 62), nombre.upper(), 76, ORO)
    texto_ajustado(d, (60, 170), que, 38, TXT)
    texto_ajustado(d, (60, 228), tecnica, 30, GRIS)
    if explica:
        texto_ajustado(d, (60, 280), explica, 25, GRIS)
    if visual is not None:
        pon(b, visual, caja, ajuste)
    if nota:
        texto_ajustado(d, (60, 1030), nota, 28, (210, 210, 215))
    texto_ajustado(d, (60, 1085), firma(perfil), 42, ORO)
    texto_ajustado(d, (60, 1148), equipo(r), 28, GRIS)
    texto_ajustado(d, (60, 1196), linea_pase(r), 27, TXT)
    return b


def pon(b, visual, caja=CAJA_VISUAL, ajuste="estirar"):
    """Coloca la imagen en el recuadro con borde dorado. 'estirar' para espectrogramas; 'encajar' para fotos."""
    x0, y0, x1, y1 = caja; d = ImageDraw.Draw(b)
    d.rectangle(caja, fill=(0, 0, 0))
    if ajuste == "encajar":
        k = min((x1 - x0) / visual.width, (y1 - y0) / visual.height); v = visual.resize((max(1, int(visual.width * k)), max(1, int(visual.height * k))), Image.LANCZOS)
    else:
        v = visual.resize((x1 - x0, y1 - y0), Image.BILINEAR)
    b.paste(v, (x0 + (x1 - x0 - v.width) // 2, y0 + (y1 - y0 - v.height) // 2))
    d.rectangle(caja, outline=ORO, width=2)


def espectrograma(x, fs, fmin=0.0, fmax=2000.0, nperseg=2048, piso=30):
    f, _, S = spectrogram(np.asarray(x, np.float64), fs, nperseg=nperseg, noverlap=nperseg * 3 // 4)
    D = 10 * np.log10(S[(f >= fmin) & (f <= fmax)] + 1e-12)
    D = np.clip((D - np.percentile(D, piso)) / (np.percentile(D, 99.8) - np.percentile(D, piso) + 1e-9), 0, 1)[::-1]
    return Image.fromarray((cm.magma(D)[:, :, :3] * 255).astype(np.uint8))


def ejes(b, fmin, fmax, caja=CAJA_VISUAL):
    x0, y0, x1, y1 = caja; d = ImageDraw.Draw(b); paso = 500 if fmax - fmin <= 3500 else 2000
    for hz in range(int(fmin // paso + 1) * paso, int(fmax), paso):
        y = y1 - int((hz - fmin) / (fmax - fmin) * (y1 - y0)); d.text((x0 + 8, y - 30), f"{hz} Hz", font=fnt(24), fill=(255, 255, 255))


def revelado(im, parte):
    """La imagen en penumbra con la parte de arriba ya a todo brillo: se ve algo desde el primer segundo."""
    b = im.point(lambda v: v * 3 // 10); h = int(im.height * min(max(parte, 0.0), 1.0))
    if h > 0:
        b.paste(im.crop((0, 0, im.width, h)), (0, 0))
    return b


def pantalla_cw(perfil, r, nombre, clip, fs, tono=None, nota="Señal real: solo filtrada y nivelada.", que=""):
    """La pantalla estandar de una baliza CW: espectrograma del audio que suena."""
    if tono is None:                                            # el tono mas fuerte entre 200 y 2500 Hz
        f, _, S = spectrogram(np.asarray(clip, np.float64), fs, nperseg=4096); m = (f > 200) & (f < 2500)
        tono = float(f[m][np.argmax(S[m].mean(axis=1))])
    fmin, fmax = max(0.0, tono - 300), tono + 300
    b = pantalla(perfil, r, nombre, que or f"Baliza CW (morse) recibida con {con_que(r)}", f"{mhz(r['freq_mhz'])} · {fecha(r)} · CW",
                 "Cada trazo es un punto o una raya del morse", nota, espectrograma(clip, fs, fmin, fmax, 1024, 80))
    ejes(b, fmin, fmax)
    return b


def cursor(b, parte, caja=CAJA_VISUAL):
    """Copia de la pantalla con el cursor en 'parte' (0 a 1) del recuadro."""
    c = b.copy(); x0, y0, x1, y1 = caja; x = x0 + int(min(max(parte, 0.0), 1.0) * (x1 - x0))
    ImageDraw.Draw(c).line((x, y0, x, y1), fill=CURSOR, width=3)
    return c


def video(salida, cuadro, dur, audio, fps=FPS):
    """cuadro(t) -> imagen 1080x1350. Sin metadatos (ni autor ni zona horaria)."""
    p = subprocess.Popen([C.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-i", str(audio),
                          "-t", f"{dur:.2f}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-c:a", "aac", "-b:a", "192k",
                          "-map_metadata", "-1", "-movflags", "+faststart", str(salida)], stdin=subprocess.PIPE)
    try:
        for i in range(max(1, int(dur * fps))):
            p.stdin.write(cuadro(i / fps).tobytes())
    finally:
        p.stdin.close()
    if p.wait():
        raise ValueError("ffmpeg no pudo crear el video.")
    return Path(salida)


def lamina(perfil, nombre, titulo, sub="", color=ORO, k=None, n=None):
    """Base de una lamina de carrusel con la misma cabecera y firma que el video. El contenido va bajo la linea (y=215, o 190 sin subtitulo) y hasta 1275."""
    b = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(b)
    texto_ajustado(d, (60, 40), nombre.upper(), 40, ORO)
    texto_ajustado(d, (60, 98), titulo, 50, TXT if color == ORO else color, negrita=True)
    if sub:
        texto_ajustado(d, (60, 166), sub, 26, GRIS)
    y = 207 if sub else 180
    d.line((60, y, W - 60, y), fill=ORO, width=2)
    texto_ajustado(d, (60, 1308), firma(perfil), 26, ORO, ancho=800, anchor="lm")
    if k and n:
        d.text((W - 60, 1308), f"{k} / {n}", font=fnt(24), fill=GRIS, anchor="rm")
    texto_ajustado(d, (60, 1336), linea_pase(), 21, GRIS, anchor="lm")
    return b, d


def texto(perfil, gancho, parrafos, frecuencia, satelite, extra=""):
    """El texto de Instagram, siempre con el mismo orden: gancho, historia, frecuencia, firma y 5 hashtags."""
    L = [gancho, ""]
    for p in parrafos:
        if p:
            L += [p, ""]
    if texto_pase():
        L += [texto_pase(), ""]
    L += [f"📻 {mhz(frecuencia)} · {extra or 'análisis con software propio en Python'}", "", f"73 de {firma(perfil)}", "", C.hashtags(satelite)]
    return "\n".join(L) + "\n"


def fila(d, y, titulo, detalle):
    """Recuadro con un título dorado y una línea de detalle."""
    d.rounded_rectangle((60, y, 1020, y + 118), 16, fill=CAJA)
    texto_ajustado(d, (90, y + 18), titulo, 34, ORO, 900, True)
    texto_ajustado(d, (90, y + 68), detalle, 28, TXT, 900)


def foto(b, y, ruta, alto=330, ancho=900):
    """Pega una foto centrada y acreditada a la altura y; devuelve dónde sigue lo de abajo."""
    if ruta is None:
        return y
    from . import ficha
    im = Image.open(ruta).convert("RGB")
    im.thumbnail((ancho, alto))
    ficha.acreditar(im)
    b.paste(im, ((W - im.width) // 2, y))
    return y + im.height + 25
