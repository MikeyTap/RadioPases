# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Senales sinteticas para probar los decodificadores: AX.25, GEOSCAN y la familia HADES, en IQ a 48 kS/s.

Sirven para comparar metodos. No predicen cuantas tramas saldran de un pase real."""
import numpy as np
from scipy.signal import resample_poly, fftconvolve

FS = 48000
FSA = 192000


def _crc16_x25(d):
    c = 0xFFFF
    for b in d:
        c ^= b
        for _ in range(8):
            c = (c >> 1) ^ 0x8408 if c & 1 else c >> 1
    return c ^ 0xFFFF


def trama_ax25(destino, origen, datos):
    def dir_(s, ult):
        return bytes(ord(c) << 1 for c in s.ljust(6)) + bytes([0x60 | ult])
    return dir_(destino, 0) + dir_(origen, 1) + b"\x03\xf0" + datos


def bits_ax25(trama, g3ruh=True, banderas=40):
    cuerpo = trama + _crc16_x25(trama).to_bytes(2, "little")
    bandera = [0, 1, 1, 1, 1, 1, 1, 0]
    bits, unos = list(bandera) * banderas, 0
    for byte in cuerpo:
        for i in range(8):
            b = (byte >> i) & 1
            bits.append(b); unos = unos + 1 if b else 0
            if unos == 5:
                bits.append(0); unos = 0
    bits += bandera * 8
    nivel, salida, reg = 0, [], 0
    for b in bits:
        if not b:
            nivel ^= 1                                  # NRZI: un cero cambia el nivel
        s = nivel
        if g3ruh:
            s = nivel ^ ((reg >> 11) & 1) ^ ((reg >> 16) & 1)
            reg = ((reg << 1) | s) & 0x1FFFF
        salida.append(s)
    return np.array(salida, np.uint8)


def _crc_cc11xx(d):
    c = 0xFFFF
    for b in d:
        c ^= b << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x8005 if c & 0x8000 else c << 1) & 0xFFFF
    return c


def _pn9(n):
    estado, out = 0x1FF, bytearray()
    for _ in range(n):
        out.append(estado & 0xFF)
        for _ in range(8):
            estado = (estado >> 1) | (((estado ^ (estado >> 5)) & 1) << 8)
    return bytes(out)


def bits_geoscan(carga):
    cuerpo = carga[:72].ljust(72, b"\x00")
    cuerpo += _crc_cc11xx(cuerpo).to_bytes(2, "big")
    cuerpo = bytes(a ^ b for a, b in zip(cuerpo, _pn9(len(cuerpo))))
    sync = np.array([int(c) for c in "10010011000010110101000111011110"], np.uint8)
    return np.concatenate((np.tile([1, 0], 48), sync, np.unpackbits(np.frombuffer(cuerpo, np.uint8)), np.tile([1, 0], 8)))


def revolver(datos):
    """Scrambler 1 + x^12 + x^17 de AMSAT EA: el bit 0 de cada byte no se toca."""
    reg, out = 0x2C350000, bytearray(datos)
    for j, b in enumerate(datos):
        o = b & 1
        for i in range(7, 0, -1):
            s = ((b >> i) ^ (reg >> 16) ^ (reg >> 11)) & 1
            o |= s << i
            reg = ((reg << 1) | s) & 0x1FFFF
        out[j] = o
    return bytes(out)


def crc_ccitt_false(d):
    c = 0xFFFF
    for b in d:
        c ^= b << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021 if c & 0x8000 else c << 1) & 0xFFFF
    return c


def bits_hades(tipo, datos, direccion, con_largo):
    cuerpo = bytes([(tipo << 4) | direccion]) + revolver(datos)
    cuerpo += crc_ccitt_false(cuerpo).to_bytes(2, "big")
    if con_largo:
        cuerpo = bytes([len(cuerpo)]) + cuerpo
    return np.unpackbits(np.frombuffer(b"\xaa" * 16 + b"\xbf\x35" + cuerpo, np.uint8))


def modular_gfsk(bits, baud, desviacion, bt=0.5):
    """IQ a 48 kS/s de unos bits en GFSK (1 = frecuencia alta)."""
    sps = FSA // baud
    nrz = np.repeat(2.0 * np.asarray(bits) - 1, sps)
    t = np.arange(-2 * sps, 2 * sps + 1) / sps
    h = np.exp(-2 * (np.pi * bt * t) ** 2 / np.log(2)); h /= h.sum()
    f = fftconvolve(nrz, h, "same")
    return resample_poly(np.exp(2j * np.pi * desviacion * np.cumsum(f) / FSA), 1, FSA // FS)


def modular_fsk_hades(bits, baud, separacion):
    """FSK de fase continua con el 1 en el tono grave, como la familia HADES."""
    return modular_gfsk(1 - np.asarray(bits), baud, separacion / 2, bt=1.0)


def modular_afsk_fm(bits, baud=1200, desviacion_fm=3000):
    """AFSK 1200 / 2200 Hz modulada en FM (APRS). El bit 1 es 1200 Hz en el nivel ya codificado."""
    sps = FSA // baud
    tono = np.repeat(np.where(np.asarray(bits) == 1, 1200.0, 2200.0), sps)
    audio = np.sin(2 * np.pi * np.cumsum(tono) / FSA)
    return resample_poly(np.exp(2j * np.pi * desviacion_fm * np.cumsum(audio) / FSA), 1, FSA // FS)


def mezcla(rafagas, cn0_dbhz, desfase_hz=0.0, hueco_s=0.4, semilla=1):
    """Une las rafagas con silencios, las desplaza y suma ruido blanco para la C/N0 pedida (portadora de potencia 1)."""
    hueco = np.zeros(int(hueco_s * FS))
    z = np.concatenate([hueco] + [p for r in rafagas for p in (r, hueco)])
    z = z * np.exp(2j * np.pi * desfase_hz * np.arange(len(z)) / FS)
    rng = np.random.default_rng(semilla)
    sigma = np.sqrt(FS / 10 ** (cn0_dbhz / 10) / 2)
    return (z + sigma * (rng.standard_normal(len(z)) + 1j * rng.standard_normal(len(z)))).astype(np.complex64)
