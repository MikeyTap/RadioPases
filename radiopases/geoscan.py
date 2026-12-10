# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Satelites con trama Geoscan (plataforma Geoscan 3U): RTU MIREA1 (RS51S) y Geoscan 1 a 6. GFSK 9600 Bd desde la IQ o el audio.

La demodulacion FM y la correccion de frecuencia se hacen aqui; el reloj, la sincronia, el descifrado PN9 y el CRC-16 los hace
el decodificador GEOSCAN de gr_satellites con su perfil del satelite. Una trama solo sale de gr_satellites si pasa ese CRC."""
import csv
import datetime as dt
import numpy as np
from scipy.signal import firwin, fftconvolve
from . import config as C, digital, geoscan_tm as TM, iq_generico as IQG, kostka_pase as KP, perfiles as P, sat

FS = 48000
SATELITES = {61785: {"nombre": "RTU MIREA1", "alias": ("RTUMIREA1", "RS51S"), "f_hz": 436_200_000}}
SATELITES.update({n: {"nombre": nom, "alias": (nom.upper().replace("-", ""),), "f_hz": round(mhz * 1e6)}
                  for n, (nom, mhz, txs, _) in P.EXTRA.items() if txs[0][2] == "GEOSCAN"})
CORTES_HZ = (6000, 7500, 10000)                     # anchos del filtro previo a la demodulacion FM


def es_geoscan(norad, nombre=""):
    """NORAD del satelite si usa trama Geoscan y esta en la lista; si no, None."""
    if int(norad) in SATELITES:
        return int(norad)
    n = "".join(ch for ch in str(nombre or "").upper() if ch.isalnum())
    # GEOSCAN1..6 por nombre exacto (un alias corto no debe atrapar a otro satelite); los demas, por contenido
    return next((k for k, v in SATELITES.items() if n and any(a == n if a.startswith("GEOSCAN") else a in n for a in v["alias"])), None)


def _doppler(tle, utc0, n, perfil, f_hz):
    """Doppler (Hz) en cada muestra, interpolado de la orbita cada 5 s."""
    dur = n / FS; tabla, _, _ = sat.tabla_orbita(tle, utc0, dur, f_hz, f_hz, perfil, paso_s=5)
    return np.interp(np.arange(n) / FS, [f["t"] for f in tabla], [f["doppler_khz"] * 1e3 for f in tabla])


def _fm(z, corte):
    y = fftconvolve(z, firwin(255, corte, fs=FS), "same")
    d = np.angle(y[1:] * np.conj(y[:-1]))
    d = np.concatenate(([0.0], d))
    return (d / np.pi).astype(np.float32)


def _pn9(n):
    """Secuencia con la que el CC11xx mezcla los datos de la trama Geoscan."""
    reg = 0x1FF; out = bytearray()
    for _ in range(n):
        out.append(reg & 0xFF)
        for _ in range(8):
            reg = (reg >> 1) | (((reg ^ (reg >> 5)) & 1) << 8)
    return bytes(out)


def ubicar(z, tramas_hex, minimo=0.6):
    """Segundo de la grabacion en que sono cada trama ya comprobada: se compara la señal demodulada con la que esa
    trama tuvo que producir (sincronia + datos mezclados, 9600 baudios). None si no se parece lo suficiente."""
    y = _fm(np.asarray(z, np.complex64), 8000).astype(np.float64)
    c1 = np.concatenate(([0.0], np.cumsum(y))); c2 = np.concatenate(([0.0], np.cumsum(y * y))); out = []
    for h in tramas_hex:
        d = bytes.fromhex(h)
        datos = bytes.fromhex("930B51DE") + bytes(a ^ b for a, b in zip(d, _pn9(len(d))))
        tp = np.repeat(np.unpackbits(np.frombuffer(datos, np.uint8)) * 2.0 - 1, FS // 9600); tp -= tp.mean(); L = len(tp)
        if len(y) < L:
            out.append(None); continue
        var = (c2[L:] - c2[:-L]) - (c1[L:] - c1[:-L]) ** 2 / L
        s = fftconvolve(y, tp[::-1], "valid") / np.sqrt(np.maximum(var, 1e-9) * np.sum(tp * tp))
        i = int(np.argmax(s))
        out.append(round(i / FS, 2) if s[i] >= minimo else None)
    return out


def censo(z, tramas, minimo=0.55):
    """Cuenta las transmisiones oidas, aunque no pasen el CRC: busca preambulo y sincronia y compara la cabecera con la de
    las tramas ya comprobadas (85 % de bits iguales). Un tipo del que no salio ninguna trama no se puede reconocer."""
    y = _fm(np.asarray(z, np.complex64), 7000).astype(np.float64); sps = FS // 9600
    sinc = np.repeat(np.unpackbits(np.frombuffer(bytes.fromhex("AAAA930B51DE"), np.uint8)) * 2.0 - 1, sps); sinc -= sinc.mean(); L = len(sinc)
    cab = {}                                                # tipo -> bits de la cabecera de una trama comprobada
    for t in tramas:
        d = bytes.fromhex(t["hex"]); clave = "baliza" if d[:2] == b"\x84\x8a" else "otro"
        cab.setdefault(clave, np.unpackbits(np.frombuffer(d[:16 if clave == "baliza" else 5], np.uint8)))
    vacio = {"series": [], "horas_otro": []}
    if not cab or len(y) < L:
        return vacio
    c1 = np.concatenate(([0.0], np.cumsum(y))); c2 = np.concatenate(([0.0], np.cumsum(y * y)))
    var = (c2[L:] - c2[:-L]) - (c1[L:] - c1[:-L]) ** 2 / L
    s = fftconvolve(y, sinc[::-1], "valid") / np.sqrt(np.maximum(var, 1e-9) * np.sum(sinc * sinc))
    cand = np.where(s > minimo)[0]; picos = []
    for i in cand[np.argsort(-s[cand])]:
        if all(abs(i - j) > 2000 for j in picos):
            picos.append(int(i))
    nmax = max(len(b) for b in cab.values()) // 8; pn = np.frombuffer(_pn9(nmax), np.uint8); oidas = {k: [] for k in cab}
    for i in sorted(picos):
        tramo = np.convolve(y[i:i + L + nmax * 8 * sps + 10] - y[i:i + L].mean(), np.ones(sps) / sps, "same"); mejor = (0.0, None)
        for fase in range(-3, 4):
            idx = L + sps // 2 + fase + np.arange(nmax * 8) * sps
            if idx[-1] >= len(tramo):
                continue
            bits = np.unpackbits(np.packbits(tramo[idx] > 0) ^ pn)
            for clave, b in cab.items():
                igual = float(np.mean(bits[:len(b)] == b))
                if igual > mejor[0]:
                    mejor = (igual, clave)
        if mejor[0] >= 0.85:
            oidas[mejor[1]].append(round(i / FS, 1))
    leidas = [t["segundo"] for t in tramas if isinstance(t.get("segundo"), (int, float))]
    out = {"series": [], "horas_otro": []}
    for clave, nombre in (("baliza", "Baliza de telemetría"), ("otro", "Segundo paquete (sin documentar)")):
        seg = oidas.get(clave)
        if seg:
            marcas = [[x, any(abs(x - l) < 0.5 for l in leidas)] for x in seg]
            out["series"].append({"clave": clave, "nombre": nombre, "oidas": len(seg), "leidas": sum(m[1] for m in marcas),
                                  "cada_s": round(float(np.median(np.diff(seg)))) if len(seg) > 1 else None, "segundos": marcas})
    for t in tramas:                                        # el paquete 0c984605bd42 trae una hora Unix en milisegundos
        d = bytes.fromhex(t["hex"])
        if d[:6] == bytes.fromhex("0c984605bd42"):
            ms = int.from_bytes(d[6:14], "little")
            if 1_600_000_000_000 < ms < 2_500_000_000_000:
                out["horas_otro"].append(dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).strftime("%H:%M:%S"))
    return out


def resumen_telemetria(tele):
    """[(nombre, texto)] con el rango de cada medida en las balizas del pase."""
    vals = [t["valores"] for t in tele or [] if t.get("valores")]
    if not vals:
        return []
    def rango(clave, unidad, escala=1, dec=0):
        x = [v[k] / escala for v in vals for k in clave.split("+")]
        a, b = (f"{n:.{dec}f}".replace(".", ",") for n in (min(x), max(x)))
        return ((a if a == b else f"{a} a {b}") + f" {unidad}").strip()
    modos = sorted({TM.NOMBRES["eps_mode"].get(v["eps_mode"], str(v["eps_mode"])) for v in vals})
    actitud = sorted({TM.NOMBRES["adcs_modo"].get(v["adcs_modo"], str(v["adcs_modo"])) for v in vals})
    out = [("Modo de energía", ", ".join(modos)), ("Batería", rango("celda_total_mv", "V", 1000, 2)),
           ("Consumo", rango("consumo_ma", "mA")), ("Paneles solares", rango("paneles_ma", "mA")),
           ("Celdas de batería", rango("t_celda1+t_celda2", "°C"))]
    for clave, nombre in (("t_xp", "Cara +X"), ("t_xn", "Cara −X"), ("t_yp", "Cara +Y"), ("t_yn", "Cara −Y")):
        if all(v[clave] != -128 for v in vals):             # -128: sensor ausente o sin respuesta
            out.append((nombre, rango(clave, "°C")))
    return out + [("Radio", rango("t_radio", "°C")), ("RSSI del receptor", rango("rssi", "dBm")),
                  ("Control de actitud", ", ".join(actitud)), ("Paquetes enviados", rango("enviados", ""))]


def analizar(num, ruta_iq, audio, utc0, tle, perfil, f_sintonia, carpeta, rx=None, log=print, progreso=lambda p: None):
    info = SATELITES[num]; nom = info["nombre"]
    out = {"nombre": nom, "modo": "GFSK 9600, trama Geoscan", "n_tramas": 0, "fuente": None, "tramas": [], "avisos": []}
    perfiles = digital.perfiles_existentes([num])
    if not C.GRSAT or not perfiles:
        out["avisos"].append(f"{nom}: para decodificar sus paquetes hace falta gr_satellites (viene con radioconda).")
        return out
    iq = KP.leer_iq(ruta_iq) if ruta_iq else None
    z0 = None                                               # IQ centrado, para ubicar las tramas en el tiempo
    senales = []                                            # (etiqueta, funcion que entrega el audio FM)
    if iq and iq[0] == FS:
        out["fuente"] = "IQ"
        z = iq[1].astype(np.complex64)
        rx = rx or {}
        sintonia = float(rx.get("nominal_hz") or f_sintonia)  # el IQ va centrado en lo que sintonizo el grabador
        fijo = float(np.clip(info["f_hz"] - sintonia, -12000, 12000)); n = np.arange(len(z)) / FS
        corregido = rx.get("doppler_correction")             # True/False si el pass.json lo dice; None si no se sabe
        modos = [("sin_doppler", None)] if corregido else [("con_doppler", True)] if corregido is False else [("sin_doppler", None), ("con_doppler", True)]
        for etiqueta, usar in modos:
            fase = fijo * n
            if usar:
                fase = fase + np.cumsum(_doppler(tle, utc0, len(z), perfil, info["f_hz"])) / FS
            zc = (z * np.exp(-2j * np.pi * fase)).astype(np.complex64)
            if z0 is None:
                z0 = zc
            for corte in CORTES_HZ:
                senales.append((f"{etiqueta}_{corte}", lambda zc=zc, corte=corte: _fm(zc, corte)))
            est = IQG.desfase_rafagas(zc, 9600, 2400)          # el desfase que quede se estima y se prueba ademas
            if est is not None and abs(est) > 300:
                for corte in CORTES_HZ:
                    senales.append((f"{etiqueta}_{corte}_{est:+.0f}", lambda zc=zc, corte=corte, est=est: IQG.audio_fm(zc, est, corte)))
    else:
        out["fuente"] = "audio"
        out["avisos"].append(f"{nom}: sin IQ solo se prueba el audio. Sirve únicamente si es audio FM sin filtrar; guarda la IQ del SDR.")
        senales.append(("audio", lambda: np.asarray(audio, np.float32)))
    carpeta.mkdir(exist_ok=True); tmp = carpeta / "_tmp.raw"; unicas = {}
    try:
        for hechos, (etiqueta, hacer) in enumerate(senales, 1):
            tramas, _ = digital._correr(perfiles[0], hacer(), tmp)
            for t in tramas:
                if t["bytes"]:
                    unicas.setdefault(t["bytes"], set()).add(etiqueta)
            progreso(hechos / len(senales))
            log(f"{nom}: prueba {hechos}/{len(senales)}, {len(unicas)} trama(s) distinta(s)")
    finally:
        tmp.unlink(missing_ok=True)
    out["n_tramas"] = len(unicas)
    out["tramas"] = [{"n": k, "bytes": len(d), "indicativos": digital._indicativo_ax25(d) or "", "variantes": len(v), "segundo": "", "hex": d.hex()}
                     for k, (d, v) in enumerate(unicas.items(), 1)]
    if unicas and out["fuente"] == "IQ":
        for f, s in zip(out["tramas"], ubicar(z0, [f["hex"] for f in out["tramas"]])):
            f["segundo"] = "" if s is None else s
        out["censo"] = censo(z0, out["tramas"])
    out["telemetria"] = [{"n": f["n"], **t} for f, d in zip(out["tramas"], unicas) if (t := TM.leer(d))]
    out["resumen"] = resumen_telemetria(out["telemetria"])
    if unicas:
        base = nom.replace(" ", "-")
        ruta = carpeta / f"{base}_tramas.csv"
        with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
            wr = csv.DictWriter(fh, list(out["tramas"][0])); wr.writeheader(); wr.writerows({k: C.celda_csv(v) for k, v in f.items()} for f in out["tramas"])
        kss = carpeta / f"{base}_tramas.kss"
        kss.write_bytes(b"".join(b"\xc0\x00" + d.replace(b"\xdb", b"\xdb\xdd").replace(b"\xc0", b"\xdb\xdc") + b"\xc0" for d in unicas))
        out["archivos"] = {"csv": ruta, "kiss": kss}
        if out["telemetria"]:
            tm = carpeta / f"{base}_telemetria.csv"
            with open(tm, "w", newline="", encoding="utf-8-sig") as fh:
                wr = csv.writer(fh); wr.writerow(["trama", "campo", "valor"])
                wr.writerows([t["n"], a, C.celda_csv(b)] for t in out["telemetria"] for a, b in t["campos"])
            out["archivos"]["telemetria"] = tm
    else:
        out["avisos"].append(f"{nom}: ninguna trama Geoscan pasó el CRC. Eso no demuestra que no transmitiera: conserva la grabación.")
    log(f"{nom}: {out['n_tramas']} trama(s) con CRC")
    return out
