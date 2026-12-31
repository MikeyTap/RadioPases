# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
# Formato adaptado de AMSAT EA (CC BY 4.0), modificado, y de HADESx-Decoder de N6RFM (MIT). Ver CREDITOS.md.
# Imagen: formato SSDV de Philip Heron (fsphil).
"""SO-127 (HADES-SA / SpinnyONE, AMSAT-EA): imagenes SSDV, telemetria y voz por FSK 800 Bd desde la IQ.

Senal: tonos separados 1600 Hz (el grave vale 1), sincronia BF35, byte de largo y byte tipo/direccion. Cada tono es una
portadora continua, asi que ademas de comparar energias se demodula de forma coherente (menos bits errados).
- Imagen (tipo 10): paquete SSDV, se acepta solo si el CRC32 cierra, tal cual o despues de Reed-Solomon (con borrados).
  Salen en fila cada 2,71 s, y se intentan todas las posiciones de esa rejilla aunque no se vea la sincronia.
- Telemetria (so127_tm): solo con CRC-16 correcto, sin cambiar bits.
- Voz (so127_voz): no tiene comprobacion.
La cuantizacion de la imagen se supone de calidad maxima: el brillo y el color pueden variar.
Si a 800 Bd no sale nada se prueba el modo de 200 Bd (solo telemetria; no comprobado con senal real).
rastrear() y buscar_paquetes() reciben un Modo: hades.py los usa para UNNE-1B y HADES-L."""
import collections
import csv
import io
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path
import numpy as np
from scipy.signal import fftconvolve, welch
from scipy.ndimage import uniform_filter1d
from . import acumula, config as C, rs_ccsds, so127_tm as TM, so127_voz as VOZ, publicar_voz
from .audio import leer_iq

FS = 48000
BAUD = 800
SEP = 1600.0
SPS = FS // BAUD                                    # 60 muestras por simbolo
SATELITES = {68446: {"nombre": "SO-127 (HADES-SA)", "alias": ("HADESSA", "SPINNYONE", "SO127", "HADESSASPINNYONE"), "f_hz": 436_875_000}}
VENTANA_S, SALTO_S = 4.5, 1.5                       # en alguna ventana cabe entero cualquier paquete (hasta ~3 s)
BUSCA_HZ = 6000.0                                   # desfase de sintonia/Doppler que se acepta
RELOJ_MIN = 8.0                                     # el reloj de 800 Bd debe sobresalir estas veces para decir que habia señal
UMBRAL = 8.0                                        # pareja de tonos / mediana de parejas (veces) para mirar la ventana
PERIODO_SSDV = 2.71                                 # s entre paquetes de imagen seguidos
SYNC = "1011111100110101"                           # BF35
ANCHO, ALTO = 320, 240


@dataclass(frozen=True)
class Modo:
    """Como transmite un satelite de la familia HADES."""
    baud: int
    sep: float
    direccion: int
    largos: dict                    # tipo -> bytes desde tipo/direccion hasta el CRC inclusive
    con_largo: bool = True          # byte de largo entre la sincronia y el tipo
    voz_tipo: int = 11
    umbral: float = UMBRAL          # pareja de tonos / mediana para mirar una ventana
    margen: float = 0.0             # Hz que puede variar la separacion real respecto de sep

    @property
    def sps(self):
        return FS // self.baud

    @property
    def ventana_s(self):            # cabe entero el paquete de telemetria mas largo
        return max(VENTANA_S, 1800 / self.baud) if self.baud < BAUD else VENTANA_S


SA = Modo(BAUD, SEP, TM.DIRECCION, TM.LARGOS)
# a 200 Bd los paquetes son cortos frente a la ventana: se mira con un umbral menor (el CRC decide)
# a 200 Bd la separacion oficial es 1125 Hz, pero en grabaciones reales se midieron 1160 a 1200
SA200 = (Modo(200, 1600.0, TM.DIRECCION, TM.LARGOS, umbral=3.5), Modo(200, 1160.0, TM.DIRECCION, TM.LARGOS, umbral=3.5, margen=60.0))
IMG200_S = 10.1                                     # duracion de un paquete de imagen a 200 Bd


def es_so127(norad, nombre=""):
    if int(norad) in SATELITES:
        return int(norad)
    n = "".join(ch for ch in str(nombre or "").upper() if ch.isalnum())
    return next((k for k, v in SATELITES.items() if n and any(a in n for a in v["alias"])), None)


