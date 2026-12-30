# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Analisis completo de un pase de KOSTKA y carpeta de reporte para el equipo (no envia nada: lo envia el usuario)."""
import csv, datetime as dt, json, zipfile
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, resample_poly, sosfiltfilt, welch
from . import config as C, cw, kostka, kostka_debil, kostka_imagen, kostka_tm

NOMBRES = {"uptime_min": ("U", "Tiempo total encendido", "min"), "reinicios": ("R", "Reinicios del radio", ""),
           "temp_mcu_c": ("T", "Temperatura del microcontrolador", "°C"), "temp_pa_c": ("P", "Temperatura del amplificador", "°C")}
EN = {"uptime_min": "total uptime (min)", "reinicios": "radio resets", "temp_mcu_c": "MCU temperature (degC)", "temp_pa_c": "PA temperature (degC)"}


def leer_iq(ruta):
    """(fs, IQ complejo) de un WAV estereo I=izquierda Q=derecha, o None."""
    try:
        fs, q = wavfile.read(str(ruta), mmap=True)
    except Exception:
        return None
    if q.ndim != 2 or q.shape[1] != 2 or fs < 38400:
        return None
    return fs, q[:, 0].astype(np.float32) + 1j * q[:, 1].astype(np.float32)


def ancho_iq(fs, z):
    """Semiancho (Hz) hasta donde el IQ conserva su ruido de fondo. Detecta un filtro de canal estrecho."""
    n = min(len(z), int(fs * 60)); ini = (len(z) - n) // 2
    f, p = welch(np.asarray(z[ini:ini + n]), fs, nperseg=4096, return_onesided=False, average="median")
    o = np.argsort(f); f = f[o]; p = 10 * np.log10(p[o] + 1e-20)
    ref = np.median(p[(np.abs(f) > 1000) & (np.abs(f) < 3500)])
    anchos = []
    for signo in (1, -1):
        m = signo * f > 1000; fa = np.abs(f[m]); pa = p[m]; orden = np.argsort(fa); fa, pa = fa[orden], pa[orden]
        suave = np.convolve(pa, np.ones(9) / 9, "same"); cae = np.flatnonzero((suave < ref - 10) & (fa > 2000))
        anchos.append(float(fa[cae[0]]) if len(cae) else fs / 2)
    return min(anchos)


def doppler_por_muestra(tle, utc0, n, fs, f_hz, perfil):
    """Doppler (Hz, positivo = se recibe por encima) muestra a muestra, calculado con el TLE."""
    import ephem
    from . import sat
    o, _, _ = sat.observador(perfil); s = ephem.readtle(*tle); ts = np.arange(0, n / fs + 2.0, 1.0); fd = []
    for k in ts:
        o.date = utc0 + dt.timedelta(seconds=float(k)); s.compute(o); fd.append(-s.range_velocity / 299792458 * f_hz)
    return np.interp(np.arange(n) / fs, ts, fd)


def iq_centrado(fs, z, utc0, tle, perfil, rx, f_hz):
    """(IQ a 48 kS/s centrado en el satelite, Doppler por muestra o None)."""
    if fs != 48000:
        z = resample_poly(np.asarray(z), 48000, fs); fs = 48000
    z = np.asarray(z).astype(np.complex64); fd = None
    corregido = (rx or {}).get("doppler_correction")
    if corregido is not None and tle:
        fd = doppler_por_muestra(tle, utc0, len(z), fs, f_hz, perfil)
        if not corregido:                                      # IQ sin corregir: se corrige aqui
            z = (z * np.exp(-2j * np.pi * np.cumsum(fd) / fs)).astype(np.complex64)
    return z, fd


def senal_debil(fs, z, utc0, tle, perfil, rx, f_hz, log, progreso):
    """Prepara el IQ y lanza el decodificador de señal debil."""
    z, fd = iq_centrado(fs, z, utc0, tle, perfil, rx, f_hz)
    return kostka_debil.buscar(z, fd, log=log, progreso=progreso)


