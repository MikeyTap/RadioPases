# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Paquete de Instagram de la imagen de MARINA: video, portada, carrusel y texto. No publica nada."""
import datetime as dt
import wave

import numpy as np
from PIL import Image
from scipy.signal import firwin, fftconvolve

from . import config as C, kostka_pase as KP, plantilla as T
from .publish import _cargar, _sha

MIN_FILAS = 24                  # con menos no se ve nada que publicar
FS = 48000
DUR = 12.0


def _imagen(r):
    """La imagen con más filas leídas de esta captura, o None."""
    lista = [d for d in (r.get("marina") or {}).get("imagenes") or [] if d.get("archivo") and (C.DATOS / d["archivo"]).is_file()
             and (d.get("completa") or (d.get("filas") or 0) >= MIN_FILAS)]
    return max(lista, key=lambda d: (d["completa"], d.get("filas") or 0), default=None)


def hay_imagen(r):
    return _imagen(r) is not None


def _sonido(r, destino):
    """El sonido real de los paquetes de imagen recibidos en este pase."""
    y = np.zeros(int(FS * DUR))
    ruta = C.DATOS / r.get("audio", "")
    iq = None
    segundos = [p["segundo"] for p in r["marina"]["paquetes"] if p["texto"].startswith("IMG,")]
    if r.get("iq"):
        ruta = C.DATOS / r["iq"]
    if ruta.is_file():
        iq = KP.leer_iq(ruta)
    if iq and iq[0] == FS and segundos:
        z = np.asarray(iq[1], np.complex64)
        trozos = []
        for s in segundos:
            t = z[max(0, int((s - .1) * FS)):int((s + .35) * FS)]
            if len(t) > 200:
                t = fftconvolve(t, firwin(161, 7500, fs=FS), "same")
                trozos.append(np.angle(t[1:] * np.conj(t[:-1])))
        if trozos:
            x = np.concatenate(trozos)
            x = 0.25 * x / (np.percentile(np.abs(x), 99) + 1e-9)
            y = np.resize(x, len(y))
    with wave.open(str(destino), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(FS)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def paquete(r, log=print):
    """Crea el paquete y devuelve su carpeta relativa a datos/."""
    d = _imagen(r)
    if not d:
        raise ValueError("Todavía no hay suficiente imagen de MARINA para publicarla.")
    perfil = C.cargar_perfil()
    nombre = "MARINA"
    mhz = r["freq_mhz"]
    fecha = T.fecha(r)
    local = dt.datetime.fromisoformat(r["inicio_local"])
    P = C.PUBLICACIONES / f"{local:%Y-%m-%d}_MARINA_imagen_{local:%H%M}"
    ig, au = P / "03_instagram", P / "01_audio"
    car = ig / "carrusel"
    for x in (car, au):
        x.mkdir(parents=True, exist_ok=True)
    im = Image.open(C.DATOS / d["archivo"]).convert("RGB")
    k = max(1, min(960 // im.width, 660 // im.height))
    grande = im.resize((im.width * k, im.height * k), Image.NEAREST)
    n, total = len(d["tengo"]), d["total"]
    estado = "Imagen completa" if d["completa"] else (f"Se leen {d['filas']} de {d['alto']} filas" if d["filas"] else "Imagen parcial")
    que = "Una imagen enviada desde el espacio"
    tecnica = f"{T.mhz(mhz)} · {fecha} · {n} de {total} fragmentos"
    nota = f"{estado}." + ("" if d["completa"] else " El cuadriculado es lo que falta.")
    tarjeta = T.pantalla(perfil, r, nombre, que, tecnica, "Llega en trozos, dentro de paquetes de datos", nota, grande, "encajar")

    # ---------------- video: la imagen aparece de arriba abajo
    x0, y0, x1, y1 = T.CAJA_VISUAL
    base = T.pantalla(perfil, r, nombre, que, tecnica, "Llega en trozos, dentro de paquetes de datos", nota)
    ver = (d["filas"] or d["alto"]) * k

    def cuadro(t):
        if t >= DUR - 4:
            return tarjeta
        h = max(1, int(ver * t / (DUR - 4)))
        parcial = Image.new("RGB", grande.size, (0, 0, 0))
        parcial.paste(grande.crop((0, 0, grande.width, h)), (0, 0))
        b = base.copy()
        T.pon(b, parcial, T.CAJA_VISUAL, "encajar")
        return b

    sonido = au / "MARINA_paquetes.wav"
    _sonido(r, sonido)
    T.video(ig / "MARINA_imagen_video.mp4", cuadro, DUR, sonido)
    tarjeta.save(ig / "MARINA_imagen_portada.png")

    # ---------------- carrusel: presentacion, datos, tarjeta, conclusion
    def lam(titulo, sub, i):
        return T.lamina(perfil, nombre, titulo, sub, T.ORO, i, 4)

    def linea(dr, yy, txt, tam=34, color=T.TXT, negrita=False):
        T.texto_ajustado(dr, (540, yy), txt, tam, color, 960, negrita, "mm")

    def fila(dr, yy, a, b_):
        dr.rounded_rectangle((60, yy, 1020, yy + 118), 16, fill=T.CAJA)
        T.texto_ajustado(dr, (90, yy + 18), a, 34, T.ORO, 900, True)
        T.texto_ajustado(dr, (90, yy + 68), b_, 28, T.TXT, 900)

    b, dr = lam("ME LLEGÓ UNA IMAGEN", "Lo que recibí el " + fecha, 1)
    T.pon(b, grande, (60, 250, 1020, 1100), "encajar")
    linea(dr, 1150, "Enviada por el satélite MARINA", 32)
    linea(dr, 1220, "Desliza  →", 32, T.CURSOR, True)
    b.save(car / "1_presentacion.png")

    b, dr = lam("LOS DATOS", "Cada fragmento pasa la comprobación CRC", 2)
    filas = [(f"{n} de {total} fragmentos", "Sumando los que he recibido hasta ahora"),
             (estado, "La imagen va comprimida: se lee desde el principio hasta el primer hueco"),
             ("GFSK 9600 AX.25", f"Señal digital en {T.mhz(mhz)}")]
    for i, (a, c) in enumerate(filas):
        fila(dr, 270 + i * 140, a, c)
    T.pon(b, grande, (60, 710, 1020, 1240), "encajar")
    b.save(car / "2_datos.png")

    tarjeta.save(car / "3_tarjeta.png")

    b, dr = lam("EN RESUMEN", "Del espacio a mi computador", 4)
    T.pon(b, grande, (60, 250, 1020, 850), "encajar")
    linea(dr, 930, "Recibido y armado en casa", 40, T.TXT, True)
    linea(dr, 1000, f"Receptor: {T.radio(r)} · RadioPases, software libre" if T.radio(r) else "RadioPases, software libre", 30)
    linea(dr, 1150, "¿Recibiste otros fragmentos?" if not d["completa"] else "¿La recibiste tú también?", 36, T.CURSOR, True)
    b.save(car / "4_conclusion.png")

    cuerpo = [f"El {local:%d/%m/%Y} grabé un pase de MARINA, un satélite de la Universidad Técnica de Košice, y venía una imagen en trozos 🧩",
              f"Tengo {n} de {total} fragmentos. {estado}.",
              "No se rellena ni se inventa nada: lo que falta queda cuadriculado.",
              "Si tienes otros fragmentos, escríbeme. 👇" if not d["completa"] else "¿La recibiste tú también? 👇"]
    (ig / "texto_publicacion_instagram.txt").write_text(
        T.texto(perfil, "🛰️🖼️ Me llegó una imagen desde el espacio", cuerpo, mhz, nombre), encoding="utf-8")
    _sha(P)
    log(f"Paquete de Instagram de la imagen de MARINA: {P.name}")
    return str(P.relative_to(C.DATOS)).replace("\\", "/")


def publicar_marina(cid):
    return paquete(_cargar(cid))
