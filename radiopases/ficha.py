# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Imagen informativa del satelite (1080x1350) con su fotografia (SatNOGS DB, con cache local), datos de orbita,
transmisores, geometria del pase y lo que se recibio en el audio. Se genera sola al analizar y se puede rehacer al publicar."""
import datetime as dt, math, urllib.request
from pathlib import Path
import ephem
from PIL import Image, ImageDraw, ImageFont
from . import config as C, sat

BG = (14, 12, 18); AC = (56, 189, 248); OR = (255, 214, 120); FG = (235, 235, 240); MU = (150, 150, 165); AM = (251, 191, 36)
MEDIA = ("https://db-satnogs.freetls.fastly.net/media/", "https://db.satnogs.org/media/")
PAISES = {"JP": "Japón", "CZ": "Chequia", "US": "EE. UU.", "DE": "Alemania", "CO": "Colombia", "FR": "Francia", "IN": "India", "CN": "China", "RU": "Rusia",
          "GB": "Reino Unido", "IT": "Italia", "ES": "España", "BR": "Brasil", "AR": "Argentina", "CA": "Canadá", "NL": "Países Bajos", "KR": "Corea del Sur",
          "TH": "Tailandia", "VN": "Vietnam", "AU": "Australia", "MX": "México", "PE": "Perú", "CL": "Chile", "EC": "Ecuador", "TR": "Turquía", "UA": "Ucrania", "PL": "Polonia", "TW": "Taiwán"}


def acreditar(im):
    """Escribe el credito sobre una fotografia de SatNOGS DB antes de ponerla en una publicacion."""
    d = ImageDraw.Draw(im); t = "Foto: SatNOGS DB · CC BY-SA 4.0"; f = _fnt(16); w = d.textlength(t, font=f)
    d.rectangle((im.width - w - 12, im.height - 24, im.width, im.height), fill=BG); d.text((im.width - w - 6, im.height - 22), t, font=f, fill=FG)
    return im


def _fnt(s, b=False):
    for n in (("arialbd.ttf" if b else "arial.ttf"), "C:/Windows/Fonts/arialbd.ttf" if b else "C:/Windows/Fonts/arial.ttf", "DejaVuSans-Bold.ttf" if b else "DejaVuSans.ttf"):
        try: return ImageFont.truetype(n, s)
        except Exception: pass
    return ImageFont.load_default()


def foto(s):
    """Ruta local de la fotografia del satelite (la descarga una vez de SatNOGS DB). None si no hay o no hay conexion."""
    rel = (s.get("image") or "").strip()
    if not rel: return None
    d = C.REFS / "imagenes"; d.mkdir(parents=True, exist_ok=True); p = d / Path(rel).name
    if p.exists() and p.stat().st_size > 1000: return p
    for base in MEDIA:
        try:
            datos = urllib.request.urlopen(urllib.request.Request(base + rel, headers={"User-Agent": "RadioPases/1.0"}), timeout=30).read()
            if len(datos) > 1000: p.write_bytes(datos); return p
        except Exception: pass
    return None


def orbita(tle):
    """Datos de orbita a partir del TLE: inclinacion, altura media, periodo, vueltas/dia, excentricidad."""
    try:
        l2 = tle[2]; inc = float(l2[8:16]); exc = float("0." + l2[26:33].strip()); n = float(l2[52:63])
        a = (398600.4418 / (n * 2 * math.pi / 86400) ** 2) ** (1 / 3); alt = a - 6378.137
        tipo = "Heliosíncrona" if 96.5 <= inc <= 99.5 and alt < 1500 else ("Ecuatorial" if inc < 10 else ("Polar" if inc > 85 else "Inclinada"))
        ep = l2 and tle[1][18:32].strip(); yy = int(ep[:2]); dia = float(ep[2:]); anio = 2000 + yy if yy < 57 else 1900 + yy
        fecha = (dt.datetime(anio, 1, 1) + dt.timedelta(days=dia - 1)).strftime("%d-%b-%Y").lower()
        return {"tipo": tipo, "inc": inc, "alt_km": alt, "periodo_min": 1440 / n, "vueltas": n, "exc": exc, "epoca": fecha}
    except Exception:
        return None


def _pie_foto(im, d, caja, ruta, nombre):
    x0, y0, x1, y1 = caja
    d.rounded_rectangle(caja, 14, fill=(24, 22, 32), outline=(60, 60, 80), width=2)
    if ruta:
        try:
            f = Image.open(ruta).convert("RGBA"); f.thumbnail((x1 - x0 - 20, y1 - y0 - 20))
            fondo = Image.new("RGBA", f.size, (24, 22, 32, 255)); fondo.alpha_composite(f)
            im.paste(fondo.convert("RGB"), (x0 + (x1 - x0 - f.width) // 2, y0 + (y1 - y0 - f.height) // 2)); return True
        except Exception: pass
    d.text(((x0 + x1) // 2, (y0 + y1) // 2 - 14), nombre, font=_fnt(40, True), fill=OR, anchor="mm")
    d.text(((x0 + x1) // 2, (y0 + y1) // 2 + 30), "sin fotografía en SatNOGS (o sin conexión)", font=_fnt(22), fill=MU, anchor="mm"); return False


def _recibido(r):
    """Filas (clave, valor, color) con lo que se recibio de verdad en el audio."""
    F = []
    so = r.get("so127") or {}
    if so.get("n_paquetes"): F.append(("Imagen SSDV", f"{so['n_paquetes']} paquetes con CRC32 · {so['n_mcus']}/{so['mcus_total']} bloques", FG))
    if so.get("n_tm"): F.append(("Telemetría", f"{so['n_tm']} paquetes con CRC correcto", FG))
    if so.get("voz"): F.append(("Voz CODEC2", f"{so['voz']['n_paquetes']} paquetes · sin comprobación", AM))
    ig = r.get("iqfsk") or {}
    if ig.get("n_tramas"): F.append(("Paquetes desde la IQ", f"{ig['n_tramas']} trama(s) con CRC correcto", FG))
    nj = r.get("nightjar") or {}
    if nj.get("n_tramas"): F.append(("Paquetes", f"{nj['n_tramas']} con CRC correcto", FG))
    cb = r.get("cubebel") or {}
    if cb.get("n_tramas"): F.append(("Balizas", f"{cb['n_tramas']} con CRC" + (f" · {cb['corregidas']} con bits corregidos" if cb["corregidas"] else ""), FG))
    ob = r.get("ootb") or {}
    if ob.get("n_tramas"): F.append(("Paquetes", f"{ob['n_tramas']} con CRC" + (f" · {ob['corregidas']} con 1 símbolo corregido" if ob["corregidas"] else ""), FG))
    hd = r.get("hades") or {}
    if hd.get("n_tm"): F.append(("Telemetría", f"{hd['n_tm']} paquetes con CRC correcto", FG))
    if hd.get("voz"): F.append(("Voz CODEC2", f"{hd['voz']['n_paquetes']} paquetes · sin comprobación", AM))
    gs = r.get("geoscan") or {}
    if gs.get("n_tramas"): F.append(("Paquetes Geoscan", f"{gs['n_tramas']} con CRC correcto", FG))
    fc = r.get("funcube") or {}
    if fc.get("n_tramas"): F.append(("Telemetría AO-73", f"{fc['n_tramas']} tramas con corrección de errores", FG))
    tm = r.get("tmicrosat") or {}                  # T.MicroSat-1 y 2, y OptiSat
    if tm.get("n_tramas"): F.append(("Tramas AX.25", f"{tm['n_tramas']} con CRC correcto", FG))
    og = r.get("origami") or {}
    if og.get("n_tramas"): F.append(("Telemetría CW", f"{og['n_tramas']} tramas · sin suma de comprobación", AM))
    cs = r.get("camsat") or {}
    if cs.get("n_tramas"): F.append(("Telemetría CW", f"{cs['n_tramas']} transmisiones · sin suma de comprobación", AM))
    if r.get("sstv"): F.append(("SSTV", f"{len(r['sstv'])} imagen(es): " + ", ".join(f"{s['lineas_ok']}/240 líneas" for s in r["sstv"][:3]), FG))
    if r.get("melodias"): F.append(("Melodía de baliza", f"{len(r['melodias'])} secuencia(s) · {r['melodias'][0]['n_notas']} notas", FG))
    cd = r.get("cw_deriva") or []
    km = max((r.get("kostka") or {}).get("cw", []), key=lambda m: len(m["campos"]), default=None)
    if km and km["campos"]:
        v = km["campos"]; dudoso = {c for c, d in km["detalle"].items() if not d["literales"]}
        def junta(lista): return " · ".join(f"{t} {v[c]}{u}" + (" (?)" if c in dudoso else "") for c, t, u in lista if c in v)
        a = junta((("uptime_min", "encendido", " min"), ("reinicios", "reinicios", "")))
        t = junta((("temp_mcu_c", "MCU", " °C"), ("temp_pa_c", "amplificador", " °C")))
        if a: F.append(("Baliza CW", a, FG))
        if t: F.append(("Temperaturas", t, FG))
        F.append(("Lectura", "con ayuda del formato" + (" · (?) = dudoso" if dudoso & set(v) else ""), MU))
    frames = (r.get("kostka") or {}).get("tramas") or []
    if frames: F.append(("Telemetría 9k6", f"{len(frames)} trama(s) AX.25 con CRC correcto", FG))
    debiles = ((r.get("kostka") or {}).get("debil") or {}).get("rafagas") or []
    if debiles:
        F.append(("Telemetría 9k6", f"{len(debiles)} baliza(s) · sin CRC verificado", AM))
        u = {c["indice"]: c for c in debiles[0]["campos"] if c["confianza"] == "firme"}
        if debiles[0]["tipo"] == "U" and 5 in u and 7 in u:
            F.append(("Por confirmar", f"MCU {u[5]['mostrado']} °C · amplificador {u[7]['mostrado']} °C", FG))
    if cd:
        F.append(("CW (tono con deriva)", f"{len(cd)} tramo(s) · {min(g['t0'] for g in cd):.0f}–{max(g['t1'] for g in cd):.0f} s · ~{cd[0].get('wpm') or '?'} ppm", FG))
        F.append(("Lectura", "tentativa, automática: " + (max(cd, key=lambda g: g.get("contraste_db", 0)).get("texto") or "—")[:34], MU))
    elif (r.get("cw") or {}).get("analisis"): F.append(("CW", "analizado a %.0f Hz · lectura tentativa" % r["cw"]["analisis"]["freq"], FG))
    nu = (r.get("usp") or {}).get("n_tramas")
    if nu: F.append(("Telemetría USP 9k6", f"{nu} trama(s) con corrección de errores", FG))
    dig = r.get("digital") or {}
    if dig and (not nu or any(v.get("fuertes") for v in dig.values())):
        fuertes = sum(len(v.get("fuertes", [])) for v in dig.values()); F.append(("Digital (AX.25…)", f"{fuertes} trama(s) fiable(s)" if fuertes else "no detectado (0 tramas)", FG if fuertes else AM))
    mt = r.get("meteor")
    if mt:
        F.append(("Imagen LRPT", f"{mt['tramas']} trama(s) con Reed-Solomon · {max(mt['cobertura'].values()):.0f} % de la imagen" if mt.get("imagenes") else mt.get("motivo", "sin imagen")[:44], FG if mt.get("imagenes") else AM))
    if not F: F.append(("Resultado", r.get("veredicto", "sin resultados"), AM))
    return F[:5]


def crear(r, destino):
    """r = resultado.json de la captura. Devuelve la ruta del PNG."""
    perfil = C.cargar_perfil(); s, txs, tle = sat.buscar_satelite(int(r["norad"]))
    im = Image.new("RGB", (1080, 1350), BG); d = ImageDraw.Draw(im)
    nombre = s.get("name") or r["nombre"]; otros = [n.strip() for n in (s.get("names") or "").split(",") if n.strip()]
    d.text((60, 36), nombre, font=_fnt(70 if len(nombre) < 18 else 54, True), fill=OR); d.text((60, 122), "Ficha del satélite y de este pase", font=_fnt(28), fill=MU)
    _pie_foto(im, d, (60, 168, 1020, 380), foto(s), nombre)
    y = [402]

    def sec(t):
        y[0] += 6
        d.text((60, y[0]), t.upper(), font=_fnt(22, True), fill=AC); d.line((60, y[0] + 30, 1020, y[0] + 30), fill=(60, 60, 80), width=2); y[0] += 40

    def row(k, v, col=FG):
        d.text((60, y[0]), k, font=_fnt(23), fill=MU); d.text((350, y[0]), str(v)[:52], font=_fnt(25, True), fill=col); y[0] += 34
    sec("Identidad")
    row("Nombres", " · ".join([nombre] + otros)[:50]); row("NORAD", s.get("norad_cat_id"))
    pais = ", ".join(PAISES.get(c, c) for c in (s.get("countries") or "").split(",") if c) or "—"; op = s.get("operator"); web = (s.get("website") or "").split("//")[-1].split("/")[0]
    row("País / origen", pais + (f" · {op}" if op and op != "None" else "") + (f" ({web})" if web else ""))
    row("Lanzamiento", (s.get("launched") or "—")[:10]); row("Estado", {"alive": "Activo", "in orbit": "En órbita", "re-entered": "Reentró", "dead": "Inactivo"}.get(s.get("status"), s.get("status") or "—"))
    o = orbita(tle) if tle else None
    sec("Órbita" + (f" (TLE del {o['epoca']})" if o else ""))
    if o: row("Tipo", f"{o['tipo']} · inclinación {o['inc']:.2f}°"); row("Altura y periodo", f"≈ {o['alt_km']:.0f} km · {o['periodo_min']:.1f} min · {o['vueltas']:.2f} vueltas/día")
    else: row("Órbita", "sin TLE disponible", AM)
    sec("Qué transmite (SatNOGS)"); vistos = []
    for t in sorted(txs, key=lambda t: (t.get("status") != "active", t["downlink_low"])):
        k = f"{t['downlink_low'] / 1e6:.3f} MHz"; v = f"{t.get('mode') or '?'}" + (f" {t['baud']:.0f} baud" if t.get("baud") else "")
        if (k, v) not in vistos: vistos.append((k, v))
    for k, v in vistos[:3]: row(k, v)
    if len(vistos) > 3: row("…", f"y {len(vistos) - 3} transmisor(es) más")
    if not vistos: row("Transmisores", "no listados", AM)
    loc = dt.datetime.fromisoformat(r["inicio_local"]); utc = dt.datetime.fromisoformat(r["inicio_utc"]); off = loc - utc; p = r.get("paso") or {}
    sec(f"Este pase · {loc:%d-%m-%Y}")
    def hl(iso): u = dt.datetime.fromisoformat(iso); return f"{u + off:%H:%M:%S} local · {u:%H:%M:%S} UTC"
    if p.get("aos"): row("Salida (AOS)", hl(p["aos"])); row("Culminación", f"{(dt.datetime.fromisoformat(p['tca']) + off):%H:%M:%S} local · elev. {p['max_el']:.1f}°"); row("Puesta (LOS)", hl(p["los"]))
    else: row("Elevación máx.", f"{r.get('elev_max')}°")
    tab = r.get("orbita") or []
    if tab: row("Doppler", f"{tab[0]['doppler_khz']:+.1f} kHz → {tab[-1]['doppler_khz']:+.1f} kHz")
    row("Grabación", f"{loc:%H:%M:%S} local · {r['niveles']['duracion_s'] // 60:.0f} min {r['niveles']['duracion_s'] % 60:.0f} s")
    sec("Qué emitió, según lo recibido")
    for k, v, col in _recibido(r): row(k, v, col)
    d.text((60, 1284), f"{perfil['indicativo']} · {C.grid_publico(perfil)} · {perfil.get('ciudad', '').split(',')[0]}", font=_fnt(30, True), fill=OR)
    d.text((60, 1322), "Foto y datos: SatNOGS DB (CC BY-SA 4.0). TLE y análisis propio." + (" Lecturas CW tentativas." if (r.get("kostka") or {}).get("cw") or r.get("cw_deriva") or (r.get("cw") or {}).get("analisis") else ""), font=_fnt(19), fill=MU)
    destino = Path(destino); destino.parent.mkdir(parents=True, exist_ok=True); im.save(destino); return destino
