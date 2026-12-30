# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
# Campos de telemetria derivados de satnogs-decoders (Libre Space Foundation), AGPL-3.0. Ver CREDITOS.md.
"""Satelites con trama USP de SPUTNIX: Luca-1 (RS90S), QMR-KWT-2 (RS95S) y UMKA-1 (RS40S). GMSK 9600 Bd desde la IQ.

Aqui se buscan las rafagas y se demodulan de forma coherente (GMSK visto como MSK). La sincronia, el Viterbi, el
descifrado y el Reed-Solomon los hace el lector USP de gr_satellites (usp_deframe.py, en un proceso aparte).
La telemetria se separa con la estructura sputnixusp.ksy de satnogs-decoders. Es la estructura general de la
plataforma: solo se muestran los valores tal como llegan, sin escalas que la fuente no da."""
import csv
import datetime as dt
import json
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
import numpy as np
from scipy.signal import firwin, fftconvolve, resample_poly
from . import config as C, digital, sat
from .audio import leer_iq

FS = 48000
FS2 = 96000
SPS = 10                                            # muestras por simbolo a 96 kS/s
SATELITES = {67287: {"nombre": "Luca-1 (RS90S)", "alias": ("RS90S", "LUCA1", "LUČA1"), "f_hz": 437_180_000, "base": "RS90S"},
             67291: {"nombre": "RS95S (QMR-KWT-2)", "alias": ("RS95S", "QMRKWT2"), "f_hz": 436_950_000, "base": "RS95S"},
             57172: {"nombre": "UMKA-1 (RS40S)", "alias": ("UMKA1", "RS40S"), "f_hz": 437_625_000, "base": "UMKA1"},
             57182: {"nombre": "RS57S (Monitor-4)", "alias": ("RS57S", "MONITOR4"), "f_hz": 436_080_000, "base": "RS57S"},
             57180: {"nombre": "RS58S (Monitor-3)", "alias": ("RS58S", "MONITOR3"), "f_hz": 435_290_000, "base": "RS58S"},
             57189: {"nombre": "RS38S (VIZARD-meteo)", "alias": ("RS38S", "VIZARD"), "f_hz": 437_825_000, "base": "RS38S"},
             57203: {"nombre": "RS27S (UTMN2)", "alias": ("RS27S", "UTMN2"), "f_hz": 435_680_000, "base": "RS27S"},
             67290: {"nombre": "RS18S (Cholbon)", "alias": ("RS18S", "SAKHACUBE"), "f_hz": 437_350_000, "base": "RS18S"}}
FC_MAX = 3000                                       # Hz: desfase de portadora que se busca
VENTANA_S = 1.1                                     # trozo que se demodula alrededor de cada candidata
MAX_CANDIDATAS = 40
POR_BLOQUE = 8                                      # candidatas por cada llamada al lector
SCRIPT = Path(__file__).with_name("usp_deframe.py")

BALIZA = ("<bbBBbbBBIIIHHB", "t_amp t_uhf rss_rx rssi_idle pf pb nres_uhf fl_uhf time_uhf uptime_uhf rxbitrate current_uhf uuhf_mv horarios")
ENERGIA = ("<3H3Hh5H4hBBBBHIIBB", "usb1 usb2 usb3 isb1 isb2 isb3 iab ich1 ich2 ich3 ich4 ich5 t1 t2 t3 t4 flags1 flags2 flags3 reserva uab_mv id_telemetria time_ps nres_ps fl_ps")
BLOQUES = {0x4246: BALIZA, 0xED21: ENERGIA}


def es_usp(norad, nombre=""):
    """NORAD del satelite si usa trama USP y esta en la lista; si no, None."""
    if int(norad) in SATELITES:
        return int(norad)
    n = "".join(ch for ch in str(nombre or "").upper() if ch.isalnum())
    return next((k for k, v in SATELITES.items() if n and any(a in n for a in v["alias"])), None)


