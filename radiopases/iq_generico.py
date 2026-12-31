# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Decodificacion desde la IQ para cualquier satelite FSK/GFSK/GMSK (y AFSK sobre FM) con perfil de gr_satellites.

Se quita la sintonia y el Doppler, se estima el desfase que queda con las dos rayas que aparecen al elevar al cuadrado la
senal, y se demodula en FM con varios filtros. gr_satellites hace el reloj, la sincronia y la comprobacion de cada trama.
Una trama AX.25 sin indicativos legibles se aparta como dudosa. Si salen tramas, se repite todo con senales de ruido de
control (mismo espectro, fase al azar). BPSK no se trata aqui."""
import csv
import re
import numpy as np
from scipy.signal import firwin, oaconvolve
from . import config as C, digital, gmsk_coherente as COH, mensajes, sat
from .audio import leer_iq

FS = 48000
FC_MAX = 8000                                       # desfase que busca el estimador (Hz)
PUNTAJE_MIN = 12.0                                  # pareja de rayas / mediana: por debajo no se considera una rafaga


def desfase_rafagas(z, baud, desviacion, fc_max=FC_MAX, con_puntaje=False):
    """Desfase (Hz) de las rafagas FSK de un IQ a 48 kS/s, o None si no se ve ninguna.

    Al elevar al cuadrado aparecen dos rayas en 2*fc +- 2*desviacion. Se exigen LAS DOS (media geometrica):
    una portadora suelta no puntua."""
    y = oaconvolve(z, firwin(255, min(fc_max + 0.8 * baud, 20000), fs=FS).astype(np.float32), "same")
    y = y / (np.std(y) + 1e-20)
    largo, salto, n = int(0.15 * FS), int(0.05 * FS), 1 << 15
    df = FS / n
    fcs = np.arange(-fc_max, fc_max + 1, df)
    alta = np.round((2 * fcs + 2 * desviacion) / df).astype(int) % n
    baja = np.round((2 * fcs - 2 * desviacion) / df).astype(int) % n
    banda = np.abs(np.fft.fftfreq(n, 1 / FS)) < 20000
    todas = []
    for i in range(0, max(0, len(y) - largo), salto):
        p = np.abs(np.fft.fft(y[i:i + largo] ** 2, n)) ** 2
        s = np.sqrt(p[alta] * p[baja]) / (np.median(p[banda]) + 1e-20)
        k = int(np.argmax(s))
        todas.append((float(s[k]), (i + largo / 2) / FS, float(fcs[k])))
    elegidas = []
    for c in sorted(todas, reverse=True):
        if all(abs(c[1] - e[1]) >= 0.2 for e in elegidas):
            elegidas.append(c)
            if len(elegidas) >= 12:
                break
    puntaje = sum(c[0] for c in elegidas)
    fuertes = [c for c in elegidas if c[0] >= PUNTAJE_MIN]
    desf = float(np.median([c[2] for c in fuertes])) if fuertes else None
    return (desf, puntaje) if con_puntaje else desf


def audio_fm(z, desfase_hz, corte_hz):
    """IQ -> audio FM (float32) para gr_satellites --rawfile."""
    if desfase_hz:
        z = (z * np.exp(-2j * np.pi * desfase_hz / FS * np.arange(len(z)))).astype(np.complex64)
    y = oaconvolve(z, firwin(255, corte_hz, fs=FS).astype(np.float32), "same")
    d = np.concatenate(([0.0], np.angle(y[1:] * np.conj(y[:-1]))))
    return (d / np.pi).astype(np.float32)


def cortes(baud, desviacion):
    """Tres filtros previos. La union de lo que sale de los tres recupera mas tramas que cualquiera solo."""
    base = desviacion + baud / 2                      # mitad del ancho ocupado (regla de Carson)
    return tuple(int(min(base * k, 20000)) for k in (0.85, 1.05, 1.4))


def transmisores(ruta_perfil):
    """[{nombre, baud, dev, modulacion, trama, f_hz}] de un perfil de gr_satellites."""
    import yaml
    with open(ruta_perfil, encoding="utf-8", errors="replace") as fh:
        d = yaml.safe_load(fh) or {}
    out = []
    for nombre, t in (d.get("transmitters") or {}).items():
        try:
            mod = str(t.get("modulation", "")).upper(); baud = float(t.get("baudrate"))
        except (TypeError, ValueError):
            continue
        dev = t.get("deviation")
        out.append({"nombre": str(nombre), "modulacion": mod, "baud": baud, "dev": abs(float(dev)) if dev else baud / 4,
                    "trama": str(t.get("framing", "")), "f_hz": float(t.get("frequency") or 0)})
    return out


def utiles(rutas, f_hz):
    """[(ruta del perfil, transmisor)] que esta ruta sabe tratar: FSK o AFSK, hasta 9600 Bd, cerca de la frecuencia."""
    out = []
    for r in rutas:
        try:
            for t in transmisores(r):
                if ("FSK" in t["modulacion"] or "MSK" in t["modulacion"]) and t["baud"] <= 9600 and (not t["f_hz"] or abs(t["f_hz"] - f_hz) < 200e3):
                    out.append((str(r), t))
        except Exception:
            continue
    return out


def _doppler(tle, utc0, n, perfil, f_hz):
    tabla, _, _ = sat.tabla_orbita(tle, utc0, n / FS, f_hz, f_hz, perfil, paso_s=5)
    return np.interp(np.arange(n) / FS, [f["t"] for f in tabla], [f["doppler_khz"] * 1e3 for f in tabla])


def centrar(z, tle, utc0, perfil, f_sat, sintonia, corregido, baud, dev, avisos, nombre):
    """IQ con el satelite cerca de 0 Hz. Si no se sabe si el grabador quito el Doppler, gana la version que mejor puntua."""
    fijo = float(np.clip(f_sat - sintonia, -12000, 12000))

    def mover(con_doppler):
        if not fijo and not con_doppler:
            return z
        fase = fijo * (np.arange(len(z)) / FS)
        if con_doppler:
            fase = fase + np.cumsum(_doppler(tle, utc0, len(z), perfil, f_sat)) / FS
        return (z * np.exp(-2j * np.pi * fase)).astype(np.complex64)
    if corregido is not None:
        return mover(not corregido)
    opciones = [mover(False), mover(True)]
    notas = [desfase_rafagas(o, baud, dev, con_puntaje=True)[1] for o in opciones]
    k = int(notas[1] > notas[0])
    avisos.append(f"{nombre}: la grabación no dice si el SDR corrigió el Doppler; se usó la versión " + ("corregida aquí con la órbita." if k else "tal como llegó."))
    return opciones[k]


def plan(z, pares):
    """[(perfil, desfase, corte)] a probar: sin mover y con el desfase estimado, tres filtros cada uno."""
    vistas, out, estimados = set(), [], []
    for ruta, t in pares:
        afsk = "AFSK" in t["modulacion"]
        baud, dev = (t["baud"], 3500.0) if afsk else (t["baud"], t["dev"])      # AFSK: portadora FM, desviacion tipica
        est = None if afsk else desfase_rafagas(z, baud, dev)
        if est is not None:
            estimados.append(est)
        for f in (0.0, est):
            if f is None:
                continue
            f = round(f / 50.0) * 50.0
            for corte in cortes(baud, dev):
                clave = (ruta, f, round(corte / 250))
                if clave not in vistas:
                    vistas.add(clave); out.append((ruta, f, corte))
    return out, (float(np.median(estimados)) if estimados else None)


def decodificar(z, pares, tmp, log=print, progreso=lambda p: None, nombre=""):
    """({trama: {"tx", "variantes"}}, (firmes, dudosas) de los controles o None, desfase estimado, variantes probadas)."""
    variantes, desf = plan(z, pares)
    trama_de = {t["nombre"]: t["trama"] for _, t in pares}
    unicas = {}
    for k, (ruta, f, corte) in enumerate(variantes, 1):
        for t in digital._correr(ruta, audio_fm(z, f, corte), tmp)[0]:
            if t["bytes"]:
                unicas.setdefault(t["bytes"], {"tx": t["tx"], "variantes": set()})["variantes"].add((f, corte))
        progreso(0.75 * k / len(variantes))
        log(f"{nombre}: prueba {k}/{len(variantes)}, {len(unicas)} trama(s) distinta(s)")
    controles = None
    if unicas:                                      # mismas oportunidades de falso positivo, pero sin la senal
        rng = np.random.default_rng(1); controles = [0, 0]
        for k, (ruta, f, corte) in enumerate(variantes, 1):
            x = audio_fm(z, f, corte); X = np.fft.rfft(x)
            fase = np.exp(2j * np.pi * rng.random(len(X))); fase[0] = fase[-1] = 1
            y = np.fft.irfft(X * fase, len(x)); y *= np.abs(x).max() / (np.abs(y).max() + 1e-12)
            for t in digital._correr(ruta, y, tmp)[0]:
                if t["bytes"]:
                    controles[es_dudosa(t["bytes"], trama_de.get(t["tx"], t["tx"]))] += 1
            progreso(0.75 + 0.25 * k / len(variantes))
    return unicas, (tuple(controles) if controles else None), desf, len(variantes)


def _inicio_rafaga(z):
    """Segundo (dentro del trozo) donde empieza la rafaga mas fuerte."""
    p = np.abs(oaconvolve(z, firwin(255, 7500, fs=FS).astype(np.float32), "same")) ** 2
    p = np.convolve(p, np.ones(960) / 960, "same")                 # 20 ms
    k = int(np.argmax(p)); medio = (p[k] + np.median(p)) / 2
    while k > 0 and p[k - 1] > medio:
        k -= 1
    return k / FS


def ubicar(z, pares, datos, variantes, tmp):
    """Segundo de la grabacion en que llego una trama, partiendo en mitades con el mismo decodificador. None si no se logra."""
    rutas = {t["nombre"]: ruta for ruta, t in pares}
    for ruta, f, corte in [v for v in plan(z, pares)[0] if v[0] in rutas.values() and (v[1], v[2]) in variantes]:
        x = audio_fm(z, f, corte); a, b = 0, len(x)
        while b - a > 4 * FS:
            m = (a + b) // 2
            for c, d in ((a, m + FS), (m - FS, b)):               # mitades solapadas: la rafaga queda entera en una
                if any(t["bytes"] == datos for t in digital._correr(ruta, x[c:d], tmp)[0]):
                    a, b = c, d
                    break
            else:
                break
        if b - a <= 8 * FS:
            return round(a / FS + _inicio_rafaga(z[a:b]), 2)
    return None


def admite_coherente(t):
    """FSK/GMSK AX.25 con G3RUH a 4800 o 9600 Bd: lo que sabe leer gmsk_coherente."""
    return "AFSK" not in t["modulacion"] and int(t["baud"]) in (4800, 9600) and "G3RUH" in t["trama"].upper()


def es_dudosa(datos, trama):
    """AX.25 sin indicativos legibles: el CRC de 16 bits deja pasar de vez en cuando basura del ruido."""
    return bool(re.search(r"AX\.?25", trama, re.I)) and not digital._indicativo_ax25(datos)


def guardar(filas, carpeta, base):
    """CSV y KISS de las tramas (dicts con 'hex')."""
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{base}_tramas.csv"
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.DictWriter(fh, list(filas[0])); wr.writeheader(); wr.writerows({k: C.celda_csv(v) for k, v in f.items()} for f in filas)
    kss = carpeta / f"{base}_tramas.kss"
    kss.write_bytes(b"".join(b"\xc0\x00" + bytes.fromhex(f["hex"]).replace(b"\xdb", b"\xdb\xdd").replace(b"\xc0", b"\xdb\xdc") + b"\xc0" for f in filas))
    return {"csv": ruta, "kiss": kss}


def analizar(nombre, pares, ruta_iq, utc0, tle, perfil, f_sintonia, f_sat, carpeta, rx=None, log=print, progreso=lambda p: None):
    modos = sorted({f"{t['modulacion']} {t['baud']:.0f} {t['trama']}" for _, t in pares})
    out = {"nombre": nombre, "modo": ", ".join(modos), "n_tramas": 0, "fuente": "IQ", "tramas": [], "dudosas": 0, "controles": None, "avisos": []}
    if not C.GRSAT:
        out["avisos"].append(f"{nombre}: para decodificar sus paquetes hace falta gr_satellites (viene con radioconda)."); return out
    iq = leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != FS:
        out["avisos"].append(f"{nombre}: sus paquetes se leen desde la grabación IQ (banda base, 48 kHz) del SDR: carga ese WAV (48 kHz, con el nombre terminado en _IQ) o un ZIP que lo incluya."); return out
    rx = rx or {}
    sintonia = float(rx.get("nominal_hz") or f_sintonia)          # el IQ va centrado en lo que sintonizo el grabador
    z = np.asarray(iq[1], np.complex64)
    z = z / (np.std(z) + 1e-20)
    t0 = pares[0][1]
    z = centrar(z, tle, utc0, perfil, f_sat, sintonia, rx.get("doppler_correction"), t0["baud"], t0["dev"], out["avisos"], nombre)
    carpeta.mkdir(parents=True, exist_ok=True); tmp = carpeta / "_tmp.raw"
    try:
        unicas, controles, desf, n_var = decodificar(z, pares, tmp, log=log, progreso=progreso, nombre=nombre)
        for datos, info in unicas.items():                        # la hora de los mensajes: el video usa su sonido real
            if mensajes.extraer(datos):
                info["segundo"] = ubicar(z, pares, datos, info["variantes"], tmp)
    finally:
        tmp.unlink(missing_ok=True)
    cabeceras = {}
    for baud in sorted({int(t["baud"]) for _, t in pares if admite_coherente(t)}):     # segundo lector, mas sensible
        tx = next(t["nombre"] for _, t in pares if admite_coherente(t) and int(t["baud"]) == baud)
        halladas, cabs = COH.buscar(z, baud, log=log, progreso=lambda p: progreso(0.99), nombre=nombre)
        for datos in halladas:
            info = unicas.setdefault(datos, {"tx": tx, "variantes": {("coherente", baud)}})
            if info.get("segundo") is None:
                info["segundo"] = halladas[datos]
        for c, veces in cabs.items():
            if len(veces) >= 2:                     # leida en al menos dos rafagas distintas
                cabeceras[c] = veces
    out["cabeceras"] = cabeceras
    tramas = {t["nombre"]: t["trama"] for _, t in pares}
    out["controles"] = controles[0] if controles else None            # tramas que se habrian dado por buenas, salidas del ruido
    out["controles_dudosos"] = controles[1] if controles else None     # AX.25 sin indicativos que tambien sale del ruido
    out["variantes_probadas"] = n_var
    out["desfase_hz"] = None if desf is None else round(desf)
    for datos, info in unicas.items():
        if es_dudosa(datos, tramas.get(info["tx"], info["tx"])):
            out["dudosas"] += 1; continue
        out["tramas"].append({"n": len(out["tramas"]) + 1, "bytes": len(datos), "indicativos": digital._indicativo_ax25(datos) or "",
                              "transmisor": info["tx"], "variantes": len(info["variantes"]), "segundo": info.get("segundo"), "hex": datos.hex()})
    out["n_tramas"] = len(out["tramas"])
    if out["tramas"]:
        out["archivos"] = guardar(out["tramas"], carpeta, re.sub(r"[^A-Za-z0-9._-]+", "-", nombre))
    else:
        out["avisos"].append(f"{nombre}: no salió ninguna trama comprobada desde la IQ. Eso no demuestra que no transmitiera: conserva la grabación.")
    if cabeceras and not out["tramas"]:
        out["avisos"].append(f"{nombre}: SE OYÓ SU SEÑAL. Cabecera AX.25 " + ", ".join(f"{c} en {len(v)} ráfagas (segundos {', '.join(f'{s:.0f}' for s in v[:6])})" for c, v in cabeceras.items())
                             + ", pero ninguna trama pasó la comprobación CRC: no cuenta como paquete recibido.")
    if out["dudosas"]:
        out["avisos"].append(f"{nombre}: {out['dudosas']} trama(s) AX.25 sin indicativos legibles se apartaron como dudosas.")
    if controles and controles[0]:
        out["avisos"].append(f"{nombre}: ATENCIÓN, las señales de ruido de control también dieron {controles[0]} trama(s) como las aceptadas: revisa las tramas antes de darlas por buenas.")
    elif controles and controles[1]:
        out["avisos"].append(f"{nombre}: el ruido de control también da tramas AX.25 sin indicativos ({controles[1]}): por eso esas se apartan.")
    log(f"{nombre}: {out['n_tramas']} trama(s) comprobada(s) desde la IQ")
    return out