def campos_debil(r):
    """Une cada campo leido con su nombre, unidad y escala segun la documentacion de KOSTKA."""
    tipo = r["tipo"]; claves = [c["valor"] for c in r["campos"]]
    if tipo == "U":
        claves = (claves + ["?"] * 14)[:14]
    base = kostka.parsear_telemetria(",".join(claves))
    por_indice = base["campos"] if tipo == "U" else [None] + base["campos"]
    out = []
    for c in r["campos"]:
        d = por_indice[c["indice"]] if c["indice"] < len(por_indice) else None
        out.append({**c, "etiqueta": d["etiqueta"] if d else ("Tipo" if c["indice"] == 0 else f"Campo {c['indice'] + 1}"),
                    "unidad": d["unidad"] if d else "", "mostrado": d["valor"] if d else c["valor"]})
    return out


def analizar(x, ruta_iq, utc0, tle, perfil, carpeta_res, log=print, progreso=lambda p: None, rx=None, f_hz=436.87e6, debil_on=True, progreso_debil=lambda p: None):
    from . import sat
    avisos = []; iso = lambda t: t.isoformat(timespec="seconds")
    mensajes = kostka.decodificar_cw_completo(x)
    for k, m in enumerate(mensajes, 1):
        u = utc0 + dt.timedelta(seconds=m["t0"]); elev, _, _ = sat.en_instante(tle, u, perfil)
        m.update({"n": k, "utc": iso(u), "elev": round(elev)})
        if "uptime_min" in m["campos"]:
            m["arranque_estimado_utc"] = iso(kostka.arranque_estimado(u, m["campos"]["uptime_min"]))
        a = max(0, int((m["t0"] - 1) * 48000)); b = min(len(x), int((m["t1"] + 1) * 48000))
        if not m.get("deriva"):
            y = sosfiltfilt(butter(4, [m["tono_hz"] - 80, m["tono_hz"] + 80], "band", fs=48000, output="sos"), x[a:b])
            y = np.clip(y / (np.percentile(np.abs(y), 99.7) + 1e-12) * 0.85, -0.95, 0.95)
            w = carpeta_res / f"kostka_cw_{k}.wav"; cw.guardar_wav(y, w); m["audio"] = str(w.resolve().relative_to(C.DATOS.resolve())).replace("\\", "/")
        log(f"KOSTKA CW #{k}: {m['t0']:.0f}-{m['t1']:.0f} s, {m['wpm']} ppm, datos {m['campos'] or 'ninguno'}")
    progreso(0.3)

    iq = leer_iq(ruta_iq) if ruta_iq else None; ancho = None
    if iq:
        fs, z = iq; ancho = ancho_iq(fs, z); fuente = "IQ de banda base"
        if ancho < 7000:
            avisos.append(f"Tu IQ está filtrado: ya cae 10 dB a ±{ancho / 1000:.1f} kHz. La telemetría de 9600 baudios necesita al menos ±7 kHz (se recomienda un receptor de 20 kHz en total): "
                          "con esta grabación es muy difícil o imposible decodificarla. En el próximo pase no uses el modo CW 8k.")
        senal, es_iq = z, True
    else:
        fs, senal, es_iq, fuente = 48000, x, False, "audio"
        avisos.append("No hay archivo IQ. La telemetría de 9600 baudios solo puede salir de un audio de discriminador FM sin filtro de voz ni de-énfasis; "
                      "con audio en modo CW/USB o de un radio portátil lo normal es que no salga. Carga el ZIP completo de la captura SDR (incluye el IQ).")
    log(f"KOSTKA 9600 Bd: buscando tramas AX.25 G3RUH en el {fuente}…")
    unicas = kostka.decodificar_g3ruh(senal, fs, es_iq, progreso=lambda p: progreso(0.3 + 0.7 * p))
    tramas, otras, azar = kostka.clasificar_tramas(unicas, perfil.get("indicativo", ""))
    for f in tramas + otras:
        f["utc"] = iso(utc0 + dt.timedelta(seconds=f["t"]))
    log(f"KOSTKA 9600 Bd: {len(tramas)} trama(s) de OK0KST, {len(otras)} de otras estaciones, {azar} coincidencia(s) de CRC sin indicativo (descartadas)")
    baliza = [f for f in tramas if f["tipo"] == "baliza"]; digi = [f for f in tramas if f["tipo"] == "digipeater"]

    imagen = None
    if iq and ancho >= 7000:
        log("KOSTKA: buscando imágenes SSDV en el IQ…")
        try:
            z_c, _ = iq_centrado(iq[0], iq[1], utc0, tle, perfil, rx, f_hz)
            rel = lambda p: str(Path(p).resolve().relative_to(C.DATOS.resolve())).replace("\\", "/")
            imagen = kostka_imagen.analizar(z_c, Path(carpeta_res) / "KOSTKA_imagen", rel, log=log, progreso=progreso_debil)
            for i in (imagen or {}).get("imagenes", []):
                i["utc"] = iso(utc0 + dt.timedelta(seconds=i["segundo"]))
        except Exception as e:
            log(f"KOSTKA imagen: error {type(e).__name__}: {e}")
            avisos.append(f"La búsqueda de imágenes falló ({type(e).__name__}).")

    debil = None
    if debil_on and iq and not baliza and ancho >= 7000:
        log("KOSTKA: el decodificador normal no sacó balizas; empieza la lectura de señal débil (puede tardar entre 5 y 15 minutos)")
        try:
            debil = senal_debil(iq[0], iq[1], utc0, tle, perfil, rx, f_hz, log, progreso_debil)
            for r in debil["rafagas"]:
                u = utc0 + dt.timedelta(seconds=r["t"]); r["utc"] = iso(u); r["campos"] = campos_debil(r)
                r["elev"] = round(sat.en_instante(tle, u, perfil)[0])
            log(f"KOSTKA señal débil: {len(debil['rafagas'])} baliza(s) leída(s) sin CRC verificado, {debil['descartadas']} candidata(s) descartada(s)")
        except Exception as e:
            log(f"KOSTKA señal débil: error {type(e).__name__}: {e}")
            avisos.append(f"La lectura de señal débil falló ({type(e).__name__}).")
    return {"imagen": imagen, "debil": debil, "cw": mensajes, "tramas": tramas, "otras_tramas": otras, "crc_descartadas": azar, "fuente_9k6": fuente,
            "iq_semiancho_hz": None if ancho is None else round(ancho), "avisos": avisos,
            "qsl_paquetes": bool(baliza or digi), "n_balizas": len(baliza), "n_digi": len(digi)}


