# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Publicacion de Instagram para pases que solo traen DATOS (telemetria o paquetes): tarjeta, video y texto.

Privacidad: locator de 4 caracteres; sin elevacion, distancia ni coordenadas. De la senal solo se muestran trozos de
poco mas de un segundo (un espectrograma del pase entero dibuja el Doppler, que depende de donde esta la estacion).
Honestidad: lo que no tiene CRC o correccion de errores verificada sale rotulado como 'por confirmar'.
No se publican datos en hex, posiciones GPS, mensajes ni indicativos de terceros."""
import datetime as dt
import subprocess
import wave
import numpy as np
from PIL import Image, ImageDraw
from matplotlib import cm
from scipy.signal import butter, sosfiltfilt, spectrogram
from . import audio, config as C, ficha, geoscan, kostka_tm, plantilla as T, publicar_geoscan, sat, telemetria_completa as TC, hades_tm
from .publish import _cargar, _sha
from .audio import leer_iq

FS = 48000
W, H = 1080, 1350
BG = (14, 12, 18); OR = (255, 214, 120); FG = (240, 240, 244); MU = (150, 150, 165); AZ = (56, 189, 248)
VE = (110, 230, 140); AM = (255, 176, 64); CAJA = (26, 24, 34)
ANTES, DESPUES = 0.45, 0.75                         # segundos alrededor del inicio de cada rafaga
MAX_RAFAGAS = 8


def _num(x, dec=1):
    return f"{x:.{dec}f}".replace(".", ",")


def _rango(valores, unidad, dec=0):
    a, b = valores[0], valores[-1]
    return f"{_num(a, dec)} {unidad}" if _num(a, dec) == _num(b, dec) else f"{_num(a, dec)} → {_num(b, dec)} {unidad}"


def _seg(r, utc):
    ini = dt.datetime.fromisoformat(r["inicio_utc"]).replace(tzinfo=None)
    return (dt.datetime.fromisoformat(utc).replace(tzinfo=None) - ini).total_seconds()


def tiene_datos(r):
    return resumen(r) is not None


def resumen(r):
    """Lo publicable de la captura, o None. {titular, estado, verificado, modo, tiempos[s], valores[(nombre, valor)], notas[]}."""
    us = r.get("usp") or {}
    if us.get("n_tramas"):
        m = [t["telemetria"] for t in us["tramas"]]; v = []
        con = lambda k: [x[k] for x in m if k in x]
        if con("uab_mv"): v.append(("Batería", _rango([x / 1000 for x in con("uab_mv")], "V", 1)))
        if con("t_amp"): v.append(("Amplificador", _rango(con("t_amp"), "°C")))
        if con("pf"): v.append(("Potencia directa", _rango(con("pf"), "dBm")))
        if con("uptime_uhf"):
            s = con("uptime_uhf")[-1]; v.append(("Radio encendida", f"{s // 3600} h {s % 3600 // 60} min"))
        return {"titular": f"{us['n_tramas']} tramas de telemetría recibidas", "estado": "Con corrección de errores Viterbi y Reed-Solomon", "verificado": True,
                "modo": "GMSK 9600 USP", "tiempos": [t["segundo"] for t in us["tramas"]], "valores": v, "notas": []}
    ma = r.get("marina") or {}
    if ma.get("n_tramas"):
        return _marina(r, ma)
    ar = r.get("arica2") or {}
    if ar.get("n_tramas"):
        ind = ar.get("indicativo"); bl = ar.get("bloques") or []
        ini = (ind or bl[0])                                # trozos seguidos: se oye el Morse sin cortes
        n = min(MAX_RAFAGAS, int((ini["fin"] - ini["segundo"] - 1) / (ANTES + DESPUES)))
        partes = (["su indicativo"] if ind else []) + ([f"{len(bl)} {'bloque' if len(bl) == 1 else 'bloques'} de telemetría"] if bl else [])
        return {"titular": "Su baliza en Morse: " + " y ".join(partes), "estado": "Morse sin suma de comprobación", "verificado": False, "modo": "CW (Morse)",
                "tiempos": [round(ini["segundo"] + 0.5 + ANTES + k * (ANTES + DESPUES), 2) for k in range(max(n, 1))],
                "valores": [("Indicativo", ind["texto"])] if ind else [], "notas": []}
    fc = r.get("funcube") or {}
    if fc.get("n_tramas"):
        return {"titular": f"{fc['n_tramas']} tramas de telemetría recibidas", "estado": "Aceptadas por la corrección Reed-Solomon", "verificado": True,
                "modo": "BPSK 1200 FUNcube", "tiempos": [], "valores": [], "notas": []}
    for clave in ("tmicrosat", "geoscan", "nightjar", "cubebel", "iqfsk", "ootb", "uvsq", "grsat"):
        d = r.get(clave) or {}
        if d.get("n_tramas"):
            modo = d.get("modo") or (d.get("tramas") or [{}])[0].get("modo") or "GFSK 9600"
            tm = d.get("telemetria"); tm = tm if isinstance(tm, dict) else {}   # en Geoscan es una lista de campos por trama
            v = [("Registros de telemetría", f"{tm['n_completos']} completos de {len(tm['registros'])}, {len(tm['ids'])} tipos")] if tm.get("registros") else []
            if clave == "geoscan" and isinstance(d.get("telemetria"), list):   # lo mas visible de las balizas, para la tarjeta
                rt = dict(geoscan.resumen_telemetria(d["telemetria"]))
                v = [(k, rt[k].strip()) for k in ("Batería", "Celdas de batería", "Paneles solares", "Consumo") if k in rt]
            if clave == "nightjar":
                rt = dict(d.get("resumen") or [])
                v = [(k, rt[k]) for k in ("Mensaje", "Indicativo") if k in rt]
            if clave == "cubebel":
                rt = dict(d.get("resumen") or [])
                v = [(c, rt[k]) for c, k in (("Tensión", "Transceptor · tensión de entrada"), ("Temperatura", "Transceptor · temperatura"),
                                             ("Bajada", "Bajada"), ("Placa encendida", "Placa · tiempo encendido")) if k in rt]
            sueltas = []                                    # una sola vez cada rafaga aunque traiga varios paquetes
            for s in sorted(t["segundo"] if isinstance(t.get("segundo"), (int, float)) else _seg(r, t["utc"])
                            for t in d.get("tramas", []) if t.get("utc") or isinstance(t.get("segundo"), (int, float))):
                if clave not in ("nightjar", "grsat") or not sueltas or s - sueltas[-1] > ANTES + DESPUES:
                    sueltas.append(s)
            return {"titular": f"{d['n_tramas']} paquetes de datos recibidos", "estado": "Comprobadas con CRC o Reed-Solomon" if clave == "grsat" else "CRC correcto tras corregir bits dudosos" if d.get("corregidas") else "Todos pasan la comprobación CRC", "verificado": True,
                    "modo": modo.split(",")[0], "tiempos": sueltas, "valores": v, "notas": []}
    hd = r.get("hades") or {}
    if hd.get("n_tm"):
        return {"titular": f"{hd['n_tm']} paquetes de telemetría recibidos", "estado": "Todos pasan la comprobación CRC-16", "verificado": True,
                "modo": hd["modo"].split(":")[0], "tiempos": [t["segundo"] for t in hd["telemetria"]], "valores": hades_tm.destacados(hd["telemetria"]), "notas": []}
    k = r.get("kostka") or {}
    if k.get("tramas"):
        return {"titular": f"{len(k['tramas'])} paquetes AX.25 recibidos", "estado": "Todos pasan la comprobación CRC", "verificado": True,
                "modo": "GFSK 9600 AX.25", "tiempos": [f["t"] for f in k["tramas"]], "valores": [], "notas": []}
    raf = (k.get("debil") or {}).get("rafagas") or []
    if raf:
        return _kostka_debil(r, raf)
    return None


def _marina(r, ma):
    """Valores de la telemetria con CRC; la baliza en Morse se menciona aparte porque no tiene suma de comprobacion."""
    p = ma.get("paquetes") or []; bal = ma.get("balizas") or []
    crudo = {q["texto"].split(",")[0]: q["texto"].split(",")[1:] for q in p if q["campos"]}
    v = []; notas = []
    if "PSU" in crudo:
        x = crudo["PSU"]
        v += [("Batería", f"{int(x[3]) / 1000:.2f}".replace(".", ",") + " V"), ("Encendido sin reiniciar", f"{int(x[1]) // 86400} días")]
    if "SOL" in crudo:
        t = [int(n) / 100 for n in crudo["SOL"][:6] if n != "nan"]
        if t: v.append(("Caras con paneles", f"{min(t):.0f} a {max(t):.0f} °C"))
    if bal: notas.append("Su baliza en Morse: " + bal[0]["texto"])
    for q in p:
        if q["texto"].startswith("OBC,") and q["campos"]:
            hora = dt.datetime.fromtimestamp(int(q["texto"].split(",")[3]), dt.timezone.utc)
            if abs((hora - dt.datetime.fromisoformat(r["inicio_utc"]).replace(tzinfo=dt.timezone.utc)).total_seconds() - q["segundo"]) <= 5:
                notas.append("La hora del reloj del satélite coincide con la hora en que lo recibí")
            break
    if v: notas.append("Las unidades no están publicadas: V y °C son una interpretación")
    if p:
        return {"titular": f"{len(p)} paquetes de datos recibidos", "estado": "Todos pasan la comprobación CRC", "verificado": True,
                "modo": "GFSK 9600 AX.25", "tiempos": sorted({q["segundo"] for q in p}), "valores": v[:4], "notas": notas}
    b = bal[0]
    return {"titular": "Su baliza en Morse", "estado": "Morse sin suma de comprobación", "verificado": False, "modo": "CW (Morse)",
            "tiempos": [round(b["segundo"] + 0.5 + ANTES + k * (ANTES + DESPUES), 2) for k in range(MAX_RAFAGAS)], "valores": [("Baliza", b["texto"])], "notas": []}


def _kostka_debil(r, raf):
    """Balizas leidas con senal debil: solo valores 'firme' o 'probable' de los campos con unidad conocida (balizas U y OBC)."""
    def valores(tipo, etiqueta):
        out = []
        for b in raf:
            if b["tipo"] == tipo:
                out += [c["mostrado"] for c in b["campos"] if c["etiqueta"] == etiqueta and c["confianza"] in ("firme", "probable")
                        and isinstance(c["mostrado"], (int, float))]
        return out
    v = []; notas = []
    for tipo, etiqueta, nombre in (("U", "Temperatura amplificador", "Amplificador"), ("U", "Temperatura radio", "Radio"), ("OBC", "Temperatura de placa", "Placa del computador")):
        x = [t for t in valores(tipo, etiqueta) if -60 <= t <= 100]
        if x: v.append((nombre, _rango(x, "°C", 1)))
    total = valores("U", "Encendido total")
    if total: v.append(("Tiempo encendido total", f"{int(total[-1] // 86400)} días"))
    desfases = []
    for b in raf:
        hora = next((c["mostrado"] for c in b["campos"] if c["etiqueta"] == "Hora Unix a bordo"), None)
        if isinstance(hora, (int, float)):
            desfases.append(abs((dt.datetime(1970, 1, 1) + dt.timedelta(seconds=int(hora)) - dt.datetime(1970, 1, 1)
                                 - (dt.datetime.fromisoformat(b["utc"]).replace(tzinfo=None) - dt.datetime(1970, 1, 1))).total_seconds()))
    if desfases and max(desfases) <= 5:
        notas.append("La hora del reloj del satélite coincide con la hora en que lo recibí")
    return {"titular": f"{len(raf)} balizas de datos leídas con señal débil", "estado": "Lectura SIN CRC verificado · por confirmar", "verificado": False,
            "modo": "GFSK 9600", "tiempos": [b["t"] for b in raf], "valores": v[:4], "notas": notas}


def _trozos(r):
    """(fuente de imagen, es_iq, audio): lo necesario para dibujar y hacer sonar cada rafaga."""
    sonido = audio.leer(C.DATOS / r["audio"])
    carpeta = (C.DATOS / r["audio"]).parent
    for p in sorted(carpeta.glob("*baseband*IQ*.wav")):
        iq = leer_iq(p)
        if iq and iq[0] == FS:
            return iq[1], True, sonido
    return sonido, False, sonido


def _panel(senal, es_iq, t, ancho, alto):
    a = max(0, int((t - ANTES) * FS)); x = np.asarray(senal[a:a + int((ANTES + DESPUES) * FS)])
    if len(x) < 4096:
        return Image.new("RGB", (ancho, alto), CAJA)
    f, _, S = spectrogram(x, FS, nperseg=512, noverlap=384, mode="psd", return_onesided=not es_iq)
    if es_iq:
        S = np.fft.fftshift(S, axes=0); f = np.fft.fftshift(f)
    S = S[(np.abs(f) <= 9000)]
    D = 10 * np.log10(S + 1e-12); D = np.clip((D - np.median(D)) / 18, 0, 1)[::-1]
    return Image.fromarray((cm.magma(D)[:, :, :3] * 255).astype(np.uint8)).resize((ancho, alto), Image.BILINEAR)


def _centro(d, y, texto, tam, color, negrita=False, x=W // 2, ancho=W - 110):
    f = ficha._fnt(tam, negrita)
    while tam > 12 and d.textlength(texto, font=f) > ancho:
        tam -= 1; f = ficha._fnt(tam, negrita)
    d.text((x, y), texto, font=f, fill=color, anchor="ma")


def foto_recibida(r):
    """(imagen para mostrar, nota) con la primera foto armada de las tramas, o None. Si llego casi negra se aclara y se dice."""
    g = r.get("geoscan") or {}
    lista = g.get("fotos_sumadas") or g.get("fotos")
    if not lista:
        return None
    f = lista[0]; im = Image.open(C.DATOS / g["archivos"][f["archivo"]]).convert("RGB")
    llego = "completa" if f["completa"] else f"incompleta: {f['trozos']} de {f['total']} trozos"
    if f.get("pases"):
        llego += f" · sumando {f['pases']} pases"
    if np.asarray(im).mean() < 40:
        return im.point(lambda v: min(255, v * 5)), f"Foto {llego}. Llegó casi negra: aquí está aclarada 5 veces."
    return im, f"Foto {llego}, tal como llegó del satélite."


def _tarjeta(r, R, perfil, nombre, tiempos, senal, es_iq, foto, hora, sonido=None):
    """La pantalla estandar de los datos. Devuelve (imagen, rectangulos de los paneles de cada rafaga o de la foto)."""
    propia = foto_recibida(r)
    que = f"Una foto recibida desde el espacio con {T.con_que(r)}" if propia else f"{R['titular'][:1].upper() + R['titular'][1:]} desde el espacio"
    nota = propia[1] if propia else ("Las ráfagas, tal como llegaron en mi grabación" if tiempos else (R["notas"][0] if R["notas"] else ""))
    b = T.pantalla(perfil, r, nombre, que, f"{T.mhz(r['freq_mhz'])} · {hora:%d-%m-%Y} · {R['modo']}", R["estado"], nota)
    d = ImageDraw.Draw(b); y1 = 850 if R["valores"] else 1000; caja = (60, 340, 1020, y1); cajas = []
    if propia:
        T.pon(b, propia[0], caja, "encajar"); cajas = [caja]
    elif tiempos:
        n = len(tiempos); hueco = 8; ancho = (960 - hueco * (n - 1)) // n
        for i, t in enumerate(tiempos):
            x = 60 + i * (ancho + hueco); b.paste(_panel(senal, es_iq, t, ancho, y1 - 340), (x, 340))
            cajas.append((x, 340, x + ancho - 1, y1 - 1)); d.rectangle(cajas[-1], outline=T.ORO, width=2)
    else:                                       # sin hora de cada rafaga no se dibuja el audio: seria solo ruido
        d.rectangle(caja, outline=T.ORO, width=2)
        _centro(d, (340 + y1) // 2 - 30, R["titular"], 40, FG, True)
    if R["valores"]:
        n = len(R["valores"]); ancho = 960 // n
        for i, (k, v) in enumerate(R["valores"]):
            x = 60 + ancho * i
            d.rounded_rectangle((x + 4, 868, x + ancho - 4, 1008), 14, fill=CAJA)
            _centro(d, 890, k, 22, MU, x=x + ancho // 2, ancho=ancho - 22); _centro(d, 940, v, 32, FG, True, x=x + ancho // 2, ancho=ancho - 22)
    return b, cajas


def _sonido(sonido, tiempos):
    """Las rafagas una tras otra: audio real del receptor, solo filtrado y nivelado."""
    sos = butter(4, [150, 7000], "band", fs=FS, output="sos"); largo = int((ANTES + DESPUES) * FS); partes = []
    for t in tiempos:
        a = max(0, int((t - ANTES) * FS)); x = np.asarray(sonido[a:a + largo], np.float64)
        x = np.pad(x, (0, largo - len(x)))
        x = sosfiltfilt(sos, x); x[:480] *= np.linspace(0, 1, 480); x[-480:] *= np.linspace(1, 0, 480); partes.append(x)
    y = np.concatenate(partes)
    return np.clip(y * 0.6 / (np.percentile(np.abs(y), 99.5) + 1e-12), -0.95, 0.95)


COLOR_SUB = {"U": (56, 189, 248), "MRG": (56, 189, 248), "OBC": (167, 139, 250), "EPS": (250, 204, 21), "SOL": (251, 146, 60)}
FILA = (22, 20, 30)
FPS = 25
T_FILA0, T_FILA = 0.3, 0.2                         # cuando sale la primera fila y cada cuanto sale otra (s)


def _txt(d, x, y, texto, tam, color, ancho, negrita=False, anchor="la"):
    f = ficha._fnt(tam, negrita)
    while tam > 14 and d.textlength(texto, font=f) > ancho:
        tam -= 1; f = ficha._fnt(tam, negrita)
    d.text((x, y), texto, font=f, fill=color, anchor=anchor)


def _escena(R, esc, k, n_esc, filas, omit, panel, nombre, perfil):
    """Imagen de la escena de un subsistema con las primeras 'filas' filas visibles. Devuelve (imagen, caja del espectrograma)."""
    col = COLOR_SUB.get(esc["cod"], OR)
    b, d = T.lamina(perfil, nombre, esc["titulo"].upper(), f"{esc['n_mensajes']} {'mensaje' if esc['n_mensajes'] == 1 else 'mensajes'} en este pase" + (" · se muestra el rango" if esc["n_mensajes"] > 1 else ""), col)
    caja = (60, 225, 1020, 415)
    b.paste(panel, (60, 225)); d.rectangle(caja, outline=(90, 80, 110), width=1)
    _centro(d, 421, "La ráfaga de este mensaje, tal como llegó", 20, MU)
    n = len(esc["items"]); alto = min(66, int(640 / max(n, 1))); y0 = 465
    for i, (campo, valor) in enumerate(esc["items"][:filas]):
        y = y0 + i * alto
        d.rounded_rectangle((60, y, 1020, y + alto - 8), 12, fill=CAJA if i % 2 == 0 else FILA)
        _txt(d, 85, y + (alto - 8) // 2, campo, 28, (205, 205, 220), 470, anchor="lm")
        _txt(d, 995, y + (alto - 8) // 2, valor, 32, FG, 450, True, anchor="rm")
    if not R["verificado"]:
        _centro(d, 1168, "Lectura SIN CRC verificado · por confirmar", 26, AM, True)
    if omit:
        _centro(d, 1210, f"{omit} valores dañados por el ruido no se muestran", 22, MU)
    for i in range(n_esc):
        cx = W // 2 + (i - (n_esc - 1) / 2) * 34
        d.ellipse((cx - 8, 1262, cx + 8, 1278), fill=col if i == k else (70, 66, 86))
    return b, caja


def carrusel(r, R, perfil, nombre, foto, hora):
    """Informe de telemetria en imagenes 1080x1350 para un carrusel de Instagram (sin horas por mensaje, hex ni indicativos de terceros)."""
    esc, omit = kostka_tm.escenas(r)
    if not esc:
        return []
    bs = kostka_tm.bloques(r); creibles = sum(1 for b in bs for f in b["filas"] if f["estado"] == "ok" and f["etiqueta"] not in kostka_tm.OCULTOS)
    n_sl = 3 + len(esc); imgs = []

    def base(titulo, sub=None, color=OR, k=0):
        return T.lamina(perfil, nombre, titulo, sub or "", color, k + 1, n_sl)

    # 1. portada
    b, d = base("INFORME DE TELEMETRÍA", "Desde el espacio a mi receptor", OR, 0)
    y = 230
    if foto:
        im = Image.open(foto).convert("RGB"); im.thumbnail((900, 330)); ficha.acreditar(im); b.paste(im, ((W - im.width) // 2, y + (330 - im.height) // 2)); y += 350
    _centro(d, y + 20, "todo lo que contó el satélite, traducido", 34, FG, True); y += 100
    for i, (n, t) in enumerate([(len(bs), "mensajes de telemetría"), (len(esc), "subsistemas"), (creibles, "valores creíbles")]):
        x = 60 + i * 330; d.rounded_rectangle((x, y, x + 300, y + 190), 18, fill=CAJA)
        _centro(d, y + 28, str(n), 74, VE, True, x=x + 150, ancho=280); _centro(d, y + 128, t, 23, MU, x=x + 150, ancho=280)
    y += 225
    if not R["verificado"]:
        _centro(d, y, "Lectura SIN CRC verificado · por confirmar", 28, AM, True); y += 50
    _centro(d, y, f"{hora:%d/%m/%Y} · {r['freq_mhz']:.3f} MHz · {R['modo']}".replace(".", ",", 1), 26, FG)
    _centro(d, y + 44, "Desliza para ver cada subsistema  →", 26, AZ, True)
    imgs.append(b)
    # 2. como leer
    b, d = base("CÓMO LEER ESTE INFORME", "Un satélite, cuatro sistemas que hablan en turnos", k=1)
    y = 240
    textos = {"U": "El radio del satélite: su temperatura, cuánto lleva encendido y qué paquetes ha recibido.",
              "OBC": "El «cerebro»: procesador, reloj y temperaturas del computador de a bordo.",
              "EPS": "La energía: batería, corrientes y consumo de cada canal.",
              "SOL": "Los paneles solares: temperatura de cada cara."}
    for e in esc:
        col = COLOR_SUB.get(e["cod"], OR); d.rounded_rectangle((60, y, 1020, y + 170), 16, fill=CAJA); d.rounded_rectangle((60, y, 74, y + 170), 7, fill=col)
        _txt(d, 100, y + 18, e["titulo"], 34, col, 880, True); _txt(d, 100, y + 76, textos.get(e["cod"], ""), 25, FG, 880)
        y += 190
    _centro(d, y + 10, "Cada valor viene traducido: nombre, número, unidad y qué mide.", 24, MU, ancho=900); imgs.append(b)
    # subsistemas
    for k, e in enumerate(esc):
        col = COLOR_SUB.get(e["cod"], OR)
        b, d = base(e["titulo"].upper(), f"{e['n_mensajes']} {'mensaje' if e['n_mensajes'] == 1 else 'mensajes'} en este pase" + (" · se muestra el rango" if e["n_mensajes"] > 1 else ""), col, k=2 + k)
        n = len(e["items"]); alto = min(98, int(990 / max(n, 1))); y0 = 225
        for i, (campo, valor) in enumerate(e["items"]):
            y = y0 + i * alto
            d.rounded_rectangle((60, y, 1020, y + alto - 8), 12, fill=CAJA if i % 2 == 0 else FILA)
            _txt(d, 85, y + 12, campo, 28, FG, 520, True)
            _txt(d, 85, y + alto - 18, kostka_tm.descripcion(campo), 19, MU, 600, anchor="ls")
            _txt(d, 995, y + (alto - 8) // 2, valor, 33, col, 380, True, anchor="rm")
        if not R["verificado"]:
            _centro(d, 1255, "Lectura SIN CRC verificado · por confirmar", 24, AM, True)
        imgs.append(b)
    # fuera y limites
    b, d = base("LO QUE NO SE MUESTRA, Y POR QUÉ", "El ruido daña algunos valores: mejor omitirlos que inventar", AM, k=2 + len(esc))
    y = 240
    for motivo, n in kostka_tm.descartados(r)[:6]:
        d.rounded_rectangle((60, y, 1020, y + 92), 14, fill=CAJA)
        _txt(d, 95, y + 46, f"{n} ×", 34, AM, 120, True, anchor="lm"); _txt(d, 215, y + 46, motivo[:1].upper() + motivo[1:], 25, FG, 780, anchor="lm"); y += 104
    y += 14
    for linea in ("Lectura de señal débil sin CRC verificado de forma independiente.", "Los contadores avanzan igual que el reloj: eso respalda la lectura, pero no la prueba.",
                  "Escalas tomadas de la documentación pública; el equipo KOSTKA debe confirmarlas."):
        _txt(d, 70, y, "• " + linea, 24, MU, 900); y += 46
    imgs.append(b)
    return imgs


def _video(P, base, wav_burst, y, tarjeta, cajas, tiempos, esc, omit, r, R, perfil, nombre, senal, es_iq, sonido, ini, fichas=()):
    """Video: la tarjeta con las rafagas, una escena por subsistema con sus valores y la tarjeta como cierre."""
    fps = FPS; salida = P / "03_instagram" / f"{base}_video.mp4"
    n_ini = int(len(y) / FS * fps); trozos = [y]; escenas_dur = []
    for e in esc:
        dur = T_FILA0 + T_FILA * len(e["items"]) + 2.6; escenas_dur.append(dur)
        t = max(0.0, (e["utc"] - ini).total_seconds()); z = np.zeros(int(dur * FS)); sb = _sonido(sonido, [t]); z[:len(sb)] = sb * 0.9
        trozos.append(z)
    T_FICHA = 5.0; trozos += [np.zeros(int(T_FICHA * FS)) for _ in fichas]   # una pausa por cada lamina de datos
    largo = bool(esc or fichas)
    cierre = 2.5; trozos.append(np.zeros(int(cierre * FS)))
    audio_total = np.concatenate(trozos)
    wav = P / "01_audio" / "_audio_video.tmp.wav" if largo else wav_burst
    if largo:
        with wave.open(str(wav), "wb") as o:
            o.setnchannels(1); o.setsampwidth(2); o.setframerate(FS); o.writeframes((audio_total * 32767).astype("<i2").tobytes())
    orden = [C.FFMPEG, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-i", str(wav),
             "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-shortest", "-map_metadata", "-1", "-movflags", "+faststart", str(salida)]
    p = subprocess.Popen(orden, stdin=subprocess.PIPE)
    try:
        for i in range(n_ini):
            en = i / fps / (ANTES + DESPUES); k = min(int(en), len(tiempos) - 1)
            cuadro = tarjeta.copy()
            if cajas and (r.get("geoscan") or {}).get("fotos"):
                x0, y0, x1, y1 = cajas[0]; recorte = tarjeta.crop((x0 + 2, y0 + 2, x1 - 2, y1 - 2))
                T_ = min(1.0, (i + 1) / max(1, n_ini * 0.85)); cuadro.paste(T.revelado(recorte, T_), (x0 + 2, y0 + 2))
                if T_ < 1:
                    corte = y0 + 2 + int((y1 - y0 - 4) * T_); ImageDraw.Draw(cuadro).line((x0, corte, x1, corte), fill=VE, width=3)
            elif cajas:
                d = ImageDraw.Draw(cuadro); x0, y0, x1, y1 = cajas[k]
                d.rectangle((x0 - 2, y0 - 2, x1 + 2, y1 + 2), outline=VE, width=4)
                cx = x0 + int((x1 - x0) * min(en - k, 1.0)); d.line((cx, y0, cx, y1), fill=VE, width=3)
            p.stdin.write(cuadro.tobytes())
        for k, e in enumerate(esc):
            t_b = max(0.0, (e["utc"] - ini).total_seconds()); panel = _panel(senal, es_iq, t_b, 960, 190); memo = {}
            for i in range(int(escenas_dur[k] * fps)):
                seg = i / fps; filas = min(len(e["items"]), max(0, int((seg - T_FILA0) / T_FILA) + 1))
                if filas not in memo:
                    memo[filas] = _escena(R, e, k, len(esc), filas, omit, panel, nombre, perfil)
                base_img, caja = memo[filas]; cuadro = base_img
                if seg < ANTES + DESPUES:
                    cuadro = base_img.copy(); d = ImageDraw.Draw(cuadro); cx = caja[0] + int((caja[2] - caja[0]) * seg / (ANTES + DESPUES)); d.line((cx, caja[1], cx, caja[3]), fill=VE, width=3)
                p.stdin.write(cuadro.tobytes())
        for im in fichas:
            crudo = im.tobytes()
            for _ in range(int(T_FICHA * fps)):
                p.stdin.write(crudo)
        if largo:
            crudo = tarjeta.tobytes()
            for _ in range(int(cierre * fps)):
                p.stdin.write(crudo)
    finally:
        p.stdin.close()
    if p.wait():
        raise RuntimeError("ffmpeg no pudo crear el video")
    if largo:
        wav.unlink(missing_ok=True)


def texto_publicacion(r, R, perfil, nombre, hora, con_video):
    bs = TC.bloques(r); todo = bool(bs) and not r.get("kostka")
    def armar(completa, omit):
        foto = (r.get("geoscan") or {}).get("fotos")
        L = [f"🛰️ Una foto desde el espacio: {nombre}" if foto else f"🛰️ Datos desde el espacio: esto me contó {nombre}", "",
             f"El {hora:%d/%m/%Y} grabé su pase con {T.equipo(r)}. 📡",
             "", f"📊 {R['titular']}." + (f" Entre ellos, una foto armada con {foto[0]['trozos']} de {foto[0]['total']} trozos." if foto else "")]
        L += [("✅ " if R["verificado"] else "⚠️ ") + R["estado"] + ("." if R["verificado"] else ". Son lecturas de señal débil: no las doy por seguras hasta que se confirmen.")]
        if completa:
            L += ["", "Toda la telemetría que entregó el satélite, traducida:" if R["verificado"] else "Toda la telemetría que se pudo leer, traducida:", ""] + completa
            if omit:
                L += ["", f"({omit} valores quedaron fuera porque el ruido los dañó o no son creíbles.)"]
        elif todo:
            L += ["", "Toda la telemetría que entregó el satélite:" if R["verificado"] else "Telemetría que se pudo leer:"] + TC.texto(bs, 1100)
        elif R["valores"]:
            L += ["", "Lo que contó el satélite:" if R["verificado"] else "Lo que se pudo leer:"] + [f"• {k}: {v}" for k, v in R["valores"]]
        if R.get("extra"):
            L += [""] + R["extra"]
        if R["notas"] and not completa:
            L += [""] + [f"🕒 {n}." for n in R["notas"]]
        if con_video:
            L += ["", "🔊 En el video suenan las ráfagas de datos, una tras otra, como llegaron al receptor. Solo están recortadas, filtradas y niveladas; no hay sonidos añadidos."]
        L += ["", *([T.texto_pase(), ""] if T.texto_pase() else []), f"📻 {T.mhz(r['freq_mhz'])} · {R['modo']}", "", f"73 de {T.firma(perfil)}", "", C.hashtags(nombre)]
        return "\n".join(L) + "\n"

    if not r.get("kostka"):
        return armar([], 0)
    for tope in (1500, 1100, 800, 500):                      # Instagram admite 2200 caracteres
        completa, omit = kostka_tm.texto_instagram(r, tope)
        texto = armar(completa, omit)
        if len(texto) <= 2150:
            break
    return texto


@T.con_pase
def publicar_datos(cid, n=1, correo_op=""):
    r = _cargar(cid); perfil = C.cargar_perfil(); R = resumen(r)
    if not R:
        raise ValueError("Esta captura no tiene tramas ni balizas de datos para publicar.")
    try:
        s, _, _ = sat.buscar_satelite(int(r["norad"])); foto = ficha.foto(s)
    except Exception:
        foto = None
    nombre = r["nombre"]
    senal, es_iq, sonido = _trozos(r)
    dur = len(sonido) / FS
    g = r.get("geoscan") or {}
    if es_iq and not R["tiempos"] and g.get("n_tramas"):    # capturas analizadas antes de guardar la hora de cada trama
        R["tiempos"] = [s for s in geoscan.ubicar(senal, [t["hex"] for t in g["tramas"]]) if s is not None]
    tiempos = sorted(t for t in R["tiempos"] if 0 <= t < dur)[:MAX_RAFAGAS]
    censo = None
    if es_iq and g.get("n_tramas"):
        censo = g.get("censo")
        if censo is None:                                   # capturas analizadas antes de contar las transmisiones
            hechas = [dict(t, segundo=s) for t, s in zip(g["tramas"], geoscan.ubicar(senal, [t["hex"] for t in g["tramas"]]))]
            censo = geoscan.censo(senal, hechas)
        oidas = sum(s["oidas"] for s in censo["series"])
        if oidas > g["n_tramas"]:
            R["extra"] = [f"📶 Oí {oidas} transmisiones; {g['n_tramas']} llegaron completas y pasan la comprobación."]
    nj = r.get("nightjar") or {}
    if nj.get("censo") and nj["censo"]["series"]:
        censo = nj["censo"]; s = censo["series"][0]
        R["extra"] = [f"📶 Oí su ciclo de 4 paquetes {s['oidas']} veces durante el pase, una cada {s['cada_s']} s."]
    local = dt.datetime.fromisoformat(r["inicio_local"]).replace(tzinfo=None)
    hora = local + dt.timedelta(seconds=tiempos[0] if tiempos else 0)
    seguro = "".join(ch if ch.isalnum() or ch in "-._" else "-" for ch in nombre)
    P = C.PUBLICACIONES / f"{local:%Y-%m-%d}_{seguro}_datos_{local:%H%M}"
    for sub in ("01_audio", "03_instagram"):
        (P / sub).mkdir(parents=True, exist_ok=True)
    tarjeta, cajas = _tarjeta(r, R, perfil, nombre, tiempos, senal, es_iq, foto, hora, sonido)
    base = f"{perfil['indicativo']}_{seguro}"
    tarjeta.save(P / "03_instagram" / f"{base}_tarjeta.png")
    bs = [] if r.get("kostka") else TC.bloques(r) or TC.basico(r, R)     # todo satelite lleva su lamina de datos
    if r.get("kostka") or censo or bs:
        if r.get("kostka"):
            sl = carrusel(r, R, perfil, nombre, foto, hora)
        elif censo:
            sl = publicar_geoscan.carrusel(r, perfil, nombre, foto, hora, censo, tarjeta, len(sonido) / FS)
        else:
            sl = TC.carrusel(r, perfil, nombre, foto, hora, tarjeta, bs, R["titular"], R["estado"])
        if sl:
            (P / "03_instagram" / "carrusel").mkdir(exist_ok=True)
            for i, im in enumerate(sl, 1):
                im.save(P / "03_instagram" / "carrusel" / f"{base}_informe_{i:02d}.png")
    if tiempos:
        y = _sonido(sonido, tiempos)
        wav = P / "01_audio" / f"{base}_rafagas.wav"
        with wave.open(str(wav), "wb") as o:
            o.setnchannels(1); o.setsampwidth(2); o.setframerate(FS); o.writeframes((y * 32767).astype("<i2").tobytes())
        esc, omit = kostka_tm.escenas(r) if r.get("kostka") else ([], 0)
        _video(P, base, wav, y, tarjeta, cajas, tiempos, esc, omit, r, R, perfil, nombre, senal, es_iq, sonido, dt.datetime.fromisoformat(r["inicio_utc"]).replace(tzinfo=None),
               fichas=TC.laminas(perfil, nombre, bs, None, None) if bs else ())
    elif bs:                                                # sin rafagas ubicadas: video en silencio con la tarjeta y los datos
        _video(P, base, None, np.zeros(4 * FS), tarjeta, [], [], [], 0, r, R, perfil, nombre, senal, es_iq, sonido,
               dt.datetime.fromisoformat(r["inicio_utc"]).replace(tzinfo=None), fichas=TC.laminas(perfil, nombre, bs, None, None))
    aviso = "ANTES DE PUBLICAR: revisa las cifras" + ("." if R["verificado"] else "; son lecturas sin CRC verificado, por confirmar.")
    (P / "03_instagram" / "texto_publicacion_instagram.txt").write_text(texto_publicacion(r, R, perfil, nombre, hora, bool(tiempos)) + "\n" + aviso + "\n", encoding="utf-8")
    _sha(P)
    return str(P.relative_to(C.DATOS)).replace("\\", "/")
