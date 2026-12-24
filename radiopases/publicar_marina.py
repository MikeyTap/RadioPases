# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Paquetes de Instagram de MARINA: el de su imagen y el de sus mensajes de texto. No publican nada.

Si la grabación trae la baliza en Morse, el video suena con sus pitidos (limpios) y lleva abajo la cascada de la señal."""
import datetime as dt
import wave

import numpy as np
from PIL import Image, ImageDraw
from scipy.signal import firwin, fftconvolve

from . import config as C, ficha, kostka_pase as KP, marina, marina_cw as CW, marina_imagen, plantilla as T, sat
from .publish import _cargar, _sha

MIN_FILAS = 24                  # con menos no se ve nada que publicar
FS = 48000
DUR = 12.0
DUR_MENSAJE = 22.0
# traducciones revisadas de los mensajes que ya se han recibido; uno nuevo sale solo en su idioma
TRADUCCIONES = {"If you can hear me, you are not alone. Happy holidays!": "Si puedes oírme, no estás solo. ¡Felices fiestas!"}


def _imagen(r):
    """La imagen con más filas leídas de esta captura, o None."""
    lista = [d for d in (r.get("marina") or {}).get("imagenes") or [] if d.get("archivo") and (C.DATOS / d["archivo"]).is_file()
             and (d.get("completa") or (d.get("filas") or 0) >= MIN_FILAS)]
    return max(lista, key=lambda d: (d["completa"], d.get("filas") or 0), default=None)


def hay_imagen(r):
    return _imagen(r) is not None


def _wav(destino, y):
    with wave.open(str(destino), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(FS)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def _sonido(r, destino, dur=DUR, solo_imagen=True):
    """El sonido real de los paquetes recibidos en este pase."""
    y = np.zeros(int(FS * dur))
    ruta = C.DATOS / r.get("audio", "")
    iq = None
    segundos = [p["segundo"] for p in r["marina"]["paquetes"] if not solo_imagen or p["texto"].startswith("IMG,")]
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
    _wav(destino, y)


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

    baliza = CW.baliza(C.DATOS / r["iq"], DUR) if r.get("iq") else None
    if baliza:
        sonido = au / "MARINA_baliza.wav"
        _wav(sonido, baliza[0])

        def cuadro(t):
            b, dr = T.lamina(perfil, nombre, que.upper(), tecnica)
            h = max(1, int(ver * min(1.0, t / (DUR - 4))))
            parcial = Image.new("RGB", grande.size, (0, 0, 0))
            parcial.paste(grande.crop((0, 0, grande.width, h if t < DUR - 4 else grande.height)), (0, 0))
            corte = grande.height if d["completa"] else min(grande.height, int(ver + grande.height * .12))
            T.pon(b, parcial.crop((0, 0, grande.width, corte)), (60, 240, 1020, 800), "encajar")
            T.texto_ajustado(dr, (540, 830), nota, 26, T.TXT, 960, False, "mm")
            CW.poner(b, baliza[1], 880, 360, t)
            return b
    else:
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


def _mensajes(r):
    return [p["texto"].strip() for p in (r.get("marina") or {}).get("paquetes") or [] if marina.es_mensaje(p["texto"])]


def hay_mensaje(r):
    return bool(_mensajes(r))


def _renglones(dr, texto, tam, ancho=940):
    """El texto partido en renglones que caben; baja el cuerpo de letra si salen más de cuatro."""
    while True:
        renglones, actual = [], ""
        for palabra in texto.split():
            prueba = f"{actual} {palabra}".strip()
            if actual and dr.textlength(prueba, font=T.fnt(tam, True)) > ancho:
                renglones.append(actual)
                actual = palabra
            else:
                actual = prueba
        renglones.append(actual)
        if len(renglones) <= 4 or tam <= 30:
            return renglones[:6], tam
        tam -= 6


def _escribir(dr, texto, y, tam, color, n=None, negrita=True, cx=540):
    """Escribe el texto centrado desde la altura y (solo las primeras n letras); devuelve dónde termina."""
    renglones, tam = _renglones(dr, texto, tam)
    for s in renglones:
        if n is None or n > 0:
            T.texto_ajustado(dr, (cx, y), s if n is None else s[:n], tam, color, 940, negrita, "mm")
        n = None if n is None else n - len(s) - 1
        y += int(tam * 1.4)
    return y


def paquete_mensaje(r, log=print):
    """Paquete de Instagram de un mensaje de texto enviado por MARINA; devuelve su carpeta relativa a datos/."""
    mensajes = _mensajes(r)
    if not mensajes:
        raise ValueError("Esta captura no tiene ningún mensaje de texto de MARINA.")
    msg = max(mensajes, key=len)
    trad = TRADUCCIONES.get(msg)
    perfil = C.cargar_perfil()
    nombre, mhz, fecha = "MARINA", r["freq_mhz"], T.fecha(r)
    local = dt.datetime.fromisoformat(r["inicio_local"])
    P = C.PUBLICACIONES / f"{local:%Y-%m-%d}_MARINA_mensaje_{local:%H%M}"
    ig, au = P / "03_instagram", P / "01_audio"
    car = ig / "carrusel"
    for x in (car, au):
        x.mkdir(parents=True, exist_ok=True)
    for viejo in car.glob("*.png"):
        viejo.unlink()

    baliza = CW.baliza(C.DATOS / r["iq"], DUR_MENSAJE) if r.get("iq") else None
    sonido = au / "MARINA_mensaje.wav"
    if baliza:
        _wav(sonido, baliza[0])
    else:
        _sonido(r, sonido, DUR_MENSAJE, solo_imagen=False)
    sello = marina_imagen.guardada(au)
    grande = None
    if sello and (sello["completa"] or sello["filas"] >= MIN_FILAS):
        im = Image.open(sello["archivo"]).convert("RGB")
        k = max(1, min(960 // im.width, 860 // im.height))
        grande = im.resize((im.width * k, im.height * k), Image.NEAREST)
    try:
        foto = ficha.foto(sat.buscar_satelite(marina.NORAD)[0])
    except Exception:
        foto = None

    laminas = []            # funciones que dibujan cada lámina, en orden: presentación, datos, tarjeta, conclusión

    def linea(dr, y, s, tam=34, color=T.TXT, negrita=False):
        T.texto_ajustado(dr, (540, y), s, tam, color, 960, negrita, "mm")

    def presentacion(b, dr):
        if foto:
            T.pon(b, Image.open(foto).convert("RGB"), (60, 250, 1020, 890), "encajar")
            linea(dr, 915, "Foto: SatNOGS DB · CC BY-SA 4.0", 20, T.GRIS)
        linea(dr, 990, "MARINA · Universidad Técnica de Košice", 38, T.TXT, True)
        linea(dr, 1060, "Un satélite me mandó un mensaje", 32)
        linea(dr, 1150, "Desliza  →", 32, T.CURSOR, True)

    def mensaje(b, dr):
        y = _escribir(dr, msg, 320, 66, T.CURSOR)
        if trad:
            _escribir(dr, f"«{trad}»", y + 30, 40, T.TXT, negrita=False)
        if baliza:
            CW.poner(b, baliza[1], 830, 360)

    laminas.append(("UN MENSAJE DESDE EL ESPACIO", "Lo recibí el " + fecha, presentacion))
    laminas.append(("EL MENSAJE", "Paquete recibido con CRC correcto", mensaje))
    if grande:
        def estampilla(b, dr):
            T.pon(b, grande, (60, 250, 1020, 1120), "encajar")
            linea(dr, 1180, "Imagen completa" if sello["completa"] else "El cuadriculado es lo que falta: no se inventa nada", 28)
        laminas.append(("LA IMAGEN QUE VIENE LLEGANDO", f"Sumando pases · {sello['tengo']} de {sello['total']} fragmentos", estampilla))

    lienzo = Image.new("RGB", (960, 660), T.CAJA)
    _escribir(ImageDraw.Draw(lienzo), msg, 90 if baliza else 220, 62, T.CURSOR, cx=480)
    if baliza:
        lienzo.paste(CW.cascada(baliza[1], None, 960, 300), (0, 360))
    tarjeta = T.pantalla(perfil, r, nombre, "Un mensaje desde órbita", f"{T.mhz(mhz)} · {fecha}", "Paquete AX.25 con CRC correcto",
                         f"«{trad}»" if trad else "Recibido y decodificado en casa", lienzo, "encajar")

    def resumen(b, dr):
        for i, (a, v) in enumerate([("Satélite", "MARINA (OM9MAR)"), ("Frecuencia", T.mhz(mhz)), ("Equipo", T.equipo(r)), ("Programa", "RadioPases")]):
            y = 260 + i * 140
            dr.rounded_rectangle((60, y, 1020, y + 118), 16, fill=T.CAJA)
            T.texto_ajustado(dr, (90, y + 16), a, 30, T.GRIS, 900)
            T.texto_ajustado(dr, (90, y + 62), v or "—", 40, T.ORO, 900, True)
        linea(dr, 1000, "¿Tú también lo recibiste?", 38, T.CURSOR, True)
        linea(dr, 1065, "Cuéntame en los comentarios", 32)

    n_laminas = len(laminas) + 2
    for i, (titulo, sub, dibuja) in enumerate(laminas, 1):
        b, dr = T.lamina(perfil, nombre, titulo, sub, T.ORO, i, n_laminas)
        dibuja(b, dr)
        b.save(car / f"{i}_lamina.png")
    tarjeta.save(car / f"{n_laminas - 1}_tarjeta.png")
    tarjeta.save(ig / "MARINA_mensaje_portada.png")
    b, dr = T.lamina(perfil, nombre, "EN RESUMEN", "Del espacio a mi computador", T.ORO, n_laminas, n_laminas)
    resumen(b, dr)
    b.save(car / f"{n_laminas}_conclusion.png")

    def cuadro(t):
        b, dr = T.lamina(perfil, nombre, "UN MENSAJE DESDE EL ESPACIO", f"{T.mhz(mhz)} · {fecha}")
        if grande and t >= DUR_MENSAJE - 6:
            linea(dr, 260, f"Y esta imagen: {sello['tengo']} de {sello['total']} fragmentos", 30)
            T.pon(b, grande.crop((0, 0, grande.width, grande.height if sello["completa"] else
                                  min(grande.height, int((sello["filas"] + 25) * grande.height / sello["alto"])))), (60, 300, 1020, 760), "encajar")
        else:
            y = _escribir(dr, msg, 320, 66, T.CURSOR, int(len(msg) * min(1.0, max(0.0, t - 1) / 9)))
            if trad and t > 11:
                _escribir(dr, f"«{trad}»", max(y + 30, 620), 40, T.TXT, negrita=False)
        if baliza:
            CW.poner(b, baliza[1], 840, 380, t)
        return b

    T.video(ig / "MARINA_mensaje_video.mp4", cuadro, DUR_MENSAJE, sonido)
    limpio = msg.replace("#", "").replace("@", "")
    cuerpo = [f"El {local:%d/%m/%Y} recibí este mensaje de MARINA, un satélite de la Universidad Técnica de Košice 📡",
              f"💬 «{limpio}»"]
    if trad:
        cuerpo.append(f"🎄 «{trad}»")
    if grande:
        cuerpo.append(f"🖼️ También viene llegando una imagen en trozos: tengo {sello['tengo']} de {sello['total']} fragmentos.")
    cuerpo.append(f"Equipo: {T.equipo(r)} y RadioPases." if T.equipo(r) else "Analizado con RadioPases.")
    cuerpo.append("Los pitidos del video son su baliza en Morse, grabada en este pase y limpiada de ruido (no es el texto de arriba). 👇"
                  if baliza else "En el video suenan los paquetes reales, filtrados. ¿Tú también lo oíste? 👇")
    (ig / "texto_publicacion_instagram.txt").write_text(T.texto(perfil, "🛰️ Un mensaje desde el espacio", cuerpo, mhz, nombre), encoding="utf-8")
    _sha(P)
    log(f"Paquete de Instagram del mensaje de MARINA: {P.name}")
    return str(P.relative_to(C.DATOS)).replace("\\", "/")


def publicar_marina(cid):
    return paquete(_cargar(cid))


def publicar_marina_mensaje(cid):
    return paquete_mensaje(_cargar(cid))