def telemetria(trama):
    """Campos de los bloques conocidos que siguen a la cabecera AX.25 (16 bytes). {} si no encaja ninguno."""
    campos = {}; i = 16
    while i + 8 <= len(trama):
        tipo, _, _, largo = struct.unpack_from("<4H", trama, i)
        cuerpo = trama[i + 8:i + 8 + largo]; i += 8 + largo
        if len(cuerpo) != largo:
            break
        if tipo in BLOQUES:
            formato, nombres = BLOQUES[tipo]
            if struct.calcsize(formato) == largo:
                campos.update(zip(nombres.split(), struct.unpack(formato, cuerpo)))
    return campos


def candidatas(z, maximo=MAX_CANDIDATAS, progreso=lambda p: None):
    """[(puntaje, centro_s, portadora_hz)] de las posibles rafagas de 9600 Bd, sin solaparse.

    Al elevar al cuadrado una senal MSK aparecen dos rayas en 2*fc - 4800 y 2*fc + 4800 Hz. Se pide que esten LAS DOS
    (media geometrica): una portadora sola, aunque sea fuerte, no puntua."""
    filtrada = fftconvolve(z, firwin(255, 7500, fs=FS), "same")
    filtrada = (filtrada / (np.std(filtrada) + 1e-20)).astype(np.complex128)   # la IQ puede venir en escala de 16 bits
    largo, salto, n = int(0.4 * FS), int(0.1 * FS), 1 << 16
    df = FS / n; fcs = np.arange(-FC_MAX, FC_MAX + 1, df)
    alta = np.round((2 * fcs + 4800) / df).astype(int) % n; baja = np.round((2 * fcs - 4800) / df).astype(int) % n
    banda = np.abs(np.fft.fftfreq(n, 1 / FS)) < 12000
    inicios = range(0, max(1, len(z) - largo + 1), salto); todas = []
    for hechos, i in enumerate(inicios):
        trozo = filtrada[i:i + largo]
        if len(trozo) < largo:
            break
        p = np.abs(np.fft.fft(trozo ** 2, n)) ** 2
        puntos = np.sqrt(p[alta] * p[baja]) / (np.median(p[banda]) + 1e-20)
        k = int(np.argmax(puntos))
        todas.append((float(puntos[k]), (i + largo / 2) / FS, float(fcs[k])))
        if hechos % 500 == 0:
            progreso(hechos / len(inicios))
    elegidas = []
    for c in sorted(todas, reverse=True):
        if all(abs(c[1] - e[1]) >= 1.0 for e in elegidas):
            elegidas.append(c)
            if len(elegidas) >= maximo:
                break
    return elegidas


def _portadora_fina(y):
    """Portadora (Hz, hasta ±3000) de un trozo a 96 kS/s, con la pareja de rayas de la senal al cuadrado."""
    n = 1 << 18; s = np.abs(np.fft.fft(y ** 2, n)); paso = FS2 / n
    fcs = np.arange(-FC_MAX, FC_MAX + 1, paso / 2)
    puntos = s[np.round((2 * fcs + 4800) / paso).astype(int) % n] + s[np.round((2 * fcs - 4800) / paso).astype(int) % n]
    return float(fcs[int(np.argmax(puntos))])


def variantes(y, fc):
    """Simbolos suaves de un trozo (96 kS/s) con varios filtros, fases de reloj, giros y memorias de fase."""
    y = y * np.exp(-2j * np.pi * fc * np.arange(len(y)) / FS2)
    medio_seno = np.sin(np.pi * np.arange(2 * SPS + 1) / (2 * SPS))
    for h in (medio_seno / medio_seno.sum(), firwin(121, 5000, fs=FS2), firwin(121, 6200, fs=FS2)):
        m = fftconvolve(y, h, "same")
        for fase in range(SPS):
            r0 = m[fase::SPS]; k = np.arange(len(r0))
            for giro in (-1j, 1j):
                r = r0 * giro ** (k % 4)
                for memoria in (48, 128, 320):
                    prom = fftconvolve(r ** 2, np.ones(memoria) / memoria, "same")
                    c = np.real(r * np.exp(-0.5j * np.unwrap(np.angle(prom))))
                    s = np.concatenate(([0.0], c[1:] * c[:-1]))
                    yield (s / (np.std(s) + 1e-12)).astype(np.float32)


