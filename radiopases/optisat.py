# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""OptiSat (NORAD 68418): GMSK 4800 G3RUH AX.25 "ABCDEF > ESGS01", desde la IQ.

Con la IQ diezmada a la mitad, 4800 Bd se tratan como 9600 Bd y se reutiliza el demodulador coherente. Para cada rafaga se
prueban varias formas de pulso y filtros. Una trama solo se acepta si pasa el CRC Y trae la estructura 11 01 33 en el campo
de informacion. No se invierten ni corrigen simbolos.
La cabecera se obtuvo de una sola grabacion, votando bit a bit entre rafagas."""
import csv, datetime as dt, re
import numpy as np
from scipy.signal import firwin, fftconvolve, resample_poly
from scipy.special import erf
from . import config as C, kostka_debil as D, optisat_tm as OT, tmicrosat as TM
from .audio import leer_iq

NORADS = (68418,)
FS = 48000
F_SAT = 400_356_000                      # SatNOGS DB; en la grabacion de prueba la medida quedo a unos 140 Hz
HDR = bytes.fromhex("8aa68ea66062e0828486888a8ce103f0")
MARCA = b"\x11\x01\x33"                   # bytes 17..19 de la trama (igual que en los T.MicroSat)
MAX_CANDIDATAS = 45
UMBRAL_CABECERA = 45                     # en ruido (control) la cabecera dio 18 a 22


def es_optisat(norad, nombre=""):
    return int(norad or 0) in NORADS or bool(re.search(r"\bOPTI\s*SAT\b", nombre or "", re.I))


def _pulso(bt, sps=20):
    """pulso principal de Laurent para GMSK h=0.5 con el BT pedido"""
    L = 3; t = np.arange(0, L * sps + 1) / sps; sig = np.sqrt(np.log(2)) / (2 * np.pi * bt)
    g = 0.5 * (erf((t - L / 2 + 0.5) / (np.sqrt(2) * sig)) - erf((t - L / 2 - 0.5) / (np.sqrt(2) * sig)))
    q = np.cumsum(g) / sps; q = 0.5 * q / q[-1]; s = np.sin(np.r_[np.pi * q[:-1], np.pi / 2 - np.pi * q]); n = (L + 1) * sps; c = np.ones(n)
    for i in range(L):
        c *= s[i * sps:i * sps + n]
    return c / np.sqrt((c ** 2).sum())


def _rafaga(T, fo, trozos, pulsos, plantilla, pols):
    """-> (puntaje de cabecera, polaridad, {trama: numero de variantes que la dieron})"""
    e = D.buscar_cabecera(trozos["lp6200"], T - 0.11, T + 0.08, fo, plantilla, fases=range(0, 20, 4), pols=pols)
    if not e or e["puntaje"] < UMBRAL_CABECERA:
        return (e or {}).get("puntaje", 0.0), 0, {}
    cal = []                                                 # que preparaciones dejan la senal mas limpia
    for bt, p in pulsos.items():
        for nom, sig in trozos.items():
            for df in range(-6, 7):
                e2 = dict(e, fase=(e["fase"] + df) % 20)
                pre = D._preparar(sig, e2, plantilla, 0.0, pulso=p)
                y = pre["y"][pre["ini"]:pre["ini"] + 520]
                cal.append((float(np.mean(np.abs(y.real)) ** 2 / (np.mean(np.abs(y.imag) ** 2) + 1e-9)), bt, nom, df))
    cal.sort(reverse=True)
    tramas = {}
    for _, bt, nom, df in cal[:14]:
        e2 = dict(e, fase=(e["fase"] + df) % 20)
        for ddf in (0.0, -1.5, 1.5, -3.0, 3.0, -5.0, 5.0):
            pre = D._preparar(trozos[nom], e2, plantilla, ddf, pulso=pulsos[bt])
            for g in ((0.02, 0.0002), (0.05, 0.001), (0.01, 0.00003), (0.0, 0.0), (0.03, 0.0004), (0.08, 0.002)):
                d = TM._a_trama(pre, TM._demodular(pre, *g), HDR)
                if d is not None and d[17:20] == MARCA:
                    tramas[d] = tramas.get(d, 0) + 1
        if tramas and max(tramas.values()) >= 12:
            break
    return e["puntaje"], e["pol"], tramas


def analizar(ruta_iq, utc0, tle, perfil, f_sintonia, carpeta, rx=None, log=print, progreso=lambda p: None):
    nom = "OptiSat"
    out = {"modelo": "optisat", "nombre": nom, "modo": "GMSK 4800 G3RUH", "baud": 4800, "n_tramas": 0, "n_normal": 0, "n_coherente": 0,
           "n_cabeceras": 0, "avisos": [], "tramas": [], "gps": [], "desfase_hz": None}
    iq = leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != FS:
        out["avisos"].append(f"{nom} necesita el IQ (baseband) a 48000 muestras/s: carga también el ZIP de baseband.")
        return out
    z = iq[1].astype(np.complex128); z /= np.sqrt(np.mean(np.abs(z) ** 2)) + 1e-12
    sintonia = float((rx or {}).get("nominal_hz") or f_sintonia)
    previo = float(np.clip(F_SAT - sintonia, -6000, 6000))     # el IQ va centrado en lo que sintonizo el grabador
    z = z * np.exp(-2j * np.pi * previo * np.arange(len(z)) / FS)
    w = resample_poly(z, 1, 2)                                 # tiempo real = 2 x tiempo interno; frecuencia real = interna / 2
    del z
    log(f"{nom}: buscando ráfagas de 4800 baudios"); progreso(0.03)
    t, sc, fo = TM.detector(w.astype(np.complex64), ventana=0.08, salto=0.01, max_desf=2500)
    sel = []
    for i in np.argsort(-sc):
        if len(sel) >= MAX_CANDIDATAS:
            break
        if all(abs(t[i] - t[j]) > 0.15 for j in sel):
            sel.append(i)
    if not sel:
        out["avisos"].append("No se detectaron ráfagas de 4800 baudios.")
        return out
    centro = float(np.median(fo[sel[:10]]))
    w = w * np.exp(-2j * np.pi * centro * np.arange(len(w)) / FS)
    out["desfase_hz"] = round(previo + centro / 2, 1)
    todo = {"o": w}
    for c in (3600, 4400, 5200, 6200, 7500):
        todo[f"lp{c}"] = fftconvolve(w, firwin(255, c, fs=FS), "same")
    pulsos = {bt: _pulso(bt) for bt in (0.3, 0.5, 1.0)}
    plantilla = D._bits(HDR, 6)
    pols = (1, -1); votos = []; halladas = []
    for hechos, i in enumerate(sel, 1):
        a = max(0, int((t[i] - 1.0) * FS)); b = min(len(w), int((t[i] + 1.2) * FS))
        pu, pol, tramas = _rafaga(float(t[i]) - a / FS, float(fo[i]) - centro, {k: v[a:b] for k, v in todo.items()}, pulsos, plantilla, pols)
        if pu >= UMBRAL_CABECERA:
            out["n_cabeceras"] += 1
            votos.append(pol)
            if len(pols) == 2 and len(votos) >= 3 and len(set(votos[:3])) == 1:
                pols = (votos[0],)
        for d, c in tramas.items():
            halladas.append((2 * float(t[i]), d, c))
        progreso(0.05 + 0.93 * hechos / len(sel))
        if hechos % 5 == 0:
            log(f"{nom}: ráfaga {hechos}/{len(sel)}, {out['n_cabeceras']} con cabecera, {len({h[1] for h in halladas})} trama(s)")
    unicas = []
    for th, d, c in sorted(halladas, key=lambda r: r[0]):
        u = next((u for u in unicas if u["d"] == d and abs(u["t"] - th) < 0.4), None)
        if u:
            u["c"] += c
        else:
            unicas.append({"t": th, "d": d, "c": c})
    out["n_tramas"] = out["n_coherente"] = len(unicas)
    local = dt.timedelta(hours=float(perfil["utc_offset_h"]))
    for u in unicas:
        o, dst = TM._dirs(u["d"]); uc = utc0 + dt.timedelta(seconds=u["t"])
        out["tramas"].append({"utc": uc.isoformat(timespec="milliseconds"), "local": (uc + local).strftime("%H:%M:%S"), "origen": o, "destino": dst,
                              "bytes": len(u["d"]), "metodo": "coherente", "coincidencias": u["c"], "debil": u["c"] < 5, "hex": u["d"].hex()})
    if unicas:
        carpeta.mkdir(exist_ok=True)
        ruta = carpeta / "OptiSat_tramas.csv"
        with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
            wr = csv.DictWriter(fh, list(out["tramas"][0])); wr.writeheader(); wr.writerows({k: C.celda_csv(v) for k, v in f.items()} for f in out["tramas"])
        kss = carpeta / "OptiSat_tramas.kss"
        kss.write_bytes(b"".join(b"\xc0\x00" + u["d"].replace(b"\xdb", b"\xdb\xdd").replace(b"\xc0", b"\xdb\xdc") + b"\xc0" for u in unicas))
        out["archivos"] = {"csv": ruta, "kiss": kss}
        try:
            est = OT.estructurar(out["tramas"])
            if est["registros"]:
                out["telemetria"] = est; out["archivos"]["registros"] = OT.guardar_csv(est, carpeta / "OptiSat_registros.csv"); out["avisos"] += est["avisos"]
        except Exception as e:
            out["avisos"].append(f"{nom}: no se pudo separar la telemetría ({e})")
        out["avisos"].append("OptiSat: «ABCDEF» parece un indicativo genérico; el satélite se atribuye por frecuencia y Doppler. No se conoce el significado de los datos.")
    elif out["n_cabeceras"]:
        out["avisos"].append(f"{nom}: se reconoció su cabecera en {out['n_cabeceras']} ráfaga(s), pero ninguna pasó el CRC. Sus paquetes llegaron con errores: conserva el IQ.")
    log(f"{nom}: {out['n_tramas']} trama(s) con CRC y estructura; cabecera en {out['n_cabeceras']} ráfaga(s)")
    progreso(1.0)
    return out
