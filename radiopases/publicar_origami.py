# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Publicaciones de Instagram de FO-126: la baliza CW, la telemetria y las dos juntas.

No muestra elevacion, distancia ni bytes en hex. El sonido es el de la recepcion (filtrado y nivelado, nada sintetizado)
y la telemetria se presenta como lo que es: sin suma de comprobacion y con un significado de bytes deducido."""
import datetime as dt
import subprocess
import wave
import numpy as np
from PIL import Image, ImageDraw
from . import config as C, ficha, sat
from .publicar_datos import BG, OR, FG, MU, W, H, _centro
from .publish import _cargar, _sha

VE = (74, 222, 128)
CAJA = (30, 27, 38)
FPS = 25
DUR_CW = 45.0
INDICATIVO = "JS1YRU ORIGAMI2"                     # el que transmite el propio satelite
NOTA = "Sin suma de comprobación; significado de los datos deducido, no oficial."


def _num(x, dec=1):
    return f"{x:.{dec}f}".replace(".", ",").replace("-", "−")


def valores(tramas):
    """[(nombre, texto)] con el rango leido de cada magnitud en todas las tramas."""
    out = []
    for nombre, claves, unidad, dec in (("Batería", ("bateria_v",), "V", 2), ("Temperatura de la batería", ("temp_bateria_c",), "°C", 0),
                                        ("Temperatura de los transmisores", ("temp_transceptor_c", "temp_banda_c_c"), "°C", 0),
                                        ("Giro del satélite (por eje)", ("giro_x", "giro_y", "giro_z"), "°/s", 1)):
        v = [t["campos"][k] for t in tramas for k in claves if t["campos"].get(k) is not None]
        if v:
            a, b = min(v), max(v)
            out.append((nombre, f"{_num(a, dec)} {unidad}" if a == b else f"{_num(a, dec)} a {_num(b, dec)} {unidad}"))
    return out


def _base(kicker, titulo, color=OR):
    b = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(b)
    d.rounded_rectangle((25, 25, W - 25, H - 25), 28, outline=OR, width=4)
    _centro(d, 55, kicker, 28, MU, True)
    _centro(d, 105, titulo, 52, color, True)
    return b, d


def _pie(d, ind, lugar, extra):
    _centro(d, 1225, extra, 22, MU)
    _centro(d, 1275, " · ".join(x for x in (ind, lugar) if x), 28, FG, True)


def _filas(d, y, vals, visibles, alto=118):
    for i, (nombre, texto) in enumerate(vals[:visibles]):
        yy = y + i * (alto + 14)
        d.rounded_rectangle((70, yy, 1010, yy + alto), 18, fill=CAJA)
        _centro(d, yy + 14, nombre, 24, MU, ancho=880)
        _centro(d, yy + 52, texto, 46, VE, True, ancho=880)


def tarjeta_telemetria(nombre, vals, n, fecha, ind, lugar, foto=None):
    b, d = _base(f"{nombre} · {fecha}", "TELEMETRÍA DESDE EL ESPACIO", VE)
    y = 200
    if foto is not None:
        f = Image.open(foto).convert("RGB"); f.thumbnail((600, 330)); ficha.acreditar(f)
        b.paste(f, ((W - f.width) // 2, y)); y += f.height + 30
    _centro(d, y, f"{n} mensajes del satélite leídos en morse", 30, FG, True)
    _filas(d, y + 70, vals, len(vals))
    _pie(d, ind, lugar, NOTA)
    return b


def _filas_ficha(d, y, filas):
    for a, c in filas:
        d.rounded_rectangle((70, y, 1010, y + 66), 12, fill=CAJA)
        d.text((95, y + 20), a, font=ficha._fnt(25), fill=MU)
        tam = 30
        while tam > 18 and d.textlength(c, font=ficha._fnt(tam, True)) > 610:
            tam -= 1
        d.text((380, y + 17), c, font=ficha._fnt(tam, True), fill=FG)
        y += 76
    return y


def _con_foto(b, y, foto, alto):
    if foto is None:
        return y
    f = Image.open(foto).convert("RGB"); f.thumbnail((800, alto)); ficha.acreditar(f)
    b.paste(f, ((W - f.width) // 2, y))
    return y + f.height + 25


def presentacion(nombre, fecha, ind, lugar, foto):
    b, d = _base(f"{nombre} · {fecha}", "CONOCE A ORIGAMISAT-2")
    y = _con_foto(b, 200, foto, 420)
    _filas_ficha(d, y, [("Quién", "OrigamiSat-2 · FO-126"), ("Indicativo", "JS1YRU"), ("Hecho en", "Japón · Institute of Science Tokyo"),
                        ("Lanzado", "23 de abril de 2026"), ("Idea", "Estructuras que se despliegan como origami"), ("Se escucha en", "437,505 MHz · morse y datos")])
    _centro(d, 1180, "Desliza para ver lo que me contó  →", 30, VE, True)
    _pie(d, ind, lugar, "Datos del satélite: SatNOGS e información pública.")
    return b


def tarjeta_satelite(nombre, ind, lugar, foto, orbita):
    b, d = _base(nombre, "TARJETA DEL SATÉLITE")
    y = _con_foto(b, 195, foto, 260)
    filas = [("Nombres", "OrigamiSat-2 · FO-126 · JS1YRU"), ("NORAD", "68795"), ("País", "Japón"), ("Lanzamiento", "23/04/2026")]
    if orbita:
        filas += [("Órbita", f"{orbita['tipo']} · {orbita['inc']:.2f}°".replace(".", ",")), ("Altura y periodo", f"≈ {orbita['alt_km']:.0f} km · {orbita['periodo_min']:.1f} min".replace(".", ",")),
                  ("Vueltas por día", f"{orbita['vueltas']:.2f}".replace(".", ","))]
    _filas_ficha(d, y, filas + [("Bajada UHF", "437,505 MHz · CW y AFSK 1200"), ("Banda C", "5840 MHz")])
    _pie(d, ind, lugar, "Fuente: SatNOGS DB y elementos orbitales (TLE).")
    return b


def conclusion(nombre, n, vals, ind, lugar):
    b, d = _base(nombre, "CONCLUSIÓN", VE)
    y = 210
    for titulo, texto, color in (("Logrado", f"Escuché su morse y leí {n} mensajes con su indicativo", VE),
                                 ("Lo que dicen", " · ".join(f"{k.split(' (')[0]}: {v}" for k, v in vals[:2]) or "Datos incompletos", VE),
                                 ("Por confirmar", "El significado de los datos es deducido, no oficial", OR),
                                 ("No logrado", "La telemetría AFSK 1200: no la encontré", (251, 113, 133))):
        d.rounded_rectangle((70, y, 1010, y + 130), 16, fill=CAJA)
        _centro(d, y + 18, titulo, 32, color, True, ancho=880); _centro(d, y + 74, texto, 28, FG, ancho=880)
        y += 148
    _centro(d, y + 50, "¿Tú también escuchas satélites?", 40, FG, True)
    _centro(d, y + 125, "Gracias al equipo de OrigamiSat-2.", 30, OR, True)
    _pie(d, ind, lugar, NOTA)
    return b


def _envolvente(x, fs):
    paso = fs // 200                                            # 200 puntos por segundo
    n = len(x) // paso
    e = np.abs(x[:n * paso]).reshape(n, paso).max(axis=1)
    return e / (np.percentile(e, 99) + 1e-9)


def _cuadro_cw(fondo, env, t, texto, y0, alto):
    """Fondo mas la traza de los ultimos 6 s (puntos y rayas) y el texto ya transmitido."""
    b = fondo.copy(); d = ImageDraw.Draw(b)
    x0, x1 = 70, 1010
    d.rounded_rectangle((x0, y0, x1, y0 + alto), 18, fill=CAJA)
    a = int((t - 6) * 200); base = y0 + alto - 20
    for px in range(x0 + 10, x1 - 10):
        i = a + int((px - x0 - 10) / (x1 - x0 - 20) * 1200)
        if 0 <= i < len(env):
            h = min(1.0, float(env[i:i + 2].max())) * (alto - 40)
            d.line((px, base, px, base - h), fill=VE if env[i] > 0.4 else MU)
    if texto:
        _centro(d, y0 + alto + 20, texto, 40, FG, True)
    return b


def _texto_visto(palabras, t0, t):
    """El indicativo a medida que suena; despues solo un aviso de que sigue la telemetria (los bytes no se muestran)."""
    dichas = [w for tw, w in palabras if t0 <= tw <= t0 + t]
    cabeza = [w for w in dichas if w in INDICATIVO.split()]
    resto = len(dichas) - len(cabeza)
    if resto > 0:
        return f"{' '.join(cabeza)} · dato {resto} de 28".strip(" ·") if resto <= 28 else " ".join(cabeza)
    return " ".join(cabeza)


def _video(salida, wav, dur, cuadro):
    p = subprocess.Popen([C.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", str(wav),
                          "-t", f"{dur:.2f}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(salida)],
                         stdin=subprocess.PIPE)
    for i in range(int(dur * FPS)):
        p.stdin.write(cuadro(i / FPS).tobytes())
    p.stdin.close()
    if p.wait():
        raise ValueError("ffmpeg no pudo crear el video.")


def textos(nombre, freq, vals, n, fecha, ind, lugar):
    """{'cw': ..., 'telemetria': ..., 'conjunto': ...} con 5 hashtags cada uno."""
    pie = ["", f"📻 {freq:.3f} MHz · CW".replace(".", ",", 1), f"📍 {lugar}", f"73 de {ind}", "", C.hashtags(nombre)]
    datos = [f"• {k}: {v}" for k, v in vals]
    cw = [f"🛰️ Morse desde el espacio: así suena {nombre}", "",
          f"El {fecha} capté su baliza CW. El satélite se presenta como {INDICATIVO} y luego envía sus datos letra por letra.", "",
          "🔊 Sube el volumen: es la señal real de mi receptor, solo filtrada y nivelada."]
    tm = [f"📊 Lo que me contó {nombre}", "", f"De {n} mensajes en morse leídos el {fecha}:", ""] + datos + ["", f"⚠️ {NOTA}"]
    junto = [f"🛰️ Conoce a OrigamiSat-2 ({nombre})", "", f"Satélite japonés del Institute of Science Tokyo. El {fecha} capté su baliza en morse ({INDICATIVO}).", "",
             "Desliza: quién es, qué datos envió, su tarjeta y mi conclusión 👉", ""] + datos + ["", f"⚠️ {NOTA}"]
    return {k: "\n".join(v + pie) + "\n" for k, v in (("cw", cw), ("telemetria", tm), ("conjunto", junto))}


def publicar_origami(cid):
    r = _cargar(cid); o = r.get("origami") or {}
    if not o.get("n_tramas"):
        raise ValueError("Esta captura no tiene tramas CW de FO-126. Vuelve a analizarla cargando la grabación IQ.")
    perfil = C.cargar_perfil(); ind = perfil["indicativo"]
    lugar = " · ".join(x for x in (perfil.get("ciudad", ""), C.grid_publico(perfil)) if x)
    nombre = r["nombre"]; tramas = o["tramas"]; vals = valores(tramas)
    local = dt.datetime.fromisoformat(r["inicio_local"]).replace(tzinfo=None); fecha = f"{local:%d/%m/%Y}"
    try:
        s, _, _ = sat.buscar_satelite(int(r["norad"])); foto = ficha.foto(s)
    except Exception:
        foto = None
    seguro = "".join(ch if ch.isalnum() or ch in "-._" else "-" for ch in nombre)
    P = C.PUBLICACIONES / f"{local:%Y-%m-%d}_{seguro}_CW_telemetria_{local:%H%M}"
    D = {k: P / "03_instagram" / v for k, v in (("cw", "1_cw"), ("telemetria", "2_telemetria"), ("conjunto", "3_conjunto"))}
    for p in list(D.values()) + [P / "01_audio"]:
        p.mkdir(parents=True, exist_ok=True)

    # ---------------- audio: el tramo que empieza en la trama mejor leida (preferida: con encabezado)
    with wave.open(str(C.DATOS / o["archivos"]["audio_cw"]), "rb") as f:
        fs = f.getframerate(); x = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(np.float32) / 32768
    mejor = max(tramas, key=lambda t: (any(w == "JS1YRU" for _, w in t.get("palabras", [])), t["encabezado"], t["bytes_leidos"]))
    t0 = max(0.0, mejor.get("t_inicio", mejor["segundo"]) - 1.0)
    clip = x[int(t0 * fs):int((t0 + DUR_CW) * fs)].copy()
    if len(clip) < fs * 5:
        raise ValueError("El audio CW es demasiado corto para un video.")
    dur = len(clip) / fs
    rampa = np.linspace(0, 1, fs // 10); clip[:len(rampa)] *= rampa; clip[-len(rampa):] *= rampa[::-1]
    env = _envolvente(clip, fs)
    base = f"{ind}_{seguro}"
    wav_cw = P / "01_audio" / f"{base}_cw.wav"

    def guardar(ruta, y):
        with wave.open(str(ruta), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(fs); w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
    guardar(wav_cw, clip)
    palabras = mejor.get("palabras", [])

    # ---------------- 1: solo CW
    fondo, d = _base(f"{nombre} · {fecha}", "MORSE DESDE EL ESPACIO")
    _centro(d, 200, f"{r['freq_mhz']:.3f} MHz · baliza CW".replace(".", ",", 1), 32, FG, True)
    _centro(d, 300, "puntos y rayas, tal como llegaron", 28, MU)
    _pie(d, ind, lugar, "Señal real: solo filtrada y nivelada.")
    cuadro_cw = lambda t: _cuadro_cw(fondo, env, t, _texto_visto(palabras, t0, t), 420, 420)
    cuadro_cw(min(8.0, dur)).save(D["cw"] / f"{base}_cw_tarjeta.png")
    _video(D["cw"] / f"{base}_cw_video.mp4", wav_cw, dur, cuadro_cw)

    # ---------------- 2: solo telemetria
    tarj = tarjeta_telemetria(nombre, vals, len(tramas), fecha, ind, lugar, foto)
    tarj.save(D["telemetria"] / f"{base}_telemetria_tarjeta.png")

    # ---------------- 3: conjunto, en orden: presentacion, datos, tarjeta del satelite y conclusion
    try:
        _, _, tle = sat.buscar_satelite(int(r["norad"])); orb = ficha.orbita(tle) if tle else None
    except Exception:
        orb = None
    intro = presentacion(nombre, fecha, ind, lugar, foto)
    sat_card = tarjeta_satelite(nombre, ind, lugar, foto, orb)
    fin = conclusion(nombre, len(tramas), vals, ind, lugar)
    fondo3, d = _base(f"{nombre} · {fecha}", "ESCÚCHALO Y MIRA QUÉ DICE")
    _pie(d, ind, lugar, NOTA)
    t_intro, t_tm, t_ficha, t_fin = 6.0, 5.0, 6.0, 6.0

    def datos_cw(t):
        im = _cuadro_cw(fondo3, env, t, _texto_visto(palabras, t0, t), 200, 300)
        vis = min(len(vals), int(max(0.0, t - 6.0) / max(1.0, (dur - 12.0) / max(1, len(vals)))) + (1 if t >= 6.0 else 0))
        _filas(ImageDraw.Draw(im), 600, vals, vis)
        return im

    def cuadro_junto(t):
        if t < t_intro:
            return intro
        t -= t_intro
        if t < dur:
            return datos_cw(t)
        t -= dur
        return tarj if t < t_tm else sat_card if t < t_tm + t_ficha else fin
    car = D["conjunto"] / "carrusel"; car.mkdir(exist_ok=True)
    for i, im in enumerate((intro, datos_cw(dur - 1.0), tarj, sat_card, fin), 1):
        im.save(car / f"{base}_{i:02d}.png")
    wav_junto = P / "01_audio" / f"{base}_conjunto.wav"
    cero = lambda seg: np.zeros(int(seg * fs), np.float32)
    guardar(wav_junto, np.concatenate([cero(t_intro), clip, cero(t_tm + t_ficha + t_fin)]))
    _video(D["conjunto"] / f"{base}_conjunto_video.mp4", wav_junto, t_intro + dur + t_tm + t_ficha + t_fin, cuadro_junto)

    for k, texto in textos(nombre, r["freq_mhz"], vals, len(tramas), fecha, ind, lugar).items():
        (D[k] / "texto_instagram.txt").write_text(texto, encoding="utf-8")
    _sha(P)
    return str(P.relative_to(C.DATOS)).replace("\\", "/")
