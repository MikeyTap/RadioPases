# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""SSTV Robot 36 muy débil, desde la grabación I/Q.

Con señal débil el demodulador FM se derrumba y el audio queda en ruido. Aquí no se demodula: para cada instante se
compara la I/Q con una portadora FM modulada con cada tono posible (portadora, armónicos en fc ± k·tono con las
amplitudes de Bessel) y se promedian puntos y líneas vecinos. Salen las formas grandes; el detalle fino se pierde.
"""
import numpy as np
from PIL import Image, ImageFilter
from scipy.ndimage import gaussian_filter, gaussian_filter1d, median_filter
from scipy.signal import butter, fftconvolve, firwin, sosfiltfilt
from scipy.special import jv

from . import sstv

FS = 48000
P = 0.150                      # duración de una línea (s)
LINEAS = 240
PASO = 24                         # 0,5 ms entre medidas
TONOS = np.arange(1475, 2326, 25.0)
K = np.arange(-3, 4)


def _fases(n):
    return np.exp(-1j * np.outer(K, np.linspace(0, 2 * np.pi, n, endpoint=False)))


def metrica(z, ta, tb, tonos, fc, dev=3400.0, ventana=0.012, paso=PASO, nphi=24):
    """Devuelve (t, E): E[tono, instante] = energía que explica una portadora en fc modulada con ese tono."""
    h = int(ventana * FS) // 2; L = 2 * h + 1
    a = int(round(ta * FS)); b = int(round(tb * FS))
    centros = np.arange(a, b, paso)
    x0 = max(0, a - h); x1 = min(len(z), b + h + 1)
    x = np.zeros(b - a + L, "c8"); x[x0 - (a - h):x1 - (a - h)] = z[x0:x1]
    j = np.array([jv(K, dev / f) for f in tonos])
    frec = (fc + np.outer(tonos, K)).ravel()                # solo las frecuencias que hacen falta
    D = (np.hanning(L)[:, None] * np.exp(-2j * np.pi * np.outer(np.arange(L), frec) / FS)).astype("c8")
    E = np.empty((len(tonos), len(centros)), "f4")
    fases = _fases(nphi)
    cuadros = np.lib.stride_tricks.sliding_window_view(x, L)
    for i0 in range(0, len(centros), 2000):
        c = centros[i0:i0 + 2000] - a
        X = (cuadros[c] @ D).reshape(len(c), len(tonos), len(K))
        for i in range(len(tonos)):
            C = (j[i][:, None] * fases).astype("c8")
            E[i, i0:i0 + len(c)] = (np.abs(X[:, i] @ C).max(1) ** 2) / np.sum(j[i] ** 2)
    return centros / FS, E


# ---------------- detección

_SONDA = np.array([1200, 1500, 1700, 1900, 2100, 2300.0])


def _plegado(t, q, periodos=(0.14988, 0.14992, 0.149955, 0.149975, 0.15000, 0.15004)):
    """Busca el pulso de sincronismo cada 150 ms. Devuelve (puntuación, fase en segundos)."""
    mejor = (0.0, 0.0)
    for per in periodos:
        cel = ((t % per) / per * 150).astype(int) % 150
        perfil = np.bincount(cel, q, 150) / np.maximum(np.bincount(cel, minlength=150), 1)
        med = np.median(perfil); mad = np.median(np.abs(perfil - med)) * 1.4826 + 1e-9
        i = int(perfil.argmax()); z = float((perfil[i] - med) / mad)
        if z > mejor[0]:
            mejor = (z, (i + 0.5) / 150 * per)
    return mejor


def _q(z, ta, tb, fc):
    t, E = metrica(z, ta, tb, _SONDA, fc, ventana=0.009, paso=48, nphi=16)
    return t, E[0] / (E.mean(0) + 1e-20)


def detectar(z, progreso=None, umbral=7.0, ventana=18.0, salto=6.0):
    """Ventanas con el ritmo de Robot 36. Devuelve [(t0, t1, puntuación, portadora)] ya unidas."""
    dur = len(z) / FS
    portadoras = (-450, -200, 50, 300)
    curvas = []
    for i, fc in enumerate(portadoras):
        trozos = [_q(z, a, min(dur, a + 30), fc) for a in np.arange(0, dur, 30.0)]
        curvas.append((np.concatenate([x for x, _ in trozos]), np.concatenate([y for _, y in trozos])))
        if progreso:
            progreso((i + 1) / len(portadoras))
    marcas = []
    for t0 in np.arange(0, max(dur - ventana, 0) + 0.1, salto):
        mejor = (0.0, 0.0)
        for fc, (t, q) in zip(portadoras, curvas):
            m = (t >= t0) & (t < t0 + ventana)
            if m.sum() > 1000:
                p = _plegado(t[m], q[m])[0]
                if p > mejor[0]:
                    mejor = (p, fc)
        if mejor[0] >= umbral:
            marcas.append((float(t0), float(min(dur, t0 + ventana)), mejor[0], mejor[1]))
    unidas = []
    for a, b, p, fc in marcas:
        if unidas and a <= unidas[-1][1]:
            u = unidas[-1]; u[1] = b
            if p > u[2]:
                u[2], u[3] = p, fc
        else:
            unidas.append([a, b, p, fc])
    return [tuple(u) for u in unidas]


# ---------------- ajuste y lectura

def _contraste(z, a, b, fc, dev):
    _, E = metrica(z, a, b, np.arange(1200, 2301, 100.0), fc, dev, ventana=0.010, paso=96, nphi=16)
    return float(E.max(0).mean() / (np.median(E) + 1e-20))


def _ajustar(z, a, b, fc):
    fc = max(np.arange(fc - 150, fc + 151, 30), key=lambda v: _contraste(z, a, b, v, 3400))
    fc = max(np.arange(fc - 20, fc + 21, 10), key=lambda v: _contraste(z, a, b, v, 3400))
    dev = max(np.arange(2800, 4101, 200), key=lambda v: _contraste(z, a, b, fc, v))
    return float(fc), float(dev)


def _inicio(z, t0, t1, fc, dev):
    """Instante de la primera línea: el bloque de 240 pulsos con más sincronismo, con la cabecera VIS delante."""
    dur = len(z) / FS
    a = max(0.0, t0 - 30); b = min(dur, t1 + 30)
    tonos = np.array([1200, 1300, 1500, 1700, 1900, 2100, 2300.0])
    t, E = metrica(z, a, b, tonos, fc, dev, ventana=0.009, paso=48, nphi=16)
    E /= E.mean(0) + 1e-20
    m = (t >= t0) & (t < t1)
    fase = _plegado(t[m], E[0, m], (P,))[1]                 # con el mismo periodo con que se cuentan las líneas
    centros = fase + np.arange(np.ceil((a - fase) / P), np.floor((b - fase) / P)) * P
    q = np.interp(centros, t, E[0]) - 1.0
    exceso = E - 1.0

    def media(i, x, y):
        s = (t >= x) & (t < y)
        return float(exceso[i, s].mean()) if s.any() else 0.0

    cand = []
    for k, c in enumerate(centros):
        ini = c - 0.0045                                   # el pulso queda 4,5 ms después del inicio de línea
        if ini < 0 or ini + 100 * P > dur:
            continue
        vis = 0.0
        if ini - 0.91 >= a:
            vis = (media(4, ini - 0.91, ini - 0.61) + media(4, ini - 0.60, ini - 0.30)
                   + 0.3 * (media(0, ini - 0.30, ini - 0.27) + media(0, ini - 0.03, ini)))
        cand.append((float(q[k:k + LINEAS].sum()) / LINEAS, vis, float(ini)))
    tope = max(c[0] for c in cand)                         # primero los 240 pulsos; entre esos, la cabecera VIS
    return max((c for c in cand if c[0] >= 0.92 * tope), key=lambda c: c[1])[2]


def _planos(z, ini, fc, dev):
    """Energía de cada tono en cada punto de la imagen: Y[tono, 240, 320] y croma C[tono, 240, 160]."""
    Y = C = 0
    sync = None
    for ventana, peso in ((0.012, 1.0), (0.020, 0.8)):
        t, E = metrica(z, max(0.0, ini - 0.05), min(len(z) / FS, ini + LINEAS * P + 0.05), TONOS, fc, dev, ventana)
        E /= gaussian_filter1d(np.median(E, axis=0), 400)[None] + 1e-20
        ty = (ini + np.arange(LINEAS)[:, None] * P + 0.012 + (np.arange(320) + 0.5) / 320 * 0.088).ravel()
        tc = (ini + np.arange(LINEAS)[:, None] * P + 0.106 + (np.arange(160) + 0.5) / 160 * 0.044).ravel()
        y = np.stack([np.interp(ty, t, e, left=0, right=0) for e in E]).reshape(len(TONOS), LINEAS, 320).astype("f4")
        c = np.stack([np.interp(tc, t, e, left=0, right=0) for e in E]).reshape(len(TONOS), LINEAS, 160).astype("f4")
        Y = Y + peso * y
        C = C + (peso if ventana < 0.015 else 1.0) * c
        if sync is None:
            ts, Es = metrica(z, max(0.0, ini - 0.05), min(len(z) / FS, ini + LINEAS * P + 0.05),
                             np.array([1200, 1500, 1900, 2100, 2300.0]), fc, dev, ventana=0.009, paso=48, nphi=16)
            q = Es[0] / (Es.mean(0) + 1e-20)
            sync = np.interp(ini + np.arange(LINEAS) * P + 0.0045, ts, q, left=0, right=0)
    return Y, C, sync


def _valor(E, sv, sh, g):
    S = np.stack([gaussian_filter(e, (sv, sh)) for e in E])
    w = np.exp(g * (S - S.max(0))); w /= w.sum(0)
    return np.clip((np.tensordot(TONOS, w, 1) - 1500) / 800 * 255, 0, 255).astype("f4")


def _croma(C, sv, sh, g):
    """R-Y (líneas pares) y B-Y (impares), sin las últimas columnas: ahí ya entra el pulso de la línea siguiente."""
    crom = []
    for par in (0, 1):
        c = _valor(C[:, par::2], sv, sh, g)
        c[:, 150:] = c[:, 149:150]
        crom.append(np.array(Image.fromarray(c, "F").resize((320, LINEAS), Image.BILINEAR)) - 128)
    return crom


def _rgb(y, cr, cb):
    return np.clip(np.dstack([y + 1.402 * cr, y - 0.344 * cb - 0.714 * cr, y + 1.772 * cb]), 0, 255).astype("u1")


def _componer(Y, C, suave):
    """Arma la imagen en color y en gris."""
    sv, sh, g = (0.7, 2.0, 1.2) if suave == 0 else (1.2, 3.0, 2.0)
    y = _valor(Y, sv, sh, g)
    return _rgb(y, *_croma(C, sv * 1.5 + 1, sh * 1.5, g * 1.3)), y.astype("u1")


def leer(z, t0, t1, fc):
    """Lee la imagen del tramo detectado. Devuelve dict (como sstv.decodificar_tramo) o None."""
    dur = len(z) / FS
    m = (t0 + t1) / 2; a, b = max(0.0, m - 6), min(dur, m + 6)
    fc, dev = _ajustar(z, a, b, fc)
    ini = _inicio(z, t0, t1, fc, dev)
    Y, C, sync = _planos(z, ini, fc, dev)
    cal = np.clip((gaussian_filter1d(sync.astype("f8"), 4) - 1.0) / 0.5, 0, 1)
    con = int((cal > 0.35).sum())
    # el ruido da un sincronismo medio de 1,0 a 1,1; una imagen, 1,7 o más
    if con < 100 or float(sync.mean()) < 1.35:              # menos de medio cuadro con señal: no se arma
        return {"rgb": None, "t_inicio": ini, "t_fin": ini + LINEAS * P, "lineas_ok": con, "fc": fc, "dev": dev}
    nitida, _ = _componer(Y, C, 0)
    suave, gris = _componer(Y, C, 1)
    return {"rgb": suave, "nitida": nitida, "gris": gris, "calidad": cal, "t_inicio": ini, "t_fin": ini + LINEAS * P,
            "lineas_ok": con, "fc": fc, "dev": dev}


def buscar(z, log=print, progreso=None, saltar=()):
    """Todas las imágenes de la grabación. `saltar` son tramos (t0, t1) que ya decodificó el lector normal."""
    z = np.asarray(z, "c8")
    imagenes = []
    for t0, t1, punt, fc in detectar(z, progreso):
        if any(min(t1, b) - max(t0, a) > 12 for a, b in saltar):
            continue
        r = leer(z, t0, t1, fc)
        r["puntuacion"] = round(punt, 1)
        if any(abs(r["t_inicio"] - q["t_inicio"]) < 18 for q in imagenes):
            continue
        log(f"SSTV débil: imagen desde el segundo {r['t_inicio']:.1f}, {r['lineas_ok']}/240 líneas con señal"
            + ("" if r["rgb"] is not None else " (muy pocas para armarla)"))
        imagenes.append(r)
    return imagenes


def mejorar(z, r):
    """Mejora una imagen recibida con ruido usando la I/Q: brillo nítido y color limpio. Devuelve un dict o None.

    El brillo sale de volver a demodular con el filtro centrado en la portadora; el color, de la lectura por tonos,
    que casi no tiene grano. En las líneas donde la señal se apaga, el brillo se apoya también en esa lectura."""
    z = np.asarray(z, "c8"); ini = r["t_inicio"]
    buenas = np.convolve(r["calidad"], np.ones(60) / 60, "valid")             # 9 s seguidos con mejor señal
    a = ini + int(np.argmax(buenas)) * P; b = min(len(z) / FS, a + 9.0)
    fc = max((-450, -200, 50, 300), key=lambda v: _contraste(z, a, b, v, 3400))
    fc, dev = _ajustar(z, a, b, fc)
    i0 = max(0, int((ini - 42) * FS)); i1 = min(len(z), int((ini + LINEAS * P + 3) * FS))
    q = fftconvolve(z[i0:i1] * np.exp(-2j * np.pi * fc * np.arange(i0, i1) / FS), firwin(257, 5500, fs=FS), "same")
    y = np.zeros(i1)
    y[i0 + 1:i1] = np.angle(q[1:] * np.conj(q[:-1])) * FS / (2 * np.pi) / 4000
    n = sstv.decodificar_tramo(y, ini, ini + LINEAS * P, inicio=ini)
    if not n:
        return None
    Y, C, _ = _planos(z, ini, fc, dev)
    cal = gaussian_filter1d(n["calidad"].astype("f8"), 3)
    w = np.clip((cal - 0.35) / 0.45, 0, 1)[:, None]          # 1 = línea limpia
    fm = n["gris"].astype("f4")
    nitida = gaussian_filter(median_filter(fm, (3, 3)), (0.35, 0.5))
    floja = 0.45 * gaussian_filter(median_filter(fm, (3, 5)), (0.7, 0.9)) + 0.55 * _valor(Y, 0.8, 2.0, 1.4)
    lum = w * nitida + (1 - w) * floja
    rgb = _rgb(lum, *_croma(C, 1.6, 4.0, 2.2))
    return {"rgb": rgb, "nitida": n["rgb"], "gris": np.clip(lum, 0, 255).astype("u1"), "calidad": n["calidad"],
            "lineas_ok": n["lineas_ok"], "lineas_parciales": n["lineas_parciales"], "fc": fc, "dev": dev}


def guardar_imagenes(res, carpeta, prefijo):
    """Mismos archivos que el lector normal, para que la interfaz y las publicaciones funcionen igual."""
    carpeta.mkdir(parents=True, exist_ok=True)
    f = {k: carpeta / f"{prefijo}_{k}.png" for k in ("original_640", "color", "gris", "reparada_640", "mejorada_640")}
    grande = lambda a, n: Image.fromarray(a).resize(n, Image.BICUBIC)
    grande(res["nitida"], (640, 480)).save(f["original_640"])
    grande(res["rgb"], (960, 720)).save(f["color"])
    grande(res["gris"], (960, 720)).save(f["gris"])
    grande(res["rgb"], (640, 480)).save(f["reparada_640"])
    grande(res["rgb"], (640, 480)).filter(ImageFilter.UnsharpMask(2, 60, 2)).save(f["mejorada_640"])
    f["publicar"] = f["mejorada_640"]
    return {k: str(v) for k, v in f.items()}


def audio_limpio(z, t0, t1, fc):
    """Audio del tramo demodulado siguiendo la portadora (no sintetiza nada): se oye mejor que el FM normal."""
    a = max(0, int(t0 * FS)); b = min(len(z), int(t1 * FS))
    s = z[a:b] * np.exp(-2j * np.pi * fc * np.arange(a, b) / FS)
    w = np.hanning(int(0.6 * FS)); w /= w.sum()
    y = np.imag(s * np.exp(-1j * np.angle(fftconvolve(s, w, "same"))))
    y = sosfiltfilt(butter(5, [1100, 2400], btype="band", fs=FS, output="sos"), y)
    y *= 0.6 / (np.percentile(np.abs(y), 99) + 1e-9)
    r = int(0.05 * FS); y[:r] *= np.linspace(0, 1, r); y[-r:] *= np.linspace(1, 0, r)
    return np.clip(y, -1, 1)
