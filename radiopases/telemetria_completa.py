# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Todos los datos que entrego el satelite, para que las publicaciones no muestren solo un resumen.

bloques(r) -> [(titulo, [(campo, valor)], nota)]. Solo entra lo que ya paso la comprobacion de cada decodificador; no se
ponen horas por mensaje, relojes de a bordo, posicion ni indicativos de terceros."""
from . import geoscan_tm as GT, plantilla as T

POR_LAMINA = 13

USP = (("t_amp", "Temperatura del amplificador", "°C", 1), ("t_uhf", "Temperatura del radio UHF", "°C", 1), ("uuhf_mv", "Tensión del radio", "V", 1000),
       ("current_uhf", "Corriente del radio", "mA", 1), ("pf", "Potencia directa", "dBm", 1), ("pb", "Potencia reflejada", "dBm", 1),
       ("rss_rx", "RSSI de recepción (crudo)", "", 1), ("rssi_idle", "RSSI sin señal (crudo)", "", 1), ("rxbitrate", "Velocidad de recepción", "bit/s", 1),
       ("uptime_uhf", "Radio encendida", "h", 3600), ("nres_uhf", "Reinicios del radio", "", 1), ("uab_mv", "Tensión de batería", "V", 1000),
       ("iab", "Corriente de batería", "mA", 1), ("t1", "Sensor de temperatura 1 (crudo)", "", 1), ("t2", "Sensor de temperatura 2 (crudo)", "", 1),
       ("t3", "Sensor de temperatura 3 (crudo)", "", 1), ("t4", "Sensor de temperatura 4 (crudo)", "", 1), ("nres_ps", "Reinicios de la placa de energía", "", 1))


def _n(x, dec=0):
    return f"{x:.{dec}f}".replace(".", ",")


def _rango(v, unidad="", dec=0):
    a, b = _n(min(v), dec), _n(max(v), dec)
    return ((a if a == b else f"{a} a {b}") + f" {unidad}").strip()


def _geoscan(g):
    vals = [t["valores"] for t in g.get("telemetria") or [] if t.get("valores")]
    if not vals:
        return []
    filas = []
    for clave, etiqueta, unidad in GT.ETIQUETAS:
        x = [v[clave] for v in vals if clave in v]
        if not x:
            continue
        if clave in GT.NOMBRES:
            txt = ", ".join(sorted({GT.NOMBRES[clave].get(i, str(i)) for i in x}))
        elif clave.startswith("t_") and all(i == -128 for i in x):
            txt = "sin lectura"                                # -128: sensor ausente o sin respuesta
        elif unidad == "mV":
            txt = _rango([i / 1000 for i in x], "V", 2)
        else:
            txt = _rango([i for i in x if not (clave.startswith("t_") and i == -128)], unidad)
        filas.append((etiqueta, txt))
    return [("TODA SU TELEMETRÍA", filas, "Valores tal como llegan, campos según geoscan.ksy (satnogs-decoders)")]


def _usp(d):
    m = [t.get("telemetria") or {} for t in d.get("tramas", [])]; filas = []
    for clave, etiqueta, unidad, div in USP:
        x = [v[clave] / div for v in m if clave in v]
        if x:
            filas.append((etiqueta, _rango(x, unidad, 2 if div == 1000 else 1 if div == 3600 else 0)))
    return [("TODA SU TELEMETRÍA", filas, "Campos según sputnixusp.ksy (satnogs-decoders)")] if filas else []


def _funcube(d):
    filas = [(c["nombre"], f"{c['valor']} {c['unidad']}".replace(".", ",").strip()) for c in d.get("campos") or []]
    return [("TODA SU TELEMETRÍA", filas, "Tramas verificadas por Reed-Solomon")] if filas else []


def _hades(d):
    ultimos = {}
    for t in d.get("telemetria") or []:
        if t.get("campos"):
            ultimos[t["tipo"]] = t                    # el paquete más reciente de cada tipo
    if ultimos:
        orden = [t for _, t in sorted(ultimos.items())]     # el reloj del satélite se dice una sola vez, en el primero
        return [(t["nombre"].upper(), [tuple(c) for c in t["campos"] if i == 0 or c[0] != "Reloj del satélite"],
                 "Paquete con CRC correcto. Campos según el programa de AMSAT EA.") for i, t in enumerate(orden)]
    cuenta = {}
    for t in d.get("telemetria") or []:
        cuenta[t["nombre"]] = cuenta.get(t["nombre"], 0) + 1
    filas = [(k, f"{n} {'paquete' if n == 1 else 'paquetes'}") for k, n in cuenta.items()]
    voz = (d.get("voz") or {}).get("n_paquetes")
    if voz:
        filas.append(("Voz digital CODEC2", f"{voz} paquetes"))
    return [("LO QUE ENVIÓ", filas, "Paquetes con CRC correcto. Sus campos todavía no se interpretan.")] if d.get("n_tm") else []


def _tmicrosat(d):
    filas = [("Tramas recibidas", str(d.get("n_tramas", 0)))]
    gps = d.get("gps") or []
    if gps:
        filas += [("Velocidad según su GPS", _rango([x["rapidez_m_s"] / 1000 for x in gps], "km/s", 2)),
                  ("Diferencia GPS frente a la órbita", _rango([x["diferencia_km"] for x in gps], "km", 1))]
    return [("LO QUE ENVIÓ", filas, "Del GPS solo se muestran velocidad y diferencia, nunca la posición")] if gps else []


def _iqfsk(d):
    """La ruta generica tambien puede traer tramas de la plataforma SputniX: se traducen con la misma estructura."""
    from . import usp
    tm = [usp.telemetria(bytes.fromhex(t["hex"])) for t in d.get("tramas") or [] if t.get("hex")]
    return _usp({"tramas": [{"telemetria": m} for m in tm if m]}) if any(tm) else []


def _arica2(d):
    ind = d.get("indicativo")
    out = [("TELEMETRÍA LEÍDA", [tuple(c) for c in bq["campos"]], f"Bloque {bq['tipo']} en Morse, sin suma de comprobación") for bq in d.get("bloques") or [] if bq.get("campos")]
    return out or ([("LO QUE ENVIÓ", [("Indicativo", ind["texto"])], "Morse, sin suma de comprobación")] if ind else [])


def _marina(d):
    out = [("BALIZA EN MORSE", [tuple(c) for c in b["campos"]], "Baliza en Morse, sin suma de comprobación") for b in (d.get("balizas") or [])[:1]]
    vistos = set()
    for q in d.get("paquetes") or []:
        if q["campos"] and q["nombre"] not in vistos and q["nombre"] != "Fragmento de imagen":
            vistos.add(q["nombre"])
            out.append((q["nombre"].upper(), [(c, v.replace(" (supuesto)", "").replace(" (sin unidad)", "")) for c, v in q["campos"]],
                        "Con CRC · unidades no publicadas, supuestas"))
    return out


def bloques(r):
    out = []
    for clave, f in (("geoscan", _geoscan), ("usp", _usp), ("funcube", _funcube), ("hades", _hades), ("tmicrosat", _tmicrosat), ("iqfsk", _iqfsk), ("arica2", _arica2), ("marina", _marina)):
        d = r.get(clave) or {}
        if d.get("n_tramas") or d.get("n_tm"):
            out += f(d)
    d = r.get("cubebel") or {}
    if d.get("n_tramas") and d.get("resumen"):
        out.append(("TODA SU TELEMETRÍA", [(k, str(v)) for k, v in d["resumen"]], "Balizas con CRC"))
    return out


def basico(r, R):
    """Para los satelites cuyos campos aun no se interpretan: lo que si consta de sus paquetes."""
    for clave in ("tmicrosat", "geoscan", "nightjar", "cubebel", "iqfsk", "ootb", "uvsq", "hades", "usp", "funcube"):
        d = r.get(clave) or {}
        n = d.get("n_tramas") or d.get("n_tm")
        if n:
            filas = [("Paquetes recibidos", str(n))]
            largo = sum(t.get("bytes") or 0 for t in d.get("tramas") or [] if isinstance(t.get("bytes"), int))
            if largo:
                filas.append(("Bytes de datos recibidos", str(largo)))
            filas += [("Modulación", R["modo"]), ("Frecuencia", T.mhz(r["freq_mhz"]))] + [(k, str(v)) for k, v in R["valores"]]
            return [("LO QUE ENVIÓ", filas, R["estado"])]
    return []


def laminas(perfil, nombre, bs, k0, n_total):
    """Una o varias laminas 1080x1350 por bloque; k0 es el numero de la primera."""
    from . import publicar_datos as PD
    trozos = [(t, filas[i:i + POR_LAMINA], nota, i // POR_LAMINA + 1, -(-len(filas) // POR_LAMINA))
              for t, filas, nota in bs for i in range(0, len(filas), POR_LAMINA)]
    out = []
    for j, (titulo, filas, nota, p, np_) in enumerate(trozos):
        b, d = T.lamina(perfil, nombre, titulo, f"Parte {p} de {np_}" if np_ > 1 else "", T.ORO, k0 + j if k0 else None, n_total)
        y = 225
        for i, (k, v) in enumerate(filas):
            d.rounded_rectangle((60, y, 1020, y + 70), 12, fill=PD.CAJA if i % 2 == 0 else PD.FILA)
            PD._txt(d, 85, y + 35, k, 28, PD.FG, 540, True, anchor="lm")
            libre = max(350, 870 - int(d.textlength(k, font=T.fnt(28, True))))   # una etiqueta corta deja sitio a un valor largo
            PD._txt(d, 995, y + 35, v, 30, PD.VE, libre, True, anchor="rm"); y += 77
        PD._centro(d, 1248, nota, 21, PD.MU)
        out.append(b)
    return out


def n_laminas(bs):
    return sum(-(-len(f) // POR_LAMINA) for _, f, _ in bs)


def texto(bs, tope):
    """Lineas para el pie de la publicacion, sin pasar de tope caracteres."""
    todas = [f"• {k}: {v}" for _, filas, _ in bs for k, v in filas]
    out, largo = [], 0
    for i, linea in enumerate(todas):
        if largo + len(linea) + 1 > tope:
            return out + [f"…y {len(todas) - i} datos más en las imágenes."]
        out.append(linea); largo += len(linea) + 1
    return out


def carrusel(r, perfil, nombre, foto, hora, tarjeta, bs, titular, estado):
    """Carrusel para los satelites sin diseno propio: presentacion, datos, tarjeta y resumen."""
    from PIL import Image
    from . import ficha, publicar_datos as PD
    n = n_laminas(bs) + 3
    b, d = T.lamina(perfil, nombre, "LO ESCUCHÉ DESDE TIERRA", "", T.ORO, 1, n); y = 230
    if foto:
        im = Image.open(foto).convert("RGB"); im.thumbnail((900, 520)); ficha.acreditar(im); b.paste(im, ((PD.W - im.width) // 2, y)); y += im.height + 60
    PD._centro(d, y, f"El {hora:%d/%m/%Y} con {T.con_que(r)}", 34, PD.FG, True)
    PD._centro(d, y + 70, T.mhz(r["freq_mhz"]), 30, PD.MU)
    PD._centro(d, y + 160, "Desliza para ver todo lo que contó  →", 30, PD.AZ, True)
    imgs = [b] + laminas(perfil, nombre, bs, 2, n) + [tarjeta.copy()]
    b, d = T.lamina(perfil, nombre, "EN RESUMEN", "", T.ORO, n, n)
    d.rounded_rectangle((60, 260, 1020, 520), 18, fill=PD.CAJA)
    paquetes = next((v for _, f, _ in bs for k, v in f if k == "Paquetes recibidos"), None)     # lamina basica: cuentan los paquetes
    grande, que = (paquetes, "paquetes recibidos") if paquetes else (str(sum(len(f) for _, f, _ in bs)), "datos del satélite en esta publicación")
    PD._centro(d, 320, grande, 90, PD.VE, True); PD._centro(d, 450, que, 28, PD.FG)
    PD._centro(d, 600, titular, 32, PD.FG, True); PD._centro(d, 670, estado, 26, PD.MU)
    PD._centro(d, 800, T.equipo(r), 28, PD.MU, ancho=900)
    return imgs + [b]
