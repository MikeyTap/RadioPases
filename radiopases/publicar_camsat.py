# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Publicacion de Instagram de CAS-2T: carrusel, video y texto.

Orden: presentacion del satelite, datos recibidos, tarjeta del satelite y conclusion. No muestra elevacion, distancia
ni horas del pase. El sonido es el de la recepcion (filtrado y nivelado). Los grupos se muestran tal como llegaron:
no hay suma de comprobacion ni se conoce que mide cada uno."""
import datetime as dt
import wave
import numpy as np
from PIL import ImageDraw
from . import config as C, ficha, sat
from .publicar_datos import OR, FG, MU, _centro
from .publicar_origami import VE, CAJA, _base, _pie, _filas_ficha, _con_foto, _envolvente, _cuadro_cw, _video
from .publish import _cargar, _sha

DUR_CW = 39.0
NOTA = "Sin suma de comprobación; no sé qué mide cada grupo."


def _legibles(consenso):
    """Los grupos como texto publico; un simbolo que no es morse se muestra como '?'."""
    return [c["valor"].replace("*", "?") for c in consenso]


def presentacion(nombre, fecha, ind, lugar, foto):
    b, d = _base(f"{nombre} · {fecha}", "CONOCE A CAS-2T")
    y = _con_foto(b, 200, foto, 420)
    _filas_ficha(d, y, [("Quién", "CAS-2T"), ("Hecho en", "China · CAMSAT y estudiantes"), ("Lanzado", "9 de noviembre de 2016"),
                        ("Tamaño", "CubeSat 2U"), ("Lleva", "Baliza morse y transpondedor FM"), ("Baliza", "435,710 MHz · CW")])
    _centro(d, 1180, "Desliza para ver lo que me contó  →", 30, VE, True)
    _pie(d, ind, lugar, "Datos del satélite: AMSAT-UK y SatNOGS.")
    return b


def datos(nombre, fecha, n, consenso, ind, lugar):
    b, d = _base(f"{nombre} · {fecha}", "LO QUE ENVIÓ EN MORSE", VE)
    _centro(d, 200, f"{n} transmisiones identificadas", 32, FG, True)
    _centro(d, 275, "Empieza con CAS2T y termina con CAMSAT", 28, MU)
    g = _legibles(consenso)
    for i, w in enumerate(g):
        col, fil = i % 3, i // 3
        x, y = 90 + col * 305, 350 + fil * 135
        d.rounded_rectangle((x, y, x + 285, y + 115), 16, fill=CAJA)
        d.text((x + 142, y + 14), f"grupo {i + 1}", font=ficha._fnt(21), fill=MU, anchor="ma")
        d.text((x + 142, y + 52), w, font=ficha._fnt(44, True), fill=VE, anchor="ma")
    _centro(d, 1130, "Cada grupo sale por voto entre las repeticiones.", 27, FG)
    _pie(d, ind, lugar, NOTA)
    return b


def tarjeta_satelite(nombre, ind, lugar, foto, orbita):
    b, d = _base(nombre, "TARJETA DEL SATÉLITE")
    y = _con_foto(b, 195, foto, 280)
    filas = [("Nombre", "CAS-2T"), ("NORAD", "41847"), ("País", "China"), ("Lanzamiento", "09/11/2016")]
    if orbita:
        filas += [("Órbita", f"{orbita['tipo']} · {orbita['inc']:.2f}°".replace(".", ",")), ("Altura y periodo", f"≈ {orbita['alt_km']:.0f} km · {orbita['periodo_min']:.1f} min".replace(".", ",")),
                  ("Vueltas por día", f"{orbita['vueltas']:.2f}".replace(".", ","))]
    _filas_ficha(d, y, filas + [("Baliza CW", "435,710 MHz"), ("Transpondedor FM", "145,925 sube · 435,615 baja")])
    _pie(d, ind, lugar, "Fuente: AMSAT-UK, SatNOGS DB y elementos orbitales (TLE).")
    return b


def conclusion(nombre, n, repetidos, ind, lugar):
    b, d = _base(nombre, "CONCLUSIÓN", VE)
    y = 220
    for titulo, texto, color in (("Logrado", f"Escuché su morse e identifiqué {n} transmisiones", VE),
                                 ("Consistente", f"{repetidos} de 13 grupos se repiten", VE),
                                 ("Por confirmar", "No sé qué mide cada grupo", OR)):
        d.rounded_rectangle((70, y, 1010, y + 130), 16, fill=CAJA)
        _centro(d, y + 18, titulo, 32, color, True, ancho=880); _centro(d, y + 74, texto, 28, FG, ancho=880)
        y += 148
    _centro(d, y + 70, "¿Tú también escuchas satélites?", 40, FG, True)
    _centro(d, y + 145, "Gracias a CAMSAT.", 30, OR, True)
    _pie(d, ind, lugar, NOTA)
    return b


def texto(nombre, fecha, n, repetidos, consenso, ind, lugar):
    return "\n".join([f"🛰️ Morse desde el espacio: {nombre}", "",
                      f"CubeSat chino de CAMSAT, en órbita desde 2016. El {fecha} capté su baliza: identifiqué {n} transmisiones. La trama empieza con CAS2T y termina con CAMSAT.", "",
                      "Desliza: quién es, qué envió, su tarjeta y mi conclusión 👉", "",
                      " ".join(_legibles(consenso)), "", f"{repetidos} de 13 grupos se repiten. ⚠️ {NOTA}", "",
                      "📻 435,710 MHz · CW", f"📍 {lugar}", f"73 de {ind}", "", C.hashtags(nombre)]) + "\n"


def publicar_camsat(cid):
    r = _cargar(cid); o = r.get("camsat") or {}
    if not o.get("n_tramas"):
        raise ValueError("Esta captura no tiene telemetría CW de CAS-2T. Vuelve a analizarla cargando la grabación IQ.")
    perfil = C.cargar_perfil(); ind = perfil["indicativo"]
    lugar = " · ".join(x for x in (perfil.get("ciudad", ""), C.grid_publico(perfil)) if x)
    nombre = o["nombre"]; consenso = o["consenso"]; n = o["n_tramas"]; rep = o["n_grupos_repetidos"]
    local = dt.datetime.fromisoformat(r["inicio_local"]).replace(tzinfo=None); fecha = f"{local:%d/%m/%Y}"
    try:
        s, _, tle = sat.buscar_satelite(int(r["norad"])); foto = ficha.foto(s); orb = ficha.orbita(tle) if tle else None
    except Exception:
        foto = orb = None
    P = C.PUBLICACIONES / f"{local:%Y-%m-%d}_CAS-2T_CW_{local:%H%M}"
    D = P / "03_instagram"; car = D / "carrusel"; au = P / "01_audio"
    for p in (car, au):
        p.mkdir(parents=True, exist_ok=True)

    # ---------------- audio: la transmision mejor leida
    with wave.open(str(C.DATOS / o["archivos"]["audio_cw"]), "rb") as f:
        fs = f.getframerate(); x = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(np.float32) / 32768
    mejor = max(o["transmisiones"], key=lambda t: (t["n_grupos"], len(t["identificadores"]), "CAS2T" in t["identificadores"]))
    t0 = max(0.0, mejor["segundo"] - 1.0)
    clip = x[int(t0 * fs):int((t0 + DUR_CW) * fs)].copy()
    if len(clip) < fs * 5:
        raise ValueError("El audio CW es demasiado corto para un video.")
    dur = len(clip) / fs
    rampa = np.linspace(0, 1, fs // 10); clip[:len(rampa)] *= rampa; clip[-len(rampa):] *= rampa[::-1]
    env = _envolvente(clip, fs)

    intro = presentacion(nombre, fecha, ind, lugar, foto)
    tabla = datos(nombre, fecha, n, consenso, ind, lugar)
    ficha_sat = tarjeta_satelite(nombre, ind, lugar, foto, orb)
    fin = conclusion(nombre, n, rep, ind, lugar)
    fondo, d = _base(f"{nombre} · {fecha}", "ASÍ SUENA SU BALIZA", VE)
    _centro(d, 250, "puntos y rayas, tal como llegaron", 30, MU)
    _pie(d, ind, lugar, "Señal real: solo filtrada y nivelada.")
    cw = lambda t: _cuadro_cw(fondo, env, t, "", 420, 420)
    for i, im in enumerate((intro, cw(min(10.0, dur)), tabla, ficha_sat, fin), 1):
        im.save(car / f"{ind}_CAS-2T_{i:02d}.png")

    # ---------------- video: presentacion, morse y datos, tarjeta y conclusion
    t_intro, t_tm, t_ficha, t_fin = 6.0, 7.0, 6.0, 6.0

    def cuadro(t):
        if t < t_intro:
            return intro
        t -= t_intro
        if t < dur:
            return cw(t)
        t -= dur
        return tabla if t < t_tm else ficha_sat if t < t_tm + t_ficha else fin
    cero = lambda seg: np.zeros(int(seg * fs), np.float32)
    y = np.concatenate([cero(t_intro), clip, cero(t_tm + t_ficha + t_fin)])
    wav = au / f"{ind}_CAS-2T_conjunto.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(fs); w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
    _video(D / f"{ind}_CAS-2T_video.mp4", wav, t_intro + dur + t_tm + t_ficha + t_fin, cuadro)

    (D / "texto_instagram.txt").write_text(texto(nombre, fecha, n, rep, consenso, ind, lugar), encoding="utf-8")
    _sha(P)
    return str(P.relative_to(C.DATOS)).replace("\\", "/")
