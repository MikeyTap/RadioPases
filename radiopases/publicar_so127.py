# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Publicacion de Instagram de SO-127 (HADES-SA), en este orden: presentacion del satelite, datos recibidos, tarjeta del
satelite y conclusion. Carrusel de 1080x1350, video con el sonido real y texto.

No muestra elevacion, distancia, Doppler ni horas del pase. La imagen es parcial y se dice asi."""
import datetime as dt
import subprocess
import wave
import numpy as np
from PIL import Image, ImageDraw
from matplotlib import cm
from scipy.signal import butter, sosfiltfilt, spectrogram
from . import audio, config as C, entrada, ficha, kostka_pase as KP, plantilla as T, publicar_voz, sat, so127 as S
from .publicar_datos import AZ, BG, FG, MU, OR, W, H, _centro, _txt
from .publish import _cargar, _sha

VE = (74, 222, 128)
AM = (251, 191, 36)
LI = (167, 139, 250)
RO = (251, 113, 133)
CAJA = (30, 27, 38)
FPS = 25
FS = 48000


def _base(k, n, titulo, sub, color):
    return T.lamina(C.cargar_perfil(), "SO-127 · HADES-SA", titulo, sub, color, k, n)


def _tarjetas(d, y, filas, color, alto=128):
    for a, c in filas:
        d.rounded_rectangle((60, y, 1020, y + alto - 12), 14, fill=CAJA)
        _txt(d, 90, y + 14, a, 29, color, 900, True); _txt(d, 90, y + 52, c, 24, FG, 900)
        y += alto
    return y


def _foto(b, y, ruta, alto=330):
    if ruta is None:
        return y
    im = Image.open(ruta).convert("RGB"); im.thumbnail((900, alto)); ficha.acreditar(im)
    b.paste(im, ((W - im.width) // 2, y))
    return y + im.height + 25


def bloques(paquetes):
    """Numeros de bloque (macrobloques de 16x16) que traen los paquetes."""
    tablas, _ = S._tablas_jpeg(); ht = {k: S._construir(*v) for k, v in tablas.items()}
    out = set()
    for p in paquetes:
        i, res = S._mcus_de(p, ht); out.update(range(i, min(i + len(res), (S.ANCHO // 16) * (S.ALTO // 16))))
    return out


def _historia(d, y, serie, color):
    """Curva de una serie de 30 muestras (una cada 3 minutos)."""
    v = serie["valores"]; lo, hi = min(v), max(v); dec = 2 if serie["unidad"] == "V" else 1
    d.rounded_rectangle((60, y, 1020, y + 300), 14, fill=CAJA)
    _txt(d, 90, y + 16, serie["nombre"], 29, color, 560, True)
    _txt(d, 660, y + 20, f"{lo:.{dec}f} a {hi:.{dec}f} {serie['unidad']}".replace(".", ","), 25, FG, 340)
    rango = (hi - lo) or 1.0
    pts = [(95 + i * 890 / (len(v) - 1), y + 245 - (x - lo) / rango * 170) for i, x in enumerate(v)]
    d.line(pts, fill=color, width=4)
    for px, py in pts:
        d.ellipse((px - 4, py - 4, px + 4, py + 4), fill=color)
    _txt(d, 90, y + 262, "hace 87 min", 20, MU, 200); _txt(d, 930, y + 262, "ahora", 20, MU, 80)


def _datos_tm(o):
    """(filas de estado sin repetir, series) de la telemetria, para las diapositivas."""
    filas, series = {}, {}
    for t in o.get("telemetria") or []:
        if t.get("serie"):
            series[t["serie"]["variable"]] = t["serie"]
            continue
        for a, c in t["campos"]:
            if not any(x in a for x in ("Reloj", "código", "Errores", "buzón")):    # el buzon ya sale en la lista
                filas[a] = c
    return list(filas.items()), list(series.values())


def _segundos(o):
    """Momentos de la grabacion con un paquete comprobado (o el comienzo de la voz si no hay ninguno)."""
    return sorted(float(p["segundo"]) for p in (o.get("paquetes") or []) + (o.get("telemetria") or [])) or \
        [float(s) for s in (o.get("voz") or {}).get("inicios") or [0.0]]


def _voz_48k(o):
    """La voz recuperada a 48 kHz, filtrada y nivelada. None si no hay."""
    a = (o.get("archivos") or {}).get("voz")
    return publicar_voz._leer_voz(C.DATOS / a) if a and (C.DATOS / a).is_file() else None


def _recibido(o):
    """(segundo, que es, comprobacion) de todo lo que se leyo, en orden de llegada."""
    out = []
    for t in o.get("telemetria") or []:
        nota = "; ".join(c for _, c in t["campos"][:1]) if t.get("tipo") == 15 else ("sin datos cargados" if not t["campos"] else "")
        out.append((float(t["segundo"]), t["nombre"] + (f": {nota}" if nota else ""), "CRC correcto"))
    out += [(float(p["segundo"]), f"Paquete {p['n']} de una imagen", "CRC32 correcto") for p in o.get("paquetes") or []]
    v = o.get("voz")
    if v:
        que = "Voz: comienzo del Quijote" if v.get("mensaje") == "quijote" else "Mensaje de voz"
        out.append((float((v.get("inicios") or [0])[0]), f"{que} ({v['n_paquetes']} paquetes)", "la voz no lleva CRC"))
    return sorted(out)


def diapositivas(o, paquetes, imagen, foto, iq, orbita, ind, lugar, fecha):
    """Lista de (clave, imagen) en el orden: presentacion, datos, tarjeta, conclusion."""
    hechos = bloques(paquetes); n_pk = len(paquetes); total = o["mcus_total"]; rs = o.get("n_con_rs", 0)
    id0 = bool(paquetes) and all(p[6] == 0 for p in paquetes)
    filas_tm, series = _datos_tm(o); n_tm = o.get("n_tm", 0)
    bd = o.get("bd", 800); sep = o.get("sep_hz") or 1600; voz = _voz_48k(o)
    claves = ["quien", "transmite", "recibido"] + (["voz"] if voz is not None else []) + (["senal"] if iq is not None else []) + (["telemetria"] if filas_tm else []) + (["historia"] if series else []) \
        + (["imagen"] if paquetes else []) + ["como", "ficha", "fin"]
    N = len(claves); out = []
    k = lambda c: claves.index(c) + 1

    b, d = _base(k("quien"), N, "SO-127: CONÓCELO", f"El satélite que escuché · datos de AMSAT-EA · {fecha}", AZ)
    y = _foto(b, 235, foto)
    y = _tarjetas(d, y, [("Constructor", "AMSAT-EA (España)"), ("Nombre", "HADES-SA «SpinnyONE», designado SO-127"),
                         ("Lanzamiento", "30 de marzo de 2026, en un cohete de SpaceX (misión compartida)"),
                         ("Carga a bordo", "Cámara SSDV de Spinning Around (Reino Unido)"), ("Misión", "Buzón digital de mensajes y de voz CODEC2")], AZ, 122)
    _centro(d, y + 25, "Desliza para ver qué transmite y qué recibí  →", 28, VE, True)
    out.append(("quien", b))

    b, d = _base(k("transmite"), N, "¿QUÉ TRANSMITE?", "Según la descripción oficial de transmisiones", OR)
    _tarjetas(d, 232, [("Bajada 436,875 MHz · FSK", "800 bps (tonos separados 1600 Hz) o 200 bps"), ("Subida 145,875 MHz · FSK 200 bps", "Para enviar mensajes y órdenes"),
                       ("Energía y temperaturas", "Paneles, voltajes, corrientes y temperaturas"), ("Estado del satélite", "Reloj, reinicios, subsistemas y antena"),
                       ("Imágenes SSDV", "Fotos enviadas en paquetes pequeños"), ("Voz digital CODEC2", "Voz comprimida en tramas cortas")], OR)
    out.append(("transmite", b))

    b, d = _base(k("recibido"), N, "TODO LO QUE RECIBÍ", "En orden de llegada, en un solo pase", VE)
    y = _tarjetas(d, 232, [(que, chk) for _, que, chk in _recibido(o)[:8]], VE, 118)
    _centro(d, y + 40, "Cada cosa lleva dicho si está comprobada", 26, MU)
    out.append(("recibido", b))

    if voz is not None:
        v = o["voz"]; quijote = v.get("mensaje") == "quijote"
        b, d = _base(k("voz"), N, "EL QUIJOTE DESDE EL ESPACIO" if quijote else "LA VOZ DEL SATÉLITE",
                     f"{v['n_paquetes']} paquetes de voz CODEC2, {round(len(voz) / FS)} segundos", AM)
        b.paste(T.espectrograma(voz, FS, 0, 3500, 1024).resize((960, 520)), (60, 232))
        if quijote:
            b.paste(publicar_voz.escena_quijote(960, 330), (60, 780))
            _centro(d, 1150, "«Primera parte del ingenioso hidalgo don Quijote…»", 34, OR, True)
        else:
            _centro(d, 830, "Cada mancha es una sílaba; los huecos, las pausas", 26, MU)
        _centro(d, 1215, "La voz no tiene suma de comprobación: puede sonar deformada", 23, MU)
        out.append(("voz", b))

    if iq is not None:
        seg = _segundos(o); s0 = max(0.0, seg[len(seg) // 2])
        x = np.asarray(iq[int(s0 * FS):int((s0 + 1.2) * FS)])
        tonos = S._tonos(np.asarray(iq[int(s0 * FS):int((s0 + 6) * FS)]), sep, 30.0 if bd == 200 else 0.0)
        b, d = _base(k("senal"), N, "ASÍ LLEGA LA SEÑAL", "Un trozo de 1,2 segundos de mi grabación", AM)
        if len(x) > 4096:
            f, _, P = spectrogram(x, FS, nperseg=1024, noverlap=896, return_onesided=False)
            f = np.fft.fftshift(f); P = np.fft.fftshift(P, axes=0); centro = (tonos[0] + tonos[1]) / 2
            D = 10 * np.log10(P[np.abs(f - centro) < 3000] + 1e-12); D = np.clip((D - np.median(D)) / 28, 0, 1)[::-1]
            b.paste(Image.fromarray((cm.magma(D)[:, :, :3] * 255).astype(np.uint8)).resize((960, 460), Image.BILINEAR), (60, 232))
        _tarjetas(d, 730, [("Dos tonos", f"Uno vale «1» y el otro «0», {bd} veces por segundo"), ("Preámbulo 1010…", "Avisa que viene un paquete"),
                           ("Sincronía BF35", "La marca que dice «aquí empieza»")], AM)
        out.append(("senal", b))

    if filas_tm:
        b, d = _base(k("telemetria"), N, "TELEMETRÍA RECIBIDA", f"{n_tm} paquetes con CRC correcto en total", VE)
        y = 232
        for a, c in filas_tm[:11]:
            d.rounded_rectangle((60, y, 1020, y + 82), 12, fill=CAJA)
            _txt(d, 90, y + 10, a, 23, MU, 900); _txt(d, 90, y + 40, c, 30, FG, 900, True)
            y += 92
        out.append(("telemetria", b))

    if series:
        b, d = _base(k("historia"), N, "LOS ÚLTIMOS 90 MINUTOS", "El satélite guarda 30 muestras y las envía juntas", VE)
        for i, q in enumerate(series[:3]):
            _historia(d, 232 + i * 320, q, (VE, AM, LI)[i])
        out.append(("historia", b))

    if paquetes:
        b, d = _base(k("imagen"), N, "LA IMAGEN PARCIAL", f"{n_pk} paquete{'s' if n_pk != 1 else ''} de imagen con CRC32 correcto", VE)
        if len(hechos) < 40:                                # muy pocos bloques: se amplian
            xs = [i % 20 for i in hechos]; ys = [i // 20 for i in hechos]; ex = imagen.width / 20; ey = imagen.height / 15
            trozo = imagen.crop((int(min(xs) * ex), int(min(ys) * ey), int((max(xs) + 1) * ex), int((max(ys) + 1) * ey)))
            esc = min(900 / trozo.width, 560 / trozo.height); trozo = trozo.resize((int(trozo.width * esc), int(trozo.height * esc)), Image.NEAREST)
            b.paste(trozo, ((W - trozo.width) // 2, 500 - trozo.height // 2))
            _centro(d, 250, "Lo recibido, ampliado: es una franja pequeña de la foto", 27, FG)
        else:
            b.paste(imagen.resize((800, 600), Image.NEAREST), (140, 230)); d.rectangle((140, 230, 939, 829), outline=VE, width=2)
        _centro(d, 850, "Mapa de bloques recibidos (verde)", 25, MU)
        for i in range(total):
            r, c = divmod(i, 20)
            d.rectangle((140 + c * 40, 895 + r * 22, 140 + c * 40 + 36, 895 + r * 22 + 18), fill=VE if i in hechos else (55, 52, 68))
        _centro(d, 1240, f"{len(hechos)} de {total} bloques", 28, FG, True)
        out.append(("imagen", b))

    b, d = _base(k("como"), N, "CÓMO LO LEÍ", "Software propio, desde la grabación IQ", LI)
    y = _tarjetas(d, 232, [("1 · Buscar los dos tonos", f"Dos picos separados unos {sep} Hz"), ("2 · Convertir a bits", "Cada tono se sigue como una portadora"),
                           ("3 · Encontrar la sincronía", "BF35 marca el comienzo del paquete"), ("4 · Comprobar la suma", "Un paquete solo se acepta si su CRC cierra"),
                           ("5 · Leer el contenido", "Cada tipo de paquete tiene su propio formato")], LI, 136)
    if rs:
        _txt(d, 75, y + 20, f"• Reed-Solomon rescató {rs} paquete(s) de imagen con bytes errados.", 24, MU, 930)
    if paquetes:
        _txt(d, 75, y + 64, "• La calidad de compresión se supuso: color y brillo pueden variar.", 24, MU, 930)
    if id0:
        _txt(d, 75, y + 108, "• AMSAT-EA indica que el identificador 0 puede ser su imagen interna de", 24, AM, 930)
        _txt(d, 92, y + 146, "respaldo; por eso no afirmo que sea una foto tomada desde el espacio.", 24, AM, 930)
    out.append(("como", b))

    b, d = _base(k("ficha"), N, "TARJETA DEL SATÉLITE", "HADES-SA · datos de SatNOGS y del TLE", AZ)
    y = _foto(b, 232, foto, 360)
    filas = [("Nombres", "HADES-SA · SpinnyONE · SO-127"), ("NORAD", "68446"), ("Origen", "España (AMSAT-EA)"), ("Lanzamiento", "30/03/2026")]
    if orbita:
        filas += [("Órbita", f"{orbita['tipo']} · {orbita['inc']:.2f}°".replace(".", ",")), ("Altura y periodo", f"≈ {orbita['alt_km']:.0f} km · {orbita['periodo_min']:.1f} min".replace(".", ",")),
                  ("Vueltas por día", f"{orbita['vueltas']:.2f}".replace(".", ","))]
    for a, c in filas + [("Bajada", "436,875 MHz · FSK / SSDV"), ("Subida", "145,875 MHz · FSK")]:
        d.rounded_rectangle((60, y, 1020, y + 62), 12, fill=CAJA)
        _txt(d, 90, y + 17, a, 25, MU, 260); _txt(d, 380, y + 14, c, 29, FG, 620, True)
        y += 70
    out.append(("ficha", b))

    b, d = _base(k("fin"), N, "CONCLUSIÓN", "Lo que logré y lo que falta", OR)
    ok = ([("Verificado", f"{n_tm} paquetes de telemetría con CRC correcto")] if n_tm else []) \
        + ([("Verificado", f"{n_pk} paquete{'s' if n_pk != 1 else ''} de imagen con CRC32 · {len(hechos)} de {total} bloques")] if n_pk else [])
    falta = ([("No logrado", "Telemetría de energía y temperaturas")] if not n_tm else []) + ([("No logrado", "La imagen completa")] if len(hechos) < total else [])
    y = _tarjetas(d, 232, ok, VE)
    if o.get("voz"):
        que = "comienzo del Quijote, " if o["voz"].get("mensaje") == "quijote" else ""
        y = _tarjetas(d, y, [("Sin suma de comprobación", f"Voz CODEC2: {que}{o['voz']['n_paquetes']} paquetes")], AM)
    y = _tarjetas(d, y, falta, RO)
    _centro(d, y + 50, "¿Tú también escuchas satélites?", 38, FG, True)
    _centro(d, y + 130, "Gracias, AMSAT-EA, por este satélite.", 30, OR, True)
    out.append(("fin", b))
    return out


def texto(o, n_bloques, fecha, freq, ind, lugar, nombre, id0):
    v = o.get("voz") or {}; quijote = v.get("mensaje") == "quijote"
    L = ["📖🛰️ SO-127 me leyó el Quijote desde el espacio" if quijote else "🛰️ SO-127 (HADES-SA): datos desde el espacio", "",
         f"El {fecha} grabé a este satélite de AMSAT-EA (España).", ""]
    if v:
        L.append(f"🔊 {'El comienzo de Don Quijote de la Mancha' if quijote else 'Un mensaje de voz'}: {v['n_paquetes']} paquetes de voz digital (sin suma de comprobación)")
    if any(t.get("tipo") == 15 for t in o.get("telemetria") or []):
        L.append("📭 Su buzón de mensajes: " + next(t["campos"][0][1] for t in o["telemetria"] if t.get("tipo") == 15))
    if o.get("n_tm"):
        L.append(f"✅ {o['n_tm']} paquetes de telemetría con CRC correcto")
    if o.get("n_paquetes"):
        L += [f"✅ {o['n_paquetes']} paquete{'s' if o['n_paquetes'] != 1 else ''} de imagen con CRC32 correcto",
              f"🧩 {n_bloques} de {o['mcus_total']} bloques: la imagen está incompleta" + (" (AMSAT-EA indica que el identificador 0 puede ser su imagen interna de respaldo)" if id0 else "")]
    L += ["", "Desliza: quién es, qué datos recibí, su ficha y mi conclusión 👉", "",
          f"📻 {T.mhz(freq)} · FSK {o.get('bd', 800)} bps", "", "73 de " + " · ".join(x for x in (ind, lugar) if x), "", C.hashtags(nombre)]
    return "\n".join(L) + "\n"


def _video(salida, wav, laminas, paquetes, o, x, total_bloques, gancho=None):
    """Las diapositivas en orden; en la de la imagen esta se arma paquete a paquete. Suena la recepcion real."""
    armado = []
    for k in range(1, len(paquetes) + 1):
        rgb, n = S.imagen(paquetes[:k])
        b, d = T.lamina(C.cargar_perfil(), "SO-127 · HADES-SA", "ASÍ SE ARMA LA IMAGEN", "Paquete a paquete, con CRC32 correcto", VE)
        b.paste(Image.fromarray(rgb).resize((960, 720), Image.NEAREST), (60, 260)); d.rectangle((60, 260, 1019, 979), outline=VE, width=3)
        _centro(d, 1030, f"Paquete {k} de {len(paquetes)}", 56, OR, True)
        _centro(d, 1110, f"{n} de {total_bloques} bloques", 36, FG, True)
        armado.append(b)
    seg = _segundos(o)
    escenas = [] if gancho is None else [(gancho, 5.0, float(seg[len(seg) // 2]))]     # (imagen o lista, segundos, segundo de audio o None)
    for clave, im in laminas:
        if clave == "imagen":
            escenas.append((armado, 8.5, float(seg[0])))
        if clave == "voz":
            hablada = _voz_48k(o)
            escenas.append((im, len(hablada) / FS + 1.0, hablada))        # suena la voz recuperada
            continue
        escenas.append((im, 6.0 if clave in ("quien", "transmite", "recibido", "telemetria", "historia", "como", "ficha", "fin") else 5.0, float(seg[len(seg) // 2]) if clave == "senal" else None))
    sos = butter(4, [200, 5000], "band", fs=FS, output="sos"); pista = []
    for _, dur, t in escenas:
        n = int(round(dur * FPS)) * FS // FPS; y = np.zeros(n)
        if isinstance(t, np.ndarray):
            y[:min(n, len(t))] = t[:n] * 0.85
        elif t is not None:
            trozo = np.asarray(x[int(t * FS):int(t * FS) + n], np.float64)
            if len(trozo) > FS:
                trozo = sosfiltfilt(sos, trozo); y[:len(trozo)] = trozo
                y *= 0.45 / (np.percentile(np.abs(y), 99.5) + 1e-9)
                r = np.linspace(0, 1, FS // 5); y[:len(r)] *= r; y[-len(r):] *= r[::-1]
        pista.append(np.clip(y, -0.95, 0.95))
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(FS); w.writeframes((np.concatenate(pista) * 32767).astype("<i2").tobytes())
    p = subprocess.Popen([C.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(wav),
                          "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-shortest", "-map_metadata", "-1", "-movflags", "+faststart", str(salida)], stdin=subprocess.PIPE)
    previa = Image.new("RGB", (W, H), BG)
    for im, dur, _ in escenas:
        total = int(round(dur * FPS))
        for i in range(total):
            cuadro = im[min(len(im) - 1, int(i / (total * 0.85) * len(im)))] if isinstance(im, list) else im
            if i < 8:
                cuadro = Image.blend(previa, cuadro, (i + 1) / 8)
            p.stdin.write(cuadro.tobytes())
        previa = im[-1] if isinstance(im, list) else im
    p.stdin.close()
    if p.wait():
        raise ValueError("ffmpeg no pudo crear el video.")


def publicar_so127(cid):
    r = _cargar(cid); o = r.get("so127") or {}
    if not (o.get("n_paquetes") or o.get("n_tm") or o.get("voz")):
        raise ValueError("Esta captura no tiene datos comprobados de SO-127. Vuelve a analizarla cargando la grabación IQ.")
    paquetes = []; imagen = None
    if o.get("n_paquetes"):
        ruta_img = C.DATOS / o["archivos"]["imagen"]
        paquetes = [f.read_bytes()[:224] for f in sorted((ruta_img.parent / "paquetes").glob("ssdv_*.bin"))]
        if not paquetes:
            raise ValueError("No encuentro los paquetes guardados de esta captura: vuelve a analizarla.")
        imagen = Image.open(ruta_img).convert("RGB")
    perfil = C.cargar_perfil(); ind = perfil["indicativo"]
    lugar = T.lugar(perfil)
    local = dt.datetime.fromisoformat(r["inicio_local"]).replace(tzinfo=None); fecha = f"{local:%d/%m/%Y}"
    foto = orb = None
    try:
        s, _, tle = sat.buscar_satelite(int(r["norad"])); foto = ficha.foto(s); orb = ficha.orbita(tle) if tle else None
    except Exception:
        pass
    ruta_audio = C.DATOS / r["audio"]
    ruta_iq = entrada.iq_de(ruta_audio)
    iq = KP.leer_iq(ruta_iq) if ruta_iq else None
    iq = iq[1] if iq and iq[0] == FS else None
    laminas = diapositivas(o, paquetes, imagen, foto, iq, orb, ind, lugar, fecha)
    seg = _segundos(o); x = audio.leer(ruta_audio); s0 = int(max(0.0, seg[len(seg) // 2] - 0.3) * FS)
    vista = imagen if imagen is not None else T.espectrograma(x[s0:s0 + 2 * FS], FS, 0, 6000, 1024)
    gancho = T.pantalla(perfil, r, "SO-127", "Una imagen parcial recibida desde el espacio" if imagen is not None else "Datos recibidos desde el espacio",
                        f"{T.mhz(r['freq_mhz'])} · {T.fecha(r)} · FSK {o.get('bd', 800)} bps",
                        f"{o.get('n_tm', 0) + len(paquetes)} paquetes con CRC correcto" + (f" y {o['voz']['n_paquetes']} de voz" if o.get("voz") else ""),
                        "Lo que suena es la señal real de mi grabación.", vista, "encajar" if imagen is not None else "estirar")

    P = C.PUBLICACIONES / f"{local:%Y-%m-%d}_SO-127_datos_{local:%H%M}"
    for sub in ("01_audio", "03_instagram/carrusel"):
        (P / sub).mkdir(parents=True, exist_ok=True)
    for viejo in (P / "03_instagram" / "carrusel").glob("SO127_*.png"):
        viejo.unlink()
    for i, (_, im) in enumerate(laminas, 1):
        im.save(P / "03_instagram" / "carrusel" / f"SO127_{i:02d}.png")
    _video(P / "03_instagram" / "SO127_video_instagram.mp4", P / "01_audio" / "SO127_video.wav", laminas, paquetes, o, x, o["mcus_total"], gancho)
    (P / "03_instagram" / "texto_publicacion_instagram.txt").write_text(
        texto(o, len(bloques(paquetes)), fecha, r["freq_mhz"], ind, lugar, r["nombre"], bool(paquetes) and all(p[6] == 0 for p in paquetes)), encoding="utf-8")
    _sha(P)
    return str(P.relative_to(C.DATOS)).replace("\\", "/")
