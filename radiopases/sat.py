# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Datos de SatNOGS (cache local), busqueda de satelites, orbita, Doppler y proximos pases."""
import datetime as dt, json, math, time, urllib.request
import ephem
from . import config as C

_cache = {}
URL = {"satellites.json": "https://db.satnogs.org/api/satellites/?format=json",
       "transmitters.json": "https://db.satnogs.org/api/transmitters/?format=json",
       "tle.json": "https://db.satnogs.org/api/tle/?format=json"}


def _leer(nombre, forzar=False):
    p = C.REFS / nombre
    viejo = not p.exists() or time.time() - p.stat().st_mtime > 3 * 86400
    if forzar or viejo:
        try:
            p.write_bytes(urllib.request.urlopen(URL[nombre], timeout=120).read())
            _cache.pop(nombre, None); _cache.pop("_tle", None)
        except Exception:
            if not p.exists():
                raise RuntimeError(f"No hay datos de SatNOGS y no hay conexion ({nombre}).")
    if nombre not in _cache:
        _cache[nombre] = json.loads(p.read_text(encoding="utf-8"))
    return _cache[nombre]


def actualizar():
    for n in URL:
        _leer(n, True)
    return True


def base():
    sats = _leer("satellites.json"); txs = _leer("transmitters.json"); tles = _leer("tle.json")
    if "_tle" not in _cache:
        d = {}
        for t in tles:
            n = t.get("norad_cat_id")
            if n:
                d[int(n)] = (t["tle0"][2:] if t["tle0"].startswith("0 ") else t["tle0"], t["tle1"], t["tle2"])
        _cache["_tle"] = d
    return sats, txs, _cache["_tle"]


def norads_de(s):
    return [int(n) for n in (s.get("norad_follow_id"), s.get("norad_cat_id")) if n]


def tle_de(s, tles):
    for n in norads_de(s):
        if n in tles:
            return tles[n]
    return None


def epoca_tle(tle):
    """fecha UTC de los elementos orbitales (columnas 19-32 de la linea 1)"""
    yy = int(tle[1][18:20]); dia = float(tle[1][20:32])
    return dt.datetime(2000 + yy if yy < 57 else 1900 + yy, 1, 1) + dt.timedelta(days=dia - 1)


def numero_catalogo(campo):
    """Numero de catalogo de las columnas 3-7 de un TLE: clasico o alpha-5 (A0610 = 100610)."""
    c = campo.strip()
    if c[:1].isalpha():
        return ("ABCDEFGHJKLMNPQRSTUVWXYZ".index(c[0].upper()) + 10) * 10000 + int(c[1:])
    return int(c)


def tle_valido(tle, norads):
    """formato, suma de control, numero NORAD y que se pueda calcular: el TLE de un pass.json viene de un archivo externo"""
    try:
        for k, linea in enumerate(tle[1:], 1):
            n = numero_catalogo(linea[2:7])
            # HJ8MEC Radio escribe 99999 cuando el numero real no cabe en el TLE (va en satellite.norad)
            suyo = n in norads or (n == 99999 and max(norads) > 99999)
            suma = sum(int(c) if c in "0123456789" else (1 if c == "-" else 0) for c in linea[:68]) % 10
            if len(linea) != 69 or not linea.isascii() or not linea.startswith(f"{k} ") or not suyo or linea[68] != str(suma):
                return False
        s = ephem.readtle(*tle); s.compute(epoca_tle(tle))
        return 100e3 < s.elevation < 60000e3
    except Exception:
        return False


def tle_de_pase(pj, norads):
    """TLE que SATCOM Tracker guarda en el pass.json, si es de este satelite y es valido; si no, None"""
    t = pj.get("tle") if isinstance(pj, dict) else None
    if not isinstance(t, dict) or not all(isinstance(t.get(k), str) for k in ("line1", "line2")):
        return None
    tle = (str(t.get("name") or "SAT")[:24], t["line1"].rstrip(), t["line2"].rstrip())
    return tle if tle_valido(tle, norads) else None


def elegir_tle(tle_ref, pj, norads, utc0):
    """(tle, datos): entre las referencias de la app y el pass.json usa el de fecha mas cercana a la grabacion"""
    opciones = [(t, f) for t, f in ((tle_ref, "referencias de la app"), (tle_de_pase(pj, norads), "pass.json de la grabación")) if t]
    if not opciones:
        return None, None
    tle, fuente = min(opciones, key=lambda o: abs((utc0 - epoca_tle(o[0])).total_seconds()))
    ep = epoca_tle(tle)
    return tle, {"fuente": fuente, "epoca_utc": ep.isoformat(timespec="seconds"), "edad_dias": round((utc0 - ep).total_seconds() / 86400, 1)}


def buscar_satelite(norad):
    sats, txs, tles = base()
    s = next((s for s in sats if norad in norads_de(s)), None)
    if not s:
        raise ValueError(f"NORAD {norad} no esta en SatNOGS")
    return s, [t for t in txs if t["sat_id"] == s["sat_id"] and t.get("downlink_low")], tle_de(s, tles)


def buscar(q, limite=25):
    """Busca por nombre o NORAD. Devuelve satelites con transmisores y TLE (frecuencias en MHz)."""
    sats, txs, tles = base(); q = (q or "").strip().lower(); por_sat = {}
    for t in txs:
        if t.get("downlink_low") and t.get("alive", True):
            por_sat.setdefault(t["sat_id"], []).append(t)
    out = []
    for s in sats:
        if s.get("status") in ("re-entered", "future"):
            continue
        if q and q not in s["name"].lower() and q not in " ".join(map(str, norads_de(s))):
            continue
        if s["sat_id"] not in por_sat or not tle_de(s, tles):
            continue
        out.append({"nombre": s["name"], "norad": norads_de(s)[0], "estado": s.get("status"),
                    "tx": [{"mhz": round(t["downlink_low"] / 1e6, 4), "modo": t.get("mode"), "baud": t.get("baud"), "desc": t.get("description")}
                           for t in sorted(por_sat[s["sat_id"]], key=lambda t: t["downlink_low"])][:14]})
    out.sort(key=lambda r: (r["nombre"].lower() != q, r["nombre"].lower()))
    return out[:limite]


