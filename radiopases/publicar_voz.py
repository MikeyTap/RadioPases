# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Paquete de Instagram cuando una captura trae voz digital (CODEC2) de un satelite: video, portada, carrusel y texto.

Sirve para cualquier satelite cuya voz quede en resultado.json (hoy UNNE-1B, HADES-L y SO-127). Si la voz es una
grabacion conocida (el comienzo del Quijote que emiten los satelites de AMSAT EA) se usa un diseño especial; si no,
el generico, que pide escuchar antes de publicar: un mensaje puede llevar indicativos o nombres de otras personas."""
import datetime as dt, math, random, wave
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy.signal import butter, sosfiltfilt, resample_poly
from . import config as C, plantilla as T
from .publish import _cargar, _sha
from .audio import leer_iq

MIN_PAQUETES = 8                        # menos de unos 3 s de habla no dan para una publicacion
FS = 48000
BLANCO, GRIS, ORO, VERDE = T.TXT, T.GRIS, T.ORO, T.CURSOR

# 11 paquetes de la grabacion conocida (35 bytes cada uno, tal como llegan), recibidos sin errores
REF_QUIJOTE = tuple(bytes.fromhex(h) for h in (
    "758088c90aecfbcefcc3abd91e3530d85e1a274abc76159d6e6e07deaa5a19b55ca40d",
    "884e55386abce0d801439c31422eeb001eee3136bba99e5d722823ce9edb19c6174c0b",
    "c5c055544490e6d50143cc348229eb3a9e84ecd2bb4fae9d750e3bcfb9a96dcec2afd8",
    "e5f5e47030e9e67b75be214a417cc4cde3c92e91ee7e6b8754d3d8118a6fac02939b58",
    "f407a8335d77ad1cedff6162416059804fc9f8d1ec7221a03780f89fce81b5395fdd87",
    "aeefa1d1fbd6e88111df7a13482e662c23ed362160d716236304512e9ad0705b32d7d4",
    "46f5edc5d9a760b91bf6afcd71a2cb39f69faeb89d9d287d716844ec13997c7d3699ef",
    "1e24f93f09133fe8b07a38b450bfa301a66aa0b5b7d719752c4851c5b2c3acc026cb47",
    "e16a71b57ccfafd5e0f6d874b9baf07df68c1bf47d8c032c1390811fd3d360fd8c7b99",
    "5d51f86f36ba33be3bba90c241611fa83782e422ef7e0ba43305891b6a2974ab6c2201",
    "aa3968741ebb32bbc8f77504e46778154e320789a972636811f0359a1475b4ebae96c7",
))


def reconocer(grupos):
    """"quijote" si al menos 3 paquetes coinciden con la grabacion conocida (se toleran errores de recepcion), o None.

    Dos paquetes sin relacion difieren en unos 140 de 280 bits; aqui se piden 56 o menos."""
    n = 0
    for g in grupos or []:
        for c in g:
            if c is not None and len(c) == 35:
                v = int.from_bytes(c, "big")
                n += any(bin(v ^ int.from_bytes(q, "big")).count("1") <= 56 for q in REF_QUIJOTE)
    return "quijote" if n >= 3 else None


def fuente(r):
    """Los datos de voz de una captura, o None."""
    for k in ("hades", "so127"):
        d = r.get(k) or {}
        if d.get("voz") and (d.get("archivos") or {}).get("voz"):
            return d
    return None


def hay_voz(r):
    d = fuente(r)
    return bool(d and d["voz"].get("n_paquetes", 0) >= MIN_PAQUETES and (C.DATOS / d["archivos"]["voz"]).is_file())


# datos comprobados de cada satelite: (nombre, detalle) de la lamina de presentacion
SATS = {
    101101: (("Quién", "Satélite de AMSAT-EA, radioaficionados de España"), ("Tamaño", "PocketQube 1,5P: unos 5 × 5 × 7,5 cm"),
             ("Lanzamiento", "Octubre de 2026, misión Transporter-18 de SpaceX"), ("A bordo", "Repetidor, telemetría, voz digital y un juego de estudiantes de Nebrija")),
}


def escena_quijote(w, h):
    """Ilustracion propia: molinos de La Mancha y un satelite que habla."""
    s = 3; W, H = w*s, h*s; im = Image.new('RGB', (W, H)); d = ImageDraw.Draw(im)
    for y in range(H):
        t = y/H; d.line((0, y, W, y), fill=(int(14+60*t**2.2), int(12+28*t**2), int(38+14*t)))
    rnd = random.Random(7)
    for _ in range(150):
        x, y = rnd.randrange(W), rnd.randrange(int(H*.62)); q = rnd.choice((1, 1, 2, 3)); g = rnd.randrange(120, 235); d.ellipse((x, y, x+q*2, y+q*2), fill=(g, g, g))
    # satelite (cubo pequeño con antenas) y ondas
    sx, sy = int(W*.80), int(H*.22); u = H//22
    d.rectangle((sx-u, sy-u, sx+u, sy+u), fill=(205, 205, 215)); d.rectangle((sx-u//2, sy-u//2, sx+u//2, sy+u//2), fill=(56, 90, 150))
    for dx, dy in ((-3.4, -1.5), (3.4, -1.5), (-3.2, 2.2), (3.2, 2.2)):
        d.line((sx, sy, sx+dx*u, sy+dy*u), fill=(225, 225, 230), width=s*2)
    for i in range(3, 9):
        rr = u*i*1.35; d.arc((sx-rr, sy-rr, sx+rr, sy+rr), 130, 185, fill=(int(255-18*i), int(214-15*i), 120), width=s*3)
    # colinas
    def colina(base, amp, fase, color):
        pts = [(x, H*base + amp*H*math.sin(x/W*5.3+fase)) for x in range(0, W+20, 20)]; d.polygon(pts + [(W, H), (0, H)], fill=color)
        return lambda x: H*base + amp*H*math.sin(x/W*5.3+fase)
    lejos = colina(.80, .035, 1.0, (34, 24, 44))
    def molino(cx, alto, giro, suelo):
        col = (8, 7, 12); b = suelo(cx)+alto*.04; a = alto*.30; top = b-alto
        d.polygon([(cx-a*.6, b), (cx+a*.6, b), (cx+a*.42, top), (cx-a*.42, top)], fill=col)
        d.polygon([(cx-a*.5, top), (cx+a*.5, top), (cx, top-alto*.28)], fill=col)
        hx, hy = cx, top + alto*.04
        d.rectangle((cx-a*.09, b-alto*.22, cx+a*.09, b), fill=(255, 190, 90)); d.rectangle((cx-a*.07, top+alto*.35, cx+a*.07, top+alto*.43), fill=(255, 190, 90))
        for k in range(4):
            an = giro + k*math.pi/2; ux, uy = math.cos(an), math.sin(an); vx, vy = -uy, ux; L = alto*.72
            d.line((hx, hy, hx+ux*L, hy+uy*L), fill=col, width=int(s*5))
            esq = [(hx+ux*L*p+vx*L*q, hy+uy*L*p+vy*L*q) for p, q in ((.25, 0), (1, 0), (1, .2), (.25, .2))]
            d.line(esq + [esq[0]], fill=col, width=s*3)
            for p in (.4, .55, .7, .85):
                d.line((hx+ux*L*p, hy+uy*L*p, hx+ux*L*p+vx*L*.2, hy+uy*L*p+vy*L*.2), fill=col, width=s*2)
        d.ellipse((hx-s*9, hy-s*9, hx+s*9, hy+s*9), fill=col)
    molino(W*.17, H*.40, .5, lejos); molino(W*.40, H*.27, .95, lejos)
    colina(.90, .03, 3.6, (12, 10, 18))
    return im.resize((w, h), Image.LANCZOS)


def _leer_voz(ruta):
    """La voz a 48 kHz, filtrada y nivelada (no se añade ni se quita ningun sonido)."""
    with wave.open(str(ruta), "rb") as w:
        fs = w.getframerate(); y = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32768
    y = sosfiltfilt(butter(4, [120, min(3500, fs * 0.45)], "band", fs=fs, output="sos"), y)
    y = resample_poly(y, FS // fs, 1)
    return y * 0.9 / (np.abs(y).max() + 1e-12)


def _tonos(carpeta_audio, inicio, sep):
    """5 s de la señal tal como llega (dos tonos), sacados de la IQ de la captura. None si no hay IQ."""
    iq = next((p for p in sorted(Path(carpeta_audio).glob("*.wav")) if p.stem.lower().endswith("iq")), None)
    d = leer_iq(iq) if iq else None
    if not d or d[0] != FS:
        return None
    z = d[1]; a = int(max(0.0, min(inicio, len(z) / FS - 6)) * FS); seg = np.asarray(z[a:a + 5 * FS], np.complex128)
    if len(seg) < 3 * FS:
        return None
    P = np.abs(np.fft.fftshift(np.fft.fft(seg, 1 << 18))) ** 2; f = np.fft.fftshift(np.fft.fftfreq(1 << 18, 1 / FS)); m = np.abs(f) < 12000
    k = int(round(sep / (f[1] - f[0]))); su = P[m][:-k] + P[m][k:]; centro = f[m][int(np.argmax(su))] + sep / 2
    y = np.real(seg * np.exp(2j * np.pi * (1600 - centro) * np.arange(len(seg)) / FS))
    y = sosfiltfilt(butter(5, [500, 2900], "band", fs=FS, output="sos"), y)
    y = np.clip(y * 0.35 / (np.percentile(np.abs(y), 99.5) + 1e-12), -0.5, 0.5)
    y[:960] *= np.linspace(0, 1, 960); y[-960:] *= np.linspace(1, 0, 960)
    return y


@T.con_pase
def paquete(r, log=print):
    """Crea el paquete y devuelve su carpeta relativa a datos/."""
    d = fuente(r)
    if not d:
        raise ValueError("Esta captura no tiene voz digital para publicar.")
    perfil = C.cargar_perfil(); nombre = r["nombre"]; v = d["voz"]; mhz = r["freq_mhz"]; fecha = T.fecha(r)
    quijote = v.get("mensaje") == "quijote"
    local = dt.datetime.fromisoformat(r["inicio_local"])
    seguro = "".join(c for c in nombre.split("(")[0].strip() if c.isalnum() or c in "-_") or "satelite"
    P = C.PUBLICACIONES / f"{local:%Y-%m-%d}_{seguro}_voz_{local:%H%M}"
    ig = P / "03_instagram"; car = ig / "carrusel"; au = P / "01_audio"
    for x in (car, au):
        x.mkdir(parents=True, exist_ok=True)
    voz = _leer_voz(C.DATOS / d["archivos"]["voz"]); seg_voz = len(voz) / FS
    bauds = 200 if "200 Bd" in d.get("modo", "") else 800
    tonos = _tonos(C.DATOS / "capturas" / r["id"] / "audio", (v.get("inicios") or [0])[0] + 0.7 * seg_voz * (4 if bauds == 200 else 1), float(d.get("sep_hz") or (1640.0 if bauds == 200 else 1600.0)))

    def guardar(ruta, y):
        with wave.open(str(ruta), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(FS); w.writeframes((np.clip(y, -0.98, 0.98) * 32767).astype(np.int16).tobytes())
    guardar(au / f"{seguro}_voz.wav", voz)
    mezcla = voz if tonos is None else np.r_[voz, np.zeros(FS // 2), tonos]
    guardar(au / f"{seguro}_video_audio.wav", mezcla)

    que = "Un satélite me leyó el Quijote desde el espacio" if quijote else "Una voz recibida desde el espacio"
    gancho = "Sube el volumen: es el comienzo de «Don Quijote de la Mancha»" if quijote else "Sube el volumen: esto es lo que dijo el satélite"
    nota = "Voz robótica: viaja comprimida a solo 700 bit/s. Solo filtro y volumen."
    esp_voz = T.espectrograma(voz, FS, 0, 3500, 1024)
    CAJA_SIG = (60, 716, 1020, 1000) if quijote else T.CAJA_VISUAL
    dibujo = escena_quijote(960, 360) if quijote else None

    def pantalla(tecnica, explica, pie, senal):
        if quijote:
            lienzo = Image.new("RGB", (960, 660), T.BG); lienzo.paste(dibujo, (0, 0)); lienzo.paste(senal.resize((960, 284)), (0, 376))
        else:
            lienzo = senal
        return T.pantalla(perfil, r, nombre, que, tecnica, explica, pie, lienzo)
    p1 = pantalla(f"{T.mhz(mhz)} · {fecha} · voz digital CODEC2", gancho, nota, esp_voz)
    p2 = None
    if tonos is not None:
        esp_ton = T.espectrograma(tonos, FS, 300, 3100, 2048, 60)
        p2 = pantalla(f"{T.mhz(mhz)} · {fecha} · FSK {bauds} baudios", "Así llegó la señal: dos tonos que llevan la voz en datos", "Este es el sonido real de mi grabación.", esp_ton)

    def cuadro(t):
        if p2 is None or t < seg_voz + 0.5:
            return T.cursor(p1, min(t / seg_voz, 1), CAJA_SIG)
        return T.cursor(p2, min((t - seg_voz - 0.5) / (len(tonos) / FS), 1), CAJA_SIG)
    video = ig / f"{seguro}_voz_video.mp4"
    T.video(video, cuadro, len(mezcla) / FS, au / f"{seguro}_video_audio.wav")
    T.cursor(p1, 0.42, CAJA_SIG).save(ig / f"{seguro}_voz_portada.png")

    # ---------------- carrusel
    datos = SATS.get(int(r["norad"]))
    total = 5 if datos else 4

    def lam(titulo, sub, k):
        return T.lamina(perfil, nombre, titulo, sub, ORO, k, total)

    def linea(dr, y, txt, tam=34, color=BLANCO, negrita=False):
        T.texto_ajustado(dr, (540, y), txt, tam, color, 960, negrita, "mm")

    def tarjeta(dr, y, a, b_, alto=118):
        dr.rounded_rectangle((60, y, 1020, y + alto), 16, fill=T.CAJA)
        T.texto_ajustado(dr, (90, y + 18), a, 34, ORO, 900, True); T.texto_ajustado(dr, (90, y + 68), b_, 28, BLANCO, 900)

    def recuadro(b, dr, im, x, y, w, h):
        b.paste(im.resize((w, h)), (x, y)); dr.rectangle((x, y, x + w - 1, y + h - 1), outline=ORO, width=2)
    b, dr = lam("EL QUIJOTE DESDE EL ESPACIO" if quijote else "UNA VOZ DESDE EL ESPACIO", "Lo que recibí el " + fecha, 1)
    if quijote:
        recuadro(b, dr, escena_quijote(960, 640), 60, 250, 960, 640)
        linea(dr, 970, "Un satélite transmitiendo", 38, BLANCO, True); linea(dr, 1030, "el libro más famoso en español", 34)
    else:
        recuadro(b, dr, esp_voz, 60, 250, 960, 640)
        linea(dr, 970, f"{nombre} habló, y mi receptor lo escuchó", 38, BLANCO, True); linea(dr, 1030, f"unos {round(seg_voz)} segundos de voz digital", 34)
    linea(dr, 1140, "Desliza para saber cómo llegó  →", 32, VERDE, True); b.save(car / "1_presentacion.png")

    b, dr = lam("CÓMO VIAJA UNA VOZ EN DATOS", "Cuatro pasos", 2)
    for i, (a, c) in enumerate((("1 · La voz se comprime", "CODEC2 a 700 bit/s: cada 40 ms de habla caben en 28 bits"), ("2 · Se parte en paquetes", "Cada paquete lleva 0,4 s de voz"),
                                ("3 · Sale en dos tonos", f"FSK a {bauds} baudios"), ("4 · Mi receptor la reconstruye", "Se leen los bits, se ordenan y vuelve la voz"))):
        tarjeta(dr, 260 + i * 140, a, c)
    if p2 is not None:
        recuadro(b, dr, esp_ton, 60, 850, 960, 270); linea(dr, 1160, "Los dos tonos en mi grabación", 26, GRIS)
    b.save(car / "2_como_viaja.png")

    b, dr = lam("LA VOZ RECUPERADA", f"{v['n_paquetes']} paquetes de voz leídos, unos {round(seg_voz)} segundos", 3)
    recuadro(b, dr, esp_voz, 60, 260, 960, 560)
    linea(dr, 870, "Cada mancha es una sílaba; los huecos, las pausas", 28, GRIS)
    if quijote:
        linea(dr, 980, "«Primera parte del ingenioso hidalgo", 46, ORO, True); linea(dr, 1045, "don Quijote de la Mancha. Capítulo primero…»", 46, ORO, True)
        linea(dr, 1115, "Así empieza la voz; el texto es de Cervantes (1605)", 28, GRIS)
    linea(dr, 1180, "La voz no tiene suma de comprobación: algunos sonidos pueden salir deformados", 24, GRIS); b.save(car / "3_la_voz.png")

    if datos:
        b, dr = lam("CONOCE A " + nombre.split("(")[0].strip(), "El satélite que escuché", 4)
        for i, (a, c) in enumerate(datos + (("Se escucha en", T.mhz(mhz) + " · UHF"),)):
            tarjeta(dr, 260 + i * 140, a, c)
        b.save(car / "4_el_satelite.png")

    b, dr = lam("SE PUEDE HACER EN CASA", "Mi estación", total)
    filas = [(a, c) for a, c in (("Receptor", T.radio(r)), ("Antena", T.antena(r)), ("Programa", "RadioPases, software libre en Python")) if c]
    for i, (a, c) in enumerate(filas):
        tarjeta(dr, 300 + i * 140, a, c)
    if quijote:
        recuadro(b, dr, escena_quijote(960, 330), 60, 760, 960, 330)
    linea(dr, 1150, "¿Qué te gustaría escuchar desde el espacio?", 36, VERDE, True); b.save(car / f"{total}_en_casa.png")

    # ---------------- texto
    con = T.equipo(r)
    if quijote:
        gancho_t = "📖🛰️ Un satélite me leyó el Quijote desde el espacio"
        cuerpo = [f"Escuché a {nombre} y entre sus datos venía una voz: el comienzo de «Don Quijote de la Mancha». 🐎"]
    else:
        gancho_t = f"🛰️🔊 Una voz desde el espacio: {nombre}"
        cuerpo = [f"Escuché a {nombre} y entre sus datos venía un mensaje de voz digital."]
    cuerpo += [f"Lo recibí el {local:%d/%m/%Y}" + (f" con {con}" if con else "") + ". La voz viaja comprimida en datos (CODEC2 a 700 bit/s), por eso suena robótica.",
               "🔊 Sube el volumen. ¿La entiendes?"]
    aviso = ("\n\nANTES DE PUBLICAR: escucha la voz y confirma que es la grabacion del Quijote.\n" if quijote else
             "\n\nANTES DE PUBLICAR: escucha la voz. Puede llevar indicativos o nombres de otras personas: no la publiques sin revisarla.\n")
    (ig / "texto_publicacion_instagram.txt").write_text(T.texto(perfil, gancho_t, cuerpo, mhz, nombre) + aviso, encoding="utf-8")
    (au / f"{seguro}_video_audio.wav").unlink()
    _sha(P)
    log(f"Paquete de Instagram de la voz: {P.name}")
    return str(P.relative_to(C.DATOS)).replace("\\", "/")


@T.con_pase
def publicar_voz(cid):
    return paquete(_cargar(cid))
