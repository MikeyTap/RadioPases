# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""T.MicroSat-1 (TRON 1) y T.MicroSat-2 (TRON 2), GFSK 9600 G3RUH AX.25: tramas con CRC en dos niveles.

1. Decodificador normal con varias preparaciones de la senal.
2. Demodulador coherente: usa la cabecera conocida TRON n > TRONGS para sincronizar; el resto de bits sale SOLO de la senal
   y el CRC se comprueba al final. No se invierten ni corrigen simbolos.
Si las balizas traen el bloque GPS #BESTXYZA, se compara con la orbita; la posicion NO se guarda en los resultados."""
import csv, datetime as dt, re, struct
import numpy as np
from scipy.signal import firwin, fftconvolve
from scipy import fft as sfft
from . import config as C, kostka as K, kostka_debil as D, kostka_pase as KP
from .audio import leer_iq

NORADS = (66766, 98515)
FS = 48000
HDR = bytes.fromhex("a8a49e9c8ea6e0a8a49e9c4062e103f0")          # TRON 1 -> TRONGS, UI, sin capa 3
HDRS = {1: HDR, 2: bytes.fromhex("a8a49e9c8ea6e0a8a49e9c4064e103f0")}    # TRON 1 / TRON 2 -> TRONGS
NORADS_2 = (68433,)
MAX_CANDIDATAS = 60
MAX_CANDIDATAS_2 = 100                     # T.MicroSat-2 manda trenes de 20 paquetes: mas rafagas por pase
UMBRAL = 70


def modelo(norad, nombre=""):
    """1 o 2 si es T.MicroSat-1 o T.MicroSat-2 (por NORAD o por nombre); None si no."""
    n = int(norad or 0)
    if n in NORADS:
        return 1
    if n in NORADS_2:
        return 2
    m = re.search(r"T\.?\s*MICRO\s*SAT-?\s*([12])\b", nombre or "", re.I)
    return int(m.group(1)) if m else None


def detector(z, ventana=0.16, salto=0.02, max_desf=4500):
    zc = fftconvolve(z, firwin(255, 9500, fs=FS), "same"); am = np.abs(zc)
    s = (zc / (am + 1e-9) * np.minimum(am, 3 * np.median(am))) ** 2; s = s.astype(np.complex64)
    n = int(ventana * FS); h = int(salto * FS); nf = 32768; win = np.hanning(n).astype(np.float32)
    df = FS / nf; off = int(round(4800 / df)); rng = int(2 * max_desf / df); ks = np.arange(-rng, rng + 1)
    idx = np.arange(0, len(s) - n, h); tt, sc, fo = [], [], []
    for c in range(0, len(idx), 256):
        blk = idx[c:c + 256]
        S = np.abs(sfft.fft(np.stack([s[i:i + n] * win for i in blk]), nf, axis=1, workers=-1)) ** 2
        S /= np.median(S, 1, keepdims=True)
        v = np.sqrt(S[:, (ks - off) % nf] * S[:, (ks + off) % nf]); j = v.argmax(1)
        tt += list(blk / FS + ventana / 2); sc += list(v[np.arange(len(blk)), j]); fo += list(ks[j] * df / 2)
    return np.array(tt), np.array(sc), np.array(fo)


def _demodular(pre, g1, g2, nmax=1400):
    y = pre["y"][pre["ini"]:pre["ini"] + nmax]
    a = np.empty(len(y)); ph = nu = 0.0
    for i, v in enumerate(y):
        w = v * complex(np.cos(ph), -np.sin(ph)); d = 1.0 if w.real > 0 else -1.0
        a[i] = d
        e = max(-1.2, min(1.2, w.imag * d)); nu += g2 * e; ph += g1 * e + nu
    return a


