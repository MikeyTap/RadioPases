# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Paquete de Instagram de una imagen LRPT de Meteor-M: video que recorre la imagen, portada, carrusel y texto. No publica nada."""
import datetime as dt
import wave

import numpy as np
from PIL import Image
from scipy.signal import resample_poly

from . import config as C, lrpt, plantilla as T
from .publish import _cargar, _sha

MIN_FILAS = 80                  # con menos lineas seguidas no se ve nada que publicar
FS = 48000
DUR = 20.0


def _bloque(im):
    """El tramo continuo mas alto de la imagen (se toleran huecos de hasta 16 lineas)."""
    a = np.asarray(im.convert("L"))
    filas = np.nonzero((a > 0).mean(axis=1) > 0.3)[0]
    if not len(filas):
        return None
    grupos = np.split(filas, np.nonzero(np.diff(filas) > 16)[0] + 1)
    g = max(grupos, key=len)
    return im.crop((0, int(g[0]), im.width, int(g[-1]) + 1))


def _imagen(r):
    rutas = [C.DATOS / p for p in (r.get("meteor") or {}).get("imagenes") or []]
    rutas = [p for p in rutas if p.is_file()]
    if not rutas:
        return None
    return _bloque(Image.open(rutas[0]).convert("RGB"))             # la primera es el color compuesto si existe


def hay_imagen(r):
    b = _imagen(r)
    return b is not None and b.height >= MIN_FILAS


