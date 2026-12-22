# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Decodificador LRPT de Meteor-M (137 MHz, OQPSK 72k/80k) desde una grabacion I/Q en WAV estereo.

Cadena: demodulacion OQPSK (portadora y reloj estimados de las lineas de z^2) -> Viterbi r=1/2 k=7 (GNU Radio)
-> diferencial -> sincronismo 1ACFFC1D -> desaleatorizador CCSDS -> Reed-Solomon (255,223) x4 -> paquetes CCSDS
-> JPEG del instrumento MSU-MR.
Solo se usa lo que pasa Reed-Solomon: nada de la imagen se inventa; lo que no llego queda en negro.

Formato y algoritmos segun las especificaciones CCSDS y los decodificadores libres SatDump y meteor_decode
(dbdexter). Meteor usa el Reed-Solomon CCSDS en base convencional. Codigo propio, sin copiar el de ellos.
"""
import io
import os
import re
import tempfile
import wave
from collections import Counter

import numpy as np
from scipy.fft import idctn
from scipy.signal import fftconvolve, resample_poly

try:
    from . import rs_ccsds
except ImportError:
    import rs_ccsds

ASM = 0x1ACFFC1D
SPS = 4
BLOQUE = 1024 * SPS                       # muestras por estimacion de fase y reloj
SUAVIZADO = 17                            # bloques que se promedian para la fase
UMBRAL_RAYA = 1.6                         # cuanto debe sobresalir una raya para recortarla


def es_iq(ruta):
    """True si el WAV es estereo a 100 kHz o mas (I/Q de banda ancha)."""
    try:
        with wave.open(str(ruta)) as w:
            return w.getnchannels() == 2 and w.getsampwidth() == 2 and w.getframerate() >= 100000
    except (wave.Error, EOFError, OSError):
        return False


# ---------------------------------------------------------------- lectura y demodulacion
class _Wav:
    def __init__(self, ruta):
        with wave.open(str(ruta)) as w:
            self.fs, self.n = w.getframerate(), w.getnframes()
        with open(ruta, "rb") as f:
            cab = f.read(4096)
        ini = cab.index(b"data") + 8
        self.a = np.memmap(ruta, np.int16, "r", offset=ini)
        self.n = min(self.n, len(self.a) // 2)

    def leer(self, i, j):
        b = self.a[2 * i:2 * j].astype(np.float32)
        return b[0::2] + 1j * b[1::2]


def _trozos(wav, rs, seg=8.0):
    """Trozos de la señal remuestreada a SPS*rs, sin costuras."""
    from fractions import Fraction
    r = Fraction(SPS * rs, wav.fs).limit_denominator(1000)
    paso = int(seg * wav.fs) // r.denominator * r.denominator
    margen = r.denominator * 200
    for i in range(0, wav.n, paso):
        a, b = max(0, i - margen), min(wav.n, i + paso + margen)
        y = resample_poly(wav.leer(a, b), r.numerator, r.denominator)
        ini = (i - a) * r.numerator // r.denominator
        largo = (min(wav.n, i + paso) - i) * r.numerator // r.denominator
        yield y[ini:ini + largo].astype(np.complex64)


def _rrc(alfa=0.6, medio=8):
    t = np.arange(-medio * SPS, medio * SPS + 1) / SPS
    h = np.empty_like(t)
    for i, x in enumerate(t):
        if abs(x) < 1e-9:
            h[i] = 1 - alfa + 4 * alfa / np.pi
        elif abs(abs(x) - 1 / (4 * alfa)) < 1e-9:
            h[i] = alfa / np.sqrt(2) * ((1 + 2 / np.pi) * np.sin(np.pi / (4 * alfa))
                                        + (1 - 2 / np.pi) * np.cos(np.pi / (4 * alfa)))
        else:
            h[i] = (np.sin(np.pi * x * (1 - alfa)) + 4 * alfa * x * np.cos(np.pi * x * (1 + alfa))) / (
                np.pi * x * (1 - (4 * alfa * x) ** 2))
    return (h / np.sqrt(np.sum(h ** 2))).astype(np.float32)


def _sin_interferencia(y, fs):
    """Quita rayas estrechas (peine del USB y similares): recorta las casillas que sobresalen de su entorno."""
    from scipy.ndimage import median_filter
    n = 4096
    hop = n // 2
    w = np.sin(np.pi * (np.arange(n) + 0.5) / n).astype(np.float32)
    x = np.concatenate([np.zeros(hop, np.complex64), y, np.zeros(n, np.complex64)])
    m = (len(x) - n) // hop + 1
    idx = np.arange(n)[None, :] + hop * np.arange(m)[:, None]
    X = np.fft.fft(x[idx] * w, axis=1)
    mag = np.abs(X)
    # promedio de 9 tramas: una raya persiste, el ruido no
    acum = np.cumsum(np.pad(mag ** 2, ((5, 4), (0, 0)), mode="edge"), axis=0)
    prom = np.sqrt(np.maximum(acum[9:] - acum[:-9], 0) / 9)
    base = median_filter(prom[::8], size=(1, 41), mode="wrap")
    base = base[np.minimum(np.arange(m) // 8, len(base) - 1)]
    gan = np.where(prom > UMBRAL_RAYA * base, base / np.maximum(prom, 1e-9), 1.0)
    z = np.fft.ifft(X * gan, axis=1).astype(np.complex64) * w
    out = np.zeros(len(x), np.complex64)
    for k in range(2):
        parte = z[k::2].reshape(-1)
        out[k * hop:k * hop + len(parte)] += parte
    return out[hop:hop + len(y)]


def demodular(ruta, rs=72000, fsuave=None, log=print, progreso=lambda p: None):
    """Devuelve (I, Q, info): simbolos suaves sin resolver todavia la ambiguedad de fase."""
    wav = _Wav(ruta)
    fs = SPS * rs
    h = _rrc()
    seg = 8.0

    def senal():
        cola = np.zeros(len(h) - 1, np.complex64)
        for y in _trozos(wav, rs, seg):
            y = _sin_interferencia(y, fs)
            x = np.concatenate([cola, y])
            cola = x[-(len(h) - 1):]
            yield fftconvolve(x, h, "valid").astype(np.complex64)

    # 1) portadora gruesa cada segundo, de las dos lineas de z^2 separadas 2*rs
    nf = 1 << 18
    gruesa, fuerza, pos = [], [], []
    total = 0
    frec = np.fft.fftfreq(nf, 1 / fs)
    paso_bin = fs / nf
    rango = int(20000 / paso_bin)
    cand = np.arange(-rango, rango + 1)
    d_rs = int(round(rs / paso_bin))
    for x in senal():
        for i in range(0, len(x) - nf + 1, nf):
            p = np.abs(np.fft.fft(x[i:i + nf].astype(np.complex128) ** 2)) ** 2
            s = p[(cand + d_rs) % nf] * p[(cand - d_rs) % nf]
            k = int(np.argmax(s))
            gruesa.append(frec[cand[k] % nf])
            fuerza.append(s[k] / (np.median(s) + 1e-30))
            pos.append(total + i + nf // 2)
        total += len(x)
        progreso(0.15 * total / (wav.n * fs / wav.fs))
    gruesa, fuerza, pos = np.array(gruesa), np.array(fuerza), np.array(pos, float)
    buenas = fuerza > 20
    if buenas.sum() < 3:
        return None, None, {"motivo": "no aparece la modulacion OQPSK a %d simbolos/s" % rs}
    ref = np.median(gruesa[buenas])
    buenas &= np.abs(gruesa - ref) < 3000
    g = np.interp(pos, pos[buenas], gruesa[buenas])
    info = {"portadora_hz": float(ref / 2), "segundos_con_senal": float(buenas.sum() * nf / fs)}
    log("portadora %.0f Hz, modulacion visible en %.0f de %.0f s" % (ref / 2, info["segundos_con_senal"], wav.n / wav.fs))

    # fase acumulada de la portadora gruesa, en nodos
    nodos = np.arange(0, total + BLOQUE, BLOQUE, dtype=float)
    fg = np.interp(nodos, pos, g)
    fi = np.concatenate([[0.0], np.cumsum(2 * np.pi * (fg[1:] + fg[:-1]) / 2 * BLOQUE / fs)])

    # 2) fase y reloj por bloque
    am, an, resto, n0 = [], [], np.zeros(0, np.complex64), 0
    for x in senal():
        x = np.concatenate([resto, x])
        m = len(x) // BLOQUE
        resto = x[m * BLOQUE:]
        n = np.arange(n0, n0 + m * BLOQUE, dtype=float)
        base = np.interp(n, nodos, fi)
        reloj = 2 * np.pi * np.mod(n * rs / fs, 1.0)
        x2 = (x[:m * BLOQUE].astype(np.complex128) ** 2) * np.exp(-1j * base)
        am.append((x2 * np.exp(-1j * reloj)).reshape(m, BLOQUE).sum(1))
        an.append((x2 * np.exp(1j * reloj)).reshape(m, BLOQUE).sum(1))
        n0 += m * BLOQUE
        progreso(0.15 + 0.25 * n0 / total)
    am, an = np.concatenate(am), np.concatenate(an)
    ventana = np.hanning(SUAVIZADO)
    am, an = np.convolve(am, ventana, "same"), np.convolve(an, ventana, "same")
    a, b = np.unwrap(np.angle(am)), np.unwrap(np.angle(an))
    centros = (np.arange(len(am)) + 0.5) * BLOQUE
    theta = (a + b) / 4
    psi = (a - b) / 2

    # 3) muestreo: I en los instantes del simbolo, Q medio simbolo despues
    fase_reloj = 2 * np.pi * centros * rs / fs + psi
    fase_reloj = np.maximum.accumulate(fase_reloj)
    k0, k1 = int(np.ceil(fase_reloj[0] / (2 * np.pi))), int(fase_reloj[-1] // (2 * np.pi))
    tk = np.interp(2 * np.pi * np.arange(k0, k1), fase_reloj, centros)
    I = np.zeros(len(tk), np.float32)
    Q = np.zeros(len(tk), np.float32)
    cola, n0 = np.zeros(0, np.complex64), 0
    for x in senal():
        x = np.concatenate([cola, x])
        ini = n0 - len(cola)
        n = np.arange(ini, ini + len(x), dtype=float)
        base = np.interp(n, nodos, fi) / 2 + np.interp(n, centros, theta)
        y = x * np.exp(-1j * base).astype(np.complex64)
        amp = np.sqrt(np.mean(np.abs(y) ** 2)) + 1e-9
        s0, s1 = np.searchsorted(tk, [ini + 2 * SPS, ini + len(x) - 2 * SPS])
        I[s0:s1] = np.interp(tk[s0:s1], n, y.real) / amp
        Q[s0:s1] = np.interp(tk[s0:s1] + SPS / 2, n, y.imag) / amp
        cola = x[-8 * SPS:]
        n0 = ini + len(x)
        progreso(0.4 + 0.2 * n0 / total)
    info["simbolos"] = len(I)
    return I, Q, info


# ---------------------------------------------------------------- Viterbi y tramas
def _viterbi(suaves):
    from gnuradio import blocks, fec, gr
    d = tempfile.mkdtemp(prefix="lrpt_")
    ent, sal = os.path.join(d, "s.f32"), os.path.join(d, "b.u8")
    try:
        np.concatenate([suaves, np.zeros(1024, np.float32)]).astype(np.float32).tofile(ent)
        tb = gr.top_block()
        src = blocks.file_source(gr.sizeof_float, ent, False)
        dec = fec.decode_ccsds_27_fb()
        snk = blocks.file_sink(gr.sizeof_char, sal, False)
        tb.connect(src, dec, snk)
        tb.run()
        snk.close()
        del tb, src, dec, snk                                   # en Windows no se pueden borrar abiertos
        return np.fromfile(sal, np.uint8)
    finally:
        for f in (ent, sal):
            try:
                os.remove(f)
            except OSError:
                pass
        try:
            os.rmdir(d)
        except OSError:
            pass


def _variante(I, Q, v):
    """Las 16 formas posibles de recomponer el par de bits (fase de 90 grados, orden y medio simbolo)."""
    desfase, cambiar, negar, correr = v
    if correr == 1:
        I, Q = I[1:], Q[:-1]
    elif correr == -1:
        I, Q = I[:-1], Q[1:]
    a, b = (Q, I) if cambiar else (I, Q)
    if negar:
        b = -b
    s = np.empty(2 * len(a), np.float32)
    s[0::2], s[1::2] = a, b
    return s[desfase:]


def _bits_diferenciales(octetos):
    b = np.unpackbits(octetos)
    return b[1:] ^ b[:-1]


def _sincronismos(bits, minimo=28):
    pat = np.array([(ASM >> (31 - i)) & 1 for i in range(32)], np.float32) * 2 - 1
    trozo = 1 << 22
    hits = []
    for i in range(0, len(bits), trozo):
        x = bits[i:i + trozo + 31].astype(np.float32) * 2 - 1
        if len(x) < 32:
            break
        c = fftconvolve(x, pat[::-1], "valid")
        hits.extend((np.nonzero(c > 2 * minimo - 32 - 0.5)[0] + i).tolist())
    return hits


VARIANTES = [(d, c, g, r) for d in (0, 1) for c in (0, 1) for g in (0, 1) for r in (0, 1, -1)]
TRAMO = 72000 * 4                         # simbolos por tramo al resolver la fase
MARGEN = 16384                            # solape (dos tramas) para no cortar las del borde


def _alineados(I, Q, v):
    """Cuantas palabras de sincronismo caen en la misma rejilla de 8192 bits. El ruido da 1 o 2."""
    h = _sincronismos(_bits_diferenciales(_viterbi(_variante(I, Q, v))), 26)
    return Counter(x % 8192 for x in h).most_common(1)[0][1] if h else 0


def _tramos_de_fase(I, Q, log, progreso):
    """[(ini, fin, variante)]: la fase puede saltar a mitad del pase, asi que se resuelve por tramos."""
    tramos, previa = [], VARIANTES[0]
    for a in range(0, len(I), TRAMO):
        b = min(len(I), a + TRAMO)
        x, y = I[a:b], Q[a:b]
        if len(x) < MARGEN:
            break
        v, n = previa, _alineados(x, y, previa)
        if n < 5:
            n, v = max(((_alineados(x, y, w), w) for w in VARIANTES), key=lambda t: t[0])
        if n >= 4:
            previa = v
            if tramos and tramos[-1][1] == a and tramos[-1][2] == v:
                tramos[-1] = (tramos[-1][0], b, v)
            else:
                tramos.append((a, b, v))
        progreso(a / len(I))
    log("fase: %d tramo(s) con sincronismo, %.0f s en total" % (len(tramos), sum(b - a for a, b, _ in tramos) / 72000))
    return tramos


def _tramas_por_tramos(I, Q, tramos, log, progreso):
    """Tramas validas de todos los tramos, sin repetir las del solape."""
    buenas, vistas, probadas = [], set(), 0
    for k, (a, b, v) in enumerate(tramos):
        a, b = max(0, a - MARGEN), min(len(I), b + MARGEN)
        bits = _bits_diferenciales(_viterbi(_variante(I[a:b], Q[a:b], v)))
        t, p = _tramas(bits, lambda *_: None, lambda p: None)
        probadas += p
        for x in t:
            clave = (x[1] & 0x3F, x[2:5])
            if clave not in vistas:
                vistas.add(clave)
                buenas.append(x)
        progreso((k + 1) / len(tramos))
    log("tramas validas: %d de %d probadas" % (len(buenas), probadas))
    return buenas, probadas


def _pn(n):
    bits = [1] * 8
    while len(bits) < 8 * n:
        k = len(bits) - 8
        bits.append(bits[k + 7] ^ bits[k + 5] ^ bits[k + 3] ^ bits[k])
    return np.packbits(np.array(bits, np.uint8))


def _tramas(bits, log, progreso):
    """Bloques de datos (892 bytes) que pasan Reed-Solomon en las 4 palabras."""
    pn = _pn(255)
    pn = np.tile(pn, 5)[:1020]
    hits = _sincronismos(bits, 26)
    if not hits:
        return [], 0
    fase = Counter(h % 8192 for h in hits).most_common(1)[0][0]
    cand = sorted(set(hits) | set(range(fase, len(bits) - 8192, 8192)))
    buenas, fin, corregidos, probadas = [], -1, 0, 0
    for k, p in enumerate(cand):
        if p < fin or p + 8192 > len(bits):
            continue
        t = np.packbits(bits[p + 32:p + 8192]) ^ pn
        datos = np.empty(892, np.uint8)
        ok, c = True, 0
        probadas += 1
        for i in range(4):
            r = rs_ccsds.corregir(t[i::4].tobytes())
            if r is None:
                ok = False
                break
            datos[i::4] = np.frombuffer(r[0], np.uint8)[:223]
            c += r[1]
        if ok and datos.any():
            buenas.append(datos.tobytes())
            corregidos += c
            fin = p + 8000
        if k % 500 == 0:
            progreso(k / len(cand))
    log("tramas validas: %d de %d probadas (%d bytes corregidos)" % (len(buenas), probadas, corregidos))
    return buenas, probadas


def _paquetes(tramas):
    """Paquetes CCSDS de cada canal virtual; si falta una trama se descarta el paquete cortado."""
    pend, ult = {}, {}
    for t in tramas:
        vc = t[1] & 0x3F
        cont = int.from_bytes(t[2:5], "big")
        ptr = ((t[8] & 7) << 8) | t[9]
        z = t[10:892]
        if vc == 63:
            continue
        seguido = ult.get(vc) is not None and cont == (ult[vc] + 1) & 0xFFFFFF
        ult[vc] = cont
        buf = pend.get(vc) if seguido else None
        if buf is None:
            if ptr == 0x7FF:
                pend[vc] = None
                continue
            buf = bytearray(z[ptr:])
        else:
            buf += z
        while len(buf) >= 6:
            largo = ((buf[4] << 8) | buf[5]) + 7
            if len(buf) < largo:
                break
            yield ((buf[0] & 7) << 8) | buf[1], bytes(buf[6:largo])
            del buf[:largo]
        pend[vc] = buf


# ---------------------------------------------------------------- JPEG del MSU-MR
def _tablas_jpeg():
    """Tablas estandar del anexo K, tomadas de un JPEG creado por Pillow."""
    from PIL import Image
    f = io.BytesIO()
    Image.new("L", (8, 8)).save(f, "JPEG", quality=50)
    d = f.getvalue()
    huff, cuant, i = {}, None, 2
    while i < len(d) - 3 and d[i] == 0xFF and d[i + 1] != 0xDA:
        m, n = d[i + 1], (d[i + 2] << 8) | d[i + 3]
        s = d[i + 4:i + 2 + n]
        if m == 0xDB and cuant is None:
            cuant = list(s[1:65])                       # en orden zigzag
        if m == 0xC4:
            j = 0
            while j < len(s):
                clase = s[j] >> 4
                cuenta = s[j + 1:j + 17]
                j += 17
                codigos, c = {}, 0
                for largo in range(1, 17):
                    for _ in range(cuenta[largo - 1]):
                        codigos[(largo, c)] = s[j]
                        j += 1
                        c += 1
                    c <<= 1
                huff[clase] = codigos
        i += 2 + n
    zz = sorted(range(64), key=lambda k: ((k // 8) + (k % 8),
                                          (k // 8) if ((k // 8) + (k % 8)) % 2 else (k % 8)))
    lut = {}
    for clase, cod in huff.items():
        t = [None] * 65536
        for (largo, c), sim in cod.items():
            ini = c << (16 - largo)
            t[ini:ini + (1 << (16 - largo))] = [(largo, sim)] * (1 << (16 - largo))
        lut[clase] = t
    return lut[0], lut[1], np.array(cuant, float), np.array(zz)


def _decodificar_mcus(datos, q, tablas):
    """14 bloques de 8x8 de un paquete; se detiene en el primer codigo imposible."""
    dc_t, ac_t, base, zz = tablas
    escala = 5000.0 / q if 20 < q < 50 else 200.0 - 2 * q
    cu = np.maximum(1, np.floor((base * escala + 50) / 100)) if q > 20 else np.maximum(1, np.floor(base * 5000.0 / max(q, 1) / 100 + 0.5))
    bits = bin(int.from_bytes(b"\x01" + datos, "big"))[3:] + "1" * 32
    fin = len(datos) * 8
    p, dc, out = 0, 0, []

    def valor(n):
        nonlocal p
        if not n:
            return 0
        v = int(bits[p:p + n], 2)
        p += n
        return v if v >> (n - 1) else v - (1 << n) + 1

    for _ in range(14):
        coef = np.zeros(64)
        e = dc_t[int(bits[p:p + 16], 2)] if p < fin else None
        if e is None:
            break
        p += e[0]
        dc += valor(e[1])
        coef[0] = dc
        k, mal = 1, False
        while k < 64:
            e = ac_t[int(bits[p:p + 16], 2)] if p < fin else None
            if e is None:
                mal = True
                break
            p += e[0]
            corrida, tam = e[1] >> 4, e[1] & 15
            if tam == 0:
                if corrida != 15:
                    break
                k += 16
                continue
            k += corrida
            if k > 63:
                mal = True
                break
            coef[k] = valor(tam)
            k += 1
        if mal:
            break
        bloque = np.zeros(64)
        bloque[zz] = coef * cu
        out.append(np.clip(idctn(bloque.reshape(8, 8), norm="ortho") + 128, 0, 255).astype(np.uint8))
    return out


def _imagenes(paquetes, carpeta, rotar, log):
    from PIL import Image
    tablas = _tablas_jpeg()
    trozos = []
    for apid, d in paquetes:
        if 64 <= apid <= 69 and len(d) > 15:
            ms = int.from_bytes(d[2:6], "big")
            trozos.append((apid, ms, d[8], d[13], d[14:]))
    if not trozos:
        return {}, []
    tiempos = np.array(sorted({t[1] for t in trozos}))
    med = np.median(tiempos)
    tiempos = tiempos[np.abs(tiempos - med) < 20 * 60 * 1000]           # descarta horas imposibles
    dif = np.diff(tiempos)
    dif = dif[(dif > 1000) & (dif < 1500)]
    periodo = float(np.median(dif)) if len(dif) else 1232.0
    t0 = tiempos[0]
    filas = int(round((tiempos[-1] - t0) / periodo)) + 1
    canales, puestos = {}, Counter()
    validos = set(tiempos.tolist())
    for apid, ms, mcu, q, datos in trozos:
        if ms not in validos or mcu > 182:
            continue
        f = int(round((ms - t0) / periodo))
        img = canales.setdefault(apid, np.zeros((filas * 8, 1568), np.uint8))
        for j, b in enumerate(_decodificar_mcus(datos, q, tablas)):
            x = (mcu + j) * 8
            img[f * 8:f * 8 + 8, x:x + 8] = b
            puestos[apid] += 1
    rutas = []
    for apid, img in sorted(canales.items()):
        if rotar:
            img = img[::-1, ::-1]
        canales[apid] = img
        r = os.path.join(carpeta, "meteor_apid%d.png" % apid)
        Image.fromarray(img).save(r)
        rutas.append(r)
    comp = None
    if 64 in canales and 65 in canales:
        rojo = canales.get(66, canales[65])
        comp = np.dstack([rojo, canales[65], canales[64]])
        hay = [c > 0 for c in (rojo, canales[65], canales[64])]
        parcial = ~(hay[0] & hay[1] & hay[2])                    # donde falta un canal: gris con el que si llego
        gris = np.maximum(np.maximum(rojo, canales[65]), canales[64])
        comp[parcial] = gris[parcial][:, None]
        r = os.path.join(carpeta, "meteor_color.png")
        Image.fromarray(comp).save(r)
        rutas.insert(0, r)
    cobertura = {a: round(100.0 * n / (filas * 196), 1) for a, n in puestos.items()}
    log("imagen: %d lineas; cobertura por canal %s" % (filas * 8, cobertura))
    return cobertura, rutas


def decodificar(ruta, carpeta, rotar=False, log=print, progreso=lambda p: None):
    """Decodifica una grabacion I/Q. Devuelve un resumen; las imagenes quedan en 'carpeta'."""
    res = {"modulacion": None, "tramas": 0, "cobertura": {}, "imagenes": [], "motivo": ""}
    for rs in (72000, 80000):
        I, Q, info = demodular(ruta, rs, log=log, progreso=progreso)
        if I is not None:
            break
    if I is None:
        res["motivo"] = info["motivo"]
        return res
    res.update(info, modulacion="OQPSK %d" % rs)
    tramos = _tramos_de_fase(I, Q, log, lambda p: progreso(0.6 + 0.2 * p))
    if not tramos:
        res["motivo"] = "hay modulacion, pero la señal es demasiado debil: ningun sincronismo de trama"
        return res
    tramas, probadas = _tramas_por_tramos(I, Q, tramos, log, lambda p: progreso(0.8 + 0.15 * p))
    res["tramas"], res["tramas_probadas"] = len(tramas), probadas
    if not tramas:
        res["motivo"] = "hay sincronismo, pero ninguna trama pasa Reed-Solomon (señal demasiado debil)"
        return res
    os.makedirs(carpeta, exist_ok=True)
    res["cobertura"], res["imagenes"] = _imagenes(list(_paquetes(tramas)), carpeta, rotar, log)
    progreso(1.0)
    return res


# ---------------------------------------------------------------- lo que usa la app
NORADS = {59051: "METEOR M2-4", 57166: "METEOR M2-3"}


def es_meteor(norad, nombre=""):
    return int(norad) in NORADS or "METEOR" in str(nombre).upper()


def frecuencia_en_nombre(nombre):
    """MHz de sintonia si el grabador la puso en el nombre (..._137900kHz_...)."""
    m = re.search(r"_(\d{5,7})kHz(?=[_.])", nombre, re.I)
    return int(m.group(1)) / 1000 if m else None


def satelite_en_nombre(nombre):
    m = re.search(r"METEOR[-_ ]?M?[-_ ]?N?2[-_ ]([34])(?!\d)", nombre, re.I)
    if not m:
        return None
    norad = 59051 if m.group(1) == "4" else 57166
    return {"norad": norad, "satelite": NORADS[norad], "freq_mhz": frecuencia_en_nombre(nombre) or 137.9}


def veredicto(res):
    if not res:
        return "METEOR: SIN DECODIFICAR (falta la grabación I/Q ancha o falló el proceso)"
    if res.get("imagenes"):
        return "METEOR: IMAGEN LRPT DECODIFICADA (%d tramas, %.0f %% de la imagen)" % (
            res["tramas"], max(res["cobertura"].values()))
    if not res.get("modulacion"):
        return "METEOR: NO APARECE LA MODULACIÓN LRPT"
    return "METEOR: SEÑAL LRPT PRESENTE, DEMASIADO DÉBIL PARA UNA IMAGEN"


def cascada(ruta, png, titulo):
    """Cascada de toda la I/Q (frecuencia respecto a la sintonia, tiempo hacia abajo)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    wav = _Wav(ruta)
    n, filas = 2048, 600
    w = np.hanning(n)
    s = np.zeros((filas, n))
    for k in range(filas):
        i = k * (wav.n // filas)
        z = wav.leer(i, i + n * 16)
        m = len(z) // n
        if m:
            s[k] = np.fft.fftshift(np.mean(np.abs(np.fft.fft(z[:m * n].reshape(m, n) * w, axis=1)) ** 2, axis=0))
    d = 10 * np.log10(s + 1e-9)
    d -= np.percentile(d, 20)
    fig, ax = plt.subplots(figsize=(12, 9))
    ax.imshow(d, aspect="auto", extent=[-wav.fs / 2000, wav.fs / 2000, wav.n / wav.fs, 0], vmin=-2, vmax=20, cmap="magma")
    ax.set_xlabel("kHz respecto a la sintonía")
    ax.set_ylabel("segundos")
    ax.set_title(titulo, fontsize=10)
    fig.tight_layout()
    fig.savefig(png, dpi=100)
    plt.close(fig)


if __name__ == "__main__":
    import json
    import sys
    print(json.dumps(decodificar(sys.argv[1], sys.argv[2], rotar=len(sys.argv) > 3), indent=1))