def observador(perfil):
    lat, lon = C.grid_a_latlon(perfil["grid"]); o = ephem.Observer()
    o.lat, o.lon, o.elevation = str(lat), str(lon), float(perfil.get("altitud_m", 0)); o.pressure = 0
    return o, lat, lon


def tabla_orbita(tle, utc0, dur, f_sat_hz, f_sint_hz, perfil, paso_s=30):
    o, _, _ = observador(perfil); s = ephem.readtle(*tle); filas = []; mejor = (-99, 0)
    for k in list(range(0, int(dur), paso_s)) + [dur]:
        o.date = utc0 + dt.timedelta(seconds=float(k)); s.compute(o)
        el = math.degrees(s.alt); dop = -s.range_velocity / 299792458 * f_sat_hz
        filas.append({"t": round(k, 1), "elev": round(el, 1), "az": round(math.degrees(s.az)), "dist_km": round(s.range / 1e3),
                      "doppler_khz": round(dop / 1e3, 2), "desfase_khz": round((f_sat_hz + dop - f_sint_hz) / 1e3, 1)})
        if el > mejor[0]:
            mejor = (el, k)
    o.date = utc0 - dt.timedelta(minutes=30)
    try:
        p = o.next_pass(s)
        paso = {"aos": ephem.Date(p[0]).datetime(), "tca": ephem.Date(p[2]).datetime(), "los": ephem.Date(p[4]).datetime(), "max_el": math.degrees(p[3])}
    except Exception:
        paso = None
    return filas, mejor, paso


def en_instante(tle, utc, perfil):
    """(elevacion, distancia_km, azimut) del satelite en un instante UTC."""
    o, _, _ = observador(perfil); s = ephem.readtle(*tle); o.date = utc; s.compute(o)
    return math.degrees(s.alt), s.range / 1e3, math.degrees(s.az)


def vecinos(sat, f_sint_hz, utc0, dur, perfil, ancho_hz=30e3):
    """Otros satelites que transmiten cerca de la sintonia y estaban visibles durante la grabacion."""
    sats, txs, tles = base(); o, _, _ = observador(perfil); out = []
    for t in txs:
        f0 = t.get("downlink_low") or 0
        if abs(f0 - f_sint_hz) > ancho_hz or t["sat_id"] == sat["sat_id"]:
            continue
        so = next((q for q in sats if q["sat_id"] == t["sat_id"]), None)
        if not so or so.get("status") in ("re-entered", "dead", "future"):
            continue
        tl = tle_de(so, tles)
        if not tl:
            continue
        e = ephem.readtle(*tl); m = (-99, 0, 0)
        try:
            for k in range(0, int(dur), 15):
                o.date = utc0 + dt.timedelta(seconds=float(k)); e.compute(o)
                el = math.degrees(e.alt)
                if el > m[0]:
                    m = (el, k, f0 - e.range_velocity / 299792458 * f0 - f_sint_hz)
        except ValueError:
            continue
        if m[0] > 0:
            out.append({"nombre": so["name"], "norad": norads_de(so)[0], "mhz": round(f0 / 1e6, 4), "modo": t.get("mode"),
                        "baud": t.get("baud"), "elev_max": round(m[0], 1), "desfase_khz": round(m[2] / 1e3, 1), "_tx": t})
    out.sort(key=lambda r: -r["elev_max"])
    return out


ORBITA_MUY_BAJA = 16.0                  # vueltas por dia (unos 270 km o menos): el roce cambia la orbita en horas


def aviso_orbita(tle):
    """Texto de aviso si el satelite esta en orbita muy baja (movimiento medio del TLE); si no, None."""
    if float(tle[2][52:63]) < ORBITA_MUY_BAJA:
        return None
    edad = (dt.datetime.utcnow() - epoca_tle(tle)).total_seconds() / 86400
    return (f"órbita muy baja, puede reingresar pronto; datos orbitales de hace {max(edad, 0):.1f} días. "
            "Pulsa «Actualizar datos de SatNOGS» antes de cada pase: los horarios pueden fallar.")


def proximos_pases(norads, horas, perfil, min_elev=10.0):
    o, _, _ = observador(perfil); ahora = dt.datetime.utcnow(); res = []
    for n in norads:
        try:
            s, tx, tle = buscar_satelite(int(n))
        except Exception:
            continue
        if not tle:
            continue
        e = ephem.readtle(*tle); o.date = ahora; fin = ahora + dt.timedelta(hours=horas)
        try:
            while True:
                p = o.next_pass(e)
                if p[0] is None or ephem.Date(p[0]).datetime() > fin:
                    break
                if math.degrees(p[3]) >= min_elev:
                    res.append({"nombre": s["name"], "norad": int(n), "aviso": aviso_orbita(tle), "aos": ephem.Date(p[0]).datetime().isoformat(),
                                "tca": ephem.Date(p[2]).datetime().isoformat(), "los": ephem.Date(p[4]).datetime().isoformat(),
                                "elev_max": round(math.degrees(p[3]), 1), "az_aos": round(math.degrees(p[1])), "az_los": round(math.degrees(p[5]))})
                o.date = p[4] + ephem.minute
        except Exception:
            continue
    res.sort(key=lambda r: r["aos"])
    return res
