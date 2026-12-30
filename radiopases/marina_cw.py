# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Baliza en Morse de MARINA para las publicaciones: pitidos limpios y cascada de la señal real.

Se toma el tramo de baliza más fuerte de la grabación IQ. Los pitidos son su manipulación real (cuándo hubo portadora),
pasada a un tono de 700 Hz y sin el ruido de fondo; la cascada se dibuja con la señal sin limpiar, en los mismos segundos.
No se sintetiza ningún texto en Morse."""
import numpy as np
from PIL import Image, ImageDraw
from scipy.signal import firwin, fftconvolve

from . import marina, plantilla as T
from .audio import leer_iq

FS = marina.FS
TONO = 700
PX = 150                        # pixeles de cascada por segundo


def _sin_portadora(x, desfase, destino=0):
    return x * np.exp(-2j * np.pi * (desfase - destino) * np.arange(len(x)) / FS)


def baliza(ruta_iq, dur):
    """(audio de 'dur' segundos, imagen de la cascada) de la baliza más fuerte, o None si la grabación no trae ninguna."""
    iq = leer_iq(ruta_iq) if ruta_iq and ruta_iq.is_file() else None
    if not iq or iq[0] != FS:
        return None
    z = np.asarray(iq[1], np.complex64)
    mejor, x = 0.0, None
    for a, b, desfase in marina.portadoras_cw(z):
        t = z[int(a * FS):int(b * FS)]
        y = fftconvolve(_sin_portadora(t, desfase), firwin(2401, 60, fs=FS), "same")
        nivel = float(np.percentile(np.abs(y), 95))
        if nivel > mejor and b - a >= 5:
            mejor, x, trozo, df = nivel, y, t, desfase
    if x is None:
        return None
    e = fftconvolve(np.abs(x), np.ones(480) / 480, "same")
    piso, alto = np.percentile(e, 20), np.percentile(e, 95)
    ventana = np.hanning(384)
    llave = fftconvolve((e > piso + .45 * (alto - piso)).astype(float), ventana / ventana.sum(), "same")
    ini = max(0, int(np.argmax(llave > .5)) - FS // 5)
    n = int(dur * FS)
    pitidos = np.resize(.35 * llave[ini:] * np.sin(2 * np.pi * TONO * np.arange(len(llave) - ini) / FS), n)
    crudo = fftconvolve(_sin_portadora(trozo, df, TONO), firwin(801, 1000, fs=FS), "same").real[ini:]
    esp = T.espectrograma(np.resize(crudo, n), FS, TONO - 200, TONO + 200, 2048, 75)
    return pitidos, esp.resize((int(dur * PX), 300), Image.BICUBIC)


def cascada(esp, t=None, ancho=960, alto=300):
    """t=None: un tramo fijo, para las láminas. Con t (segundos): ventana que corre, con el cursor en el centro."""
    x0 = PX if t is None else int(t * PX) - ancho // 2
    v = Image.new("RGB", (ancho, 300), (0, 0, 4))
    v.paste(esp, (-x0, 0))
    if t is not None:
        ImageDraw.Draw(v).line((ancho // 2, 0, ancho // 2, 300), fill=T.CURSOR, width=3)
    return v.resize((ancho, alto))


def poner(b, esp, y, alto, t=None):
    """Rótulo y cascada en la imagen b (1080 de ancho), desde la altura y."""
    d = ImageDraw.Draw(b)
    T.texto_ajustado(d, (540, y), "Así llegó su baliza en Morse (cascada de la señal real)", 28, T.GRIS, 960, False, "mm")
    b.paste(cascada(esp, t, 960, alto), (60, y + 30))
    d.rectangle((60, y + 30, 1020, y + 30 + alto), outline=T.ORO, width=2)
