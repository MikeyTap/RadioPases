# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Imagenes SSDV de cualquier satelite (9600 Bd G3RUH, o dentro de tramas ya comprobadas).

Un paquete SSDV con correccion empieza en 0x55 0x66, lleva el indicativo, y termina en CRC32 + 32 bytes de Reed-Solomon.
La formula vale para el paquete normal de 256 bytes y para los acortados (KOSTKA usa 196). Solo se dibuja lo que pasa el
CRC32; lo que no llega queda gris. No se rellena ni se retoca nada."""
import collections, zlib
from pathlib import Path
import numpy as np
from scipy.signal import fftconvolve, firwin, resample_poly
from . import acumula, paralelo, rs_ccsds

FS, U = 48000, 4
FU = FS * U
SINC = b"\x55\x66"
LARGOS = (196, 256)                                       # bytes por paquete que se prueban en la señal
CALIDAD = (1, 14, 29, 43, 50, 71, 86, 100)                # calidad JPEG segun el indicador SSDV


class Formato:
    """Como viene el paquete: indicativo (6 primeros bytes), largo total y si lleva bits de relleno (HDLC)."""
    def __init__(self, cab, largo, relleno=True):
        self.cab, self.L, self.relleno = bytes(cab), largo, relleno
        self.nb = (largo + 2) * 8
        self.patron = np.array([(c >> i) & 1 for c in self.cab for i in range(8)], np.float32) * 2 - 1


def indicativo(cab):
    """Indicativo en base 40 de la cabecera SSDV, o '' si no es valido."""
    v = int.from_bytes(cab[2:6], "big")
    if not 0 < v <= 0xF423FFFF:
        return ""
    out = ""
    while v:
        c = v % 40; v //= 40
        out += "-" if c == 0 else chr(ord("0") + c - 1) if c <= 10 else "-" if c <= 13 else chr(ord("A") + c - 14)
    return out


def _portadora(x):
    n = 1 << 16
    s = np.abs(np.fft.fft(x ** 2, n)) ** 2; df = FS / n; f = np.arange(-400, 401, df)
    return float(f[np.argmax(s[np.round((2 * f + 4800) / df).astype(int) % n] + s[np.round((2 * f - 4800) / df).astype(int) % n])])


def _descifrar(v):
    """Valores blandos de los simbolos -> bits descifrados (G3RUH + NRZI)."""
    niv = (v[1:] * v[:-1] > 0).astype(np.uint8)
    d = niv.copy(); d[12:] ^= niv[:-12]; d[17:] ^= niv[:-17]
    s = np.ones_like(d); s[1:] = 1 ^ d[1:] ^ d[:-1]
    return s


def _simbolos(m, pos):
    i = pos.astype(int); f = pos - i
    return (m[i] * (1 - f) + m[i + 1] * f) * ((-1j) ** (np.arange(len(i)) % 4))


def _fase(r, ventana):
    return np.real(r * np.exp(-0.5j * np.unwrap(np.angle(fftconvolve(r * r, ventana, "same")))))


def _cabeceras(x, f):
    """Lectura rapida de un bloque: {muestra donde empieza una cabecera de paquete: aciertos}."""
    y = resample_poly(x, U, 1); t = np.arange(len(y)) / FU; T = FU / 9600.0
    k = np.arange(-int(T), int(T) + 1); h = np.cos(np.pi * k / (2 * T))
    hallados = {}
    for fc in sorted({round(_portadora(x)), 0, 60}):
        m = fftconvolve(y * np.exp(-2j * np.pi * fc * t), h, "same")
        for tau in np.arange(0.0, T, T / 8):
            pos = tau + np.arange(int((len(m) - tau - 2) / T)) * T
            s = _descifrar(_fase(_simbolos(m, pos), np.ones(48) / 48))
            c = fftconvolve(s.astype(np.float32) * 2 - 1, f.patron[::-1], "valid")
            for p in np.flatnonzero(c >= len(f.patron) - 12.5):          # hasta 6 bits mal
                m48 = int(pos[p] / U)
                if c[p] > hallados.get(m48, 0):
                    hallados[m48] = float(c[p])
    return hallados


def _agrupar(hallados):
    pos = []
    for m in sorted(hallados):
        if not pos or m - pos[-1] > 0.1 * FS:
            pos.append(m)
        elif hallados[m] > hallados[pos[-1]]:
            pos[-1] = m
    return [p for p in pos if any(q != p and abs(q - p) < 2 * FS for q in pos)]      # las imagenes llegan en tren


def _quitar_relleno(bits, conf, f):
    if not f.relleno:
        return list(bits[:f.nb]), list(conf[:f.nb])
    out, oc, unos, i = [], [], 0, 0
    while i < len(bits) and len(out) < f.nb:
        b = bits[i]; out.append(b); oc.append(conf[i])
        if b:
            unos += 1
            if unos == 5:
                i += 1; unos = 0
        else:
            unos = 0
        i += 1
    return out, oc


def _leer(v, fijo, f):
    """(paquete de f.L bytes sin corregir, confianza por byte) o None."""
    s = _descifrar(v)
    tope = int(f.nb * 1.2)
    if len(s) < tope:
        return None
    c = np.correlate(s[30:450].astype(np.float32) * 2 - 1, f.patron, "valid"); j = int(np.argmax(c))
    if c[j] < len(f.patron) - 16:
        return None
    p = 30 + j; r = np.abs(v); r = r / (np.median(r) + 1e-9)
    rel = r[:len(s)].copy()
    for d in (-1, 1, -12, -11, -13, -17, -16, -18):        # un error se copia a estas posiciones al descifrar
        rel = np.minimum(rel, np.roll(r, -d)[:len(s)])
    bits, conf = _quitar_relleno(s[p:p + tope].tolist(), rel[p:p + tope].tolist(), f)
    if len(bits) < f.nb:
        return None
    by = bytearray(np.packbits(np.array(bits, np.uint8), bitorder="little").tobytes()[:f.L])
    cf = np.array(conf).reshape(-1, 8).min(axis=1)[:f.L]
    by[:len(fijo)] = fijo; cf[:len(fijo)] = 99
    return bytes(by), cf


def _verificar(p):
    L = len(p)
    return p[:2] == SINC and zlib.crc32(p[1:L - 36]) & 0xffffffff == int.from_bytes(p[L - 36:L - 32], "big")


def _corregir(p, conf, borrados=(0, 6, 12, 18, 24, 28, 31)):
    """(paquete con CRC32 correcto, bytes corregidos) o None. 'conf': mas bajo = mas dudoso."""
    L = len(p)
    if _verificar(p):
        return p, 0
    orden = [int(i) + 255 - (L - 1) for i in np.argsort(conf[1:L])]
    bloque = bytes(256 - L) + p[1:L]
    for e in borrados:
        r = rs_ccsds.corregir(bloque, orden[:e])
        if r and not any(r[0][:256 - L]):
            q = b"\x55" + r[0][256 - L:]
            if _verificar(q):
                return q, r[1]
    return None


def _recuperar(z, ini, fijo, f):
    """Busca a fondo un paquete que empieza en la muestra 'ini'."""
    dur = f.nb * 1.2 / 9600 + 0.042
    a = max(0, ini - int(0.02 * FS)); x = z[a:a + int(dur * FS)]
    if len(x) < int((dur - 0.04) * FS):
        return None
    x = x / (np.std(x) + 1e-20)
    y = resample_poly(x, U, 1); t = np.arange(len(y)) / FU
    fc0 = _portadora(x); lecturas = []
    for baud in (9598.5, 9600.0, 9597.0, 9601.5):
        T = FU / baud
        formas = []
        for ancho in (1.0, 1.3, 1.6):
            k = np.arange(-int(ancho * T), int(ancho * T) + 1); formas.append(np.cos(np.pi * k / (2 * ancho * T)) ** 2)
        formas += [firwin(161, 0.5 * baud, fs=FU), firwin(129, 0.55 * baud, fs=FU)]
        for fc in (fc0, 60.0, fc0 + 30, fc0 - 30):
            base = y * np.exp(-2j * np.pi * fc * t)
            ms = [fftconvolve(base, h / h.sum(), "same") for h in formas]
            for tau in np.arange(0.0, T, T / 10):
                pos = tau + np.arange(int((len(y) - tau - 2) / T)) * T
                grupo = []
                for m in ms:
                    r = _simbolos(m, pos)
                    for mem in (24, 48, 96):
                        v = _fase(r, np.hanning(2 * mem) / mem); grupo.append(v / (np.std(v) + 1e-9))
                for n, v in enumerate([np.sum(grupo, axis=0)] + grupo):
                    res = _leer(v, fijo, f)
                    if not res:
                        continue
                    if _verificar(res[0]):
                        return res[0], 0
                    a_ = np.minimum(np.abs(v), 2)
                    lecturas.append((float(np.mean(a_) / (np.std(a_) + 1e-9)), res[0], res[1]))
                    if n == 0:
                        ok = _corregir(*res)
                        if ok:
                            return ok
    lecturas.sort(key=lambda q: -q[0])
    for _, p, cf in lecturas[:60]:
        ok = _corregir(p, cf, (0, 10, 18, 26))
        if ok:
            return ok
    for k in (7, 21, 61):                                  # voto byte a byte entre las mejores lecturas
        if not lecturas:
            break
        M = np.array([np.frombuffer(p, np.uint8) for _, p, _ in lecturas[:k]]); voto = np.zeros(f.L, np.uint8); ac = np.zeros(f.L)
        for i in range(f.L):
            c = np.bincount(M[:, i], minlength=256); voto[i] = c.argmax(); ac[i] = c.max() / len(M)
        cf = np.mean([c for _, _, c in lecturas[:k]], axis=0)
        ok = _corregir(voto.tobytes(), ac + 0.15 * np.minimum(cf, 2))
        if ok:
            return ok
    return None


def _de_bloque(x, f):
    return _cabeceras(x / (np.std(x) + 1e-20), f)


def _tarea(z, ini, fijo, f):
    """El trozo que necesita _recuperar para el paquete que empieza en 'ini' (así viaja poco a cada proceso)."""
    a = max(0, ini - int(0.02 * FS))
    return z[a:a + int((f.nb * 1.2 / 9600 + 0.042) * FS)], ini - a, fijo, f


def buscar_paquetes(z, f, log=print, progreso=lambda p: None, nombre="SSDV"):
    """(z: IQ a 48 kS/s centrado en el satelite) -> ({(imagen, numero): (paquete, segundo, corregidos)}, detectados)."""
    z = np.asarray(z, np.complex64); paso, solape = 10 * FS, FS // 4
    hallados = {}
    inicios = range(0, max(1, len(z) - FS), paso)
    bloques = paralelo.repartir(_de_bloque, [(z[a:a + paso + solape], f) for a in inicios])
    for k, (a, de_bloque) in enumerate(zip(inicios, bloques)):
        progreso(0.25 * k / len(inicios))
        for m, c in de_bloque.items():
            hallados[a + m] = max(c, hallados.get(a + m, 0))
    posiciones = _agrupar(hallados)
    if not posiciones:
        return {}, 0
    log(f"{nombre}: {len(posiciones)} paquete(s) de imagen detectados; verificando (puede tardar varios minutos)")
    paquetes, hechos = {}, set()

    def guardar(ini, p, corr):
        paquetes[(p[6], int.from_bytes(p[7:9], "big"))] = (p, round(ini / FS, 3), corr); hechos.add(ini)

    primera = paralelo.repartir(_recuperar, [_tarea(z, ini, f.cab, f) for ini in posiciones])
    for k, (ini, r) in enumerate(zip(posiciones, primera)):
        progreso(0.25 + 0.4 * k / len(posiciones))
        if r:
            guardar(ini, *r)
    # segunda vuelta: con la imagen ya identificada se conoce el numero de imagen, el tamaño y el numero de paquete
    # (por el instante). Son solo una ayuda para corregir: el CRC32 decide.
    pendientes = [i for i in posiciones if i not in hechos]
    orden = sorted((n, seg) for (_, n), (_, seg, _) in paquetes.items())
    pasos = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(orden, orden[1:]) if b[0] > a[0] and b[1] > a[1]]
    paso_s = float(np.median(pasos)) if pasos else f.nb * 1.2 / 9600
    segunda = []
    for ini in pendientes:
        if not paquetes:
            break
        (img, num), (p, seg, _) = min(paquetes.items(), key=lambda q: abs(q[1][1] - ini / FS))
        n = num + int(round((ini / FS - seg) / paso_s))
        if not 0 <= n < 65536 or (img, n) in paquetes:
            continue
        segunda.append((ini, _tarea(z, ini, f.cab + bytes([img]) + n.to_bytes(2, "big") + p[9:12], f)))
    for k, ((ini, _), r) in enumerate(zip(segunda, paralelo.repartir(_recuperar, [t for _, t in segunda]))):
        progreso(0.65 + 0.35 * k / len(segunda))
        if r:
            guardar(ini, *r)
    return paquetes, len(posiciones)


def en_tramas(tramas):
    """{(imagen, numero): (paquete, segundo, 0)} de los paquetes SSDV que van dentro de tramas ya comprobadas."""
    out = {}
    for seg, d in tramas:
        o = d.find(SINC)
        while 0 <= o:
            for L in range(min(256, len(d) - o), 99, -1):
                p = d[o:o + L]
                if _verificar(p) and indicativo(p[:6]):
                    out[(p[6], int.from_bytes(p[7:9], "big"))] = (p, seg, 0)
                    break
            o = d.find(SINC, o + 1)
    return out


def armar(paquetes):
    """({numero: paquete}) de UNA imagen -> (matriz RGB, bloques dibujados, bloques totales)."""
    from . import so127 as SS                             # import tardio: so127 importa a quien nos usa
    from PIL import Image
    import io
    primero = next(iter(paquetes.values()))
    ancho, alto = primero[9] * 16, primero[10] * 16; mw = ancho // 16; total = mw * (alto // 16)
    q = CALIDAD[((primero[11] >> 3) & 7) ^ 4]
    b = io.BytesIO(); Image.new("RGB", (16, 16)).save(b, "JPEG", quality=q); tablas = Image.open(io.BytesIO(b.getvalue())).quantization
    ql, qc = (np.array(tablas[i], float).reshape(8, 8) for i in (0, 1))
    H, _ = SS._tablas_jpeg(); HT = {k: SS._construir(*v) for k, v in H.items()}
    M = np.array([[(np.sqrt(1 / 8) if u == 0 else np.sqrt(2 / 8)) * np.cos((2 * x + 1) * u * np.pi / 16) for x in range(8)] for u in range(8)])
    Y = np.full((alto, ancho), 128.0); Cb = np.full((alto // 2, ancho // 2), 128.0); Cr = Cb.copy(); hechos = set()
    for n in sorted(paquetes):
        p = paquetes[n]; off = p[12]; idx = (p[13] << 8) | p[14]
        if off == 0xFF:
            continue
        data = p[15:len(p) - 36][off:]
        sig = paquetes.get(n + 1); L = len(p)
        if sig is not None:                                # el final del ultimo bloque viaja en el paquete siguiente
            data += sig[15:len(sig) - 36][:len(sig) - 51 if sig[12] == 0xFF else sig[12]]
        bits = SS._Bits(data, 0); pred = [0, 0, 0]; k = 0
        try:
            while idx + k < total:
                m = []
                for j, comp in enumerate((0, 0, 0, 0, 1, 1)):
                    ci = 0 if j < 4 else j - 3
                    s = bits.huff(HT[(0, comp)]); pred[ci] += SS._ext(bits.leer(s), s) if s else 0
                    c = np.zeros(64); c[0] = pred[ci]; i = 1
                    while i < 64:
                        rs = bits.huff(HT[(1, comp)]); r, s = rs >> 4, rs & 15
                        if s == 0:
                            if r == 15:
                                i += 16; continue
                            break
                        i += r
                        if i > 63:
                            raise ValueError
                        c[SS.ZZ[i]] = SS._ext(bits.leer(s), s); i += 1
                    m.append(c)
                idct = lambda v, t: M.T @ (v.reshape(8, 8) * t) @ M
                f, col = divmod(idx + k, mw)
                for j in range(4):
                    yy, xx = f * 16 + (j // 2) * 8, col * 16 + (j % 2) * 8; Y[yy:yy + 8, xx:xx + 8] = idct(m[j], ql) + 128
                Cb[f * 8:f * 8 + 8, col * 8:col * 8 + 8] = idct(m[4], qc) + 128; Cr[f * 8:f * 8 + 8, col * 8:col * 8 + 8] = idct(m[5], qc) + 128
                hechos.add(idx + k); k += 1
        except (SS._Fin, ValueError):
            pass
    Cb = np.kron(Cb, np.ones((2, 2))); Cr = np.kron(Cr, np.ones((2, 2)))
    rgb = np.stack([Y + 1.402 * (Cr - 128), Y - 0.344136 * (Cb - 128) - 0.714136 * (Cr - 128), Y + 1.772 * (Cb - 128)], -1)
    return np.clip(rgb, 0, 255).astype(np.uint8), len(hechos), total


def guardar(paquetes, detectados, carpeta, rel, log=print, nombre="SSDV", etiqueta="imagen"):
    """Dibuja y guarda las imagenes de unos paquetes comprobados. 'rel' convierte una ruta en la que usa la app."""
    from PIL import Image
    carpeta = Path(carpeta); carpeta.mkdir(parents=True, exist_ok=True)
    for viejo in carpeta.iterdir():
        if viejo.suffix in (".png", ".bin"):
            viejo.unlink()
    por_imagen = collections.defaultdict(dict)
    for (img, n), v in paquetes.items():
        por_imagen[img][n] = v
    imagenes = []
    for img, ps in sorted(por_imagen.items()):
        for n, v in ps.items():
            (carpeta / f"ssdv_img{img:02d}_{n:03d}.bin").write_bytes(v[0])
        try:
            rgb, bloques, total = armar({n: v[0] for n, v in ps.items()})
        except (ValueError, KeyError, IndexError):
            log(f"{nombre}: imagen {img}: los paquetes se guardaron pero no se pudieron dibujar")
            continue
        def dibujo(matriz, destino):
            Image.fromarray(matriz).resize((matriz.shape[1] * 3, matriz.shape[0] * 3), Image.NEAREST).save(destino)
            return rel(destino)
        ruta = carpeta / f"{etiqueta}_{img:02d}.png"
        dibujo(rgb, ruta)
        uno = next(iter(ps.values()))[0]
        todos, pases = acumula.sumar(carpeta, f"ssdv:{indicativo(uno[:6])}:{img}:{uno[9]}x{uno[10]}", {n: v[0][:-32] + bytes(32) for n, v in ps.items()})   # sin la paridad: no la cubre el CRC
        sumada = None
        if pases > 1:                                     # la imagen se completa con pases cercanos, rotulado
            try:
                rgb2, b2, t2 = armar(todos)
                sumada = {"pases": pases, "paquetes": len(todos), "bloques": b2, "total": t2,
                          "archivo": dibujo(rgb2, carpeta / f"{etiqueta}_{img:02d}_sumada.png")}
            except (ValueError, KeyError, IndexError):
                pass
        imagenes.append({"id": img, "indicativo": indicativo(next(iter(ps.values()))[0][:6]), "ancho": rgb.shape[1], "alto": rgb.shape[0],
                         "paquetes": len(ps), "numeros": sorted(ps), "con_rs": sum(v[2] > 0 for v in ps.values()), "bloques": bloques,
                         "total": total, "segundo": min(v[1] for v in ps.values()), "archivo": rel(ruta), **({"sumada": sumada} if sumada else {})})
    log(f"{nombre}: {sum(i['paquetes'] for i in imagenes)} de {max(detectados, len(paquetes))} paquetes con CRC32 correcto")
    return {"imagenes": imagenes, "detectados": max(detectados, len(paquetes))}
