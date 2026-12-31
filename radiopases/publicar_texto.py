# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Paquete de Instagram para un mensaje de texto recibido de cualquier satélite. No publica nada."""
import datetime as dt
import re
import textwrap
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.signal import firwin, fftconvolve

from . import config as C, ficha, mensajes, plantilla as T, sat, telemetria_completa as TC
from .publish import _cargar, _sha
from .audio import leer_iq

FS = 48000
INTRO, ESCRIBE, QUIETO, LAMINA = 4.0, 12.0, 6.0, 4.0        # segundos de cada parte del video


def hay_mensaje(r):
    """Solo los del propio satélite se preparan solos; los de otras estaciones quedan a tu decisión."""
    return any(not m["terceros"] for m in r.get("mensajes") or [])


def _mono(tam):
    """Letra de ancho fijo, para que los dibujos hechos con texto no se deformen."""
    rutas = ["C:/Windows/Fonts/consolab.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"]
    try:
        import matplotlib
        rutas.insert(0, str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSansMono-Bold.ttf"))
    except ImportError:
        pass
    ruta = next((x for x in rutas if Path(x).is_file()), None)
    return ImageFont.truetype(ruta, tam) if ruta else T.fnt(tam, True)


def _renglones(texto):
    out = []
    for x in texto.split("\n"):
        out += textwrap.wrap(x, 36, replace_whitespace=False, drop_whitespace=True) if len(x) > 44 else [x]
    return out[:18]


def _escribir(dr, texto, y0, alto, visibles=None):
    """Dibuja el mensaje centrado como bloque; visibles = cuántos caracteres ya se han escrito."""
    lineas = _renglones(texto)
    ancho = max(1, max(len(x) for x in lineas))
    tam = int(min(64, 940 / (ancho * 0.61), alto / (len(lineas) * 1.3)))
    f = _mono(tam)
    x = (1080 - dr.textlength("M" * ancho, font=f)) / 2
    y = y0 + (alto - len(lineas) * tam * 1.3) / 2
    quedan = 10 ** 6 if visibles is None else visibles
    for linea in lineas:
        dr.text((x, y), linea[:max(0, quedan)], font=f, fill=T.CURSOR)
        quedan -= len(linea)
        y += tam * 1.3


def _rafaga(r, segundo):
    """El sonido real del paquete del mensaje (FM de la I/Q o el audio), o None."""
    if segundo is None:
        return None
    for clave in ("iq", "audio"):
        ruta = C.DATOS / (r.get(clave) or "")
        if not r.get(clave) or not ruta.is_file():
            continue
        if clave == "iq":
            iq = leer_iq(ruta)
            if not iq or iq[0] != FS:
                continue
            z = np.asarray(iq[1][max(0, int((segundo - .15) * FS)):int((segundo + .9) * FS)], np.complex64)
            if len(z) < FS // 4:
                continue
            z = fftconvolve(z, firwin(161, 7500, fs=FS), "same")
            x = np.angle(z[1:] * np.conj(z[:-1]))
        else:
            with wave.open(str(ruta)) as w:
                if w.getframerate() != FS or w.getsampwidth() != 2:
                    continue
                w.setpos(min(w.getnframes(), max(0, int((segundo - .15) * FS))))
                x = np.frombuffer(w.readframes(int(1.05 * FS)), np.int16)[::w.getnchannels()].astype("f8")
        return 0.25 * x / (np.percentile(np.abs(x), 99) + 1e-9)
    return None


def _baliza(r):
    """La baliza Morse real del pase a tono fijo (la mas larga), o None."""
    rutas = [C.DATOS / v for t in r.get("cw_deriva") or [] for v in (t.get("archivos") or {}).values() if str(v).endswith(".wav")]
    rutas = [x for x in rutas if x.is_file()]
    if not rutas:
        return None
    with wave.open(str(max(rutas, key=lambda x: x.stat().st_size))) as w:
        if w.getframerate() != FS or w.getsampwidth() != 2:
            return None
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16)[::w.getnchannels()].astype("f8")
    return 0.3 * x / (np.percentile(np.abs(x), 99) + 1e-9)