def _a_trama(pre, a, hdr=HDR):
    """simbolos -> descifrado -> NRZI -> sin relleno -> bytes hasta la bandera; datos solo si el CRC es correcto"""
    if len(a) < 40:
        return None
    s = (a * np.r_[pre["a"], a[:-1]] > 0).astype(np.int8)
    previos = np.array([(pre["hist"] >> i) & 1 for i in range(16, -1, -1)], np.int8)
    t = np.r_[previos, s]
    nr = t[17:] ^ t[5:-12] ^ t[:-17]
    bits = (nr == np.r_[pre["lv"], nr[:-1]]).astype(np.int8)
    unos = pre["unos"]; out = []
    for b in bits:
        if b:
            unos += 1; out.append(1)
            if unos >= 6:
                break
        else:
            if unos != 5:
                out.append(0)
            unos = 0
    else:
        return None
    cuerpo = out[:-7]
    if len(cuerpo) < 24 or len(cuerpo) % 8:
        return None
    datos = hdr + np.packbits(np.array(cuerpo, np.uint8), bitorder="little").tobytes()
    if K.crc16_x25(datos[:-2]) == datos[-2] | (datos[-1] << 8):
        return datos[:-2]
    return None


def candidata(T, f, trozos, t_ini, pols=(1, -1), hdr=HDR):
    """una rafaga: trozo de senal (±1 s) en sus 4 preparaciones -> (puntaje de cabecera, polaridad, {trama: coincidencias})"""
    pl = D._bits(hdr, 24); rel = T - t_ini
    e = D.buscar_cabecera(trozos["limpio"], rel - 0.11, rel + 0.08, f, pl, pols=pols)
    tramas = {}
    if e and e["puntaje"] >= 35:
        for nom in ("limpio", "original", "limpio_lp", "original_lp"):
            for dfase in (0, -2, 2, -4, 4):
                e2 = dict(e, fase=(e["fase"] + dfase) % 20)
                for ddf in (0.0, -2.0, 2.0):
                    pre = D._preparar(trozos[nom], e2, pl, ddf)
                    for g in ((0.02, 0.0002), (0.05, 0.001), (0.01, 0.00003), (0.0, 0.0)):
                        d = _a_trama(pre, _demodular(pre, *g), hdr)
                        if d is not None:
                            tramas[d] = tramas.get(d, 0) + 1
            if tramas and max(tramas.values()) >= 8:
                break
    return (e or {}).get("puntaje", 0.0), (e or {}).get("pol", 0), tramas


def _registros(tramas):
    """une los registros numerados de las balizas (id, 0, banderas, largo, datos) en orden de llegada"""
    R = []; abierto = None
    for t, d in tramas:
        p = d[16:]; i = 7
        if p[1:4] != b"\x11\x01\x33" or p[5:7] != b"\x05\x01":
            continue
        while i + 4 <= len(p):
            rid, _, _, L = p[i:i + 4]
            if L == 0:
                break
            data = p[i + 4:i + 4 + L]
            if abierto and abierto["id"] == rid and abierto["falta"] == L and t - abierto["t"] < 3:
                abierto["d"] += data; abierto["falta"] -= len(data); abierto["t"] = t
            else:
                abierto = {"id": rid, "d": bytearray(data), "falta": L - len(data), "t": t}; R.append(abierto)
            i += 4 + len(data)
    return R


def gps(tramas, tle):
    """Compara las soluciones BESTXYZ completas con la orbita. Devuelve solo diferencias, nunca la posicion."""
    import ephem
    sat = ephem.readtle(*tle); out = []

    def calc(t):
        sat.compute(t)
        la, lo, h = float(sat.sublat), float(sat.sublong), sat.elevation
        ra, e2 = 6378137.0, 0.00669437999014
        N = ra / np.sqrt(1 - e2 * np.sin(la) ** 2)
        return np.array([(N + h) * np.cos(la) * np.cos(lo), (N + h) * np.cos(la) * np.sin(lo), (N * (1 - e2) + h) * np.sin(la)])
    for r in _registros(tramas):
        b = bytes(r["d"]); k = b.find(b"#BESTXYZA")
        if k < 0 or len(b) < k + 143:
            continue
        semana = struct.unpack_from("<H", b, k + 46)[0]; sow = struct.unpack_from("<f", b, k + 50)[0]
        pos = np.array(struct.unpack_from("<3d", b, k + 75)); vel = np.array(struct.unpack_from("<3d", b, k + 119))
        if not (2000 < semana < 4000 and 0 <= sow < 604800 and np.all(np.isfinite(pos)) and 6.6e6 < np.linalg.norm(pos) < 7.6e6):
            continue
        t = dt.datetime(1980, 1, 6) + dt.timedelta(weeks=semana, seconds=float(sow) - 18)
        dif = float(np.linalg.norm(pos - calc(t)) / 1000)
        if dif < 50:
            out.append({"utc": t.isoformat(timespec="milliseconds"), "diferencia_km": round(dif, 2), "rapidez_m_s": round(float(np.linalg.norm(vel)))})
    return out