def simbolos(z, centro, fc_gruesa):
    """Todos los simbolos suaves (en las dos polaridades) de la candidata, seguidos y separados por silencios."""
    s0 = max(0, int((centro - VENTANA_S / 2) * FS)); trozo = z[s0:s0 + int(VENTANA_S * FS)]
    seg = resample_poly(trozo, 2, 1)
    medio = int((centro * FS - s0) * 2); parte = seg[max(0, medio - int(0.25 * FS2)):medio + int(0.25 * FS2)]
    portadoras = [_portadora_fina(parte)]
    if abs(portadoras[0] - fc_gruesa) > 40:           # las dos estimaciones no coinciden: se prueban ambas
        portadoras.append(fc_gruesa)
    hueco = np.zeros(600, np.float32); trozos = []
    for fc in portadoras:
        for s in variantes(seg, fc):
            trozos += [s, hueco, -s, hueco]
    trozos.append(np.zeros(20000, np.float32))
    return np.concatenate(trozos)


def _leer_bloque(rutas):
    """{indice: [bytes, ...]} con lo que el lector USP saco de cada archivo."""
    r = subprocess.run([sys.executable, str(SCRIPT), *map(str, rutas)], capture_output=True, text=True, errors="replace", timeout=900, env=C.entorno_gr())
    out = {}
    for linea in r.stdout.splitlines():
        if linea.startswith("USP "):
            _, k, datos = linea.split(" ", 2)
            out[int(k)] = [bytes.fromhex(h) for h in json.loads(datos)]
    if len(out) != len(rutas):
        raise RuntimeError("el lector USP de gr_satellites no terminó: " + (r.stderr or r.stdout)[-300:].strip())
    return out


def buscar_tramas(z, log=print, progreso=lambda p: None, maximo=MAX_CANDIDATAS):
    """{trama: {"t": segundo aproximado en que empieza, "portadora": Hz}} de un IQ a 48 kS/s ya centrado."""
    cands = sorted(candidatas(z, maximo, progreso=lambda p: progreso(0.1 * p)), key=lambda c: c[1])
    halladas = {}
    carpeta = Path(tempfile.mkdtemp(prefix="usp_"))
    try:
        for ini in range(0, len(cands), POR_BLOQUE):
            grupo = cands[ini:ini + POR_BLOQUE]; rutas = []
            for j, (_, centro, fc) in enumerate(grupo):
                ruta = carpeta / f"c{j}.f32"; simbolos(z, centro, fc).tofile(ruta); rutas.append(ruta)
            for j, tramas in _leer_bloque(rutas).items():
                for d in tramas:
                    halladas.setdefault(d, {"t": round(max(0.0, grupo[j][1] - 0.23), 1), "portadora": round(grupo[j][2])})
            progreso(0.1 + 0.9 * min(1.0, (ini + len(grupo)) / len(cands)))
            log(f"USP: {ini + len(grupo)}/{len(cands)} ráfagas posibles revisadas, {len(halladas)} trama(s)")
    finally:
        shutil.rmtree(carpeta, ignore_errors=True)
    return halladas


def _doppler(tle, utc0, n, perfil, f_hz):
    """Doppler (Hz) en cada muestra, interpolado de la orbita cada 5 s."""
    tabla, _, _ = sat.tabla_orbita(tle, utc0, n / FS, f_hz, f_hz, perfil, paso_s=5)
    return np.interp(np.arange(n) / FS, [f["t"] for f in tabla], [f["doppler_khz"] * 1e3 for f in tabla])


def _centrar(z, tle, utc0, perfil, f_sat, sintonia, corregido, avisos):
    """IQ con el satelite cerca de 0 Hz. Si no se sabe si el grabador quito el Doppler, se queda con la version que mejor puntua."""
    fijo = float(np.clip(f_sat - sintonia, -12000, 12000)); n = np.arange(len(z)) / FS
    def mover(con_doppler):
        fase = fijo * n
        if con_doppler:
            fase = fase + np.cumsum(_doppler(tle, utc0, len(z), perfil, f_sat)) / FS
        return (z * np.exp(-2j * np.pi * fase)).astype(np.complex64)
    if corregido is not None:
        return mover(not corregido)
    opciones = [mover(False), mover(True)]
    notas = [sum(c[0] for c in candidatas(o, 5)) for o in opciones]
    k = int(notas[1] > notas[0])
    avisos.append("USP: la grabación no dice si el SDR corrigió el Doppler; se usó la versión " + ("corregida aquí con la órbita." if k else "tal como llegó."))
    return opciones[k]


