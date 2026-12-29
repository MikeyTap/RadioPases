# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Deteccion y decodificacion automatica de imagenes SSTV Robot 36 (ISS / ARISS) desde el audio de un radio FM.

Robot 36: 240 lineas de 150 ms. Cada linea: sincronismo 9 ms a 1200 Hz, porche 3 ms a 1500 Hz, luminancia 88 ms
(1500 Hz = negro, 2300 Hz = blanco), separador 4,5 ms (1500 Hz en lineas pares, 2300 Hz en impares), porche 1,5 ms
a 1900 Hz y croma 44 ms (R-Y en pares, B-Y en impares).
"""
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, median_filter
from scipy.signal import butter, hilbert, sosfiltfilt

FS = 48000
T_SYNC, T_PORCH, T_Y, T_SEP, T_PORCH2, T_C = 0.009, 0.003, 0.088, 0.0045, 0.0015, 0.044
LINEAS, P_NOM = 240, 0.150
_SOS = butter(6, [1000, 2600], btype="band", fs=FS, output="sos")


def frecuencia_instantanea(x):
    s = sosfiltfilt(_SOS, x); z = hilbert(s); amp2 = np.abs(z[1:]) ** 2
    fi = np.diff(np.unwrap(np.angle(z))) * FS / (2 * np.pi)
    k = np.ones(24)
    return np.convolve(fi * amp2, k, "same") / (np.convolve(amp2, k, "same") + 1e-20)


def _indicador(fi):
    ind = (fi < 1350).astype("f8"); n = int(T_SYNC * FS)
    return np.convolve(ind, np.ones(n) / n, "same")


def _plegar(ind, periodos, celdas=600):
    t = np.arange(len(ind)) / FS; mejor = (-1.0, P_NOM, 0, None)
    for P in periodos:
        fase = ((t % P) / P * celdas).astype(int)
        perfil = np.bincount(fase, weights=ind, minlength=celdas) / np.maximum(np.bincount(fase, minlength=celdas), 1)
        z = (perfil.max() - perfil.mean()) / (perfil.std() + 1e-9)
        if z > mejor[0]:
            mejor = (z, P, int(perfil.argmax()), perfil)
    return mejor


def ventanas_z(x, ventana=12.0, paso=3.0, progreso=None):
    """Puntuacion de 'huella Robot 36' por ventana: [(t0, t1, z)]. El ruido da z<3.8; SSTV da 4.4-4.9."""
    n = len(x) / FS; pts = []; t = 0.0
    periodos = np.linspace(P_NOM - 0.00045, P_NOM + 0.00045, 7)
    while t + 4 <= n:
        a = int(t * FS); b = min(len(x), int((t + ventana) * FS))
        if b - a < 4 * FS:
            break
        fi = frecuencia_instantanea(x[a:b]); z = _plegar(_indicador(fi), periodos)[0]
        pts.append((t, t + (b - a) / FS, float(z)))
        if progreso:
            progreso(t / n)
        t += paso
    return pts


def detectar(x, ventana=12.0, paso=4.0, umbral=4.2, progreso=None):
    """Tramos con la huella del sincronismo de Robot 36 (pulso de 1200 Hz cada 150 ms). Devuelve [(t0, t1, z_max)]."""
    segs = []; actual = None
    for t0, t1, z in ventanas_z(x, ventana, paso, progreso):
        if z >= umbral:
            if actual and t0 <= actual[1] + 0.01:
                actual[1] = t1; actual[2] = max(actual[2], z)
            else:
                actual = [t0, t1, z]; segs.append(actual)
    return [(a, b, c) for a, b, c in segs]


def _muestrear(fi, ta, tb, n):
    bordes = np.linspace(ta, tb, n + 1) * FS
    c = np.concatenate(([0.0], np.cumsum(fi)))
    i0 = np.clip(bordes[:-1].astype(int), 0, len(fi)); i1 = np.clip(np.maximum(bordes[1:].astype(int), i0 + 1), 0, len(fi))
    return (c[i1] - c[i0]) / np.maximum(i1 - i0, 1)


def _a_nivel(f):
    return np.clip((f - 1500) / 800 * 255, 0, 255)


def _calidad_lineas(fi, t_sync, P):
    n = int((len(fi) / FS - t_sync) / P); q = np.zeros(max(n, 0))
    for k in range(n):
        ts = t_sync + k * P
        if ts < 0:
            continue
        s = fi[int(ts * FS):int((ts + T_SYNC) * FS)]
        q[k] = np.mean(s < 1350) if len(s) else 0
    return q


def _cabecera(x, t0, t1, t_linea, P, minimo=0.64):
    """Inicio de la imagen según la cabecera VIS (1900 Hz, 10 ms a 1200 Hz, 1900 Hz y bit de arranque), o None.

    t_linea es el instante de cualquier línea. Se busca en la rejilla de líneas, hasta 40 s antes del tramo."""
    a0 = max(0.0, t0 - 40); fi = frecuencia_instantanea(x[int(a0 * FS):int(min(len(x) / FS, t1) * FS)])
    c19 = np.concatenate(([0.0], np.cumsum(np.abs(fi - 1900) < 200))); c12 = np.concatenate(([0.0], np.cumsum(np.abs(fi - 1200) < 200)))

    def parte(c, a, b):
        i, j = int((a - a0) * FS), int((b - a0) * FS)
        return (c[j] - c[i]) / max(j - i, 1) if 0 <= i < j < len(c) else 0.0

    mejor = (minimo, None)
    for n in range(int(np.ceil((a0 + 0.92 - t_linea) / P)), int((t1 - t_linea) / P)):
        t = t_linea + n * P
        punt = (parte(c19, t - 0.91, t - 0.61) + parte(c19, t - 0.60, t - 0.30) + parte(c12, t - 0.03, t)) / 3
        if punt > mejor[0]:
            mejor = (punt, t)
    return mejor[1]


def decodificar_tramo(x, t0, t1, relleno=1.5, inicio=None):
    """Decodifica UNA imagen cuyo final cae dentro de [t0, t1] (segundos del audio). Devuelve dict o None."""
    a0 = max(0.0, t0 - relleno); a1 = min(len(x) / FS, t1 + relleno)
    xs = x[int(a0 * FS):int(a1 * FS)]; fi = frecuencia_instantanea(xs)
    z, P, celda, perfil = _plegar(_indicador(fi), np.linspace(P_NOM - 0.0004, P_NOM + 0.0004, 81))
    t_sync = (celda + 0.5) / 600 * P - T_SYNC / 2
    q = _calidad_lineas(fi, t_sync, P)
    if len(q) < 20:
        return None
    qs = np.convolve(q, np.ones(5) / 5, "same")
    buenas = np.flatnonzero(qs > 0.4)
    if len(buenas) < 12:
        return None
    n_ult = int(buenas[-1]); n_pri = max(0, n_ult - LINEAS + 1)
    n_ult = min(n_ult, len(q) - 2)
    # con cabecera VIS el inicio es exacto; sin ella se ancla en la última línea buena
    vis = inicio if inicio is not None else _cabecera(x, t0, t1, a0 + t_sync, P)
    if vis is not None:
        a0 = max(0.0, vis - 1.0); xs = x[int(a0 * FS):int(min(len(x) / FS, vis + LINEAS * P + 1.0) * FS)]
        fi = frecuencia_instantanea(xs); t_sync = vis - a0; q = _calidad_lineas(fi, t_sync, P); n_ult = LINEAS - 1
    Y = np.zeros((LINEAS, 320)); Cc = np.zeros((LINEAS, 160)); sep = np.zeros(LINEAS); cal = np.zeros(LINEAS)
    for j in range(LINEAS):
        n = n_ult - (LINEAS - 1) + j
        ts = t_sync + n * P
        if n < 0 or ts < 0 or ts + P > len(fi) / FS:
            continue
        Y[j] = _muestrear(fi, ts + T_SYNC + T_PORCH, ts + T_SYNC + T_PORCH + T_Y, 320)
        t1_ = ts + T_SYNC + T_PORCH + T_Y; i0 = int((t1_ + 0.0008) * FS)
        sep[j] = np.median(fi[i0:max(int((t1_ + T_SEP - 0.0008) * FS), i0 + 1)])
        Cc[j] = _muestrear(fi, t1_ + T_SEP + T_PORCH2, t1_ + T_SEP + T_PORCH2 + T_C, 160)
        cal[j] = q[n]
    idx = np.arange(LINEAS)
    score0 = np.sum(cal * (sep - 1900) * np.where(idx % 2 == 0, -1, 1)); par0 = 0 if score0 >= 0 else 1
    Yn = _a_nivel(Y); Cn = _a_nivel(Cc); rgb = np.zeros((LINEAS, 320, 3))
    for k in range(LINEAS):
        es_ry = (k - par0) % 2 == 0
        otro = k + 1 if k + 1 < LINEAS else k - 1
        ry, by = (Cn[k], Cn[otro]) if es_ry else (Cn[otro], Cn[k])
        cr = np.repeat(ry, 2) - 128; cb = np.repeat(by, 2) - 128
        rgb[k, :, 0] = Yn[k] + 1.402 * cr; rgb[k, :, 1] = Yn[k] - 0.344 * cb - 0.714 * cr; rgb[k, :, 2] = Yn[k] + 1.772 * cb
    rgb = np.clip(rgb, 0, 255).astype("u1"); gris = np.clip(Yn, 0, 255).astype("u1")
    t_fin = a0 + t_sync + (n_ult + 1) * P
    return {"rgb": rgb, "gris": gris, "calidad": cal, "periodo_ms": P * 1000, "z": float(z), "t_inicio": t_fin - LINEAS * P, "t_fin": t_fin,
            "lineas_ok": int((cal > 0.6).sum()), "lineas_parciales": int(((cal > 0.3) & (cal <= 0.6)).sum())}


def reparar(rgb, calidad, umbral=0.6, maximo=14):
    """Rellena las lineas con mal sincronismo interpolando entre las vecinas buenas (solo para publicar)."""
    out = rgb.astype("f4"); buenas = np.flatnonzero(calidad >= umbral); n = 0
    for l in np.flatnonzero(calidad < umbral):
        a = buenas[buenas < l]; b = buenas[buenas > l]
        if len(a) and len(b) and b[0] - a[-1] <= maximo:
            w = (l - a[-1]) / (b[0] - a[-1]); out[l] = (1 - w) * rgb[a[-1]] + w * rgb[b[0]]; n += 1
    return out.clip(0, 255).astype("u1"), n


def mejorar_color(rgb_rep):
    """Mediana en la luminancia y suavizado de la croma (el color de SSTV llega con mas ruido que el brillo)."""
    im = Image.fromarray(np.array(Image.fromarray(rgb_rep).resize((960, 720), Image.NEAREST))).convert("YCbCr")
    a = np.array(im).astype("f4")
    a[..., 0] = median_filter(a[..., 0], size=(3, 3))
    for c in (1, 2):
        a[..., c] = gaussian_filter(median_filter(a[..., c], size=(9, 5)), (2, 1.5))
    a[..., 0] = np.clip((a[..., 0] - 12) * 1.08, 0, 255)
    return np.array(Image.fromarray(a.clip(0, 255).astype("u1"), "YCbCr").convert("RGB"))


def mejorar_gris(gris):
    g = np.array(Image.fromarray(gris).resize((960, 720), Image.NEAREST)).astype("f4")
    b = gaussian_filter(median_filter(g, size=(3, 9)), (3, 2.0))
    lo, hi = np.percentile(b, 3), np.percentile(b, 99.7)
    return (np.clip((b - lo) / (hi - lo + 1e-6), 0, 1) * 255).astype("u1")


def guardar_imagenes(res, carpeta, prefijo):
    """Escribe PNG: original 640x480 (para ARISS), color grande, gris, reparada, mejorada. Devuelve rutas y metricas."""
    carpeta.mkdir(parents=True, exist_ok=True)
    rgb, cal = res["rgb"], res["calidad"]
    big = lambda a: Image.fromarray(a).resize((960, 720), Image.NEAREST)
    rep, nrep = reparar(rgb, cal); pct = res["lineas_ok"] / LINEAS
    f = {"original_640": carpeta / f"{prefijo}_original_640x480.png", "color": carpeta / f"{prefijo}_color.png",
         "gris": carpeta / f"{prefijo}_gris.png", "reparada_640": carpeta / f"{prefijo}_reparada_640x480.png",
         "mejorada_640": carpeta / f"{prefijo}_mejorada_640x480.png"}
    Image.fromarray(rgb).resize((640, 480), Image.LANCZOS).save(f["original_640"])
    big(rgb).save(f["color"]); big(res["gris"]).save(f["gris"])
    Image.fromarray(rep).resize((640, 480), Image.LANCZOS).save(f["reparada_640"])
    if pct >= 0.5:
        Image.fromarray(mejorar_color(rep)).resize((640, 480), Image.LANCZOS).save(f["mejorada_640"])
        f["publicar"] = f["mejorada_640"]
    else:   # senal debil: el color es ruido; se publica en blanco y negro filtrado
        Image.fromarray(mejorar_gris(res["gris"])).resize((640, 480), Image.LANCZOS).save(f["mejorada_640"])
        f["publicar"] = f["mejorada_640"]
    np.save(carpeta / f"{prefijo}_calidad.npy", cal)
    return {k: str(v) for k, v in f.items()}, nrep


def clasificar(pct):
    if pct >= 0.85: return "casi completa"
    if pct >= 0.5: return "parcial"
    return "debil"