def _dirs(d):
    def llamada(c):
        return bytes(x >> 1 for x in c[:6]).decode("ascii", "replace").rstrip()
    return llamada(d[7:14]), llamada(d[:7])


def audio_del_iq(ruta_iq, desf):
    """Audio FM demodulado del IQ, centrado en el satelite y con filtro estrecho (sirve para la melodia). Solo demodula y filtra:
    no sintetiza nada. Devuelve float en [-1, 1] a 48 kS/s, o None."""
    iq = leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != FS:
        return None
    z = iq[1].astype(np.complex64)
    x = z * np.exp(-2j * np.pi * desf * np.arange(len(z)) / FS).astype(np.complex64)
    x = fftconvolve(x, firwin(511, 3600, fs=FS).astype(np.float32), "same")
    am = np.abs(x); d = np.angle(x[1:] * np.conj(x[:-1])).astype(np.float32) * FS / (2 * np.pi); d = np.r_[d, d[-1:]]
    d *= np.minimum(am / (np.median(am) + 1e-12), 1.0)          # atenua los chasquidos cuando casi no hay senal
    y = fftconvolve(d, firwin(1023, 1400, fs=FS).astype(np.float32), "same")
    return np.clip(y / (np.percentile(np.abs(y), 99.7) + 1e-9) * 0.8, -0.95, 0.95)


