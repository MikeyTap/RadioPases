# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
# Campos de telemetria derivados de satnogs-decoders (Libre Space Foundation), AGPL-3.0. Ver CREDITOS.md.
"""CubeBel-2 (EU11S, NORAD 57175): balizas FSK 9600, AX.25 con G3RUH, desde la grabacion IQ.

Con senal justa cada trama llega con algun bit erroneo y el CRC falla. Se prueba entonces a invertir uno o dos bits
dudosos, y la trama solo se acepta si (a) el CRC cuadra, (b) las longitudes internas coinciden con la estructura de
CubeBel-2 y (c) la misma trama sale de al menos MIN_VARIANTES demodulaciones distintas, porque un CRC de 16 bits puede
cuadrar por azar. Aun asi una trama corregida es menos segura que una leida a la primera: se marca en "corregidos".
Campos segun cubebel2.ksy (satnogs-decoders); la estructura no da unidades, y las deducidas se marcan como tales."""
import csv
import itertools
import struct

import numpy as np
from scipy.ndimage import median_filter, uniform_filter1d
from scipy.signal import fftconvolve, firwin

from . import config as C, digital, kostka_pase as KP, sat

FS = 48000
NORAD, F_HZ = 57175, 436_990_000
CABECERA = bytes.fromhex("8aaa62b0b040608aaa6262a6406103f0")      # EU11S > EU1XX, UI, PID F0
BANDERA = [0, 1, 1, 1, 1, 1, 1, 0]
MIN_VARIANTES = 3                          # demodulaciones iguales para aceptar una trama corregida
MAX_CANDIDATAS = 160                       # demodulaciones que se intentan corregir por rafaga
BITS_1, BITS_2 = 90, 40                    # bits dudosos que se prueban de uno en uno y por parejas


def es_cubebel2(norad, nombre):
    n = "".join(ch for ch in str(nombre or "").upper() if ch.isalnum())
    return int(norad or 0) == NORAD or n in ("CUBEBEL2", "CUBEBEL2EU11S")


def _fcs(d):
    c = 0xFFFF
    for b in d:
        c ^= b
        for _ in range(8):
            c = (c >> 1) ^ 0x8408 if c & 1 else c >> 1
    return c ^ 0xFFFF


def _descr(ch):
    """G3RUH y NRZI sobre los bits del canal."""
    ds = ch.copy(); ds[12:] ^= ch[:-12]; ds[17:] ^= ch[:-17]
    nz = np.ones_like(ds); nz[1:] = 1 ^ (ds[1:] ^ ds[:-1])
    return nz


def _trama(nz, p):
    """Bytes (con FCS) desde el bit p, justo despues de una bandera, hasta la bandera de cierre; None si no es valida."""
    out, unos = [], 0
    for bit in nz[p:p + 2400].tolist():
        if unos == 5:
            unos = 0
            if bit:
                out = out[:-6]
                if len(out) % 8 or len(out) < 160:
                    return None
                return np.packbits(np.array(out, np.uint8), bitorder="little").tobytes()
            continue
        out.append(bit); unos = unos + 1 if bit else 0
    return None


def _valida(fr):
    return fr is not None and fr[:16] == CABECERA and _fcs(fr[:-2]) == int.from_bytes(fr[-2:], "little")


def estructura_ok(d):
    """Las dos longitudes internas coinciden con el tamano de la trama (sin FCS)."""
    info = d[16:]
    return len(info) >= 34 and info[25] == len(info) - 26 and info[33] == info[25] - 8


