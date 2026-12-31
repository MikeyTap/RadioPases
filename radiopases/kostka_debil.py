# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""KOSTKA con señal debil: lectura de balizas 9600 Bd AX.25 G3RUH que el decodificador normal no puede sacar.

Pasos: 1) quitar interferencias fijas en tierra (usa el Doppler del TLE), 2) buscar rafagas GMSK 9600, 3) buscar de forma
coherente la cabecera conocida CQ <- OK0KST, 4) decodificar por secuencias (haz) usando el scrambler G3RUH como codigo, la
preferencia por texto CSV y seguimiento de fase.

IMPORTANTE: el FCS se calcula dentro de la busqueda, asi que NO sirve como comprobacion. Estas lecturas nunca se presentan
como tramas con CRC correcto. El respaldo es: formato de baliza, acuerdo entre configuraciones, indicativo falso como
control y, si hay dos balizas U, que sus contadores avancen igual que el tiempo de la grabacion.
"""
import re
from collections import Counter
import numpy as np
from scipy import fft as sfft
from scipy.ndimage import median_filter
from scipy.signal import firwin, fftconvolve, resample_poly, stft, istft
from scipy.special import erf
from . import paralelo
from . import kostka as K

FS = 48000; BAUD = 9600; UP = 4; SPS = FS * UP // BAUD
PER = 2 ** 17 - 1; NFFT = 1 << 17
MAX_CANDIDATAS = 14
UMBRAL_RAFAGA = 75          # puntaje del detector GMSK (el ruido real llego a ~78: aqui solo se preselecciona)
UMBRAL_CABECERA = 35        # en ruido la cabecera da 16-21
MARGEN_FALSO = 1.15         # el indicativo verdadero debe ganar al falso por este factor
INDICATIVO_FALSO = "OK9ZZZ"
VENTANA = (0.09, 0.075)     # zona de busqueda de la cabecera alrededor del centro de rafaga detectado (s)
PREFIJOS = re.compile(r"^(U,\d{3,},\d{3,},\d|(OBC|EPS|SOL),-?\d+,-?\d+)")
# (ganancia de fase, ganancia de frecuencia, ajuste de frecuencia Hz, filtro)
CONFIGS = [(0.015, 0.0001, 0.0, 0), (0.03, 0.0004, 0.0, 0), (0.0, 0.0, 0.0, 0), (0.03, 0.0004, 1.5, 1), (0.015, 0.0001, -1.5, 1)]

ALFA = "0123456789,ABCDEFGHIJKLMNOPQRSTUVWXYZ- .\r\n"
_PRIOR = np.log(np.r_[np.full(10, 0.070), [0.22], np.full(29, 0.08 / 29), 0.0015, 0.0015]).astype(np.float32)
_CODES = np.array([ord(c) for c in ALFA], np.int64)
_cache = {}


def _pulso():
    """pulso principal de Laurent para GMSK h=0.5, BT=0.5"""
    L = 3; t = np.arange(0, L * SPS + 1) / SPS
    sig = np.sqrt(np.log(2)) / (2 * np.pi * 0.5)
    g = 0.5 * (erf((t - L / 2 + 0.5) / (np.sqrt(2) * sig)) - erf((t - L / 2 - 0.5) / (np.sqrt(2) * sig)))
    q = np.cumsum(g) / SPS; q = 0.5 * q / q[-1]
    s = np.sin(np.r_[np.pi * q[:-1], np.pi / 2 - np.pi * q])
    n = (L + 1) * SPS; c = np.ones(n)
    for i in range(L):
        c *= s[i * SPS:i * SPS + n]
    return c / np.sqrt((c ** 2).sum())


def _secuencia():
    """secuencia m del scrambler x^17+x^12+1 (+-1) y su FFT"""
    if "M" not in _cache:
        m = np.zeros(PER, np.uint8); m[0] = 1
        for n in range(17, PER):
            m[n] = m[n - 12] ^ m[n - 17]
        M = 1.0 - 2.0 * m
        _cache["M"] = (M, sfft.fft(np.r_[M, M[:1]].astype(np.complex64)), _pulso())
    return _cache["M"]


# ---------------------------------------------------------------- AX.25
def _dir(call, byte_final):
    return bytes(ord(c) << 1 for c in call.ljust(6)) + bytes([byte_final])


def bytes_cabecera(src="OK0KST", dst="CQ"):
    return _dir(dst, 0x60) + _dir(src, 0x61) + b"\x03\xf0"


def _bits(datos, banderas):
    out = []; unos = 0
    for b in datos:
        for i in range(8):
            v = (b >> i) & 1; out.append(v); unos = unos + 1 if v else 0
            if unos == 5:
                out.append(0); unos = 0
    return [0, 1, 1, 1, 1, 1, 1, 0] * banderas + out


def _canal(bits):
    """bits -> NRZI -> scrambler desde estado cero -> producto acumulado MSK (+-1)"""
    lv = 1; s = []
    for n, b in enumerate(bits):
        if not b:
            lv ^= 1
        s.append(lv ^ (s[n - 12] if n >= 12 else 0) ^ (s[n - 17] if n >= 17 else 0))
    return np.cumprod(2.0 * np.array(s) - 1.0)


# ---------------------------------------------------------------- 1) limpieza de interferencia fija en tierra
def limpiar(z, fd, umbral=2.0):
    """z con Doppler ya corregido; fd = correccion aplicada (Hz) por muestra. Se deshace, se atenuan lineas persistentes y se rehace."""
    e = np.exp(1j * 2 * np.pi * np.cumsum(fd) / FS).astype(np.complex64)
    N = 8192
    _, _, Z = stft(z * e, FS, nperseg=N, noverlap=N * 3 // 4, return_onesided=False)
    P = (np.abs(Z) ** 2).astype(np.float32)
    paso = max(1, int(12 * FS / (N // 4)) // 2); G = np.ones_like(P)
    for a in range(0, P.shape[1], paso):
        med = np.median(P[:, max(0, a - paso // 2):a + paso + paso // 2], 1)
        fondo = median_filter(med, size=121, mode="wrap")
        mal = 10 * np.log10(med / (fondo + 1e-20) + 1e-9) > umbral
        mal = mal | np.roll(mal, 1) | np.roll(mal, -1)
        G[mal, a:a + paso] = (fondo[mal] / (med[mal] + 1e-20))[:, None] * 0.25
    _, y = istft(Z * np.sqrt(np.clip(G, 0, 1)), FS, nperseg=N, noverlap=N * 3 // 4, input_onesided=False)
    return (y[:len(z)].astype(np.complex64) * np.conj(e)).astype(np.complex64)


# ---------------------------------------------------------------- 2) detector de rafagas GMSK 9600
def detectar_rafagas(z, ventana=0.16, salto=0.02):
    """GMSK h=0.5: z^2 tiene dos lineas separadas 9600 Hz. Devuelve [(t, puntaje, desfase_hz)] de mayor a menor."""
    zc = fftconvolve(z, firwin(255, 8500, fs=FS), "same")
    a = np.abs(zc)
    m = zc / (a + 1e-9) * np.minimum(a, 3 * np.median(a))
    s = (m * m).astype(np.complex64)
    n = int(ventana * FS); h = int(salto * FS); nf = 32768; win = np.hanning(n).astype(np.float32)
    df = FS / nf; off = int(round(4800 / df)); rng = int(4000 / df); ks = np.arange(-rng, rng + 1)
    idx = np.arange(0, len(s) - n, h); tt, sc, fo = [], [], []
    for c0 in range(0, len(idx), 256):
        blk = idx[c0:c0 + 256]
        S = np.abs(sfft.fft(np.stack([s[i:i + n] * win for i in blk]), nf, axis=1, workers=-1)) ** 2
        S /= np.median(S, 1, keepdims=True)
        v = np.sqrt(S[:, (ks - off) % nf] * S[:, (ks + off) % nf]); j = v.argmax(1)
        tt += list(blk / FS + ventana / 2); sc += list(v[np.arange(len(blk)), j]); fo += list(ks[j] * df / 2)
    out = []
    for i in np.argsort(-np.array(sc)):
        if sc[i] < UMBRAL_RAFAGA or len(out) >= MAX_CANDIDATAS:
            break
        if all(abs(tt[i] - r[0]) > 1.0 for r in out):
            out.append((float(tt[i]), float(sc[i]), float(fo[i])))
    return out


# ---------------------------------------------------------------- 3) cabecera coherente
def _simbolos(z, t0, t1, fo, fase, pulso=None):
    c0 = _secuencia()[2] if pulso is None else pulso       # pulso: otra forma de pulso (OptiSat)
    a = max(0, int(t0 * FS)); b = min(len(z), int(t1 * FS))
    s = z[a:b] * np.exp(-2j * np.pi * fo * np.arange(a, b) / FS)
    y = fftconvolve(resample_poly(s, UP, 1), c0[::-1], "full")[len(c0) - 1:]
    return y[fase::SPS]


def buscar_cabecera(z, t0, t1, fo, plantilla, fases=range(0, 20, 5), pols=(1, -1), bloque=32):
    """Maximo de |correlacion|^2 normalizada sobre posicion, fase de reloj, polaridad y los 131071 estados del scrambler."""
    M, FM, _ = _secuencia()
    Ap = _canal(plantilla).astype(np.float32); L = len(Ap); mejor = None
    for fase in fases:
        y = _simbolos(z, t0, t1, fo, fase); npos = len(y) - L
        if npos <= 0:
            continue
        pw = np.convolve(np.abs(y) ** 2, np.ones(L), "valid")[:npos] + 1e-20
        for pol in pols:
            r = (y * (-1j * pol) ** (np.arange(len(y)) % 4)).astype(np.complex64)
            for c in range(0, npos, bloque):
                pos = np.arange(c, min(c + bloque, npos))
                W = np.stack([r[p:p + L] * Ap for p in pos])
                FW = sfft.fft(np.conj(W), NFFT, axis=1, workers=-1)
                corr = sfft.ifft(np.conj(FW) * FM[None, :], axis=1, workers=-1, overwrite_x=True)[:, :PER]
                v = np.abs(corr) ** 2 / pw[pos][:, None]
                i = np.unravel_index(v.argmax(), v.shape)
                if mejor is None or v[i] > mejor["puntaje"]:
                    mejor = {"puntaje": float(v[i]), "p": int(pos[i[0]]), "k": int(i[1]), "fase": fase, "pol": pol, "fo": fo, "t0": t0}
    return mejor


def _preparar(z, e, plantilla, ddf=0.0, pulso=None):
    """Ajusta fase y frecuencia con la cabecera y devuelve la señal normalizada y el estado inicial del decodificador."""
    M, _, _ = _secuencia()
    L = len(plantilla); p = e["p"]
    y = _simbolos(z, e["t0"], e["t0"] + (p + L) / BAUD + 0.20, e["fo"], e["fase"], pulso)
    r = y * (-1j * e["pol"]) ** (np.arange(len(y)) % 4)
    a = _canal(plantilla) * M[(np.arange(L) + e["k"]) % PER]; n = np.arange(L); seg = r[p:p + L]
    fr = np.arange(-25, 25.01, 0.25)
    df = fr[int(np.argmax([abs(np.sum(seg * a * np.exp(-2j * np.pi * f * n / BAUD))) for f in fr]))] + ddf
    c = np.sum(seg * a * np.exp(-2j * np.pi * df * n / BAUD)); A = abs(c) / L
    rr = r * np.exp(-1j * (np.angle(c) + 2 * np.pi * df * (np.arange(len(r)) - p) / BAUD))
    ruido = max(np.mean(np.abs(rr[p:p + L] - A * a) ** 2), 1e-20)
    s = np.r_[0, ((a[1:] * a[:-1]) > 0).astype(np.int64)]
    nr = s[17:] ^ s[5:-12] ^ s[:-17]
    hist = 0
    for i in range(17):
        hist |= int(s[L - 1 - i]) << i
    unos = 0
    for b in plantilla[::-1]:
        if not b:
            break
        unos += 1
    return {"y": (rr / A).astype(np.complex64), "s2": float(ruido / A ** 2), "ini": p + L, "hist": hist, "lv": int(nr[-1]),
            "a": float(a[-1]), "unos": unos, "esn0_db": float(10 * np.log10(A ** 2 / ruido))}


# ---------------------------------------------------------------- 4) decodificador por secuencias
def _paso(S, y, s2, g1, g2, bits, mask):
    """avanza un bit de datos (con relleno HDLC) en los caminos marcados; cada camino sigue su propia fase"""
    hist, lv, a, unos, pos, met, ph, nu = S

    def uno(bv, m):
        nonlocal hist, lv, a, pos, met, ph, nu
        lv = np.where(m, lv ^ (1 - bv), lv)
        s = lv ^ ((hist >> 11) & 1) ^ ((hist >> 16) & 1)
        hist = np.where(m, ((hist << 1) | s) & 0x1FFFF, hist)
        a = np.where(m, a * (2 * s - 1), a).astype(np.float32)
        v = y[np.minimum(pos, len(y) - 1)] * (np.cos(ph) - 1j * np.sin(ph))
        x = (4 / s2) * v.real * a
        inc = np.where(pos < len(y), 0.6931 - np.logaddexp(0, -x), -0.7)
        met = np.where(m, met + inc, met).astype(np.float32)
        if g1:
            err = np.clip(v.imag * a, -1.2, 1.2) * np.tanh(np.abs(x) / 2)
            nu = np.where(m, nu + g2 * err, nu).astype(np.float32)
            ph = np.where(m, ph + g1 * err + nu, ph).astype(np.float32)
        pos = np.where(m, pos + 1, pos)

    uno(bits, mask)
    unos = np.where(mask, np.where(bits == 1, unos + 1, 0), unos)
    relleno = mask & (unos == 5)
    if relleno.any():
        uno(np.zeros_like(lv), relleno); unos = np.where(relleno, 0, unos)
    return (hist, lv, a, unos, pos, met, ph, nu)


def decodificar_secuencia(pre, hdr, g1=0.015, g2=0.0001, ancho=3500, maxlen=130, final=1200):
    """Devuelve (metrica, texto) del mejor camino que termina en FCS+banderas."""
    y = pre["y"]; s2 = pre["s2"]
    i64 = lambda v: np.array([v], np.int64); f32 = lambda v: np.array([v], np.float32)
    S = (i64(pre["hist"]), i64(pre["lv"]), f32(pre["a"]), i64(pre["unos"]), i64(pre["ini"]), f32(0), f32(0), f32(0))
    texto = np.zeros((1, 0), np.int8); na = len(_CODES); mejor = (-np.inf, "")
    for n in range(maxlen):
        B = len(S[0]); T = tuple(np.repeat(v, na) for v in S); ch = np.tile(_CODES, B); idx = np.tile(np.arange(na), B)
        todos = np.ones(B * na, bool)
        for i in range(8):
            T = _paso(T, y, s2, g1, g2, (ch >> i) & 1, todos)
        met = T[5] + _PRIOR[idx]; k = min(ancho, len(met))
        sel = np.argpartition(-met, k - 1)[:k]; sel = sel[np.argsort(-met[sel])]
        S = tuple(v[sel] for v in T); S = S[:5] + (met[sel],) + S[6:]
        texto = np.concatenate([texto[sel // na], idx[sel][:, None].astype(np.int8)], 1)
        if n >= 1:                                            # intento de cierre: FCS calculado + banderas
            m = min(final, len(sel))
            cad = ["".join(ALFA[j] for j in texto[q]) for q in range(m)]
            fcs = np.array([K.crc16_x25(hdr + c.encode("ascii")) for c in cad], np.int64)
            F = tuple(v[:m].copy() for v in S); todo = np.ones(m, bool)
            for i in range(16):
                F = _paso(F, y, s2, g1, g2, (fcs >> i) & 1, todo)
            hist, lv, a, _, pos, mt, ph, nu = F
            for _ in range(2):
                for b in (0, 1, 1, 1, 1, 1, 1, 0):
                    lv = lv ^ (1 - b); s = lv ^ ((hist >> 11) & 1) ^ ((hist >> 16) & 1)
                    hist = ((hist << 1) | s) & 0x1FFFF; a = a * (2 * s - 1)
                    v = y[np.minimum(pos, len(y) - 1)] * (np.cos(ph) - 1j * np.sin(ph)); x = (4 / s2) * v.real * a
                    mt = mt + np.where(pos < len(y), 0.6931 - np.logaddexp(0, -x), -0.7); pos = pos + 1; ph = ph + nu
            j = int(np.argmax(mt))
            if mt[j] - 4.0 > mejor[0]:
                mejor = (float(mt[j] - 4.0), cad[j])
        if n > 30 and S[5][0] < mejor[0] - 25:
            break
    return mejor


# ---------------------------------------------------------------- acuerdo y reglas de aceptacion
def acordar(textos, total=None):
    """Campo a campo: valor mayoritario mientras al menos 3 de 5 lecturas coincidan. La confianza nunca sube hacia el final.
    En balizas U: campos 0-8 'firme' solo con 4 o mas votos; 9-10 como mucho 'probable'; despues 'dudoso'.
    Los otros tipos no se han probado con señal real: como mucho 'probable'."""
    total = total or len(textos)
    partes = [t.split(",") for t in textos]
    if not partes:
        return []
    tipo = Counter(p[0] for p in partes).most_common(1)[0][0]
    out = []; nivel = 0; vivos = partes
    for i in range(20):
        votos = Counter(p[i].strip("\r\n") for p in vivos if len(p) > i)
        if not votos:
            break
        valor, n = votos.most_common(1)[0]
        if n < max(2, int(np.ceil(0.6 * total))) or not valor:
            break
        if tipo == "U" and i not in (0, 9) and not re.fullmatch(r"-?\d+", valor):   # en la baliza U el resto son enteros
            break
        este = 0 if n >= int(np.ceil(0.8 * total)) else 1
        if tipo == "U":
            este = max(este, 0 if i <= 8 else 1 if i <= 10 else 2)
        else:
            este = max(este, 1)
        nivel = max(nivel, este)
        out.append({"indice": i, "valor": valor, "votos": n, "de": total, "confianza": ("firme", "probable", "dudoso")[nivel]})
        vivos = [p for p in vivos if len(p) > i and p[i].strip("\r\n") == valor]
    return out


def coherencia_contadores(rafagas, tolerancia=2.0):
    """Entre balizas U, el contador total debe avanzar lo mismo que el tiempo de la grabacion. Devuelve lista de comparaciones."""
    us = [r for r in rafagas if r["tipo"] == "U" and len(r["campos"]) >= 3]
    out = []
    for a, b in zip(us, us[1:]):
        try:
            d = int(b["campos"][2]["valor"]) - int(a["campos"][2]["valor"])
        except ValueError:
            continue
        dt_ = b["t"] - a["t"]
        out.append({"entre": [round(a["t"], 1), round(b["t"], 1)], "contador_s": d, "grabacion_s": round(dt_, 2), "coincide": bool(abs(d - dt_) <= tolerancia)})
    return out


# ---------------------------------------------------------------- programa principal
def _una_rafaga(entradas, inicio, T, punt, fo, pl, pl_falsa, hdr):
    """Lee una ráfaga de su propio trozo de IQ. 'entradas' = [sin filtrar, filtrada]; 'inicio' = segundo donde empieza el trozo.
    Devuelve (lectura o None, mensaje para el registro)."""
    t = T - inicio
    e = buscar_cabecera(entradas[0], t - VENTANA[0], t + VENTANA[1], fo, pl)
    if not e or e["puntaje"] < UMBRAL_CABECERA:
        return None, ""
    lecturas = []
    for i, (g1, g2, ddf, filtro) in enumerate(CONFIGS):
        pre = _preparar(entradas[filtro], e, pl, ddf)
        lecturas.append(decodificar_secuencia(pre, hdr, g1, g2)[1])
        # si las dos primeras lecturas no tienen forma de baliza, no merece seguir
        if i == 1 and not any(PREFIJOS.match(x) for x in lecturas):
            break
    buenas = [x for x in lecturas if PREFIJOS.match(x)]
    campos = acordar(buenas, len(CONFIGS)) if len(buenas) >= 3 else []
    if len(campos) < 3:
        return None, ""
    ef = buscar_cabecera(entradas[0], t - VENTANA[0], t + VENTANA[1], fo, pl_falsa)
    falso = ef["puntaje"] if ef else 0.0
    if e["puntaje"] < MARGEN_FALSO * falso:
        return None, f"KOSTKA señal débil: ráfaga {T:.1f} s descartada (el indicativo falso puntúa {falso:.0f} frente a {e['puntaje']:.0f})"
    t_cab = inicio + e["t0"] + (e["p"] * SPS + e["fase"]) / (FS * UP)
    r = {"t": float(t_cab), "tipo": campos[0]["valor"], "campos": campos, "texto": ",".join(c["valor"] for c in campos),
         "puntaje_cabecera": round(e["puntaje"], 1), "puntaje_indicativo_falso": round(falso, 1), "puntaje_rafaga": round(punt),
         "lecturas": lecturas}
    return r, f"KOSTKA señal débil: ráfaga {t_cab:.1f} s -> {r['texto']}  (sin CRC verificado)"


def buscar(z, fd=None, log=print, progreso=lambda p: None):
    """z = IQ complejo a 48 kS/s centrado en el satelite. fd = Doppler corregido por muestra (Hz) o None si no se corrigio.
    Devuelve {rafagas:[...], descartadas:int, candidatas:int, coherencia:[...], limpieza:bool}."""
    z = np.asarray(z).astype(np.complex64)
    z = z / (np.sqrt(np.mean(np.abs(z) ** 2)) + 1e-12)
    if fd is not None:
        log("KOSTKA señal débil: atenuando interferencias fijas en tierra…")
        zl = limpiar(z, fd)
    else:
        zl = z
    progreso(0.04)
    cand = detectar_rafagas(zl)
    log(f"KOSTKA señal débil: {len(cand)} ráfaga(s) candidata(s) de 9600 Bd")
    progreso(0.08)
    entera = zl.astype(np.complex128)
    entradas = [entera, fftconvolve(entera, firwin(255, 6500, fs=FS), "same")]
    pl = _bits(bytes_cabecera(), 24); pl_falsa = _bits(bytes_cabecera(INDICATIVO_FALSO), 24); hdr = bytes_cabecera()
    tareas = []
    for T, punt, fo in sorted(cand):
        if T < 0.2 or T * FS > len(z) - int(0.4 * FS):
            continue
        a = max(0, int(T) - 3)                             # segundos enteros: los tiempos se restan sin redondeos
        tareas.append(([x[a * FS:(int(T) + 4) * FS] for x in entradas], a, T, punt, fo, pl, pl_falsa, hdr))
    rafagas, descartadas = [], 0
    for num, (r, mensaje) in enumerate(paralelo.repartir(_una_rafaga, tareas)):
        progreso(0.08 + 0.92 * (num + 1) / max(1, len(tareas)))
        if mensaje:
            log(mensaje)
        if r:
            rafagas.append(r)
        else:
            descartadas += 1
    progreso(1.0)
    return {"rafagas": rafagas, "candidatas": len(cand), "descartadas": descartadas, "coherencia": coherencia_contadores(rafagas), "limpieza": fd is not None}
