# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Publicacion de Instagram de CANVAS, en este orden: presentacion del satelite, datos recibidos, tarjeta del satelite y
conclusion. Carrusel de 1080x1350, video con el sonido real y texto.

No muestra elevacion, distancia, Doppler, horas del pase ni datos en hex."""
import datetime as dt
import wave
import numpy as np
from PIL import Image
from scipy.signal import butter, sosfiltfilt
from . import audio, config as C, ficha, plantilla as T, sat
from .publicar_datos import AZ, FG, MU, OR, W, _centro, _txt
from .publish import _cargar, _sha

VE = (74, 222, 128)
AM = (251, 191, 36)
RO = (251, 113, 133)


def _filas(d, y, filas, color, alto=104):
    for a, c in filas:
        d.rounded_rectangle((60, y, 1020, y + alto - 10), 12, fill=T.CAJA)
        _txt(d, 90, y + 12, a, 25, color, 900, True)
        _txt(d, 90, y + 47, c, 30, FG, 900)
        y += alto
    return y


def _foto(b, y, ruta, alto):
    if ruta is None:
        return y
    im = Image.open(ruta).convert("RGB")
    im.thumbnail((900, alto))
    ficha.acreditar(im)
    b.paste(im, ((W - im.width) // 2, y))
    return y + im.height + 25


def _curva(d, y, x, series, titulo, unidad, dec):
    """series: [(valores, color)] sobre el mismo eje."""
    d.rounded_rectangle((60, y, 1020, y + 320), 14, fill=T.CAJA)
    lo = min(min(v) for v, _ in series)
    hi = max(max(v) for v, _ in series)
    _txt(d, 90, y + 16, titulo, 29, FG, 580, True)
    _txt(d, 690, y + 20, f"{lo:.{dec}f} a {hi:.{dec}f} {unidad}".replace(".", ","), 25, MU, 320)
    rango = (hi - lo) or 1.0
    ancho = (x[-1] - x[0]) or 1.0
    for v, color in series:
        pts = [(95 + (t - x[0]) / ancho * 890, y + 285 - (val - lo) / rango * 200) for t, val in zip(x, v)]
        if len(pts) > 1:
            d.line(pts, fill=color, width=3)
        for px, py in pts:
            d.ellipse((px - 4, py - 4, px + 4, py + 4), fill=color)


def diapositivas(perfil, cv, foto, orbita, sonido, fecha):
    claves = ["quien", "recibido", "estado", "curvas", "ficha", "fin"]
    N = len(claves)
    out = []
    base = lambda c, titulo, sub, color: T.lamina(perfil, "CANVAS", titulo, sub, color, claves.index(c) + 1, N)

    b, d = base("quien", "CANVAS: CONÓCELO", f"El satélite que escuché · {fecha}", AZ)
    y = _foto(b, 232, foto, 330)
    y = _filas(d, y, [("Quién lo hizo", "LASP, Universidad de Colorado en Boulder (EE. UU.)"), ("Qué es", "Un CubeSat de 3 unidades"),
                      ("Su misión", "Medir ondas de muy baja frecuencia (VLF) en el espacio"), ("Lanzamiento", "7 de abril de 2026, desde Vandenberg")], AZ)
    _centro(d, y + 30, "Desliza para ver qué me contó  →", 30, VE, True)
    out.append(("quien", b))

    b, d = base("recibido", "LO QUE RECIBÍ", "Balizas de estado en GMSK 9600", AM)
    if sonido is not None:
        b.paste(T.espectrograma(sonido, 48000, 0, 9000, 1024).resize((960, 520)), (60, 232))
    y = _filas(d, 780, [("Paquetes comprobados", f"{cv['n_tramas']}, de ellos {cv['n_balizas']} balizas de estado"),
                        ("Cómo se comprueban", "Cada paquete debe cerrar su CRC"),
                        ("Rescatados", f"{cv['n_corregidas']} corrigiendo 1 o 2 bits, con doble comprobación" if cv["n_corregidas"] else "Ninguno necesitó corrección")], AM, 112)
    out.append(("recibido", b))

    b, d = base("estado", "ASÍ ESTÁ EL SATÉLITE", "Leído de sus propias balizas", VE)
    _filas(d, 232, [tuple(f) for f in cv["estado"][:10]], VE, 104)
    out.append(("estado", b))

    s = cv["series"]
    b, d = base("curvas", "EN VIVO DURANTE EL PASE", "Cada punto es una baliza recibida", VE)
    _curva(d, 232, s["segundo"], [(s["bus_v"], VE)], "Bus principal", "V", 2)
    _curva(d, 576, s["segundo"], [(v, c) for v, c in zip(s["panel"], (AZ, AM, RO))], "Paneles: 1 azul · 2 amarillo · 3 rosa", "V", 1)
    _curva(d, 920, s["segundo"], [(s["giro"], AM)], "Giro del satélite", "°/s", 3)
    out.append(("curvas", b))

    b, d = base("ficha", "TARJETA DEL SATÉLITE", "CANVAS · datos del TLE y de SatNOGS", AZ)
    y = _foto(b, 232, foto, 360)
    filas = [("Nombre", "CANVAS"), ("NORAD", "68635")]
    if orbita:
        filas += [("Órbita", f"{orbita['tipo']} · {orbita['inc']:.2f}°".replace(".", ",")),
                  ("Altura y periodo", f"≈ {orbita['alt_km']:.0f} km · {orbita['periodo_min']:.1f} min".replace(".", ",")),
                  ("Vueltas por día", f"{orbita['vueltas']:.2f}".replace(".", ","))]
    for a, c in filas + [("Bajada", "437,250 MHz · GMSK 9600"), ("Protocolo", "AX.25 con paquetes CCSDS")]:
        d.rounded_rectangle((60, y, 1020, y + 66), 12, fill=T.CAJA)
        _txt(d, 90, y + 19, a, 25, MU, 260)
        _txt(d, 380, y + 16, c, 29, FG, 620, True)
        y += 74
    out.append(("ficha", b))

    b, d = base("fin", "CONCLUSIÓN", "Lo que logré y lo que falta", OR)
    y = _filas(d, 232, [("Verificado", f"{cv['n_tramas']} paquetes con CRC correcto"),
                        ("Legible", "Energía, modo, comandos, memoria y giro del satélite")], VE, 118)
    y = _filas(d, y, [("Sin unidades publicadas", "Temperaturas, corrientes y ruedas: no las interpreto")], AM, 118)
    _centro(d, y + 70, "¿Tú también escuchas satélites?", 38, FG, True)
    _centro(d, y + 150, "Gracias, LASP, y a SatNOGS por documentar el formato.", 28, OR, True)
    out.append(("fin", b))
    return out


def texto(perfil, cv, fecha, freq):
    e = dict(tuple(f) for f in cv["estado"])
    return T.texto(perfil, "🛰️ CANVAS me contó cómo está, directo desde el espacio", [
        f"El {fecha} grabé a CANVAS, un CubeSat de la Universidad de Colorado que mide ondas de radio de muy baja frecuencia.",
        f"✅ {cv['n_tramas']} paquetes con CRC correcto, {cv['n_balizas']} de ellos balizas de estado.",
        f"🔋 Batería: {e['Carga de batería']} · bus {e['Bus principal']}\n🧭 Modo: {e['Modo del satélite'].lower()}\n📟 Comandos: {e['Comandos ejecutados']}",
        "Desliza: quién es, qué recibí, su estado, su ficha y mi conclusión 👉"], freq, "CANVAS", "GMSK 9600 · software propio")


def _sonido(x, segundos, fs=48000):
    """Hasta cuatro rafagas seguidas de la recepcion real (con una pausa corta), filtradas y niveladas."""
    sos = butter(4, [200, 9000], "band", fs=fs, output="sos")
    trozos = []
    for t in segundos[:4]:
        y = np.asarray(x[int(max(0.0, t - 0.05) * fs):int((t + 0.4) * fs)], np.float64)
        if len(y) > fs // 10:
            trozos += [sosfiltfilt(sos, y), np.zeros(fs // 4)]
    if not trozos:
        return None
    y = np.concatenate(trozos)
    return y * 0.6 / (np.percentile(np.abs(y), 99.5) + 1e-9)


def publicar_canvas(cid):
    r = _cargar(cid)
    cv = r.get("canvas") or {}
    if not cv.get("n_balizas"):
        raise ValueError("Esta captura no tiene balizas comprobadas de CANVAS. Vuelve a analizarla cargando la grabación IQ.")
    perfil = C.cargar_perfil()
    local = dt.datetime.fromisoformat(r["inicio_local"]).replace(tzinfo=None)
    fecha = f"{local:%d/%m/%Y}"
    foto = orb = None
    try:
        s, _, tle = sat.buscar_satelite(int(r["norad"]))
        foto = ficha.foto(s)
        orb = ficha.orbita(tle) if tle else None
    except Exception:
        pass
    x = audio.leer(C.DATOS / r["audio"])
    fuertes = sorted(cv["tramas"], key=lambda t: (t["bits_corregidos"], t["segundo"]))
    sonido = _sonido(x, sorted(t["segundo"] for t in fuertes[:4]))
    laminas = diapositivas(perfil, cv, foto, orb, sonido, fecha)

    carpeta = C.PUBLICACIONES / f"{local:%Y-%m-%d}_CANVAS_datos_{local:%H%M}"
    for sub in ("01_video", "02_carrusel", "03_texto", "05_datos"):
        (carpeta / sub).mkdir(parents=True, exist_ok=True)
    for i, (clave, im) in enumerate(laminas, 1):
        im.save(carpeta / "02_carrusel" / f"{i:02d}_{clave}.png")
    (carpeta / "03_texto" / "texto_publicacion_instagram.txt").write_text(texto(perfil, cv, fecha, r["freq_mhz"]), encoding="utf-8")
    if sonido is not None:
        wav = carpeta / "05_datos" / "sonido_video.wav"
        durs = [6.0] * len(laminas)
        total = sum(durs)
        pista = np.zeros(int(total * 48000))
        t0 = int(durs[0] * 48000)                          # suena en "lo que recibi" y "estado"
        n = min(len(sonido), len(pista) - t0)
        pista[t0:t0 + n] = sonido[:n]
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(48000)
            w.writeframes((np.clip(pista, -0.95, 0.95) * 32767).astype("<i2").tobytes())

        def cuadro(t):
            i = min(len(laminas) - 1, int(t / 6.0))
            return laminas[i][1]

        T.video(carpeta / "01_video" / "video_CANVAS.mp4", cuadro, total, wav)
    _sha(carpeta)
    return str(carpeta)