def analizar(ruta_iq, utc0, tle, perfil, f_hz, carpeta, rx=None, log=print, progreso=lambda p: None, num=1):
    nom = f"T.MicroSat-{num}"; hdr = HDRS[num]; maximo = MAX_CANDIDATAS if num == 1 else MAX_CANDIDATAS_2
    out = {"modelo": num, "nombre": nom, "n_tramas": 0, "n_normal": 0, "n_coherente": 0, "avisos": [], "tramas": [], "gps": [], "desfase_hz": None, "n_cabeceras": 0}
    iq = leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != FS:
        out["avisos"].append(f"{nom} necesita el IQ (baseband) a 48000 muestras/s: carga también el ZIP de baseband.")
        return out
    carpeta.mkdir(exist_ok=True)
    z = iq[1].astype(np.complex128); z /= np.sqrt(np.mean(np.abs(z) ** 2)) + 1e-12
    if KP.ancho_iq(FS, z) < 7000:
        out["avisos"].append("El IQ conserva menos de ±7 kHz: graba en modo ancho (12 kHz).")
    n = np.arange(len(z))
    log(f"{nom}: limpiando interferencias fijas"); progreso(0.03)
    fd = KP.doppler_por_muestra(tle, utc0, len(z), FS, f_hz, perfil)
    zl = D.limpiar(z.astype(np.complex64), fd).astype(np.complex128)
    t, sc, fo = detector(zl.astype(np.complex64)); progreso(0.1)
    sel = []
    for i in np.argsort(-sc):
        if sc[i] < UMBRAL or len(sel) >= maximo:
            break
        if all(abs(t[i] - t[j]) > 0.3 for j in sel):
            sel.append(i)
    if not sel:
        out["avisos"].append("No se detectaron ráfagas de 9600 baudios.")
        return out
    desf = float(np.median([fo[i] for i in sel[:10]]))
    out["desfase_hz"] = round(desf, 1)
    log(f"{nom}: {len(sel)} ráfagas candidatas, desfase del satélite {desf:+.0f} Hz")
    halladas = []                                            # (t, datos, origen, coincidencias)
    pasos = 0
    for base in (z, zl):
        for f0 in (desf, desf + 120, desf - 130):
            s = base * np.exp(-2j * np.pi * f0 * n / FS)
            for corte in (None, 6000, 7500):
                x = s if corte is None else fftconvolve(s, firwin(255, corte, fs=FS), "same")
                for u in K.decodificar_g3ruh(x, FS, True):
                    if u["datos"].startswith(hdr):
                        halladas.append((u["t"], u["datos"], "normal", 1))
                pasos += 1; progreso(0.1 + 0.35 * pasos / 18)
    log(f"{nom}: decodificador normal, {len({h[1] for h in halladas})} trama(s) distintas")
    vistos_normal = {h[1] for h in halladas}
    mez = np.exp(2j * np.pi * -desf * n / FS); h_lp = firwin(255, 6000, fs=FS)
    senales = {"original": z, "limpio": zl}
    for prep in ("original", "limpio"):                       # no reutilizar nom: es el nombre del satelite
        senales[prep + "_lp"] = fftconvolve(senales[prep] * mez, h_lp, "same") * np.conj(mez)
    pols = (1, -1); votos = []
    for hechos, i in enumerate(sorted(sel, key=lambda i: -sc[i]), 1):          # las mas fuertes primero
        a = max(0, int((t[i] - 1.0) * FS)); b = min(len(z), int((t[i] + 1.2) * FS))
        puntaje, pol, tramas = candidata(float(t[i]), float(fo[i]), {k: v[a:b] for k, v in senales.items()}, a / FS, pols, hdr)
        out["n_cabeceras"] += int(puntaje >= 45)            # en ruido la cabecera da 16-22
        for d, c in tramas.items():
            halladas.append((float(t[i]), d, "coherente", c))
        if tramas and len(pols) == 2:                    # la polaridad es la misma en toda la grabacion: tras 3 aciertos se fija
            votos.append(pol)
            if len(votos) >= 3 and len(set(votos)) == 1:
                pols = (pol,)
        progreso(0.45 + 0.53 * hechos / len(sel))
        if hechos % 10 == 0:
            log(f"{nom}: demodulador coherente {hechos}/{len(sel)} ráfagas, {len({h[1] for h in halladas})} trama(s) distintas")
    unicas = []
    for th, d, origen, c in sorted(halladas, key=lambda r: r[0]):
        u = next((u for u in unicas if u["d"] == d and abs(u["t"] - th) < 1.2), None)
        if not u:
            u = {"t": th, "d": d, "normal": 0, "coherente": 0}; unicas.append(u)
        u[origen] += c
        if origen == "coherente":
            u["t"] = th
    out["n_tramas"] = len(unicas)
    out["n_normal"] = sum(u["normal"] > 0 for u in unicas); out["n_coherente"] = len(unicas) - out["n_normal"]
    local = dt.timedelta(hours=float(perfil["utc_offset_h"]))
    for u in unicas:
        o, dst = _dirs(u["d"]); uc = utc0 + dt.timedelta(seconds=u["t"])
        out["tramas"].append({"utc": uc.isoformat(timespec="milliseconds"), "local": (uc + local).strftime("%H:%M:%S"), "origen": o, "destino": dst,
                              "bytes": len(u["d"]), "metodo": "normal" if u["normal"] else "coherente", "coincidencias": u["normal"] or u["coherente"],
                              "debil": not u["normal"] and u["coherente"] < 5, "hex": u["d"].hex()})
    textos = sorted({m.decode() for u in unicas for m in re.findall(rb"#BESTXYZA|COM1", u["d"][16:])})
    out["textos"] = textos
    try:
        out["gps"] = gps([(u["t"], u["d"]) for u in unicas], tle)
    except Exception as e:
        log(f"{nom}: no se comparó el GPS ({e})")
    if unicas:
        ruta = carpeta / f"TMicroSat{num}_tramas.csv"
        with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.DictWriter(fh, list(out["tramas"][0])); w.writeheader(); w.writerows({k: C.celda_csv(v) for k, v in t.items()} for t in out["tramas"])
        kss = carpeta / f"TMicroSat{num}_tramas.kss"
        kss.write_bytes(b"".join(b"\xc0\x00" + u["d"].replace(b"\xdb", b"\xdb\xdd").replace(b"\xc0", b"\xdb\xdc") + b"\xc0" for u in unicas))
        out["archivos"] = {"csv": ruta, "kiss": kss}
    if not unicas and out["n_cabeceras"]:
        out["avisos"].append(f"{nom}: se reconoció su cabecera en {out['n_cabeceras']} ráfaga(s), pero ninguna pasó el CRC. Sus paquetes llegaron con errores: conserva el IQ.")
    log(f"{nom}: {out['n_tramas']} trama(s) con CRC ({out['n_normal']} normal, {out['n_coherente']} solo coherente)")
    progreso(1.0)
    return out