def _tonos(x, sep=SEP, margen=0.0):
    """(grave, agudo, puntaje) de la pareja de tonos separados sep (+-margen) con mas energia, o None."""
    f, P = welch(x, FS, nperseg=1 << 14, return_onesided=False)
    f = np.fft.fftshift(f); P = np.fft.fftshift(P); k = np.abs(f) < BUSCA_HZ; f, P = f[k], P[k]
    paso = f[1] - f[0]; mejor = None
    for d in range(int(round((sep - margen) / paso)), int(round((sep + margen) / paso)) + 1):
        if d >= len(P):
            break
        suma = P[:-d] + P[d:]; i = int(np.argmax(suma))
        if mejor is None or suma[i] > mejor[0]:
            mejor = (suma[i], i, d, np.median(suma))
    if mejor is None:
        return None
    v, i, d, med = mejor
    return float(f[i]), float(f[i + d]), float(v / (med + 1e-30))


def _crc_ok(p):
    return zlib.crc32(p[1:220]) & 0xFFFFFFFF == int.from_bytes(p[220:224], "big")


SYN = np.array([1.0 if c == "1" else -1.0 for c in SYNC])


def _blandos(x, lo, hi, desvios=(0.0,), largos=(720, 1200), mezcla=(), sps=SPS):
    """Decisiones blandas (positivo = 1 = tono grave): por energia y coherentes (fase seguida con ventanas cortas)."""
    n = np.arange(len(x)); fino = []
    for f in (lo, hi):                              # la linea de cada tono, afinada
        X = np.abs(np.fft.fft(x * np.exp(-2j * np.pi * f * n / FS), 1 << 19)); fr = np.fft.fftfreq(1 << 19, 1 / FS); m = np.abs(fr) < 12
        fino.append(f + float(fr[m][np.argmax(X[m])]))
    caja = np.ones(sps) / sps
    suave = lambda m, L: uniform_filter1d(uniform_filter1d(m.real, L), L) + 1j * uniform_filter1d(uniform_filter1d(m.imag, L), L)
    for df in desvios:
        base = [x * np.exp(-2j * np.pi * (f + df) * n / FS) for f in fino]
        M = [fftconvolve(m, caja, "same") for m in base]
        energia = np.abs(M[0]) ** 2 - np.abs(M[1]) ** 2
        for L in tuple(largos) + tuple(mezcla):
            P = [suave(m, L) for m in base]
            C0, C1 = [np.real(m * np.conj(p)) / (np.abs(p) + 1e-12) for m, p in zip(M, P)]
            s = C0 - C1
            if L in mezcla:
                am = np.abs(M[0]) - np.abs(M[1]); s = s / (np.std(s) + 1e-12) + am / (np.std(am) + 1e-12)
            yield s
        yield energia


def _bits1(v):
    return bin(v).count("1")


def _cabeceras(v, modo=SA):
    """(posicion tras la sincronia, tipo, largo, aciertos de sincronia) en una fila de simbolos blandos.

    Con byte de largo, la posicion es la de ese byte; sin el (UNNE-1B), la del byte de tipo."""
    c = np.correlate(np.sign(v), SYN, "valid")
    for j in np.flatnonzero(c >= 14):               # hasta 1 bit errado en la sincronia
        a = j + 16
        if a + 16 > len(v):
            continue
        largo, tipo = (int(b) for b in np.packbits(v[a:a + 16] > 0))
        if modo.con_largo:
            for t, L in modo.largos.items():
                if _bits1(largo ^ L) + _bits1(tipo ^ ((t << 4) | modo.direccion)) <= 1:
                    if a + 8 * (1 + L) <= len(v):
                        yield a, t, L, int(c[j])
                    break
        else:
            for t, L in modo.largos.items():           # varios tipos pueden quedar a un bit: decide el CRC
                if _bits1(largo ^ ((t << 4) | modo.direccion)) <= 1 and a + 8 * L <= len(v):
                    yield a, t, L, int(c[j])
            # la voz si lleva byte de largo (0x25) delante del tipo
            if _bits1(largo ^ 0x25) + _bits1(tipo ^ ((modo.voz_tipo << 4) | modo.direccion)) <= 1:
                yield a, modo.voz_tipo, 37, int(c[j])


def _ssdv(v, vistos, borrados=(0, 10, 18, 26)):
    """(paquete de 224 B, bytes corregidos, borrados usados) de 252 x 8 simbolos tras la sincronia, o None."""
    por = np.packbits(v[:2016] > 0).tobytes()
    p = b"\x55\x66\xbf\x35\xfb" + por[1:252]           # 0x55 0x66 BF35 FB + los 251 bytes del paquete
    if _crc_ok(p):
        return p[:224], 0, 0
    bloque = p[1:256]
    if bloque in vistos:
        return None
    vistos.add(bloque)
    dudoso = np.abs(v[:2016]).reshape(252, 8).min(axis=1)
    peor = [int(k) + 3 for k in np.argsort(dudoso) if 5 <= k + 3 < 255]
    for e in borrados:
        r = rs_ccsds.corregir(bloque, peor[:e])
        if r:
            q = b"\x55" + r[0]
            if q[1:5] == b"\x66\xbf\x35\xfb" and _crc_ok(q):
                return q[:224], r[1], e
    return None