def _imagenes(k):
    return ((k or {}).get("imagen") or {}).get("imagenes") or []


def veredicto(k):
    if _imagenes(k):
        n = sum(i["paquetes"] for i in _imagenes(k))
        return f"KOSTKA: IMAGEN RECIBIDA ({n} paquetes con CRC)" + (f" + TRAMA AX.25 ({len(k['tramas'])})" if k["tramas"] else "")
    if k["tramas"]:
        return f"KOSTKA: TRAMA AX.25 DECODIFICADA ({len(k['tramas'])})"
    if (k.get("debil") or {}).get("rafagas"):
        return f"KOSTKA: TELEMETRÍA 9600 RECUPERADA SIN CRC ({len(k['debil']['rafagas'])} baliza(s), por confirmar)"
    if k["cw"]:
        n = max(len(m["campos"]) for m in k["cw"])
        return f"KOSTKA: BALIZA CW {'DECODIFICADA' if n == 4 else 'PARCIAL'} ({n}/4 datos)"
    return None


def resumen_md(k):
    L = ["", "## KOSTKA"]
    for m in k["cw"]:
        L.append(f"- CW #{m['n']} · {m['utc'][11:19]} UTC · elevación {m['elev']}° · {m['wpm']} ppm")
        L.append(f"  - lectura de ejemplo: `{m['texto_literal']}`")
        for c, v in _ordenados(m):
            L.append(f"  - {NOMBRES[c][0]} · {NOMBRES[c][1]}: **{f'{v} {NOMBRES[c][2]}'.strip()}** — {_confianza(m, c)}")
        if m.get("arranque_estimado_utc"):
            L.append(f"  - encendido total contado hacia atrás: {m['arranque_estimado_utc'].replace('T', ' ')} UTC (no descuenta apagados)")
    if not k["cw"]:
        L.append("- CW: no se reconoció la baliza")
    L.append(f"- Telemetría 9600 Bd ({k['fuente_9k6']}): {k['n_balizas']} baliza(s), {k['n_digi']} por digipeater")
    for f in k["tramas"]:
        L.append(f"  - {f['utc'][11:19]} UTC · {f['tipo']} · {f['origen']}>{f['destino']} · `{f['info_texto']}`")
        for c in (f.get("telemetria") or {}).get("campos", []):
            L.append(f"    - {c['etiqueta']}: {c['valor']} {c['unidad']}")
    for i in _imagenes(k):
        L.append(f"- Imagen SSDV n.º {i['id']} ({i['ancho']}×{i['alto']}) · {i['utc'][11:19]} UTC · {i['paquetes']} paquete(s) con CRC32 · "
                 f"{i['bloques']} de {i['total']} bloques · `{i['archivo']}` (lo gris no llegó)")
    L += resumen_debil(k)
    L += [f"- ⚠ {a}" for a in k["avisos"]]
    return L


