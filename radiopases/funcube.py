# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""AO-73 / FUNcube-1 (BPSK 1200, AO-40 FEC): tramas verificadas por Reed-Solomon, telemetria, mensaje e historia de orbita.

Dos caminos: gr_satellites tal cual (referencia) y un demodulador propio que mide la portadora y el reloj de simbolos reales
de la grabacion y entrega los simbolos al MISMO bloque Viterbi + Reed-Solomon de gr_satellites."""
import argparse, csv, datetime as dt, math, subprocess, sys
from pathlib import Path
import numpy as np
from scipy.signal import firwin, fftconvolve
from scipy import fft as sfft
from . import config as C

NORAD = 39444
FS = 9600
SYMS = 1200.0


def es_funcube(norad, nombre=""):
    return int(norad or 0) == NORAD or "FUNCUBE-1" in (nombre or "").upper() or "AO-73" in (nombre or "").upper()


def _rrc(alfa, sps=8, span=10):
    t = np.arange(-span * sps, span * sps + 1) / sps
    with np.errstate(all="ignore"):
        h = (np.sin(np.pi * t * (1 - alfa)) + 4 * alfa * t * np.cos(np.pi * t * (1 + alfa))) / (np.pi * t * (1 - (4 * alfa * t) ** 2))
    h[t == 0] = 1 - alfa + 4 * alfa / np.pi
    m = np.isclose(np.abs(t), 1 / (4 * alfa))
    h[m] = alfa / np.sqrt(2) * ((1 + 2 / np.pi) * np.sin(np.pi / 4 / alfa) + (1 - 2 / np.pi) * np.cos(np.pi / 4 / alfa))
    return h / np.sqrt(np.sum(h ** 2))


def _a9600(z48, f0):
    s = z48 * np.exp(-2j * np.pi * f0 * np.arange(len(z48)) / 48000)
    s = fftconvolve(s, firwin(401, 2400, fs=48000), "same")[::5]
    return s / (np.sqrt(np.mean(np.abs(s) ** 2)) + 1e-12)


def _reloj_de(seg):
    """frecuencia y fuerza de la linea de reloj de simbolos en |y|^2"""
    p = np.abs(seg) ** 2; n = 1 << 19
    S = np.abs(sfft.rfft((p - p.mean()) * np.hanning(len(p)), n)); f = np.arange(len(S)) * FS / n
    m = (f > 1194) & (f < 1210); ref = np.median(S[(f > 900) & (f < 1500)])
    j = int(S[m].argmax())
    return float(f[m][j]), float(S[m][j] / (ref + 1e-12))


def medir(z48, log=print):
    """Busca la senal BPSK1200: devuelve portadora(t) = a + b*t (Hz), reloj(t) = r0 + pend*(t - tc), y el tramo util en s."""
    mejor = None
    for c in range(-3000, 3001, 500):
        y = fftconvolve(_a9600(z48, c), _rrc(0.5), "same"); v = []
        for a in range(0, len(y) // FS - 8, 8):
            v.append((a + 4,) + _reloj_de(y[a * FS:(a + 8) * FS]))
        fuertes = sorted((r for r in v), key=lambda r: -r[2])[:8]
        punt = sum(r[2] for r in fuertes)
        if mejor is None or punt > mejor[0]:
            mejor = (punt, c, fuertes)
    _, c, fuertes = mejor
    if np.median([r[2] for r in fuertes]) < 6.0:
        return None
    y = _a9600(z48, c); pts = []
    zonas = sorted({int(r[0]) - 4 for r in fuertes})
    a0, a1 = max(0, min(zonas) - 60), min(len(y) // FS, max(zonas) + 70)
    for a in range(a0, max(a0 + 1, a1 - 4), 2):
        s = y[a * FS:(a + 4) * FS]
        if len(s) < 4 * FS:
            continue
        S = np.abs(sfft.fft((s ** 2) * np.hanning(len(s)), 1 << 18)); f = np.fft.fftfreq(1 << 18, 1 / FS)
        m = np.abs(f) < 1100; j = int(S[m].argmax()); q = S[m][j] / np.median(S[m])
        if q > 8:
            pts.append((a + 2.0, c + f[m][j] / 2, q))
    if len(pts) < 4:
        return None
    P = np.array(pts); rng = np.random.default_rng(1); top = None
    for _ in range(600):                                  # recta robusta (RANSAC): ignora portadoras ajenas
        i, j = rng.choice(len(P), 2, replace=False)
        if abs(P[i, 0] - P[j, 0]) < 6:
            continue
        b = (P[j, 1] - P[i, 1]) / (P[j, 0] - P[i, 0]); a = P[i, 1] - b * P[i, 0]
        ok = np.abs(P[:, 1] - a - b * P[:, 0]) < 8; val = P[ok, 2].sum()
        if abs(b) < 3 and (top is None or val > top[0]):
            top = (val, ok)
    if top is None or top[1].sum() < 4:
        return None
    ok = top[1]; b, a = np.polyfit(P[ok, 0], P[ok, 1], 1, w=np.sqrt(P[ok, 2]))
    t0, t1 = P[ok, 0].min(), P[ok, 0].max()
    z = _derotar(z48, a, b, t0, t1)
    y = fftconvolve(z, _rrc(0.5), "same"); rel = []
    for s0 in range(int(t0), int(t1) - 8, 8):
        f, q = _reloj_de(y[s0 * FS:(s0 + 10) * FS])
        if q > 8:
            rel.append((s0 + 5.0, f, q))
    if len(rel) < 2:
        return None
    R = np.array(rel); med = np.median(R[:, 1]); R = R[np.abs(R[:, 1] - med) < 0.4]
    pend, r_tc = np.polyfit(R[:, 0] - (t0 + t1) / 2, R[:, 1], 1, w=np.sqrt(R[:, 2])) if len(R) > 2 else (0.0, med)
    m = {"a": float(a), "b": float(b), "t0": float(t0), "t1": float(t1), "tc": float((t0 + t1) / 2), "r0": float(r_tc), "pend": float(np.clip(pend, -0.01, 0.01))}
    log(f"AO-73: portadora {m['a'] + m['b'] * m['tc']:+.0f} Hz (deriva {m['b']:+.2f} Hz/s), reloj {m['r0']:.2f} baudios, señal util {t0:.0f}-{t1:.0f} s")
    return m


def _derotar(z48, a, b, t0, t1):
    base = a + b * (t0 + t1) / 2
    z = _a9600(z48, base)
    t = np.arange(len(z)) / FS
    res = a + b * np.clip(t, t0 - 12, t1 + 12) - base
    return z * np.exp(-2j * np.pi * np.cumsum(res) / FS)


def _remuestrear(y, r0, pend, tc, a_s, z_s):
    """8 muestras exactas por simbolo para el reloj medido"""
    t = np.arange(len(y)) / FS
    sim = r0 * t + pend * ((t - tc) ** 2 - tc ** 2) / 2
    k = np.arange(int(sim[int(a_s * FS)] * 8), int(sim[min(int(z_s * FS), len(y) - 1)] * 8)) / 8
    pos = np.interp(k, sim, t) * FS
    i = np.clip(pos.astype(int) - 1, 0, len(y) - 4); u = pos - i - 1
    p0, p1, p2, p3 = y[i], y[i + 1], y[i + 2], y[i + 3]
    yk = p1 + 0.5 * u * (p2 - p0 + u * (2 * p0 - 5 * p1 + 4 * p2 - p3 + u * (3 * (p1 - p2) + p3 - p0)))
    return yk, pos / FS


def _blandos(y, fase, modo, w):
    d = y[fase::8]
    if modo == "dif":
        s = np.real(d[1:] * np.conj(d[:-1]))
        s /= np.sqrt(fftconvolve(s ** 2, np.ones(512) / 512, "same") + 1e-12)
        return np.clip(s, -4, 4)
    q = fftconvolve(d ** 2, np.hanning(w), "same")
    b = np.real(d * np.exp(-0.5j * np.unwrap(np.angle(q))))
    b /= np.sqrt(fftconvolve(b ** 2, np.ones(512) / 512, "same") + 1e-12)
    return np.clip(np.sign(b[1:] * b[:-1]) * np.minimum(np.abs(b[1:]), np.abs(b[:-1])), -4, 4)


def _fec(soft, umbral=22):
    """[(trama, errores corregidos)] que acepta Reed-Solomon (bloque de gr-satellites)"""
    import pmt
    from gnuradio import gr, blocks
    from satellites.components.deframers.ao40_fec_deframer import ao40_fec_deframer
    tb = gr.top_block(); src = blocks.vector_source_f(soft.astype(np.float32).tolist())
    d = ao40_fec_deframer(syncword_threshold=umbral, options=argparse.Namespace(syncword_threshold=umbral))
    dbg = blocks.message_debug()
    tb.connect(src, d); tb.msg_connect((d, "out"), (dbg, "store")); tb.start(); tb.wait()
    out = []
    for i in range(dbg.num_messages()):
        m = dbg.get_message(i); meta = pmt.to_python(pmt.car(m)) or {}
        out.append((bytes(pmt.u8vector_elements(pmt.cdr(m))), int(meta.get("rs_errors", -1))))
    return out


def decodificar_propio(z48, m, log=print, progreso=lambda p: None):
    z = _derotar(z48, m["a"], m["b"], m["t0"], m["t1"])
    a_s, z_s = max(0.0, m["t0"] - 45), min(len(z) / FS - 1, m["t1"] + 45)
    relojes = [(0.0, 0.0), (0.0, -0.0015), (0.06, 0.0), (-0.06, 0.0), (0.12, -0.0015), (-0.14, 0.0)]
    modos = (("dif", 0), ("coh", 65), ("coh", 129), ("coh", 257), ("coh", 33))
    total = 3 * len(relojes) * len(modos); n = 0; U = {}
    for alfa in (0.5, 0.35, 0.8):
        y0 = fftconvolve(z, _rrc(alfa), "same")
        for dr, dp in relojes:
            y, _ = _remuestrear(y0, m["r0"] + dr, m["pend"] + dp, m["tc"], a_s, z_s)
            for modo, w in modos:
                for fase in range(8):
                    for trama, err in _fec(_blandos(y, fase, modo, w)):
                        u = U.setdefault(trama, {"rs": 99, "variantes": 0}); u["rs"] = min(u["rs"], err); u["variantes"] += 1
                n += 1; progreso(n / total)
        log(f"AO-73: {len(U)} trama(s) distintas con Reed-Solomon tras {n}/{total} variantes")
    return U


def decodificar_grsat(ruta_iq, f_off, carpeta, log=print):
    if not C.GRSAT:
        return None
    script = Path(C.GRSAT).with_suffix(".py")
    cmd = ([sys.executable, str(script)] if script.exists() else [C.GRSAT]) + ["AO-73", "--wavfile", str(ruta_iq), "--samp_rate", "48000", "--iq",
           "--f_offset", f"{f_off:.0f}", "--syncword_threshold", "12", "--kiss_out", str(carpeta / "grsat_AO73.kss")]
    k = carpeta / "grsat_AO73.kss"
    if k.exists():
        k.unlink()
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=900, env=C.entorno_gr())
    except Exception as e:
        log(f"AO-73: gr_satellites no pudo ejecutarse ({e})"); return None
    if r.returncode:
        log(f"AO-73: gr_satellites terminó con error: {r.stderr[-300:]}"); return None
    datos = k.read_bytes() if k.exists() else b""
    tramas = (b[1:].replace(b"\xdb\xdc", b"\xc0").replace(b"\xdb\xdd", b"\xdb") for b in datos.split(b"\xc0") if len(b) > 1 and b[0] == 0)   # tipo 9 = marca de tiempo
    return {t for t in tramas if len(t) == 256}


# ---------------------------------------------------------------- telemetria
CAMPOS = [("Batería", "eps.batteryvoltage", 1000, "V", 3), ("Temperatura de batería", "eps.batterytemp", 1, "°C", 0), ("Corriente total de paneles", "eps.photocurrent", 1, "mA", 0),
          ("Corriente del sistema", "eps.systemcurrent", 1, "mA", 0), ("Línea de 5 V", "bob.5voltage", 1000, "V", 3), ("Línea de 3,3 V", "bob.3v3voltage", 1000, "V", 3),
          ("Panel X+", "bob.paneltempX+", 1, "°C", 1), ("Panel X-", "bob.paneltempX-", 1, "°C", 1), ("Panel Y+", "bob.paneltempY+", 1, "°C", 1),
          ("Panel Y-", "bob.paneltempY-", 1, "°C", 1), ("Temperatura del radio", "rf.temp", 1, "°C", 1), ("Potencia directa del transmisor", "pa.fwdpwr", 1, "mW", 0),
          ("Potencia reflejada", "pa.revpwr", 1, "mW", 0), ("Corriente de la placa amplificadora", "pa.boardcurr", 1, "mA", 0), ("Reinicios acumulados", "eps.rebootcount", 1, "", 0),
          ("Errores de software", "eps.softwareerrors", 1, "", 0)]
EN = ["Battery voltage", "Battery temperature", "Total solar panel current", "System current", "5 V rail", "3.3 V rail", "Panel X+", "Panel X-", "Panel Y+", "Panel Y-",
      "RF board temperature", "TX forward power", "TX reverse power", "PA board current", "Reboot count", "Software errors"]


def _tipo(n):
    return f"WO{n + 1}" if n < 12 else {12: "HR1", 16: "HR2", 20: "HR3"}.get(n, "FM%d" % (n - 12 - sum(n > h for h in (12, 16, 20)) + 1))


def telemetria(tramas):
    from satellites.telemetry.funcube import Frame
    filas = []
    for t in tramas:
        if t[0] >> 6 != 2:                       # solo el modelo de vuelo FUNcube-1
            continue
        p = Frame.parse(t); rt = {}
        for grupo, c in p.realtime.items():
            if hasattr(c, "items"):
                for k, v in c.items():
                    if not k.startswith("_") and isinstance(v, (int, float)):
                        rt[f"{grupo}.{k}"] = v
        filas.append({"tipo": _tipo(t[0] & 63), "n": t[0] & 63, "rt": rt, "seq": int(p.realtime.sw.seqnumber), "eclipse": bool(p.realtime.sw.eclipse),
                      "modo_seguro": bool(p.realtime.sw.safemode), "bytes": t})
    return filas


def mensajes(filas):
    out = []
    for f in filas:
        if f["tipo"].startswith("FM"):
            s = f["bytes"][56:].split(b"\0")[0]
            if len(s) >= 8 and all(32 <= c < 127 for c in s):
                out.append({"trama": f["tipo"], "texto": s.decode("ascii")})
    return out


def resumen_campos(filas):
    out = []
    for (nombre, clave, div, unidad, dec), en in zip(CAMPOS, EN):
        v = [f["rt"][clave] / div for f in filas if clave in f["rt"]]
        if v:
            a, b = f"{min(v):.{dec}f}", f"{max(v):.{dec}f}"
            out.append({"nombre": nombre, "en": en, "valor": a if a == b else f"{a} a {b}", "valor_en": a if a == b else f"{a} to {b}", "unidad": unidad})
    return out


def historia(filas, tle, utc_rx, carpeta, log=print):
    """Une trozos Whole Orbit consecutivos de un mismo ciclo y compara la sombra medida con la calculada."""
    from satellites.telemetry.funcube import WholeOrbitFC1
    wo = {}
    for f in filas:
        if f["n"] < 12:
            wo.setdefault(f["seq"], {})[f["n"]] = f["bytes"][56:256]
    mejor = []
    for seq, trozos in wo.items():
        ks = sorted(trozos); corrida = []
        for k in ks:
            corrida = corrida + [k] if corrida and k == corrida[-1] + 1 else [k]
            if len(corrida) > len(mejor):
                mejor = [(k2) for k2 in corrida]; sq = seq
    if len(mejor) < 2:
        return None
    datos = b"".join(wo[sq][k] for k in mejor); base = 200 * mejor[0]
    r0 = -(-base // 23); r1 = (base + len(datos)) // 23
    R = [WholeOrbitFC1.parse(datos[23 * r - base:23 * r - base + 23]) for r in range(r0, r1)]
    col = {k: [float(x[k]) for x in R] for k in ("tempblackpanel", "tempsilverpanel", "batteryvoltage", "photocurrent")}
    h = {"registros": len(R), "trozos": [k + 1 for k in mejor], "primer_registro": r0,
         "rangos": {k: [min(v), max(v)] for k, v in col.items()}}
    sombra = np.array([c < 20 for c in col["photocurrent"]]); h["minutos_sombra"] = int(sombra.sum())
    try:
        import ephem
        s = ephem.readtle(*tle); res = []
        ultimo = r0 + len(R) - 1
        centro = -(103 - ultimo)                       # si son los mas recientes, el registro 103 es de ahora
        for d in range(centro - 6, centro + 7):
            pred = []
            for i in range(len(R)):
                s.compute(utc_rx + dt.timedelta(minutes=d - (len(R) - 1 - i))); pred.append(bool(s.eclipsed))
            res.append((int((np.array(pred) == sombra).sum()), -abs(d - centro), d))
        n, _, d = max(res)
        h.update({"coinciden": n, "ultimo_registro_utc": (utc_rx + dt.timedelta(minutes=d)).isoformat(timespec="seconds"), "con_sombra": bool(sombra.any() and not sombra.all())})
    except Exception as e:
        log(f"AO-73: no se comparó la sombra ({e})")
    ruta = carpeta / "AO73_historia_orbita.csv"
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh); nombres = [k for k in R[0].keys() if not k.startswith("_")]
        w.writerow(["registro"] + nombres)
        for i, x in enumerate(R):
            w.writerow([r0 + i] + [list(x[k]) if k == "photovoltage" else round(float(x[k]), 2) for k in nombres])
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(3, 1, figsize=(9, 7.5), sharex=True); m = np.arange(len(R))
    ax[0].plot(m, col["tempblackpanel"], label="panel negro"); ax[0].plot(m, col["tempsilverpanel"], label="panel plateado"); ax[0].set_ylabel("°C"); ax[0].legend()
    ax[1].plot(m, np.array(col["batteryvoltage"]) / 1000, color="tab:green"); ax[1].set_ylabel("batería (V)")
    ax[2].plot(m, col["photocurrent"], color="tab:orange"); ax[2].set_ylabel("paneles (mA)"); ax[2].set_xlabel("minutos de historia")
    for q in ax:
        q.fill_between(m, 0, 1, where=sombra, transform=q.get_xaxis_transform(), alpha=.15, color="k"); q.grid(alpha=.3)
    plt.tight_layout(); fig.savefig(carpeta / "AO73_historia_orbita.png", dpi=90); plt.close(fig)
    h["csv"] = ruta; h["figura"] = carpeta / "AO73_historia_orbita.png"
    return h


def analizar(ruta_iq, utc0, tle, carpeta, log=print, progreso=lambda p: None):
    from .kostka_pase import leer_iq
    out = {"n_tramas": 0, "avisos": [], "tramas": [], "mensajes": [], "campos": []}
    iq = leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != 48000:
        out["avisos"].append("AO-73 necesita el IQ (baseband) a 48000 muestras/s de la captura SDR: carga también el ZIP de baseband.")
        return out
    try:
        import gnuradio, satellites  # noqa: F401
    except Exception:
        out["avisos"].append("No encontré GNU Radio / gr-satellites en este Python. Abre la app con INICIAR.bat (radioconda).")
        return out
    carpeta.mkdir(exist_ok=True)
    z = iq[1].astype(np.complex128); z /= np.sqrt(np.mean(np.abs(z) ** 2)) + 1e-12
    progreso(0.02)
    m = medir(z, log)
    if not m:
        out["avisos"].append("No se encontró una señal BPSK de 1200 baudios en esta grabación.")
        return out
    out["medida"] = {"portadora_hz": round(m["a"] + m["b"] * m["tc"]), "deriva_hz_s": round(m["b"], 2), "reloj_baudios": round(m["r0"], 2)}
    progreso(0.1)
    gs = decodificar_grsat(ruta_iq, m["a"] + m["b"] * m["tc"], carpeta, log)
    if gs is None:
        out["avisos"].append("gr_satellites no se ejecutó: no hay confirmación con un segundo programa.")
    else:
        log(f"AO-73: gr_satellites sacó {len(gs)} trama(s)")
    progreso(0.2)
    U = decodificar_propio(z, m, log, lambda p: progreso(0.2 + 0.78 * p))
    for t in (gs or set()):
        U.setdefault(t, {"rs": -1, "variantes": 0})
    filas = telemetria(sorted(U, key=lambda t: (U[t].get("rs", 0), t)))
    filas.sort(key=lambda f: (f["seq"], f["n"]))
    out["n_tramas"] = len(filas); out["n_grsat"] = None if gs is None else sum(f["bytes"] in gs for f in filas)
    out["mensajes"] = mensajes(filas); out["campos"] = resumen_campos(filas)
    out["eclipse"] = any(f["eclipse"] for f in filas); out["modo_seguro"] = any(f["modo_seguro"] for f in filas)
    out["tramas"] = [{"tipo": f["tipo"], "secuencia": f["seq"], "grsat": bool(gs and f["bytes"] in gs), "hex": f["bytes"].hex()} for f in filas]
    if filas:
        ruta = carpeta / "AO73_tramas.csv"
        with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
            claves = sorted(filas[0]["rt"]); w = csv.writer(fh)
            w.writerow(["tipo", "secuencia", "tambien_gr_satellites"] + claves + ["trama_hex"])
            for f in filas:
                w.writerow([f["tipo"], f["seq"], "si" if gs and f["bytes"] in gs else "no"] + [round(f["rt"].get(k, 0), 2) for k in claves] + [f["bytes"].hex()])
        kss = carpeta / "AO73_tramas.kss"
        kss.write_bytes(b"".join(b"\xc0\x00" + f["bytes"].replace(b"\xdb", b"\xdb\xdd").replace(b"\xc0", b"\xdb\xdc") + b"\xc0" for f in filas))
        out["archivos"] = {"csv": ruta, "kiss": kss}
        try:
            h = historia(filas, tle, utc0 + dt.timedelta(seconds=m["tc"]), carpeta, log)
            if h:
                out["archivos"]["historia_csv"] = h.pop("csv"); out["archivos"]["historia_png"] = h.pop("figura"); out["historia"] = h
        except Exception as e:
            log(f"AO-73: historia de órbita: error {e}")
    progreso(1.0)
    return out