def _ventana(z, a, n):
    x = np.asarray(z[max(0, a):max(0, a) + n], dtype=np.complex64)
    return x / (np.std(x) + 1e-20)


def rastrear(z, log=print, progreso=lambda p: None, modo=SA, nombre="SO-127"):
    """Recorre la IQ por ventanas. Devuelve {ssdv: {paquete: (segundo, corregidos)}, tm: {cuerpo: segundo},
    pos_ssdv: [segundos], voz: [segundos], activas: n}."""
    ssdv, tm, vistos, pos_ssdv, voz = {}, {}, set(), [], []
    fuertes = []
    sps = modo.sps; escala = sps / SPS; paso = max(1, sps // 15)
    ssdv_si = modo is SA                            # las imagenes solo van en el modo de 800 Bd de SO-127
    activas = 0; largo = int(modo.ventana_s * FS); salto = int(SALTO_S * modo.ventana_s / VENTANA_S * FS)
    inicios = list(range(0, max(1, len(z) - FS), salto))
    for h, ini in enumerate(inicios):
        progreso(0.75 * (h + 1) / len(inicios))
        x = _ventana(z, ini, largo)
        if len(x) < FS:
            continue
        t = _tonos(x, modo.sep, modo.margen)
        if not t or t[2] < modo.umbral:
            continue
        activas += 1
        fuertes.append((t[2], ini, t[0], t[1]))
        hechos = set()                                  # (tipo, instante) ya resueltos en esta ventana
        for s in _blandos(x, t[0], t[1], largos=(int(720 * escala), int(1200 * escala)), sps=sps):
            for fase in range(0, sps, paso):
                v = s[fase::sps]
                for a, tipo, L, sy in _cabeceras(v, modo):
                    seg = ini / FS + (fase + (a - 16) * sps) / FS
                    clave = (tipo, round(seg * 4))
                    if clave in hechos:
                        continue
                    if tipo == 10 and ssdv_si:
                        if sy == 16:
                            pos_ssdv.append(seg)
                        r = _ssdv(v[a:], vistos, borrados=(0,))
                        if r:
                            ssdv.setdefault(r[0], (round(seg, 2), r[1])); hechos.add(clave)
                    elif tipo == modo.voz_tipo and (L == 37):
                        if sy >= 15:
                            voz.append(seg); hechos.add(clave)
                    elif tipo != 13 or not modo.con_largo:
                        ini_c = a + 8 if modo.con_largo else a
                        cuerpo = np.packbits(v[ini_c:ini_c + 8 * L] > 0).tobytes()
                        cuerpo = bytes([(tipo << 4) | modo.direccion]) + cuerpo[1:]
                        if TM.abrir(cuerpo):
                            tm.setdefault(cuerpo, round(seg, 2)); hechos.add(clave)
        log(f"{nombre}: ventana en {ini / FS:.0f} s · {len(ssdv)} de imagen, {len(tm)} de telemetría")
    return {"ssdv": ssdv, "tm": tm, "pos_ssdv": pos_ssdv, "voz": voz, "activas": activas, "vistos": vistos, "fuertes": fuertes}


def _rejilla(z, r, progreso=lambda p: None):
    """Intenta cada posicion de la rejilla de 2,71 s alrededor de donde se vieron paquetes de imagen."""
    anclas = [s for s, _ in r["ssdv"].values()] or r["pos_ssdv"]
    if not anclas:
        return
    fase0 = float(np.angle(np.mean(np.exp(2j * np.pi * np.array(anclas) / PERIODO_SSDV))) / (2 * np.pi) * PERIODO_SSDV) % PERIODO_SSDV
    vistas = anclas + r["pos_ssdv"]
    desde = max(0.0, min(vistas) - 8 * PERIODO_SSDV); hasta = min(len(z) / FS - 2.7, max(vistas) + 16 * PERIODO_SSDV)
    huecos = [fase0 + k * PERIODO_SSDV for k in range(int((desde - fase0) / PERIODO_SSDV), int((hasta - fase0) / PERIODO_SSDV) + 1)]
    huecos = [t for t in huecos if t > 0.15 and not any(abs(t - s) < 1.0 for s, _ in r["ssdv"].values())]
    for i, t in enumerate(huecos):
        progreso(0.75 + 0.2 * (i + 1) / len(huecos))
        x = _ventana(z, int((t - 0.15) * FS), int(2.9 * FS))
        tn = _tonos(_ventana(z, int(t * FS), int(2.6 * FS)))
        if len(x) < int(2.7 * FS) or not tn or tn[2] < 4:
            continue
        r_ = None
        for s in _blandos(x, tn[0], tn[1], desvios=(0.0, -6.0, 6.0), largos=(720, 480, 1200, 360), mezcla=(960,)):
            cands = []
            for fase in range(0, SPS, 3):
                v = s[fase::SPS]; ini = v[:320]
                c = np.correlate(np.sign(ini), SYN, "valid")
                for j in np.flatnonzero(c >= 10):          # la posicion se conoce: se tolera una sincronia sucia
                    w = float(np.dot(ini[j:j + 16], SYN)) / (np.mean(np.abs(ini[j:j + 16])) + 1e-12)
                    cands.append((w, fase, int(j)))
            for _, fase, j in sorted(cands, reverse=True)[:5]:
                v = s[fase + (j + 16) * SPS::SPS]
                if len(v) >= 2016:
                    r_ = _ssdv(v, r["vistos"])
                    if r_:
                        break
            if r_:
                r["ssdv"].setdefault(r_[0], (round(t, 2), r_[1] or r_[2])); break


def _voz(z, posiciones, progreso=lambda p: None, modo=SA):
    """[[carga de 35 bytes o None, ...] por mensaje], [segundo de inicio de cada mensaje]."""
    sps = modo.sps; escala = sps / SPS
    dur = 320 / modo.baud                           # un paquete de voz son 320 simbolos
    tipo_voz = (modo.voz_tipo << 4) | modo.direccion
    grupos = []
    for t in sorted(posiciones):
        if grupos and t - grupos[-1][-1] < 8 * escala:
            grupos[-1].append(t)
        else:
            grupos.append([t])
    out, inicios = [], []
    for g in grupos:
        ref = g[0]
        if len({round((t - ref) / dur) for t in g}) < 3:
            continue
        cargas = {}
        for k in range(-20, int((g[-1] - ref) / dur) + 12):
            t = ref + k * dur
            a = int((t - 1.5 * dur) * FS)
            if a < 0 or a + int(4 * dur * FS) > len(z):
                continue
            x = _ventana(z, a, int(4 * dur * FS)); tn = _tonos(_ventana(z, int(a - 1.25 * dur * FS), int(6 * dur * FS)), modo.sep, modo.margen)
            if not tn:
                continue
            mejor = None
            for s in _blandos(x, tn[0], tn[1], largos=(int(720 * escala), int(1200 * escala)), sps=sps):
                esc = np.std(s) + 1e-12
                for o in range(-8 * sps, 8 * sps + 1, max(1, int(8 * escala))):     # +-8 simbolos alrededor del sitio esperado
                    v = s[int(1.5 * dur * FS) + o::sps][:320]
                    if len(v) < 320:
                        continue
                    sy = float(np.dot(np.sign(v[:16]), SYN)); l_, t_ = (int(b) for b in np.packbits(v[16:32] > 0))
                    mal = _bits1(l_ ^ 0x25) + _bits1(t_ ^ tipo_voz)
                    nota = sy - 2 * mal + 4 * float(np.mean(np.abs(v))) / esc
                    if mejor is None or nota > mejor[0]:
                        mejor = (nota, sy, mal, v)
            if mejor and mejor[1] >= 12 and mejor[2] <= 2:
                cargas[k] = np.packbits(mejor[3][40:320] > 0).tobytes()
        if len(cargas) >= 3:
            k0, k1 = min(cargas), max(cargas)
            out.append([cargas.get(k) for k in range(k0, k1 + 1)]); inicios.append(round(ref + k0 * dur, 1))
    progreso(1.0)
    return out, inicios


def reloj_de_simbolos(z, fuertes, baud=BAUD, maximo=20):
    """Cuanto sobresale el reloj de simbolos en las ventanas con dos tonos (veces sobre su entorno).

    Una FSK con datos cambia de tono cada 1/baud segundos y deja una raya en esa frecuencia; dos portadoras sueltas o
    el ruido no. Sirve para decir que habia señal aunque no salga ningun paquete."""
    sps = FS // baud; caja = np.ones(sps) / sps; n = 1 << 18; fr = np.fft.rfftfreq(n, 1 / FS); zona = (fr > baud - 200) & (fr < baud + 200)
    suma, usadas = 0.0, []
    for _, ini, lo, hi in sorted(fuertes, reverse=True):
        if any(abs(ini - u) < VENTANA_S * FS for u in usadas):
            continue
        x = _ventana(z, ini, int(VENTANA_S * FS)); k = np.arange(len(x)) / FS
        m0, m1 = (fftconvolve(x * np.exp(-2j * np.pi * f * k), caja, "same") for f in (lo, hi))
        d = np.abs(np.abs(m0) ** 2 - np.abs(m1) ** 2)
        s = np.abs(np.fft.rfft(d - d.mean(), n)[zona]) ** 2
        suma = suma + s / (np.median(s) + 1e-30); usadas.append(ini)
        if len(usadas) >= maximo:
            break
    if len(usadas) < 3:
        return 0.0
    cerca = np.abs(fr[zona] - baud) < 2.5
    return float(np.max(suma[cerca]) / (np.median(suma) + 1e-30))


def _imagen200(z, r, modo, log=print):
    """Paquetes de imagen a 200 Bd: duran 10 s, mas que la ventana del rastreo, y se buscan aparte.

    Se miran ventanas de 13 s alrededor de donde hubo dos tonos. Solo se acepta un paquete si su CRC32 cierra."""
    sps = modo.sps; largo = int(13 * FS); hallados = []
    momentos = sorted(ini / FS for _, ini, _, _ in r["fuertes"])
    inicios = []
    for t in momentos:
        t0 = max(0.0, t - 2.0)
        if not inicios or t0 - inicios[-1] >= 2.5:
            inicios.append(t0)
    for t0 in inicios:
        if any(t0 > s - 3.0 and t0 < s + IMG200_S - 3.0 for s in hallados):
            continue
        x = _ventana(z, int(t0 * FS), largo)
        tn = _tonos(x, modo.sep, modo.margen)
        if len(x) < int((IMG200_S + 0.2) * FS) or not tn or tn[2] < modo.umbral:
            continue
        cands = []
        for s in _blandos(x, tn[0], tn[1], desvios=(0.0, -3.0, 3.0), largos=(180, 480, 960), mezcla=(240,), sps=sps):
            for fase in range(0, sps, 8):
                v = s[fase::sps]
                c = np.correlate(np.sign(v), SYN, "valid")
                for j in np.flatnonzero(c >= 12):
                    q = int(j) + 16
                    if q + 2016 > len(v) or _bits1(int(np.packbits(v[q:q + 8] > 0)[0]) ^ 251) > 1:
                        continue
                    w = float(np.dot(v[j:q], SYN)) / (np.mean(np.abs(v[j:q])) + 1e-12)
                    cands.append((w, len(cands), t0 + (fase + int(j) * sps) / FS, v[q:]))
        cands.sort(key=lambda c: -c[0])
        for _, _, seg, v in cands[:600]:
            p = _ssdv(v, r["vistos"])
            if p:
                r["ssdv"].setdefault(p[0], (round(seg, 2), p[1])); hallados.append(seg)
                log(f"SO-127: paquete de imagen a 200 Bd en {seg:.0f} s")
                break


def _telemetria200(z, r, modo):
    """Segunda pasada a 200 Bd con filtros mas cortos: paquetes que el rastreo no alcanza. Solo con CRC, sin tocar bits."""
    sps = modo.sps; momentos = sorted(ini / FS for _, ini, _, _ in r["fuertes"]); inicios = []
    for t in momentos:
        t0 = max(0.0, t - 1.0)
        if not inicios or t0 - inicios[-1] >= 2.5:
            inicios.append(t0)
    for t0 in inicios:
        if any(t0 <= s <= t0 + 3.0 for s in r["tm"].values()):
            continue
        x = _ventana(z, int(t0 * FS), int(6 * FS))
        tn = _tonos(x, modo.sep, modo.margen)
        if len(x) < FS or not tn or tn[2] < modo.umbral:
            continue
        for s in _blandos(x, tn[0], tn[1], desvios=(0.0, -4.0, 4.0), largos=(180, 300, 480), mezcla=(240,), sps=sps):
            for fase in range(0, sps, 10):
                v = s[fase::sps]
                for a, tipo, L, _ in _cabeceras(v, modo):
                    if tipo in (10, 11, 13):
                        continue
                    cuerpo = np.packbits(v[a + 8:a + 8 + 8 * L] > 0).tobytes()
                    cuerpo = bytes([(tipo << 4) | modo.direccion]) + cuerpo[1:]
                    if TM.abrir(cuerpo):
                        r["tm"].setdefault(cuerpo, round(t0 + (fase + (a - 16) * sps) / FS, 2))


def buscar_200(z, log=print, progreso=lambda p: None, nombre="SO-127"):
    """SO-127 alterna 800 y 200 Bd. Devuelve (resultado como buscar_paquetes, Modo usado) o (None, None)."""
    pruebas = [(rastrear(z, log=log, modo=m, nombre=nombre), m) for m in SA200]
    q, m = max(pruebas, key=lambda a: (len(a[0]["tm"]), len(a[0]["voz"]), a[0]["activas"]))
    for otro, _ in pruebas:
        for cuerpo, seg in otro["tm"].items():
            q["tm"].setdefault(cuerpo, seg)
    q["voz_grupos"], q["voz_inicios"] = _voz(z, q["voz"], progreso=progreso, modo=m)
    _telemetria200(z, q, m)
    _imagen200(z, q, m, log=log)
    if not (q["ssdv"] or q["tm"] or q["voz_grupos"]):
        return None, None
    return q, m


def buscar_paquetes(z, log=print, progreso=lambda p: None, modo=SA, nombre="SO-127"):
    """Todo lo que se lee de una IQ a 48 kS/s: el rastreo mas la rejilla de imagen y los mensajes de voz."""
    r = rastrear(z, log=log, progreso=progreso, modo=modo, nombre=nombre)
    if modo is SA:
        _rejilla(z, r, progreso=progreso)
    r["voz_grupos"], r["voz_inicios"] = _voz(z, r["voz"], progreso=progreso, modo=modo)
    return r


# ---------------------------------------------------------------- imagen SSDV
ZZ = [0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28, 35, 42, 49, 56, 57, 50, 43, 36,
      29, 22, 15, 23, 30, 37, 44, 51, 58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63]


def _tablas_jpeg():
    """Tablas Huffman estandar y cuantizacion de calidad 100, sacadas de libjpeg (Pillow) para no copiarlas a mano."""
    from PIL import Image
    b = io.BytesIO(); Image.new("RGB", (16, 16)).save(b, "JPEG", quality=100, subsampling=2); d = b.getvalue()
    i = 2; H = {}
    while i < len(d):
        m = d[i + 1]; L = struct.unpack(">H", d[i + 2:i + 4])[0]; seg = d[i + 4:i + 2 + L]
        if m == 0xC4:
            k = 0
            while k < len(seg):
                cnt = list(seg[k + 1:k + 17]); n = sum(cnt); H[(seg[k] >> 4, seg[k] & 15)] = (cnt, list(seg[k + 17:k + 17 + n])); k += 17 + n
        if m == 0xDA:
            break
        i += 2 + L
    q = Image.open(io.BytesIO(d)).quantization
    return H, [np.array(q[0]), np.array(q[1])]


def _construir(cnt, vals):
    code = 0; k = 0; t = {}
    for ln in range(1, 17):
        for _ in range(cnt[ln - 1]):
            t[(ln, code)] = vals[k]; k += 1; code += 1
        code <<= 1
    return t


class _Fin(Exception):
    pass


class _Bits:
    def __init__(self, data, pos):
        self.d = data; self.p = pos; self.n = len(data) * 8

    def leer(self, k):
        if self.p + k > self.n:
            raise _Fin()
        v = 0
        for _ in range(k):
            v = (v << 1) | ((self.d[self.p >> 3] >> (7 - (self.p & 7))) & 1); self.p += 1
        return v

    def huff(self, tab):
        code = 0
        for ln in range(1, 17):
            code = (code << 1) | self.leer(1)
            if (ln, code) in tab:
                return tab[(ln, code)]
        raise ValueError("huffman")


def _ext(v, n):
    return v if n == 0 or v >= (1 << (n - 1)) else v - (1 << n) + 1


def _mcus_de(p, HT):
    """(indice del primer MCU, [6 bloques de coeficientes cada uno]) de un paquete; los DC se reinician en cada paquete."""
    off = p[12]; idx = (p[13] << 8) | p[14]
    if off == 0xFF:
        return idx, []
    b = _Bits(p[15:220], off * 8); pred = [0, 0, 0]; res = []
    try:
        while True:
            m = []
            for k, comp in enumerate((0, 0, 0, 0, 1, 1)):
                ci = 0 if k < 4 else k - 3
                s = b.huff(HT[(0, comp)]); diff = _ext(b.leer(s), s) if s else 0
                pred[ci] += diff; c = np.zeros(64); c[0] = pred[ci]; i = 1
                while i < 64:
                    rs = b.huff(HT[(1, comp)]); r, s = rs >> 4, rs & 15
                    if s == 0:
                        if r == 15:
                            i += 16; continue
                        break
                    i += r
                    if i > 63:
                        raise ValueError("ac")
                    c[ZZ[i]] = _ext(b.leer(s), s); i += 1
                m.append(c)
            res.append(m)
    except (_Fin, ValueError):
        pass
    return idx, res


def imagen(paquetes):
    """(matriz RGB 240x320 uint8, numero de macrobloques recuperados). Lo que falta queda gris."""
    H, Q = _tablas_jpeg(); HT = {k: _construir(*v) for k, v in H.items()}
    ql = np.zeros(64); qc = np.zeros(64)
    for k in range(64):
        ql[ZZ[k]] = Q[0][k]; qc[ZZ[k]] = Q[1][k]
    ql = ql.reshape(8, 8); qc = qc.reshape(8, 8)
    M = np.array([[(np.sqrt(1 / 8) if u == 0 else np.sqrt(2 / 8)) * np.cos((2 * x + 1) * u * np.pi / 16) for x in range(8)] for u in range(8)])
    idct = lambda c, q: M.T @ (c.reshape(8, 8) * q) @ M
    mw = ANCHO // 16; Y = np.full((ALTO, ANCHO), 128.0); Cb = np.full((ALTO // 2, ANCHO // 2), 128.0); Cr = Cb.copy(); hechos = set()
    for p in paquetes:
        idx, res = _mcus_de(p, HT)
        for k, m in enumerate(res):
            r, c = divmod(idx + k, mw)
            if r >= ALTO // 16:
                continue
            hechos.add(idx + k)
            for j in range(4):
                Y[r * 16 + (j // 2) * 8:r * 16 + (j // 2) * 8 + 8, c * 16 + (j % 2) * 8:c * 16 + (j % 2) * 8 + 8] = idct(m[j], ql) + 128
            Cb[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = idct(m[4], qc) + 128; Cr[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = idct(m[5], qc) + 128
    Cb = np.kron(Cb, np.ones((2, 2))); Cr = np.kron(Cr, np.ones((2, 2)))
    rgb = np.stack([Y + 1.402 * (Cr - 128), Y - 0.344136 * (Cb - 128) - 0.714136 * (Cr - 128), Y + 1.772 * (Cb - 128)], -1)
    return np.clip(rgb, 0, 255).astype(np.uint8), len(hechos)


def sumar_imagen(out, orden, carpeta):
    """La misma imagen SSDV completada con pases cercanos; va aparte, en out["sumada"]."""
    from PIL import Image
    mios = {int.from_bytes(p[7:9], "big"): bytes(p) for p in orden}
    todos, pases = acumula.sumar(carpeta, f"so127:{orden[0][:7].hex()}", mios)
    if pases < 2:
        return
    rgb, nm = imagen([todos[n] for n in sorted(todos)])
    ruta = carpeta / "imagen_ssdv_sumada.png"
    Image.fromarray(rgb).resize((ANCHO * 2, ALTO * 2), Image.NEAREST).save(ruta)
    out["archivos"]["imagen_sumada"] = ruta
    out["sumada"] = {"pases": pases, "paquetes": len(todos), "bloques": nm}


def analizar(num, ruta_iq, carpeta, log=print, progreso=lambda p: None):
    info = SATELITES[num]; nom = info["nombre"]
    out = {"nombre": nom, "modo": "FSK 800 Bd: imagen, telemetría y voz", "n_paquetes": 0, "n_mcus": 0, "mcus_total": (ANCHO // 16) * (ALTO // 16), "paquetes": [],
           "telemetria": [], "n_tm": 0, "voz": None, "avisos": [], "archivos": {}}
    iq = leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != FS:
        out["avisos"].append(f"{nom}: para leer sus datos hace falta la grabación IQ (banda base, 48 kHz) del SDR: carga ese WAV (48 kHz, con el nombre terminado en _IQ) o un ZIP que lo incluya. El audio solo no sirve.")
        return out
    r = buscar_paquetes(iq[1], log=log, progreso=progreso)
    hay800 = bool(r["ssdv"] or r["tm"] or r["voz_grupos"])
    q, m200 = buscar_200(iq[1], log=log, nombre=nom)          # tambien a 200 Bd: telemetria, voz e imagen
    if q:
        for cuerpo, seg in q["tm"].items():
            r["tm"].setdefault(cuerpo, seg)
        for p, dato in q["ssdv"].items():
            r["ssdv"].setdefault(p, dato)
        if sum(c is not None for g in q["voz_grupos"] for c in g) > sum(c is not None for g in r["voz_grupos"] for c in g):
            r["voz_grupos"], r["voz_inicios"] = q["voz_grupos"], q["voz_inicios"]
        r["activas"] += q["activas"]
        partes = [n for n, hay in (("imagen", q["ssdv"]), ("telemetría", q["tm"]), ("voz", q["voz_grupos"])) if hay]
        out["modo"] = ("FSK 800 y 200 Bd" if hay800 else "FSK 200 Bd") + ": " + ", ".join(partes)
        tn = _tonos(_ventana(iq[1], int(max(q["fuertes"])[1]), int(VENTANA_S * FS)), m200.sep, m200.margen)
        out["bd"] = 800 if hay800 else 200; out["sep_hz"] = round(tn[1] - tn[0]) if tn and not hay800 else 1600
    out["ventanas_con_senal"] = r["activas"]
    if not (r["ssdv"] or r["tm"] or r["voz_grupos"]):
        out["reloj_800"] = round(reloj_de_simbolos(iq[1], r.get("fuertes") or []), 1)
        out["senal_oida"] = out["reloj_800"] >= RELOJ_MIN
    if r["ssdv"] or r["tm"] or r["voz_grupos"]:
        carpeta.mkdir(parents=True, exist_ok=True)

    # ---------------- imagen (si hubiera paquetes de varias imagenes, se arma la que mas tiene)
    if r["ssdv"]:
        por_img = collections.Counter(p[6] for p in r["ssdv"]); principal = por_img.most_common(1)[0][0]
        (carpeta / "paquetes").mkdir(exist_ok=True)
        for viejo in (carpeta / "paquetes").glob("ssdv_*.bin"):
            viejo.unlink()
        orden = sorted((p for p in r["ssdv"] if p[6] == principal), key=lambda p: int.from_bytes(p[7:9], "big"))
        for p in orden:
            n = int.from_bytes(p[7:9], "big"); (carpeta / "paquetes" / f"ssdv_{n:04d}.bin").write_bytes(p + bytes(32))
            out["paquetes"].append({"n": n, "mcu_inicial": (p[13] << 8) | p[14], "segundo": r["ssdv"][p][0], "corregidos": r["ssdv"][p][1]})
        rgb, nm = imagen(orden)
        from PIL import Image
        Image.fromarray(rgb).resize((ANCHO * 2, ALTO * 2), Image.NEAREST).save(carpeta / "imagen_ssdv_parcial.png")
        out["n_paquetes"] = len(orden); out["n_mcus"] = nm; out["n_con_rs"] = sum(r["ssdv"][p][1] > 0 for p in orden)
        out["archivos"]["imagen"] = carpeta / "imagen_ssdv_parcial.png"
        sumar_imagen(out, orden, carpeta)
        out["avisos"].append(f"{nom}: imagen SSDV con {nm} de {out['mcus_total']} bloques. La calidad de cuantización se supuso máxima (color y brillo pueden variar). "
                             f"{out['n_con_rs']} paquete(s) se recuperaron con Reed-Solomon (además del CRC32)."
                             + (f" Hay {len(r['ssdv']) - len(orden)} paquete(s) de otra imagen que no se dibujan." if len(r["ssdv"]) > len(orden) else ""))

    # ---------------- telemetria
    for cuerpo, seg in sorted(r["tm"].items(), key=lambda a: a[1]):
        d = TM.leer(TM.abrir(cuerpo)); d["segundo"] = seg; d["hex"] = TM.abrir(cuerpo).hex()
        out["telemetria"].append(d)
    out["n_tm"] = len(out["telemetria"])
    if out["n_tm"]:
        tabla = carpeta / "telemetria.csv"
        with open(tabla, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["segundo", "tipo", "campo", "valor"])
            for d in out["telemetria"]:
                w.writerows([d["segundo"], d["nombre"], a, b] for a, b in d["campos"])
                if d.get("serie"):
                    q = d["serie"]
                    w.writerows([d["segundo"], d["nombre"], f"{q['nombre']} hace {(29 - i) * q['minutos_entre_muestras']} min", v] for i, v in enumerate(q["valores"]))
                w.writerow([d["segundo"], d["nombre"], "hex", d["hex"]])
        out["archivos"]["csv"] = tabla
        out["avisos"].append(f"{nom}: {out['n_tm']} paquete(s) de telemetría con CRC correcto.")

    # ---------------- voz (sin comprobacion)
    if r["voz_grupos"]:
        n = sum(c is not None for g in r["voz_grupos"] for c in g)
        wav = carpeta / "voz_codec2.wav"
        try:
            dur = VOZ.a_wav(r["voz_grupos"], wav)
        except Exception as e:
            dur = 0.0; out["avisos"].append(f"{nom}: la voz CODEC2 no se pudo decodificar ({e}).")
        out["voz"] = {"n_paquetes": n, "segundos": dur, "mensajes": len(r["voz_grupos"]), "inicios": r["voz_inicios"], "mensaje": publicar_voz.reconocer(r["voz_grupos"])}
        if dur:
            out["archivos"]["voz"] = wav
            out["avisos"].append(f"{nom}: voz CODEC2 ({n} paquetes, {dur} s). No tiene suma de comprobación: puede oírse deformada.")
        else:
            out["avisos"].append(f"{nom}: se vieron {n} paquetes de voz, pero falta el programa c2dec para oírlos.")

    if not (out["n_paquetes"] or out["n_tm"] or out["voz"]):
        if out.get("senal_oida"):
            out["avisos"].append(f"{nom}: SE OYÓ SU SEÑAL (dos tonos separados 1600 Hz con reloj de 800 baudios), pero demasiado débil para leer paquetes. No cuenta como recibido ningún dato.")
        out["avisos"].append(f"{nom}: no se leyó ningún paquete" + (f" (hubo {r['activas']} ventana(s) con dos tonos separados 1600 Hz)." if r["activas"] else ".")
                             + " Eso no demuestra que no transmitiera: conserva la grabación.")
    log(f"{nom}: {out['n_paquetes']} paquete(s) de imagen, {out['n_tm']} de telemetría, voz {(out['voz'] or {}).get('n_paquetes', 0)}")
    return out