def resumen_debil(k):
    d = k.get("debil")
    if not d:
        return []
    if not d["rafagas"]:
        return [f"- Señal débil: {d['candidatas']} ráfaga(s) candidata(s), ninguna se pudo leer"]
    L = ["", "### Lectura de señal débil (SIN CRC verificado, por confirmar)"]
    for r in d["rafagas"]:
        L.append(f"- {r['utc'][11:19]} UTC · elevación {r.get('elev', '?')}° · cabecera {r['puntaje_cabecera']} (indicativo falso {r['puntaje_indicativo_falso']})")
        L.append(f"  - `{r['texto']}`")
        for c in r["campos"]:
            L.append(f"    - {c['etiqueta']}: {c['mostrado']} {c['unidad']} — {c['confianza']} ({c['votos']}/{c['de']} lecturas)")
    for c in d["coherencia"]:
        L.append(f"- Contadores: avanzan {c['contador_s']} s y en tu grabación pasaron {c['grabacion_s']} s -> {'COINCIDE' if c['coincide'] else 'NO coincide'}")
    L.append("- El FCS se calcula dentro de la búsqueda: no demuestra que la lectura sea correcta.")
    return L


def _ordenados(m):
    return [(c, m["campos"][c]) for c in NOMBRES if c in m["campos"]]


def _confianza(m, c):
    d = m["detalle"][c]
    t = f"coincide en {d['lecturas']} de {d['de']} lecturas"
    if not d["literales"]:
        t += "; SOLO al recuperar un punto desvanecido (dudoso)"
    if c == "uptime_min" and m.get("u_inferida"):
        t += "; la letra U no se leyó limpia (se infiere por el formato)"
    return t


def _kiss(tramas):
    out = bytearray()
    for f in tramas:
        d = bytes.fromhex(f["hex"]).replace(b"\xdb", b"\xdb\xdd").replace(b"\xc0", b"\xdb\xdc")
        out += b"\xc0\x00" + d + b"\xc0"
    return bytes(out)


