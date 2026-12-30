# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""CANVAS (LASP, Universidad de Colorado; NORAD 68635): balizas de estado en GMSK 9600, AX.25 y paquetes CCSDS.

Lee la grabacion IQ rafaga por rafaga con un demodulador coherente. El orden y los nombres de los campos siguen la
definicion publica canvas.ksy de satnogs-decoders (ver CREDITOS.md); aqui no se copia su codigo.

Una trama se acepta si cierra el CRC-16 de AX.25. Si para leerla hubo que cambiar 1 o 2 bits, ademas debe cerrar el
Fletcher-32 que lleva el propio paquete (formula deducida de las tramas recibidas)."""
import csv
import datetime as dt
import re
import struct
import time
import numpy as np
from scipy.ndimage import median_filter, uniform_filter1d
from scipy.signal import firwin, fftconvolve
from . import kostka as K
from .audio import leer_iq

FS = 48000
BAUD = 9600
SPS = 5
NORAD = 68635
EPOCA = dt.datetime(2000, 1, 1)
CABECERA = bytes.fromhex("86829cac82a6609882a6a04040e103f0")        # LASP -> CANVAS, UI

SPEC = """fsw_major B|fsw_minor B|fsw_patch B|fsw_image B|seq_auto B|seq_op B|seq_buf_auto H|seq_buf_op H|fp_resp H|fp_passive H|fp_err H|des_met_s I|des_cycle H|cmd_recv H|cmd_fmt H|cmd_rjct H|cmd_succ H|pad1 I|cmd_fail B|cmd_xsum B|store_wr_misc I|store_rd_misc I|store_pbk_misc I|store_wr_sci I|store_rd_sci I|store_pbk_sci I|log_msgid H|adcs_hk H|adcs_alive B|adcs_eclipse B|adcs_rx H|adcs_rej H|batt1_temp H|batt2_temp H|battpcb_temp H|panel1_temp H|panel2_temp H|pnl_i H|pnl_v H|pnl3_i H|pnl3_v H|xact_i H|xact_v H|v3_i H|v3_v H|pnl2_i H|pnl2_v H|pnl1_i H|pnl1_v H|bus_i H|bus_v H|v12_i H|v12_v H|temp_12vo h|temp_3v3 h|batt_curr h|soc H|heater H|sp1_ocv H|sp2_ocv H|sp3_ocv H|clt_cnt B|mode B|adcs_acpt B|adcs_cmdrej B|eps_err0 I|eps_err1 I|sd0 B|sd1 B|sd2 B|bits_pld B|bits_eps H|t_digital H|t_ana H|t_cdh H|t_back H|d33_i h|d33_v h|d18_i h|d18_v h|d10_i h|d10_v h|a12_i h|a12_v h|a25_i h|a25_v h|hstx_pwr H|hstx_temp H|hstx_curr H|clt_thr I|q1 i|q2 i|q3 i|q4 i|rate1 i|rate2 i|rate3 i|rw1 h|rw2 h|rw3 h|sun_err H|css1 h|css2 h|css3 h|att_mode B|sun_state B|ana_det_temp h|ana_mot_temp h|checksum I"""
CAMPOS = [s.split() for s in SPEC.split("|")]
FMT = ">" + "".join(c for _, c in CAMPOS)              # 236 bytes

MODOS = {0: "PHOENIX", 1: "SEGURO", 2: "NOMINAL"}
SD = {0: "apagada", 1: "encendida", 11: "lista", 15: "fallida"}


def es_canvas(norad, nombre=""):
    return int(norad or 0) == NORAD or bool(re.fullmatch(r"\s*CANVAS\s*", nombre or "", re.I))


def fletcher32(d):
    a = b = 0
    for i in range(0, len(d) - len(d) % 2, 2):
        a = (a + (d[i] | d[i + 1] << 8)) % 65535
        b = (b + a) % 65535
    return b << 16 | a


def suma_ok(trama):
    return len(trama) > 40 and fletcher32(trama[16:-4]) == int.from_bytes(trama[-4:], "big")


def rafagas(z, fs=FS):
    """[(segundo, duracion, fuerza_db)] de la potencia en el canal, sobre el nivel de fondo."""
    y = fftconvolve(z, firwin(201, 8000, fs=fs), "same")
    paso = fs // 100
    p = np.add.reduceat(np.abs(y) ** 2, np.arange(0, len(y), paso)) / paso
    db = 10 * np.log10(p + 1e-9)
    s = uniform_filter1d(db, 5)
    s = s - median_filter(db, min(3001, len(db)))
    on = np.r_[False, s > 1.5, False]
    bordes = np.flatnonzero(on[1:] != on[:-1])
    return [(a / 100, (b - a) / 100, float(s[a:b].max())) for a, b in zip(bordes[::2], bordes[1::2]) if 15 <= b - a <= 150]


def _tramas(a, corregida):
    out = []
    for _, d in K._tramas_en_bits(K._descifrar(a).view(np.int8)):
        d = bytes(d)
        if d[:16] == CABECERA and (not corregida or suma_ok(d)):
            out.append(d)
    return out


def _leer(s, buscar=False, fin=None):
    """Una rafaga (IQ) -> (trama, bits cambiados) o None. Con buscar, prueba a cambiar los simbolos mas dudosos."""
    n = np.arange(len(s))
    S2 = np.abs(np.fft.fft(fftconvolve(s, firwin(121, 12000, fs=FS), "same") ** 2, 1 << 17))
    fr = np.fft.fftfreq(1 << 17, 1 / FS)
    k = int(round(BAUD / 2 / (FS / (1 << 17))))
    idx = np.flatnonzero(np.abs(fr) < 22000)                   # GMSK: s^2 tiene dos rayas en 2*f0 +- baud/2
    puntos = S2[(idx - k) % (1 << 17)] + S2[(idx + k) % (1 << 17)]
    cand = []
    for o in np.argsort(puntos)[::-1]:
        f = fr[idx[o]] / 2
        if all(abs(f - c) > 60 for c in cand):
            cand.append(f)
        if len(cand) == 3:
            break
    t = np.arange(-SPS * 2, SPS * 2 + 1) / SPS
    pulsos = (np.where(np.abs(t) <= 1, np.cos(np.pi * t / 2), 0.0), np.exp(-t ** 2 * 2.0))
    for f0 in cand:
        base = s * np.exp(-2j * np.pi * f0 * n / FS)
        for corte in (6000, 4800, 7500):
            x = fftconvolve(base, firwin(121, corte, fs=FS), "same")
            for pulso in pulsos:
                mf = fftconvolve(x, pulso, "same")
                for fase in range(SPS):
                    y = mf[fase::SPS]
                    kk = np.arange(len(y))
                    for giro in (1j, -1j):
                        c = y * giro ** (kk % 4)
                        for df in (0.0, -12.0, 12.0, -25.0, 25.0):
                            if fin and time.time() > fin:
                                return None
                            cc = c * np.exp(-2j * np.pi * df * kk / BAUD)
                            for largo in (384, 128, 900):
                                q = cc ** 2
                                m = uniform_filter1d(q.real, largo) + 1j * uniform_filter1d(q.imag, largo)
                                v = np.real(cc * np.exp(-1j * np.unwrap(np.angle(m)) / 2))
                                sg = (v > 0).astype(np.uint8)
                                r = _tramas(sg[1:] ^ sg[:-1], False)
                                if r:
                                    return r[0], 0
                                if buscar and largo == 384 and df == 0.0:
                                    r = _corregir(y, v, sg)
                                    if r:
                                        return r
    return None


def _corregir(y, v, sg):
    env = np.flatnonzero(uniform_filter1d(np.abs(y), 50) > np.percentile(np.abs(y), 60))
    if len(env) < 500:
        return None
    a, b = env[0], env[-1]
    flojos = a + np.argsort(np.abs(v[a:b]))[:18]
    for i, p in enumerate(flojos):
        for p2 in [None, *flojos[i + 1:]]:
            g = sg.copy()
            g[p] ^= 1
            if p2 is not None:
                g[p2] ^= 1
            r = _tramas(g[1:] ^ g[:-1], True)
            if r:
                return r[0], 1 if p2 is None else 2
    return None


def interpretar(trama):
    """Trama AX.25 (sin CRC) -> baliza de estado como diccionario, o None si es otro tipo de paquete."""
    w, sec, largo = struct.unpack(">3H", trama[16:22])
    if w & 0x3FF != 0x20 or len(trama) < 28 + struct.calcsize(FMT):
        return None
    d = dict(zip((n for n, _ in CAMPOS), struct.unpack(FMT, trama[28:28 + struct.calcsize(FMT)])))
    reloj = struct.unpack(">I", trama[22:26])[0] + trama[26] / 256
    return {"secuencia": sec & 0x3FFF, "reloj": reloj, **d}


def resumen_estado(balizas):
    """(campo, valor) legibles. Solo lo que tiene escala clara; lo demas va en crudo en el CSV."""
    u = balizas[-1]

    def rango(k, div, dec, uni):
        lo, hi = min(b[k] for b in balizas) / div, max(b[k] for b in balizas) / div
        t = f"{lo:.{dec}f}" if f"{lo:.{dec}f}" == f"{hi:.{dec}f}" else f"{lo:.{dec}f} a {hi:.{dec}f}"
        return f"{t} {uni}".replace(".", ",")

    giro = [np.linalg.norm([b[f"rate{i}"] for i in (1, 2, 3)]) * 2.864788975654116e-07 for b in balizas]
    return [("Modo del satélite", MODOS.get(u["mode"], str(u["mode"]))),
            ("Carga de batería", rango("soc", 1, 0, "%")),
            ("Bus principal", rango("bus_v", 1000, 2, "V")),
            ("Rieles de 3,3 y 12 V", rango("v3_v", 1000, 2, "V") + " · " + rango("v12_v", 1000, 2, "V")),
            ("Comandos ejecutados", f"{u['cmd_succ']} de {u['cmd_recv']} recibidos, {u['cmd_rjct']} rechazados"),
            ("Giro del satélite", f"{min(giro):.2f} a {max(giro):.2f} grados por segundo".replace(".", ",")),
            ("Control de actitud", "activo" if u["adcs_alive"] == 2 else "sin respuesta"),
            ("Instrumento científico", "apagado" if not u["bits_pld"] & 3 else "encendido"),
            ("Tarjetas de memoria", ", ".join(f"SD{i} {SD.get(u[f'sd{i}'], u[f'sd{i}'])}" for i in range(3))),
            ("Programa de vuelo", f"{u['fsw_major']}.{u['fsw_minor']}.{u['fsw_patch']}")]


def analizar(ruta_iq, utc0, carpeta, log=print, progreso=lambda p: None, extra_s=420.0):
    """extra_s: tiempo maximo dedicado a recuperar rafagas cambiando bits."""
    out = {"nombre": "CANVAS", "modo": "GMSK 9600 AX.25 CCSDS", "n_tramas": 0, "n_balizas": 0, "n_corregidas": 0, "n_rafagas": 0,
           "estado": [], "tramas": [], "avisos": []}
    iq = leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != FS:
        out["avisos"].append("CANVAS: sus balizas se leen desde la grabación IQ (banda base, 48 kHz): carga ese WAV o un ZIP que lo incluya.")
        return out
    z = np.asarray(iq[1], np.complex128)
    z = z / (np.std(z) + 1e-20)
    rs = rafagas(z)
    out["n_rafagas"] = len(rs)
    trozo = lambda t, d: z[int(max(0.0, t - 0.06) * FS):int((t + d + 0.1) * FS)]
    halladas = {}
    for i, (t, d, _) in enumerate(rs):
        progreso(0.3 * i / max(len(rs), 1))
        r = _leer(trozo(t, d))
        if r:
            halladas[i] = r
    fin = time.time() + extra_s
    faltan = sorted((i for i in range(len(rs)) if i not in halladas), key=lambda i: -rs[i][2])
    for j, i in enumerate(faltan):
        if time.time() > fin:
            break
        progreso(0.3 + 0.7 * j / max(len(faltan), 1))
        r = _leer(trozo(*rs[i][:2]), buscar=True, fin=fin)
        if r:
            halladas[i] = r
    vistas = set()
    balizas = []
    for i in sorted(halladas):
        trama, bits = halladas[i]
        if trama in vistas:
            continue
        vistas.add(trama)
        b = interpretar(trama)
        out["tramas"].append({"segundo": round(rs[i][0], 1), "bytes": len(trama), "bits_corregidos": bits,
                              "tipo": "baliza de estado" if b else f"paquete APID {struct.unpack('>H', trama[16:18])[0] & 0x3FF}",
                              "hex": trama.hex()})
        if b:
            balizas.append({"segundo": round(rs[i][0], 1), "bits_corregidos": bits, **b})
    out["n_tramas"] = len(out["tramas"])
    out["n_balizas"] = len(balizas)
    out["n_corregidas"] = sum(t["bits_corregidos"] > 0 for t in out["tramas"])
    if balizas:
        out["estado"] = resumen_estado(balizas)
        out["reloj_utc"] = (EPOCA + dt.timedelta(seconds=balizas[-1]["reloj"])).strftime("%Y-%m-%d %H:%M:%S")
        out["series"] = {"segundo": [b["segundo"] for b in balizas], "bus_v": [b["bus_v"] / 1000 for b in balizas],
                         "giro": [round(float(np.linalg.norm([b[f"rate{i}"] for i in (1, 2, 3)]) * 2.864788975654116e-07), 4) for b in balizas],
                         "panel": [[b[f"pnl{i}_v"] / 1000 for b in balizas] for i in (1, 2, 3)]}
    if out["n_tramas"]:
        carpeta.mkdir(parents=True, exist_ok=True)
        hx = carpeta / "CANVAS_tramas.hex"
        hx.write_text("\n".join(t["hex"] for t in out["tramas"]) + "\n", encoding="utf-8")
        out["archivos"] = {"hex": hx}
        if balizas:
            f = carpeta / "CANVAS_balizas.csv"
            with open(f, "w", newline="", encoding="utf-8-sig") as fh:
                w = csv.DictWriter(fh, list(balizas[0]))
                w.writeheader()
                w.writerows(balizas)
            out["archivos"]["csv"] = f
    elif rs:
        out["avisos"].append(f"CANVAS: hay {len(rs)} ráfagas pero ninguna pasó la comprobación CRC: no cuenta como paquete recibido.")
    log(f"CANVAS: {out['n_tramas']} trama(s), {out['n_balizas']} baliza(s), {out['n_corregidas']} con bits corregidos, de {len(rs)} ráfagas")
    return out
