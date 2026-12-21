# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Carrusel de Instagram de un pase Geoscan o NIGHTJAR: presentacion, datos, transmisiones, tarjeta y conclusion.

No muestra elevacion, Doppler, horas por mensaje ni datos en hexadecimal."""
from PIL import Image, ImageDraw

from . import config as C, ficha, geoscan, plantilla as T, telemetria_completa as TC

TEXTOS = {
    "geoscan": {"quien": "Un CubeSat de la empresa rusa Geoscan", "como": "Transmite telemetría digital a 9600 baudios en UHF",
                "fuente": "Valores tal como llegan, campos según geoscan.ksy (satnogs-decoders)", "punto": "Cada punto es una transmisión que llegó a mi antena",
                "leyenda": "Verde: completa y comprobada con CRC.  Vacío: se oyó, pero con errores.", "gracias": "Gracias al equipo de Geoscan. 73"},
    "nightjar": {"quien": "Un CubeSat de Taiwán, también llamado RIoT", "como": "Saluda y envía datos a 4800 baudios en UHF",
                 "fuente": "El formato no está documentado: solo se muestra lo seguro", "punto": "Cada punto es un ciclo de 4 paquetes que llegó a mi antena",
                 "leyenda": "Verde: con algún paquete completo (CRC).  Vacío: se oyó, pero con errores.", "gracias": "Gracias al equipo de Nightjar. 73"},
}


def carrusel(r, perfil, nombre, foto, hora, censo, tarjeta, dur):
    from . import publicar_datos as PD
    clave = "nightjar" if r.get("nightjar") else "geoscan"; X = TEXTOS[clave]
    g = r[clave]; datos = g.get("resumen") if clave == "nightjar" else geoscan.resumen_telemetria(g.get("telemetria"))
    oidas = sum(s["oidas"] for s in censo["series"]); propia = PD.foto_recibida(r)
    bs = [] if clave == "nightjar" else TC.bloques({"geoscan": g})     # todos los campos de la baliza
    n_sl = 3 + (TC.n_laminas(bs) if bs else bool(datos)) + bool(censo["series"]) + bool(propia)

    def base(titulo, k):
        return T.lamina(perfil, nombre, titulo, "", T.ORO, k, n_sl)

    imgs = []
    b, d = base("CONÓCELO", 1); y = 215
    if foto:
        im = Image.open(foto).convert("RGB"); k = min(900 / im.width, 520 / im.height); im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS); ficha.acreditar(im); b.paste(im, ((PD.W - im.width) // 2, y)); y += im.height + 60
    PD._centro(d, y, X["quien"], 38, PD.FG, True)
    PD._centro(d, y + 70, X["como"], 30, PD.MU)
    PD._centro(d, y + 150, f"Lo escuché el {hora:%d/%m/%Y} con {T.con_que(r)}", 32, PD.FG)
    PD._centro(d, y + 230, "Desliza para ver qué contó  →", 30, PD.AZ, True); imgs.append(b)

    if bs:
        imgs += TC.laminas(perfil, nombre, bs, len(imgs) + 1, n_sl)
    elif datos:
        b, d = base("LO QUE CONTÓ EL SATÉLITE", len(imgs) + 1); y = 215
        alto = min(80, 1000 // len(datos))
        for i, (k, v) in enumerate(datos):
            d.rounded_rectangle((60, y, 1020, y + alto - 8), 12, fill=PD.CAJA if i % 2 == 0 else PD.FILA)
            PD._txt(d, 90, y + (alto - 8) // 2, k, 28, PD.FG, 500, True, anchor="lm")
            PD._txt(d, 990, y + (alto - 8) // 2, v.strip(), 30, PD.VE, 380, True, anchor="rm"); y += alto
        PD._centro(d, 1245, X["fuente"], 21, PD.MU)
        imgs.append(b)

    if propia:
        b, d = base("LA FOTO QUE ENVIÓ", len(imgs) + 1)
        T.pon(b, propia[0], (60, 260, 1020, 980), "encajar")
        PD._centro(d, 1030, propia[1], 28, PD.FG)
        PD._centro(d, 1090, "Armada con trozos que pasan la comprobación CRC", 25, PD.MU)
        imgs.append(b)

    if censo["series"]:
        b, d = base("TRANSMISIONES DEL PASE", len(imgs) + 1)
        PD._centro(d, 215, X["punto"], 28, PD.MU); y = 270
        for s in censo["series"]:
            d.rounded_rectangle((60, y, 1020, y + 330), 18, fill=PD.CAJA)
            PD._txt(d, 100, y + 28, "Trozos de la foto" if propia and s.get("clave") == "otro" else s["nombre"], 32, PD.OR, 880, True)
            PD._txt(d, 100, y + 90, (f"Uno cada {s['cada_s']} s aprox.  ·  oídos {s['oidas']}  ·  con paquetes completos {s['leidas']}" if clave == "nightjar"
                                     else (f"Una cada {s['cada_s']} s aprox.  ·  " if s["cada_s"] else "") + f"oídas {s['oidas']}  ·  completas {s['leidas']}"), 27, PD.FG, 880)
            d.line((110, y + 210, 970, y + 210), fill=(90, 80, 110), width=3)
            for seg, ok in s["segundos"]:
                x = 110 + int(860 * min(seg / max(dur, 1), 1))
                d.ellipse((x - 15, y + 195, x + 15, y + 225), fill=PD.VE if ok else PD.CAJA, outline=PD.VE if ok else PD.MU, width=4)
            PD._txt(d, 100, y + 255, "inicio de la grabación", 20, PD.MU, 300)
            PD._txt(d, 980, y + 255, "final", 20, PD.MU, 200, anchor="ra"); y += 370
        PD._centro(d, y + 20, X["leyenda"], 25, PD.MU, ancho=900)
        imgs.append(b)

    imgs.append(tarjeta.copy())

    b, d = base("EN RESUMEN", len(imgs) + 1); y = 230
    lineas = [(str(g["n_tramas"]), "paquetes completos, todos con CRC correcto"), (str(oidas), "ciclos de 4 paquetes oídos en el pase" if clave == "nightjar" else "transmisiones oídas en el pase")]
    if g.get("telemetria"):
        lineas.append((str(len(g["telemetria"])), "balizas de telemetría traducidas"))
    for n, t in lineas:
        d.rounded_rectangle((60, y, 1020, y + 200), 18, fill=PD.CAJA)
        PD._centro(d, y + 30, n, 84, PD.VE, True); PD._centro(d, y + 140, t, 28, PD.FG, ancho=900); y += 230
    PD._centro(d, y + 40, T.equipo(r), 28, PD.MU, ancho=900)
    PD._centro(d, y + 100, X["gracias"], 34, PD.AZ, True)
    imgs.append(b)
    return imgs