def _guardar(filas, tramas, carpeta, base):
    carpeta.mkdir(exist_ok=True)
    ruta = carpeta / f"{base}_tramas.csv"
    planas = [{**{k: v for k, v in f.items() if k not in ("telemetria", "hex")}, **f["telemetria"], "hex": f["hex"]} for f in filas]
    columnas = list(dict.fromkeys(k for f in planas for k in f if k != "hex")) + ["hex"]
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.DictWriter(fh, columnas, restval=""); wr.writeheader(); wr.writerows({k: C.celda_csv(v) for k, v in f.items()} for f in planas)
    kss = carpeta / f"{base}_tramas.kss"
    kss.write_bytes(b"".join(b"\xc0\x00" + d.replace(b"\xdb", b"\xdb\xdd").replace(b"\xc0", b"\xdb\xdc") + b"\xc0" for d in tramas))
    return {"csv": ruta, "kiss": kss}


def analizar(num, ruta_iq, utc0, tle, perfil, f_sintonia, carpeta, rx=None, log=print, progreso=lambda p: None):
    info = SATELITES[num]; nom = info["nombre"]
    out = {"nombre": nom, "modo": "GMSK 9600, trama USP", "n_tramas": 0, "tramas": [], "avisos": []}
    if not C.GRSAT:
        out["avisos"].append(f"{nom}: para decodificar sus tramas hace falta gr_satellites (viene con radioconda).")
        return out
    iq = leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != FS:
        out["avisos"].append(f"{nom}: para leer su telemetría 9600 hace falta la grabación IQ (banda base, 48 kHz) del SDR: carga ese WAV (48 kHz, con el nombre terminado en _IQ) o un ZIP que lo incluya. El audio solo no sirve.")
        return out
    rx = rx or {}
    sintonia = float(rx.get("nominal_hz") or f_sintonia)          # el IQ va centrado en lo que sintonizo el grabador
    z = _centrar(iq[1].astype(np.complex64), tle, utc0, perfil, info["f_hz"], sintonia, rx.get("doppler_correction"), out["avisos"])
    halladas = buscar_tramas(z, log=log, progreso=progreso)
    desfase_h = float(perfil["utc_offset_h"])
    for k, (d, h) in enumerate(sorted(halladas.items(), key=lambda r: r[1]["t"]), 1):
        u = utc0 + dt.timedelta(seconds=h["t"]); tm = telemetria(d); reloj = tm.get("time_uhf")
        naive = u.replace(tzinfo=None) if u.tzinfo else u
        pareja = (digital._indicativo_ax25(d) or "").split(">")      # viene como destino>origen: se muestra origen>destino
        out["tramas"].append({"n": k, "segundo": h["t"], "hora_local": f"{naive + dt.timedelta(hours=desfase_h):%H:%M:%S}", "utc": f"{naive:%H:%M:%S}",
                              "indicativos": ">".join(reversed(pareja)) if len(pareja) == 2 else "", "bytes": len(d),
                              "atraso_reloj_s": round((naive - dt.datetime(1970, 1, 1)).total_seconds() - reloj) if reloj else "",
                              "telemetria": tm, "hex": d.hex()})
    out["n_tramas"] = len(out["tramas"])
    if halladas:
        out["archivos"] = _guardar(out["tramas"], [bytes.fromhex(t["hex"]) for t in out["tramas"]], carpeta, info["base"])
    else:
        out["avisos"].append(f"{nom}: no se leyó ninguna trama USP. Eso no demuestra que no transmitiera: conserva la grabación.")
    log(f"{nom}: {out['n_tramas']} trama(s) USP")
    return out