def rafagas(z):
    """[(inicio_s, fin_s)] de las rafagas cortas que sobresalen del ruido."""
    y = fftconvolve(z, firwin(127, 8500, fs=FS).astype(np.float32), "same")
    paso = FS // 50
    e = np.abs(y) ** 2
    e = e[:len(e) // paso * paso].reshape(-1, paso).mean(1)
    if len(e) < 25:
        return []
    r = uniform_filter1d(e, 5) / (median_filter(e, size=501) + 1e-20)
    grupos = []
    for c in np.where(r > 1.35)[0]:
        if grupos and c - grupos[-1][-1] <= 10:
            grupos[-1].append(c)
        else:
            grupos.append([c])
    return [(g[0] * 0.02, (g[-1] + 1) * 0.02) for g in grupos if 3 <= len(g) <= 60]


def _variantes(x):
    """(etiqueta, muestras de decision) de una rafaga: desfases, filtros, suavizados y fases de medio paso."""
    m = np.arange(len(x))

    def discriminar(off, corte):
        y = fftconvolve(x * np.exp(-2j * np.pi * off * m / FS), firwin(95, corte, fs=FS), "same")
        d = np.concatenate(([0], np.angle(y[1:] * np.conj(y[:-1]))))
        p = uniform_filter1d(np.abs(y) ** 2, 100)
        fuerte = p > np.percentile(p, 97) * 0.35
        return d, fuerte

    d, fuerte = discriminar(0.0, 8500)
    centro = float(d[fuerte].mean()) * FS / (2 * np.pi)
    for off in [centro + 100 * k for k in range(-3, 4)]:
        for corte in (5200, 6000, 7000):
            d, fuerte = discriminar(off, corte)
            d = d - d[fuerte].mean()
            for sm in (1, 3, 5):
                s = uniform_filter1d(d, sm) if sm > 1 else d
                mitad = np.interp(np.arange(0, len(s), 0.5), np.arange(len(s)), s)
                for fase in range(10):
                    yield (int(off), corte, sm, fase), mitad[fase::10]


def _leer_rafaga(x):
    """(trama sin FCS, bits corregidos, demodulaciones que la dan) o None."""
    sobre = np.concatenate((BANDERA, np.unpackbits(np.frombuffer(CABECERA[:6], np.uint8), bitorder="little"))).astype(np.uint8)
    directas, candidatas, vistas = {}, [], set()
    for etiqueta, suave in _variantes(x):
        nz = _descr((suave > 0).astype(np.uint8))
        if len(nz) < len(sobre):
            continue
        err = (np.lib.stride_tricks.sliding_window_view(nz, len(sobre)) != sobre).sum(1)
        for i in np.flatnonzero(err <= 7):
            p = int(i) + 8
            tramo = suave[p:p + 1750]
            if len(tramo) < 200:
                continue
            fr = _trama(nz, p)
            if _valida(fr):
                directas.setdefault(fr[:-2], set()).add(etiqueta)
                continue
            clave = np.packbits(tramo > 0).tobytes()
            if clave not in vistas:
                vistas.add(clave)
                calidad = float(np.abs(tramo).mean() / (np.abs(tramo).std() + 1e-9))
                candidatas.append((int(err[i]), -calidad, etiqueta, p, suave))
    if directas:
        d, v = max(directas.items(), key=lambda kv: len(kv[1]))
        return d, 0, len(v)
    corregidas = {}
    for _, _, etiqueta, p, suave in sorted(candidatas, key=lambda c: c[:2])[:MAX_CANDIDATAS]:
        a = max(p - 26, 0); b = min(p + 1790, len(suave))
        canal = (suave[a:b] > 0).astype(np.uint8)
        orden = np.argsort(np.abs(suave[a:b])).tolist()
        for bits in itertools.chain(itertools.combinations(orden[:BITS_1], 1), itertools.combinations(orden[:BITS_2], 2)):
            for j in bits:
                canal[j] ^= 1
            fr = _trama(_descr(canal), p - a)
            for j in bits:
                canal[j] ^= 1
            if _valida(fr) and estructura_ok(fr[:-2]):
                corregidas.setdefault(fr[:-2], {})[etiqueta] = min(len(bits), corregidas.get(fr[:-2], {}).get(etiqueta, 9))
    if corregidas:
        d, v = max(corregidas.items(), key=lambda kv: len(kv[1]))
        if len(v) >= MIN_VARIANTES:
            return d, min(v.values()), len(v)
    return None


def _campos(datos, formato, nombres):
    return dict(zip(nombres.split(), struct.unpack_from("<" + formato, datos)))


def campos(d):
    """Campos de una trama (sin FCS) segun cubebel2.ksy: {tipo, ...} o {} si la estructura no cuadra."""
    if not estructura_ok(d):
        return {}
    info = d[16:]
    out = _campos(info, "BIHBBIHBHHBBBbB", "baliza encendido vbus reinicios reinicios_wd t_wd temp_amp rx_ajuste rx_periodo "
                  "rx_secuencia rx_total rx_validos tx_ajuste tx_potencia tx_cuenta")
    out["tipo"] = "baliza"
    cdm, datos = struct.unpack_from("<H", info, 26)[0], info[34:]
    if cdm == 33169 and len(datos) == 157:
        out["tipo"] = "placa"
        out.update(_campos(datos[6:], "9H", "temp1 temp2 antena1 antena2 v_paneles v_bus i_bus v_micro i_micro"))
        out["baterias"] = [struct.unpack_from("<H", datos, 24 + 14 * k + 12)[0] for k in range(2)]
        out["paneles_i"] = [struct.unpack_from("<H", datos, 52 + 6 * k)[0] for k in range(6)]
        out["sobrecorrientes"] = sum(datos[88 + 5 * k + 4] for k in range(1, 9) if datos[88 + 5 * k] != 0xFE) + sum(datos[149:152])
    elif cdm == 33172 and len(datos) >= 142:
        out["tipo"] = "transceptor"
        formato = "BBBIBIqffBfIIBBfBfBffffBBBBBBBBBBBffIIBIIIIIIIbIIII"
        out.update(_campos(datos, formato, "placa_id rst rst_wd rst_wd_t rcc mcu_encendido reloj v_reloj temp_micro modem_id vbus_f "
                           "inicio_ant inicio_act ds_ini ds_hab temp_ds tmp_ini temp_tmp ina_ini i_amp temp_itx v_amp temp_vtx "
                           "tps_ini ch1 ch1_oc ch2 ch2_oc tps32 tps32_oc tps61 tps61_hab modem_ini modem_estado p_directa p_reflejada "
                           "rx_hz rx_baudios rx_modo rx_on rx_off rx_todos rx_ok rx_sec tx_hz tx_baudios tx_dbm tx_todos "
                           "digi_ax25 digi_gc_rx digi_gc_tx"))
        out["texto"] = datos[struct.calcsize("<" + formato):].split(b"\0")[0].decode("ascii", "replace")
    return out


def resumen_telemetria(tramas):
    """[(nombre, texto)] de la ultima trama de cada tipo. «aprox.» marca las unidades deducidas, no documentadas."""
    ultimas = {}
    for t in tramas:
        c = campos(bytes.fromhex(t["hex"]))
        if c:
            ultimas[c["tipo"]] = c
    num = lambda x, n=2: f"{x:.{n}f}".replace(".", ",")
    horas = lambda s: f"{num(s / 86400, 1)} días" if s >= 172800 else f"{num(s / 3600, 1)} h"
    out = []
    p = ultimas.get("placa")
    if p:
        out += [("Placa · tiempo encendido", horas(p["encendido"])), ("Placa · tensión de entrada", f"{num(p['vbus'] / 1000)} V"),
                ("Placa · temperatura del amplificador", f"{num(p['temp_amp'] / 1000, 1)} °C"),
                ("Baterías (aprox.)", " y ".join(f"{num(v / 100)} V" for v in p["baterias"])),
                ("Bus del satélite (aprox.)", f"{num(p['v_bus'] / 1000)} V · {p['i_bus']} mA"),
                ("Placa · reinicios", str(p["reinicios"]))]
    x = ultimas.get("transceptor")
    if x:
        out += [("Transceptor · identidad", x["texto"]), ("Transceptor · tiempo encendido", horas(x["encendido"])),
                ("Transceptor · tensión de entrada", f"{num(x['vbus_f'])} V"),
                ("Transceptor · temperatura", f"{num(x['temp_ds'], 1)} °C"),
                ("Bajada", f"{num(x['tx_hz'] / 1e6, 3)} MHz · {x['tx_baudios']} baudios"),
                ("Subida", f"{x['rx_baudios']} baudios · {x['rx_todos']} recepciones, {x['rx_ok']} válidas"),
                ("Reinicios del transceptor", str(x["reinicios"]))]
    b = ultimas.get("baliza")
    if b and not (p or x):
        out += [("Tiempo encendido", horas(b["encendido"])), ("Tensión de entrada", f"{num(b['vbus'] / 1000)} V")]
    return out


def analizar(ruta_iq, utc0, tle, perfil, f_sintonia, carpeta, rx=None, log=print, progreso=lambda p: None):
    out = {"nombre": "CubeBel-2", "modo": "FSK 9600, AX.25 G3RUH", "n_tramas": 0, "fuente": "IQ", "tramas": [], "avisos": []}
    iq = KP.leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != FS:
        out["avisos"].append("CubeBel-2: sus balizas se leen desde la grabación IQ (banda base, 48 kHz) del SDR: carga ese WAV (48 kHz, con el nombre terminado en _IQ) o un ZIP que lo incluya.")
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
    lista = rafagas(z)
    halladas = []
    for k, (a, b) in enumerate(lista, 1):
        tramo = z[max(int((a - 0.12) * FS), 0):int((b + 0.2) * FS)]
        r = _leer_rafaga(tramo)
        if r and not any(h[0] == r[0] and abs(h[3] - a) < 1.0 for h in halladas):
            halladas.append((r[0], r[1], r[2], a))
        progreso(k / len(lista))
    out["n_rafagas"] = len(lista)
    out["n_tramas"] = len(halladas)
    out["corregidas"] = sum(1 for h in halladas if h[1])
    out["tramas"] = [{"n": k, "bytes": len(d), "indicativos": digital._indicativo_ax25(d), "variantes": v, "corregidos": c,
                      "segundo": round(float(t), 2), "hex": d.hex()} for k, (d, c, v, t) in enumerate(halladas, 1)]
    if not halladas:
        out["avisos"].append("CubeBel-2: ninguna baliza pasó el CRC. Eso no demuestra que no transmitiera: conserva la grabación.")
        log("CubeBel-2: sin balizas con CRC")
        return out
    out["resumen"] = resumen_telemetria(out["tramas"])
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / "CubeBel-2_tramas.csv"
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.DictWriter(fh, list(out["tramas"][0])); wr.writeheader(); wr.writerows({k: C.celda_csv(v) for k, v in f.items()} for f in out["tramas"])
    kss = carpeta / "CubeBel-2_tramas.kss"
    kss.write_bytes(b"".join(b"\xc0\x00" + d.replace(b"\xdb", b"\xdb\xdd").replace(b"\xc0", b"\xdb\xdc") + b"\xc0" for d, *_ in halladas))
    out["archivos"] = {"csv": ruta, "kiss": kss}
    log(f"CubeBel-2: {out['n_tramas']} baliza(s) con CRC")
    return out