def _dibujo_rafaga(r, segundo):
    """Espectrograma de la señal de radio (I/Q) alrededor del mensaje: la ráfaga se ve brillante. None si no hay I/Q."""
    ruta = C.DATOS / (r.get("iq") or "")
    if segundo is None or not r.get("iq") or not ruta.is_file():
        return None
    iq = leer_iq(ruta)
    if not iq or iq[0] != FS:
        return None
    z = np.asarray(iq[1][max(0, int((segundo - .5) * FS)):int((segundo + 1.3) * FS)], np.complex64)
    if len(z) < FS // 2:
        return None
    x = np.real(z * np.exp(2j * np.pi * 8000 * np.arange(len(z)) / FS))       # la portadora, al centro del dibujo
    return T.espectrograma(x / (np.max(np.abs(x)) + 1e-9), FS, 1000, 15000, 512).resize((960, 560))


@T.con_pase
def paquete(r, nota="", log=print):
    """Crea el paquete y devuelve su carpeta relativa a datos/. nota = frase extra que escribes tú (opcional)."""
    lista = [m for m in r.get("mensajes") or mensajes.buscar(r) if not m["terceros"]] or r.get("mensajes") or []
    if not lista:
        raise ValueError("Este pase no tiene ningún mensaje de texto.")
    m = max(lista, key=lambda x: len(x["texto"]))
    perfil = C.cargar_perfil()
    nombre = (r.get(m.get("origen")) or {}).get("nombre") or r["nombre"]      # el nombre conocido del satélite
    f_mhz, fecha = r["freq_mhz"], T.fecha(r)
    local = dt.datetime.fromisoformat(r["inicio_local"])
    corto = re.sub(r"[^A-Za-z0-9-]+", "_", nombre).strip("_")
    P = C.PUBLICACIONES / f"{local:%Y-%m-%d}_{corto}_mensaje_{local:%H%M}"
    ig, au = P / "03_instagram", P / "01_audio"
    car = ig / "carrusel"
    for x in (car, au):
        x.mkdir(parents=True, exist_ok=True)
    for viejo in car.glob("*.png"):
        viejo.unlink()
    foto = None
    try:
        foto = ficha.foto(sat.buscar_satelite(r["norad"])[0])
    except Exception as e:
        log(f"Sin foto del satélite: {e}")
    bloques = TC.bloques(r)
    n_tele = TC.n_laminas(bloques) if bloques else 0
    total = 3 + n_tele
    trad = m.get("traduccion") or ""
    equipo = T.equipo(r)

    def centro(dr, y, txt, tam=32, color=T.TXT, negrita=False):
        T.texto_ajustado(dr, (540, y), txt, tam, color, 960, negrita, "mm")

    x = _rafaga(r, m.get("segundo"))

    dibujo = _dibujo_rafaga(r, m.get("segundo"))

    def presentacion(k, n):
        b, dr = T.lamina(perfil, nombre, "UN MENSAJE DESDE EL ESPACIO", f"Lo recibí el {fecha}", T.ORO, k, n)
        if foto:
            im = Image.open(foto).convert("RGB")
            e = min(940 / im.width, 620 / im.height)
            im = ficha.acreditar(im.resize((int(im.width * e), int(im.height * e)), Image.LANCZOS))
            b.paste(im, ((1080 - im.width) // 2, 250 + (620 - im.height) // 2))
        elif dibujo is not None:                              # sin foto: la ráfaga real que traía el mensaje
            b.paste(dibujo, (60, 260))
            centro(dr, 860, "La ráfaga que traía el mensaje, tal como llegó", 26, T.GRIS)
        centro(dr, 950, "Un satélite me mandó un mensaje", 40, T.TXT, True)
        if nota:
            centro(dr, 1020, nota, 30, T.ORO)
        centro(dr, 1085, f"{T.mhz(f_mhz)}" + (f" · {equipo}" if equipo else ""), 26, T.GRIS)
        if k:
            centro(dr, 1180, "Desliza  →", 32, T.CURSOR, True)
        return b

    def mensaje(k, n, visibles=None, final=True):
        b, dr = T.lamina(perfil, nombre, "EL MENSAJE", "Paquete comprobado con corrección de errores", T.ORO, k, n)
        dr.rounded_rectangle((40, 260, 1040, 900), 18, fill=T.CAJA)
        _escribir(dr, m["texto"], 280, 600, visibles)
        if final and trad:
            centro(dr, 980, f"«{trad}»", 44, T.TXT)
        if final:
            centro(dr, 1100, "Tal como llegó: no le añadí ni le quité letras", 26, T.GRIS)
        return b

    def resumen(k, n):
        b, dr = T.lamina(perfil, nombre, "EN RESUMEN", "Del espacio a mi computador", T.ORO, k, n)
        filas = [("Satélite", nombre), ("Frecuencia", T.mhz(f_mhz)), ("Equipo", equipo or "—"), ("Programa", "RadioPases")]
        for i, (a, v) in enumerate(filas):
            y = 260 + i * 140
            dr.rounded_rectangle((60, y, 1020, y + 118), 16, fill=T.CAJA)
            T.texto_ajustado(dr, (90, y + 16), a, 30, T.GRIS, 900)
            T.texto_ajustado(dr, (90, y + 62), v, 40, T.ORO, 900, True)
        centro(dr, 1000, "¿Tú también lo recibiste?", 38, T.CURSOR, True)
        centro(dr, 1065, "Cuéntame en los comentarios", 32)
        return b

    tele = TC.laminas(perfil, nombre, bloques, 3, total) if n_tele else []
    laminas = [presentacion(1, total), mensaje(2, total)] + tele + [resumen(total, total)]
    for i, b in enumerate(laminas, 1):
        b.save(car / f"{i:02d}_lamina.png")
    laminas[1].save(ig / f"{corto}_mensaje_portada.png")

    dur = INTRO + ESCRIBE + QUIETO + LAMINA * (len(tele) + 1)
    y = np.zeros(int(FS * dur))
    baliza = _baliza(r)                                      # la baliza real del pase suena donde no va la rafaga
    if baliza is not None:
        y[:] = np.resize(baliza, len(y))
        if x is not None:
            y[int(INTRO * FS):int((INTRO + ESCRIBE) * FS)] = 0
    if x is not None:                                        # la ráfaga repetida; sin baliza, durante todo el video
        desde, hasta = (INTRO, INTRO + ESCRIBE) if baliza is not None else (0.3, dur)
        for t in np.arange(desde, hasta - len(x) / FS, len(x) / FS + 0.6):
            i = int(t * FS)
            y[i:i + len(x)] = x
    sonido = au / f"{corto}_mensaje.wav"
    with wave.open(str(sonido), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(FS)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
    portada = presentacion(None, None)
    letras = sum(len(x_) for x_ in _renglones(m["texto"]))
    finales = [mensaje(None, None)] + tele + [resumen(None, None)]

    def cuadro(t):
        if t < INTRO:
            return portada
        t -= INTRO
        if t < ESCRIBE:
            return mensaje(None, None, int(letras * min(1.0, t / (ESCRIBE - 2))), final=False)
        t -= ESCRIBE
        return finales[0] if t < QUIETO else finales[min(len(finales) - 1, 1 + int((t - QUIETO) / LAMINA))]

    T.video(ig / f"{corto}_mensaje_video.mp4", cuadro, dur, sonido)
    cuerpo = [f"El {local:%d/%m/%Y} recibí este mensaje de {nombre} 📡" + (f" {nota}" if nota else ""),
              "💬 " + " ".join(re.findall(r"[^\s\\/|_~*^-]+", m["texto"])),
              f"🎂 En español: «{trad}»" if trad else "",
              "Llegó dibujado con letras; míralo completo en la segunda imagen." if "\n" in m["texto"] else "",
              f"Equipo: {equipo} y RadioPases." if equipo else "Analizado con RadioPases.",
              ((f"En el video suena la ráfaga real que traía el mensaje, repetida {'mientras aparece el texto' if baliza is not None else 'de principio a fin'}. ") if x is not None else "")
              + ("También suena la baliza Morse real que emitió en el mismo pase. " if baliza is not None else "")
              + "¿Tú también lo recibiste? 👇"]
    (ig / "texto_publicacion_instagram.txt").write_text(T.texto(perfil, "🛰️ Un mensaje desde el espacio", cuerpo, f_mhz, nombre), encoding="utf-8")
    _sha(P)
    log(f"Paquete de Instagram del mensaje: {P.name}")
    return str(P.relative_to(C.DATOS)).replace("\\", "/")


@T.con_pase
def publicar_texto(cid):
    return paquete(_cargar(cid))
