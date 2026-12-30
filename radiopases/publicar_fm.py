# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Paquete de Instagram de un pase por un repetidor FM: video con las voces limpias, portada, carrusel y texto. No publica nada."""
import datetime as dt
import re
import wave

import numpy as np
from PIL import Image
from scipy.io import wavfile

from . import config as C, ficha, plantilla as T, sat
from .publish import _cargar, _sha

MIN_VOCES, MIN_SEGUNDOS = 2, 8          # menos que esto no da para una publicacion
MAX_VIDEO = 90.0
FS = 48000


def hay_voces(r):
    d = r.get("voz_fm") or {}
    a = (d.get("archivos") or {}).get("voz")
    return bool(a and d.get("n_voces", 0) >= MIN_VOCES and d.get("segundos_voz", 0) >= MIN_SEGUNDOS and (C.DATOS / a).is_file())


def paquete(r, log=print):
    """Crea el paquete y devuelve su carpeta relativa a datos/."""
    d = r.get("voz_fm") or {}
    if not (d.get("archivos") or {}).get("voz"):
        raise ValueError("Esta captura no tiene voces de un repetidor FM.")
    perfil = C.cargar_perfil()
    nombre = r["nombre"]
    corto = nombre.split("(")[0].strip()
    el = "la ISS" if corto == "ISS" else corto
    mhz = r["freq_mhz"]
    fecha = T.fecha(r)
    local = dt.datetime.fromisoformat(r["inicio_local"])
    seguro = "".join(c for c in corto if c.isalnum() or c in "-_") or "satelite"
    P = C.PUBLICACIONES / f"{local:%Y-%m-%d}_{seguro}_repetidor_{local:%H%M}"
    ig, au = P / "03_instagram", P / "01_audio"
    car = ig / "carrusel"
    for x in (car, au):
        x.mkdir(parents=True, exist_ok=True)
    fs, y = wavfile.read(C.DATOS / d["archivos"]["voz"])
    y = y.astype(np.float64) / 32768
    if len(y) > MAX_VIDEO * fs:
        y = y[:int(MAX_VIDEO * fs)]
        y[-fs // 2:] *= np.linspace(1, 0, fs // 2)
    sonido = au / f"{seguro}_voces.wav"
    with wave.open(str(sonido), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(fs)
        w.writeframes((y * 32767).astype(np.int16).tobytes())
    dur = len(y) / fs
    n, seg = d["n_voces"], round(d["segundos_voz"])

    subida = re.search(r"subida\s*([\d.,]+)\s*MHz", d.get("detalle") or "", re.I)
    tono = re.search(r"\(?\b(\d{2,3}(?:[.,]\d)?)\s*Hz", d.get("detalle") or "")
    que = "Voces de radioaficionados a través del espacio"
    debil = all(t.get("calidad") == "débil" for t in d.get("transmisiones") or [] if t.get("es_voz"))   # pase apenas audible: no se adorna
    esp = T.espectrograma(y, fs, 0, 3200, 1024, 40)
    pantalla = T.pantalla(perfil, r, nombre, que, f"{T.mhz(mhz)} · {fecha} · repetidor FM",
                          f"{n} intervenciones · {seg} segundos de voz", "Sube el volumen: es lo que bajó del satélite", esp)
    video = ig / f"{seguro}_repetidor_video.mp4"
    T.video(video, lambda t: T.cursor(pantalla, t / dur), dur, sonido)
    T.cursor(pantalla, .4).save(ig / f"{seguro}_repetidor_portada.png")

    # ---------------- carrusel: presentacion, datos, tarjeta, conclusion
    def lam(titulo, sub, k):
        return T.lamina(perfil, nombre, titulo, sub, T.ORO, k, 4)

    def linea(dr, yy, txt, tam=34, color=T.TXT, negrita=False):
        T.texto_ajustado(dr, (540, yy), txt, tam, color, 960, negrita, "mm")

    def fila(dr, yy, a, b_):
        dr.rounded_rectangle((60, yy, 1020, yy + 118), 16, fill=T.CAJA)
        T.texto_ajustado(dr, (90, yy + 18), a, 34, T.ORO, 900, True)
        T.texto_ajustado(dr, (90, yy + 68), b_, 28, T.TXT, 900)

    try:
        foto = ficha.foto(sat.buscar_satelite(int(r["norad"]))[0])
    except Exception:
        foto = None
    b, dr = lam("HABLAMOS POR EL ESPACIO", "Lo que recibí el " + fecha, 1)
    if foto:
        T.pon(b, Image.open(foto).convert("RGB"), (60, 250, 1020, 890), "encajar")
        linea(dr, 915, "Foto: SatNOGS DB · CC BY-SA 4.0", 20, T.GRIS)
    else:
        T.pon(b, esp, (60, 250, 1020, 890))
    linea(dr, 990, f"El repetidor de {el}", 40, T.TXT, True)
    linea(dr, 1050, "radioaficionados hablando a través de un satélite", 32)
    linea(dr, 1150, "Desliza  →", 32, T.CURSOR, True)
    b.save(car / "1_presentacion.png")

    b, dr = lam("CÓMO FUNCIONA", "Un repetidor en órbita", 2)
    filas = [("1 · Alguien habla desde tierra", f"Transmite en {subida.group(1).replace('.', ',')} MHz" + (f" con tono de {tono.group(1)} Hz" if tono else "")
              if subida else "Transmite en la frecuencia de subida del satélite"),
             ("2 · El satélite lo repite", f"Lo devuelve en {T.mhz(mhz)}"),
             ("3 · Lo oye media región", "Cualquiera bajo el satélite con una radio y una antena"),
             ("4 · Todo en pocos minutos", "Cuando el satélite se va, se acaba la conversación")]
    for i, (a, c) in enumerate(filas):
        fila(dr, 260 + i * 140, a, c)
    T.pon(b, esp, (60, 850, 1020, 1190))
    linea(dr, 1230, "Las voces de mi grabación", 26, T.GRIS)
    b.save(car / "2_como_funciona.png")

    T.cursor(pantalla, .4).save(car / "3_tarjeta.png")

    b, dr = lam("EN RESUMEN", "Voces al límite" if debil else "Un excelente pase", 4)
    datos = [(f"{n} intervenciones de voz", f"{seg} segundos, ya sin el ruido entre una y otra"),
             ("Receptor", T.radio(r)), ("Antena", T.antena(r)), ("Programa", "RadioPases, software libre en Python")]
    for i, (a, c) in enumerate([x for x in datos if x[1]]):
        fila(dr, 270 + i * 140, a, c)
    linea(dr, 1040, "Gracias a los colegas del pase", 40, T.TXT, True)
    linea(dr, 1150, "¿Nos escuchamos en el próximo?", 36, T.CURSOR, True)
    b.save(car / "4_conclusion.png")

    con = T.equipo(r)
    cuerpo = [(f"Pasó {el} y por su repetidor FM llegaron voces muy débiles." if debil else f"Pasó {el} y su repetidor FM estaba lleno de colegas.") + f" El {local:%d/%m/%Y} grabé el pase" + (f" con {con}" if con else "") + " 📡",
              f"Quité el ruido y dejé solo las voces: {n} intervenciones, {seg} segundos.",
              "Recibido, no transmitido: es lo que mi estación escuchó.",
              "¿Te reconoces? Déjame tu indicativo en los comentarios. 🙌"]
    aviso = ("\n\nANTES DE PUBLICAR: escucha el video completo. Son voces e indicativos de otras personas; recorta lo que no deba salir "
             "(nombres, direcciones) y, si puedes, avísales.\n")
    (ig / "texto_publicacion_instagram.txt").write_text(
        T.texto(perfil, f"🛰️🎙️ Voces desde el espacio: repetidor FM de {el}", cuerpo, mhz, nombre) + aviso, encoding="utf-8")
    _sha(P)
    log(f"Paquete de Instagram del repetidor FM: {P.name}")
    return str(P.relative_to(C.DATOS)).replace("\\", "/")


def publicar_fm(cid):
    return paquete(_cargar(cid))