def crear_reporte(res, destino):
    """Carpeta (y ZIP) con el borrador del correo en ingles y los datos. Solo locator de 4 caracteres."""
    k = res.get("kostka")
    dr = ((k or {}).get("debil") or {}).get("rafagas") or []
    if not k or not (k["cw"] or k["tramas"] or dr or _imagenes(k)):
        return None
    destino = Path(destino); destino.mkdir(parents=True, exist_ok=True)
    for viejo in destino.iterdir():
        if viejo.is_file():
            viejo.unlink()
    perfil = C.cargar_perfil(); call = perfil.get("indicativo", ""); grid = C.grid_publico(perfil); e = res["estacion"]
    firma = (perfil.get("nombre") or "[your name]")
    ini = res["inicio_utc"][:19].replace("T", " ")
    if k["qsl_paquetes"]:
        asunto = f"KOSTKA AX.25 reception report - {call} - {ini[:10]}"
        intro = (f"I decoded {k['n_balizas']} beacon frame(s) and {k['n_digi']} digipeated frame(s), each with a valid CRC-16, and I am glad to send them to you. "
                 "If you issue QSL cards for packet reception, I would be happy to receive one.")
    elif dr:
        asunto = f"KOSTKA 9k6 reception report (no verified CRC) - {call} - {ini[:10]}"
        intro = ("I would like to share a partial reception of your 9k6 beacon. The signal was too weak for a standard decoder, so I used a soft-decision "
                 "sequence decoder. I do NOT have a frame with an independently verified CRC: please check the values below against your logs. "
                 "If you issue QSL cards and this kind of reception qualifies, I would be very happy to receive one.")
    elif _imagenes(k):
        asunto = f"KOSTKA SSDV image reception report - {call} - {ini[:10]}"
        intro = "I would like to share a reception of your SSDV image transmission. Every packet used passes its CRC-32."
    else:
        asunto = f"KOSTKA CW reception report - {call} - {ini[:10]}"
        intro = "I would like to share a reception of your CW beacon. I did not decode any AX.25 packet in this recording, so this is a CW report only."
    L = [f"SUBJECT: {asunto}", "", "Dear KOSTKA team,", "", intro, "", f"Station: {call}, locator {grid}", f"Radio: {e.get('radio', '')}   Antenna: {e.get('antena', '')}",
         f"Recording start: {ini} UTC   Frequency: {res['freq_mhz']:.3f} MHz", ""]
    for m in k["cw"]:
        L.append(f"CW beacon at {m['utc'][11:19]} UTC (elevation about {m['elev']} deg, about {round(m['wpm'])} WPM):")
        for c, v in _ordenados(m):
            d = m["detalle"][c]; nota = f"agreed in {d['lecturas']} of {d['de']} decoder settings"
            if not d["literales"]:
                nota += "; ONLY after recovering a faded dot - please treat as uncertain"
            if c == "uptime_min" and m.get("u_inferida"):
                nota += "; the letter U was not copied cleanly, inferred from your format"
            L.append(f"  - {EN[c]}: {v}  ({nota})")
    if k["cw"]:
        L += ["", "Method: my own software reads the audio with several filter and threshold settings and takes the majority value, using the published beacon format. It is not a blind copy."]
    if k["tramas"]:
        L += ["", "AX.25 frames (details in frames.csv and frames.kss, KISS format):"]
        L += [f"  - {f['utc'].replace('T', ' ')} UTC  {f['origen']}>{f['destino']}{(' via ' + ','.join(f['via'])) if f['via'] else ''}  {f['info_texto'][:90]}" for f in k["tramas"][:40]]
    if dr:
        L += ["", "9k6 beacons recovered by soft decision (no verified CRC; doubtful fields omitted):"]
        for r in dr:
            L.append(f"  - {r['utc'].replace('T', ' ')} UTC (elevation about {r.get('elev', '?')} deg): " + ",".join(c["valor"] for c in r["campos"] if c["confianza"] != "dudoso"))
            prob = [str(c["indice"] + 1) for c in r["campos"] if c["confianza"] == "probable"]
            if prob:
                L.append(f"    (less certain CSV positions: {', '.join(prob)})")
        for c in k["debil"]["coherencia"]:
            if c["coincide"]:
                L.append(f"  The uptime counters advance by {c['contador_s']} s; the bursts are {c['grabacion_s']:.1f} s apart in my recording.")
        L.append("  The FCS is computed inside the decoder search, so it is not evidence by itself.")
    if _imagenes(k):
        L += [""] + [f"SSDV image #{i['id']} ({i['ancho']}x{i['alto']}) at {i['utc'][11:19]} UTC: {i['paquetes']} packets with a valid CRC-32 "
                     f"(numbers {', '.join(map(str, i['numeros']))}), {i['bloques']} of {i['total']} blocks. Picture and packets attached." for i in _imagenes(k)]
    L += ["", "I can also send the audio or IQ recording if it is useful.", "", "73,", f"{firma} - {call}"]
    (destino / "email_draft_EN.txt").write_text("\n".join(L) + "\n", encoding="utf-8")
    if k["cw"]:
        with open(destino / "cw_beacon.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh); w.writerow(["utc", "field", "value", "agreeing_settings", "total_settings", "settings_without_recovery", "example_copy"])
            for m in k["cw"]:
                for c, v in m["campos"].items():
                    d = m["detalle"][c]; w.writerow([C.celda_csv(x) for x in (m["utc"], EN[c], v, d["lecturas"], d["de"], d["literales"], m["texto_literal"])])
    if dr:
        with open(destino / "weak_signal_fields_NO_CRC.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh); w.writerow(["utc", "position", "field_raw", "confidence", "agreeing_readings", "total_readings", "crc_verified"])
            for r in dr:
                for c in r["campos"]:
                    w.writerow([r["utc"], c["indice"] + 1, C.celda_csv(c["valor"]), {"firme": "high", "probable": "medium", "dudoso": "low"}[c["confianza"]], c["votos"], c["de"], "no"])
    if k["tramas"]:
        with open(destino / "frames.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh); w.writerow(["utc", "type", "source", "destination", "via", "info_text", "hex_without_crc"])
            for f in k["tramas"]:
                w.writerow([C.celda_csv(x) for x in (f["utc"], f["tipo"], f["origen"], f["destino"], " ".join(f["via"]), f["info_texto"], f["hex"])])
        (destino / "frames.kss").write_bytes(_kiss(k["tramas"]))
    if kostka_tm.bloques(res):
        (destino / "full_telemetry_EN.md").write_text(kostka_tm.markdown(res, "en"), encoding="utf-8")
        (destino / "telemetria_completa_ES.md").write_text(kostka_tm.markdown(res, "es"), encoding="utf-8")
    estado = ("SI: hay paquetes AX.25 verificados (CRC correcto e indicativo OK0KST). Puedes pedir la QSL de paquetes." if k["qsl_paquetes"]
              else "POR CONFIRMAR: hay lecturas de señal debil SIN CRC verificado. El borrador lo dice claramente y deja que el equipo decida; no las presentes como paquetes verificados." if dr
              else "TODAVIA NO: no hay paquetes AX.25 ni uso del digipeater en esta grabacion. El borrador es solo un reporte de CW y no pide esa QSL.")
    es = ["REPORTE PARA KOSTKA - LEEME", "", f"¿Cumple para la QSL de paquetes? {estado}", "",
          "Nada se ha enviado. Pasos:",
          "1. Revisa email_draft_EN.txt y compara los datos con tu audio.",
          "1b. telemetria_completa_ES.md es el informe de telemetria completo traducido (full_telemetry_EN.md es el mismo en ingles y va en el ZIP).",
          "2. Envialo tu al contacto oficial del equipo: pega el texto y adjunta los CSV (y frames.kss si existe).",
          "3. SatNOGS: para aportar como estacion necesitas crear tu cuenta y tu propia estacion (https://wiki.satnogs.org/Main_Page); la app no lo hace por ti ni sube datos.",
          "", "Avisos de esta grabacion:"] + [f"- {a}" for a in k["avisos"]]
    (destino / "LEEME_ES.txt").write_text("\n".join(es) + "\n", encoding="utf-8")
    with zipfile.ZipFile(destino / f"reporte_KOSTKA_{call}_{res['inicio_utc'][:10]}.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        for f in destino.iterdir():
            if f.suffix in (".csv", ".kss") or f.name in ("email_draft_EN.txt", "full_telemetry_EN.md"):
                zf.write(f, f.name)
        for i in _imagenes(k):
            img = C.DATOS / i["archivo"]
            for f in [img, *img.parent.glob(f"ssdv_img{i['id']:02d}_*.bin")]:
                zf.write(f, f.name)
    return destino
