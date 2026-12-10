# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""NIGHTJAR (RIoT, NORAD 60535): FSK 4800 baudios, AX.25 con G3RUH, desde la grabacion IQ.

El satelite repite cada ~17 s un ciclo de cuatro paquetes (tipos 0x80 a 0x83); el primero es un saludo en texto. El
formato de los demas no esta documentado: solo se muestra el contador de segundos del tipo 0x82, que se deduce del pase."""
import csv
import datetime as dt
import struct

import numpy as np
from scipy.signal import fftconvolve, firwin

from . import config as C, digital, iq_generico as IQG, kostka_pase as KP, sat

FS = 48000
SPS = 10                                  # muestras por bit a 4800 baudios
NORAD, F_HZ = 60535, 435_350_000
CICLO_S = 17.035                          # periodo del ciclo medido en el pase del 9-dic-2026
BANDERA = [0, 1, 1, 1, 1, 1, 1, 0]


def es_nightjar(norad, nombre):
    n = "".join(ch for ch in str(nombre or "").upper() if ch.isalnum())
    return int(norad or 0) == NORAD or n == "NIGHTJAR"


def _fcs(d):
    c = 0xFFFF
    for b in d:
        c ^= b
        for _ in range(8):
            c = (c >> 1) ^ 0x8408 if c & 1 else c >> 1
    return c ^ 0xFFFF


def _flujos(z, desfases, cortes=(3000, 3800, 5000), fases=range(0, SPS, 2)):
    """Bits ya des-mezclados (G3RUH) y des-codificados (NRZI) para cada desfase, filtro y fase de muestreo."""
    n = np.arange(len(z))
    for off in desfases:
        zc = (z * np.exp(-2j * np.pi * off * n / FS)).astype(np.complex64)
        for corte in cortes:
            y = fftconvolve(zc, firwin(127, corte, fs=FS), "same")
            d = np.concatenate(([0], np.angle(y[1:] * np.conj(y[:-1])))).astype(np.float32)
            d -= fftconvolve(d, np.ones(4800) / 4800, "same").astype(np.float32)
            sm = fftconvolve(d, np.ones(7) / 7, "same")
            for fase in fases:
                b = (sm[fase::SPS] > 0).astype(np.uint8)
                ds = b.copy(); ds[12:] ^= b[:-12]; ds[17:] ^= b[:-17]
                nz = np.ones_like(ds); nz[1:] = 1 ^ (ds[1:] ^ ds[:-1])
                yield (off, corte), fase, nz


def _hdlc(bits):
    """(posicion_en_bits, trama sin FCS) de cada trama con CRC correcto e indicativos legibles."""
    v = np.lib.stride_tricks.sliding_window_view(bits, 8)
    fl = np.where((v == np.array(BANDERA, np.uint8)).all(1))[0]
    for a, b in zip(fl[:-1], fl[1:]):
        if not 17 * 8 <= b - a - 8 <= 3000:
            continue
        out, unos = [], 0
        for bit in bits[a + 8:b].tolist():
            if unos == 5:
                if bit:
                    break
                unos = 0; continue
            out.append(bit); unos = unos + 1 if bit else 0
        else:
            if len(out) % 8:
                continue
            by = np.packbits(np.array(out, np.uint8), bitorder="little").tobytes()
            if len(by) >= 18 and _fcs(by[:-2]) == int.from_bytes(by[-2:], "little") and digital._indicativo_ax25(by[:-2]):
                yield int(a), by[:-2]


def _esperados(trama):
    """La trama tal como deberia leerse tras des-codificar, en +1/-1, para reconocerla aunque tenga errores."""
    by = trama + _fcs(trama).to_bytes(2, "little"); out, unos = [], 0
    for b in np.unpackbits(np.frombuffer(by, np.uint8), bitorder="little").tolist():
        out.append(b); unos = unos + 1 if b else 0
        if unos == 5:
            out.append(0); unos = 0
    return np.array(BANDERA + out + BANDERA, np.float32) * 2 - 1


def censo(z, tramas, desfase):
    """Ciclos oidos: en cada hueco de 17 s se compara con los paquetes ya comprobados. Coincidir por encima de lo que da
    el ruido dice que el paquete estaba ahi; no recupera su contenido."""
    por_tipo = {bytes.fromhex(t["hex"])[19]: bytes.fromhex(t["hex"]) for t in tramas}
    if not por_tipo:
        return {"series": [], "horas_otro": []}
    flujos = [nz.astype(np.float32) * 2 - 1 for _, _, nz in _flujos(z, (desfase,), (3000, 3800))]
    dur = len(z) / FS

    def mejor(trama, t0, t1):
        tp = _esperados(trama); L = len(tp); m = 0.0
        for s in flujos:
            a = max(int(t0 * 4800), 0); b = min(int(t1 * 4800) + L, len(s))
            if b - a >= L:
                m = max(m, float(fftconvolve(s[a:b], tp[::-1], "valid").max()) / L)
        return (m + 1) / 2                                  # fraccion de bits iguales

    ref = tramas[0]; fase = (ref["segundo"] - 0.17 * (bytes.fromhex(ref["hex"])[19] - 0x80)) % CICLO_S
    huecos = np.arange(fase, max(dur - 1.0, fase), CICLO_S)
    # umbral: lo que se consigue entre ciclos, donde no puede haber nada, con un margen
    ruido = max(mejor(f, t + 5.0, t + 5.8) for f in por_tipo.values() for t in huecos[::max(1, len(huecos) // 6)])
    umbral = max(0.68, ruido + 0.05)
    marcas = []
    for t in huecos:
        n = 0
        for tipo, f in por_tipo.items():
            ini = t + 0.17 * (tipo - 0x80)
            seq = (bytes.fromhex(ref["hex"])[16] + 4 * int(round((ini - ref["segundo"]) / CICLO_S)) + tipo - bytes.fromhex(ref["hex"])[19]) & 0xFF
            g = bytearray(f); g[16] = seq
            n += mejor(bytes(g), ini - 0.4, ini + 0.4) >= umbral
        if n:
            marcas.append([round(float(t), 1), any(abs(x["segundo"] - t) < 1.0 for x in tramas)])
    serie = {"clave": "ciclo", "nombre": "Ciclos de 4 paquetes", "oidas": len(marcas), "leidas": sum(m[1] for m in marcas),
             "cada_s": 17, "segundos": marcas, "huecos": len(huecos)}
    return {"series": [serie] if marcas else [], "horas_otro": []}


def resumen_telemetria(tramas):
    """[(nombre, texto)] solo con lo que se puede afirmar."""
    out = []
    textos = sorted({bytes.fromhex(t["hex"])[20:].decode("ascii", "replace") for t in tramas if bytes.fromhex(t["hex"])[19] == 0x80})
    if textos:
        out.append(("Mensaje", textos[0]))
    ind = sorted({t["indicativos"].split(">")[-1] for t in tramas if t["indicativos"]})
    if ind:
        out.append(("Indicativo", ", ".join(ind)))
    seg = [struct.unpack_from("<I", bytes.fromhex(t["hex"]), 22)[0] for t in tramas
           if bytes.fromhex(t["hex"])[19] == 0x82 and len(t["hex"]) >= 52]
    if seg:
        miles = lambda x: f"{x:,}".replace(",", " ")
        out.append(("Contador de segundos", miles(min(seg)) if min(seg) == max(seg) else f"{miles(min(seg))} a {miles(max(seg))}"))
        out.append(("Equivale a (¿desde el reinicio?)", f"{max(seg) / 86400:.1f} días".replace(".", ",")))
    return out


def analizar(ruta_iq, utc0, tle, perfil, f_sintonia, carpeta, rx=None, log=print, progreso=lambda p: None):
    out = {"nombre": "NIGHTJAR", "modo": "FSK 4800, AX.25 G3RUH", "n_tramas": 0, "fuente": "IQ", "tramas": [], "avisos": []}
    iq = KP.leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != FS:
        out["avisos"].append("NIGHTJAR: sus paquetes se leen desde la grabación IQ (banda base, 48 kHz) del SDR: carga ese WAV (48 kHz, con el nombre terminado en _IQ) o un ZIP que lo incluya.")
        return out
    rx = rx or {}
    z = np.asarray(iq[1], np.complex64)
    sintonia = float(rx.get("nominal_hz") or f_sintonia)
    n = np.arange(len(z)) / FS
    fase = (F_HZ - sintonia if abs(F_HZ - sintonia) <= 12000 else 0) * n
    if rx.get("doppler_correction") is False:
        tabla, _, _ = sat.tabla_orbita(tle, utc0, len(z) / FS, F_HZ, F_HZ, perfil, paso_s=5)
        fase = fase + np.cumsum(np.interp(n, [f["t"] for f in tabla], [f["doppler_khz"] * 1e3 for f in tabla])) / FS
    z = (z * np.exp(-2j * np.pi * fase)).astype(np.complex64)
    est = IQG.desfase_rafagas(z, 4800, 1200)
    desfases = [-2400.0, 0.0] + ([float(est)] if est is not None and min(abs(est + 2400), abs(est)) > 60 else [])
    halladas = {}                                           # trama -> [variantes, segundos, desfase]
    total = len(desfases) * 3 * 5
    for hecho, (variante, f, bits) in enumerate(_flujos(z, desfases), 1):
        for pos, d in _hdlc(bits):
            t = (pos * SPS + f) / FS
            e = halladas.setdefault((d, int(t // 2)), [set(), t, variante[0]]); e[0].add(variante + (f,))
        progreso(0.6 * hecho / total)
    unicas = []
    for (d, _), (v, t, off) in sorted(halladas.items(), key=lambda kv: kv[1][1]):
        if not any(u[0] == d and abs(u[2] - t) < 1.0 for u in unicas):
            unicas.append((d, len(v), t, off))
    out["n_tramas"] = len(unicas)
    out["tramas"] = [{"n": k, "bytes": len(d), "indicativos": digital._indicativo_ax25(d), "variantes": v,
                      "segundo": round(t, 2), "hex": d.hex()} for k, (d, v, t, _) in enumerate(unicas, 1)]
    if not unicas:
        out["avisos"].append("NIGHTJAR: ningún paquete pasó el CRC. Eso no demuestra que no transmitiera: conserva la grabación.")
        log("NIGHTJAR: sin paquetes con CRC")
        return out
    out["desfase_hz"] = int(unicas[0][3])
    out["censo"] = censo(z, out["tramas"], unicas[0][3]); progreso(1.0)
    out["resumen"] = resumen_telemetria(out["tramas"])
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / "NIGHTJAR_tramas.csv"
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.DictWriter(fh, list(out["tramas"][0])); wr.writeheader(); wr.writerows({k: C.celda_csv(v) for k, v in f.items()} for f in out["tramas"])
    kss = carpeta / "NIGHTJAR_tramas.kss"
    kss.write_bytes(b"".join(b"\xc0\x00" + d.replace(b"\xdb", b"\xdb\xdd").replace(b"\xc0", b"\xdb\xdc") + b"\xc0" for d, *_ in unicas))
    out["archivos"] = {"csv": ruta, "kiss": kss}
    log(f"NIGHTJAR: {out['n_tramas']} paquete(s) con CRC")
    return out