def _sonido(r, destino):
    """Un trozo real de la grabacion I/Q, llevado a audio: suena a soplido, que es como suena LRPT."""
    ruta = C.DATOS / r.get("audio", "")
    y = None
    if ruta.is_file() and lrpt.es_iq(ruta):
        w = lrpt._Wav(ruta)
        paso = int(w.fs * DUR)
        trozos = range(0, max(1, w.n - paso), paso)
        i = max(trozos, key=lambda k: float(np.mean(np.abs(w.leer(k, k + w.fs)))))
        z = w.leer(i, i + paso)
        x = np.real(z * np.exp(2j * np.pi * 9000 * np.arange(len(z)) / w.fs))
        y = resample_poly(x, FS // 100, w.fs // 100)
        y = 0.25 * y / (np.percentile(np.abs(y), 99.5) + 1e-9)
    if y is None:
        y = np.zeros(int(FS * DUR))
    with wave.open(str(destino), "wb") as s:
        s.setnchannels(1)
        s.setsampwidth(2)
        s.setframerate(FS)
        s.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def paquete(r, log=print):
    """Crea el paquete y devuelve su carpeta relativa a datos/."""
    img = _imagen(r)
    if img is None or img.height < MIN_FILAS:
        raise ValueError("La imagen de Meteor es demasiado pequeña para publicarla.")
    m = r["meteor"]
    perfil = C.cargar_perfil()
    nombre = r["nombre"]
    mhz = r["freq_mhz"]
    fecha = T.fecha(r)
    local = dt.datetime.fromisoformat(r["inicio_local"])
    seguro = "".join(c for c in nombre if c.isalnum() or c in "-_") or "METEOR"
    P = C.PUBLICACIONES / f"{local:%Y-%m-%d}_{seguro}_{local:%H%M}"
    ig, au = P / "03_instagram", P / "01_audio"
    car = ig / "carrusel"
    for x in (car, au, P / "02_imagen"):
        x.mkdir(parents=True, exist_ok=True)
    img.save(P / "02_imagen" / f"{seguro}_imagen.png")
    que = "Foto de la Tierra recibida desde el espacio"
    tecnica = f"{T.mhz(mhz)} · {fecha} · imagen LRPT"
    nota = "Imagen real: lo que no llegó queda en negro. Color compuesto."

    # ---------------- video: la camara recorre la imagen de lado a lado
    x0, y0, x1, y1 = caja = T.CAJA_VISUAL
    alto = y1 - y0
    grande = img.resize((max(x1 - x0, img.width * alto // img.height), alto), Image.LANCZOS)
    base = T.pantalla(perfil, r, nombre, que, tecnica, "Recorrido de la imagen de oeste a este", nota)
    completa = T.pantalla(perfil, r, nombre, que, tecnica, "La imagen que armó mi estación", nota, img, "encajar")

    def cuadro(t):
        if t >= DUR - 4:
            return completa
        x = int((grande.width - (x1 - x0)) * t / (DUR - 4))
        b = base.copy()
        T.pon(b, grande.crop((x, 0, x + x1 - x0, alto)), caja)
        return b

    sonido = au / f"{seguro}_senal.wav"
    _sonido(r, sonido)
    T.video(ig / f"{seguro}_video.mp4", cuadro, DUR, sonido)
    completa.save(ig / f"{seguro}_portada.png")

    # ---------------- carrusel: presentacion, datos, tarjeta, conclusion
    def lam(titulo, sub, k):
        return T.lamina(perfil, nombre, titulo, sub, T.ORO, k, 4)

    def linea(dr, yy, txt, tam=34, color=T.TXT, negrita=False):
        T.texto_ajustado(dr, (540, yy), txt, tam, color, 960, negrita, "mm")

    def fila(dr, yy, a, b_):
        dr.rounded_rectangle((60, yy, 1020, yy + 118), 16, fill=T.CAJA)
        T.texto_ajustado(dr, (90, yy + 18), a, 34, T.ORO, 900, True)
        T.texto_ajustado(dr, (90, yy + 68), b_, 28, T.TXT, 900)

    def recorte(k):                                             # k de 0 a 1: ventana cuadrada de la imagen
        lado = min(img.width, img.height)
        x = int((img.width - lado) * k)
        return img.crop((x, 0, x + lado, img.height))

    b, dr = lam("LA TIERRA DESDE ARRIBA", "Lo que recibí el " + fecha, 1)
    T.pon(b, recorte(0.0), (60, 250, 1020, 1100), "encajar")
    linea(dr, 1150, "Imagen enviada por un satélite meteorológico", 32)
    linea(dr, 1220, "Desliza  →", 32, T.CURSOR, True)
    b.save(car / "1_presentacion.png")

    b, dr = lam("LOS DATOS", "Verificados con Reed-Solomon", 2)
    canales = len(m.get("cobertura") or {})
    filas = [(f"{m.get('tramas', 0)} tramas correctas", "Solo se usa lo que pasa la corrección de errores"),
             (f"{img.height} líneas seguidas de imagen", f"{canales} canales del sensor"),
             (m.get("modulacion") or "OQPSK", f"Señal digital en {T.mhz(mhz)}")]
    for i, (a, c) in enumerate(filas):
        fila(dr, 250 + i * 140, a, c)
    T.pon(b, img, (60, 690, 1020, 1200), "encajar")
    b.save(car / "2_datos.png")

    completa.save(car / "3_tarjeta.png")

    b, dr = lam("EN RESUMEN", "Del espacio a mi computador", 4)
    T.pon(b, recorte(1.0), (60, 250, 1020, 850), "encajar")
    linea(dr, 930, "Recibido y decodificado en casa", 40, T.TXT, True)
    linea(dr, 1000, f"Receptor: {T.radio(r)} · RadioPases, software libre" if T.radio(r) else "RadioPases, software libre", 30)
    linea(dr, 1150, "¿Qué ves en la imagen?", 36, T.CURSOR, True)
    b.save(car / "4_conclusion.png")

    cuerpo = [f"El {local:%d/%m/%Y} pasó el satélite meteorológico {nombre} y mi estación recibió esta imagen 🌍☁️",
              "No es de internet: la señal bajó del satélite y la decodifiqué en mi computador.",
              "Color compuesto de los canales del sensor; lo que no llegó queda en negro, sin rellenar.",
              "¿Qué ves en la imagen? 👇"]
    (ig / "texto_publicacion_instagram.txt").write_text(
        T.texto(perfil, f"🛰️🌎 Una foto de la Tierra recibida desde el satélite {nombre}", cuerpo, mhz, nombre), encoding="utf-8")
    _sha(P)
    log(f"Paquete de Instagram de Meteor: {P.name}")
    return str(P.relative_to(C.DATOS)).replace("\\", "/")


def publicar_meteor(cid):
    return paquete(_cargar(cid))
