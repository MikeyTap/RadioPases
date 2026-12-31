# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Orquestador: analiza una grabacion de un pase de principio a fin y deja todo ordenado en datos/capturas/."""
import csv, datetime as dt, json, re, shutil, subprocess
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.signal import spectrogram
from . import universal, voz_fm, marina, audio, config as C, cw, cwglide, cubebel, digital, entrada, funcube, geoscan, hades, iq_generico, kostka, kostka_pase, informe, melodia, sat, canvas, sstv, sstv_debil, tmicrosat, optisat, fm_ventanas, usp, so127, origami, camsat, nightjar, lrpt, ootb, uvsq, arica2
from .audio import leer_iq

FS = audio.FS


def _rel(p):
    return str(Path(p).resolve().relative_to(C.DATOS.resolve())).replace("\\", "/")


def _espectrograma(x, ruta, titulo, tabla, f_sat, f_sint, tle, utc0, perfil, cortes, sstv_t, cw_f):
    f, t, S = spectrogram(x, FS, nperseg=2048, noverlap=1024, mode="psd"); db = 10 * np.log10(S + 1e-14)
    b = (f >= 300) & (f < 5000); P = S[b] + 1e-14; flat = np.exp(np.log(P).mean(0)) / P.mean(0)
    fig, ax = plt.subplots(4, 1, figsize=(16, 12), sharex=True, gridspec_kw={"height_ratios": [3, 1, 1, 1]})
    ax[0].imshow(db, origin="lower", aspect="auto", extent=[0, t[-1], 0, FS / 2], cmap="magma", vmin=np.percentile(db, 5), vmax=np.percentile(db, 99.7))
    ax[0].set_ylim(0, 8000); ax[0].set_ylabel("Hz (audio)"); ax[0].set_title(titulo)
    for a, bb in sstv_t:
        ax[0].axvspan(a, bb, color="cyan", alpha=.12); ax[0].text(a, 7600, "SSTV", color="cyan", size=9)
    if cw_f:
        ax[0].axhline(cw_f, color="lime", lw=.6, alpha=.6)
    ts = [r["t"] for r in tabla]
    ax[1].plot(ts, [r["elev"] for r in tabla], color="tab:orange"); ax[1].axhline(0, color="k", lw=.5); ax[1].set_ylabel("elevacion (°)"); ax[1].grid(alpha=.3)
    ax[2].plot(ts, [r["desfase_khz"] for r in tabla], color="tab:orange"); ax[2].axhspan(-6, 6, color="gray", alpha=.15)
    ax[2].set_ylim(-25, 25); ax[2].set_ylabel("desfase vs\nsintonia (kHz)"); ax[2].grid(alpha=.3)
    ax[3].plot(t, np.convolve(flat, np.ones(11) / 11, "same"), "k", lw=.7); ax[3].set_ylabel("planitud\n(0.25 = ruido)"); ax[3].grid(alpha=.3)
    for k in cortes:
        for q in ax:
            q.axvline(k, color="lime", lw=.5, ls="--", alpha=.6)
    ax[3].set_xlabel("segundos desde el inicio")
    plt.tight_layout(); plt.savefig(ruta, dpi=75); plt.close()


def analizar(ruta_audio, norad, freq_mhz, nombre=None, inicio_local=None, cw_freq=None, digital_on=False, log=print, progreso=lambda p, m="": None, inicio_zona="local"):
    perfil = C.cargar_perfil(); ruta_audio = Path(ruta_audio)
    if str(perfil.get("grid", "")).strip().upper() == C.PERFIL_BASE["grid"]:        # con JJ00 todo saldria "bajo el horizonte"
        raise ValueError("Primero configura tu estación en la pestaña Perfil: indicativo, grid locator y diferencia con UTC. "
                         "Sin tu ubicación no se puede saber si el satélite se veía.")
    progreso(0.02, "Hora de inicio")
    utc0, fuente = audio.hora_inicio(ruta_audio, perfil, inicio_local, inicio_zona)
    if utc0 is None:
        raise ValueError("No pude saber la hora de inicio. Indica la hora local de inicio (AAAA-MM-DD HH:MM:SS) en el formulario.")
    loc0 = utc0 + dt.timedelta(hours=float(perfil["utc_offset_h"]))
    log(f"Inicio {loc0:%Y-%m-%d %H:%M:%S} local = {utc0:%H:%M:%S} UTC ({fuente})")
    aviso_hora = ""
    if inicio_local:                                   # la hora escrita a mano manda, pero avisamos si el nombre del archivo dice otra cosa
        nom = audio.hora_en_nombre(ruta_audio.name, float(perfil["utc_offset_h"]))
        if nom:
            dif = (loc0 - nom).total_seconds()
            if abs(dif) > 90:
                aviso_hora = (f"El nombre del archivo indica inicio {nom:%H:%M:%S} local y escribiste {loc0:%H:%M:%S} ({dif / 60:+.1f} min). "
                              "Elevación, Doppler y ventana de sintonía se calcularon con la hora que escribiste: si la grabación empezó a la del archivo, déjala en blanco.")
                log("AVISO: " + aviso_hora)
    s, txs, tle_ref = sat.buscar_satelite(int(norad))
    tle, tle_info = sat.elegir_tle(tle_ref, audio.datos_pase(ruta_audio), {int(norad), *sat.norads_de(s)}, utc0)
    if not tle:
        raise ValueError(f"No hay TLE para {s['name']}. Usa 'Actualizar datos de SatNOGS'.")
    dist = abs(tle_info["edad_dias"])
    log(f"TLE: {tle_info['fuente']}, fecha {tle_info['epoca_utc'][:16]} UTC ({dist:.1f} días de la grabación)"
        + (". AVISO: están lejos de la fecha; elevación, Doppler y comparación GPS pueden tener error." if dist > 3 else ""))
    nombre = nombre or s["name"]; seguro = re.sub(r"[^A-Za-z0-9._-]+", "-", nombre)
    es_mt = lrpt.es_meteor(norad, nombre)           # Meteor-M: imagenes LRPT desde la I/Q ancha
    f_nom = lrpt.frecuencia_en_nombre(ruta_audio.name)
    if es_mt and f_nom and abs(f_nom - float(freq_mhz)) > 0.02:     # el nombre lo pone el grabador: es la sintonia real
        log(f"AVISO: el nombre del archivo dice {f_nom:.3f} MHz y en el formulario hay {float(freq_mhz):.3f}: uso la del archivo")
        freq_mhz = f_nom
    f_sint = float(freq_mhz) * 1e6
    tx_ref = min(txs, key=lambda t: abs(t["downlink_low"] - f_sint)) if txs else None
    f_sat = tx_ref["downlink_low"] if tx_ref else f_sint
    carpeta = C.CAPTURAS / f"{loc0:%Y-%m-%d_%H%M}_{seguro}"; (carpeta / "audio").mkdir(parents=True, exist_ok=True)
    res_dir = carpeta / "resultados"; res_dir.mkdir(exist_ok=True)
    # I/Q de SDR guardada como WAV estereo (otra tasa, o sin "IQ" en el nombre): sin esto se leeria como audio
    ruta_original = ruta_audio
    if not es_mt and entrada.es_iq_estereo(ruta_audio):
        log("El archivo es una I/Q de SDR: se convierte a 48 kHz para analizarla")
        progreso(0.02, "Convirtiendo la I/Q a 48 kHz")
        ruta_audio = entrada.iq_a_48k(ruta_audio, carpeta / "audio")
    destino = carpeta / "audio" / ruta_audio.name
    if ruta_audio.resolve() != destino.resolve():
        shutil.copy2(ruta_audio, destino)
    es_kos = kostka.es_kostka(norad, nombre); es_fc = funcube.es_funcube(norad, nombre); num_tm = tmicrosat.modelo(norad, nombre); es_tm = num_tm == 1; es_tm2 = num_tm == 2
    es_opt = optisat.es_optisat(norad, nombre)
    es_nj = nightjar.es_nightjar(norad, nombre)        # NIGHTJAR: paquetes 4800 desde la IQ
    es_cb = cubebel.es_cubebel2(norad, nombre)         # CubeBel-2: balizas 9600 desde la IQ
    es_uv = uvsq.es_uvsq(norad, nombre)                # UVSQ-SAT NG: paquetes BPSK desde la IQ
    es_ar = arica2.es_arica2(norad, nombre)            # ARICA-2: baliza en Morse desde la IQ; ademas intenta la ruta generica
    es_ma = marina.es_marina(norad, nombre)            # MARINA: baliza en Morse y telemetria 9600, desde la IQ
    es_datos = es_fc or es_tm or es_opt or es_nj or es_cb or es_uv or es_ma     # satelites de datos: no tiene sentido buscar SSTV, CW ni melodias
    es_ob = ootb.es_ootb(norad, nombre)               # Out of the Box: paquetes 9600 y melodia, desde la IQ
    num_gs = geoscan.es_geoscan(norad, nombre)          # Geoscan: paquetes ademas de baliza CW, asi que lo demas se busca igual
    num_usp = usp.es_usp(norad, nombre)                # USP (Luca-1): telemetria 9600 y tambien SSTV, asi que lo demas se busca igual
    num_so = so127.es_so127(norad, nombre)             # SO-127 (HADES-SA): imagenes SSDV por FSK 800 Bd, solo desde la IQ
    num_or = origami.es_origami(norad, nombre)        # FO-126: baliza CW (portadora) que solo se ve en la IQ
    num_cs = camsat.es_camsat(norad, nombre)         # CAS-2T: baliza CW que deriva; se lee desde la IQ
    num_hd = hades.es_hades(norad, nombre)           # UNNE-1B y HADES-L: FSK de AMSAT EA, desde la IQ
    # cualquier otro satelite FSK/GMSK con perfil: ruta generica desde la IQ
    es_cv = canvas.es_canvas(norad, nombre)            # CANVAS: balizas GMSK 9600 desde la IQ
    dedicado = es_cv or es_kos or es_datos or es_tm2 or num_gs or num_so or num_hd or num_or or num_cs or es_mt or es_ob
    pares_iq = []
    if not dedicado:
        ns = sat.norads_de(s); perfiles_iq = digital.perfiles_existentes(ns)
        if not perfiles_iq and C.GRSAT:
            g = digital.generar_perfil(nombre, ns[0], txs, str(res_dir / "perfil_generado.yml"), f_sint)
            perfiles_iq = [g] if g else []
        pares_iq = iq_generico.utiles(perfiles_iq, f_sat)
    pj = audio.datos_pase(ruta_audio)
    senal = pj.get("captured_signal") or pj.get("selected_signal") or {}
    es_sstv = str(senal.get("kind") or "").upper() == "SSTV"     # pase de SSTV: la IQ sirve si el audio no alcanza
    ruta_iq = None if es_mt else entrada.iq_de(ruta_audio)
    es_fm = voz_fm.es_repetidor(senal, freq_mhz)        # repetidor FM de voz: se limpian las voces desde la IQ
    pref = re.sub(r"_(audio_raw|audio_clean|audio_desde_IQ)$", "", ruta_audio.stem, flags=re.I)
    for extra in [ruta_iq, ruta_original.with_name(re.sub(r"_(audio_raw|audio_clean|audio_desde_IQ)$", "", ruta_original.stem, flags=re.I) + "_pass.json")]:     # viajan con la captura, para poder re-analizar
        if extra and extra.is_file() and extra.resolve() != (carpeta / "audio" / extra.name).resolve():
            shutil.copy2(extra, carpeta / "audio" / extra.name)
    if ruta_iq:
        ruta_iq = carpeta / "audio" / ruta_iq.name
        if ruta_iq.resolve() == destino.resolve():      # cargaron solo el IQ: se deriva el audio (parte real = USB)
            iqd = leer_iq(ruta_iq)
            if iqd and iqd[0] == FS:
                y = iqd[1].real.astype(np.float64); y /= np.abs(y).max() + 1e-9
                destino = carpeta / "audio" / (re.sub(r"_?baseband.*$", "", ruta_iq.stem, flags=re.I) + "_audio_desde_IQ.wav"); cw.guardar_wav(y * 0.9, destino)
    iqd = leer_iq(ruta_iq) if (es_tm2 or es_opt) and ruta_iq else None
    tm2_iq = bool(iqd and iqd[0] == FS); del iqd          # T.MicroSat-2 manda melodia Y datos: con IQ no se busca SSTV ni CW
    sin_voz = es_datos or tm2_iq or es_mt
    progreso(0.05, "Leyendo audio")
    x = audio.leer(destino); niv = audio.niveles(x); dur = niv["duracion_s"]
    if dur < 3:
        raise ValueError(f"La grabación dura {dur:.1f} s: es demasiado corta para analizarla.")
    log(f"Audio {dur:.0f} s · pico {niv['pico_dbfs']} dBFS · RMS {niv['rms_dbfs']} dBFS")
    tabla, mejor, paso = sat.tabla_orbita(tle, utc0, dur, f_sat, f_sint, perfil)
    visible = mejor[0] > 0
    log(f"{nombre}: elevacion maxima en la grabacion {mejor[0]:.1f}° " + ("(visible)" if visible else "(BAJO EL HORIZONTE: no pudo recibirse)"))
    vec = sat.vecinos(s, f_sint, utc0, dur, perfil); cortes = [c for c in audio.cortes_memoria(x) if c < dur - 15]
    res = {"id": carpeta.name, "nombre": nombre, "norad": int(norad), "freq_mhz": float(freq_mhz), "inicio_utc": utc0.isoformat(), "inicio_local": loc0.isoformat(),
           "fuente_hora": fuente, "tle": tle_info, "niveles": niv, "visible": visible, "elev_max": round(mejor[0], 1), "orbita": tabla,
           "paso": {k: (v.isoformat() if hasattr(v, "isoformat") else round(v, 1)) for k, v in (paso or {}).items()},
           "vecinos": [{k: v for k, v in r.items() if k != "_tx"} for r in vec[:6]], "cortes_memoria": cortes,
           "transmisores": [{"mhz": round(t["downlink_low"] / 1e6, 4), "modo": t.get("mode"), "baud": t.get("baud"), "desc": t.get("description")} for t in txs],
           "estacion": {"indicativo": perfil["indicativo"], "grid": C.grid_publico(perfil), "radio": C.radio_activo(perfil), "antena": C.antena_activa(perfil),
                        "cable_m": perfil.get("cable_m", ""), "grabador": perfil.get("grabador", "")},
           "audio": _rel(destino), "aviso_hora": aviso_hora, "sstv": [], "melodias": [], "cw": {"candidatos": [], "analisis": None}, "cw_deriva": [], "digital": {}, "archivos": {}, "avisos_datos": []}

    pj = audio.datos_pase(ruta_audio); rx = pj.get("receiver") or {}
    if rx:                                             # grabado con SDR: el radio del perfil no aplica
        res["estacion"]["radio"] = "SDR " + (str(pj.get("sdr_model") or "RTL-SDR")) + (f" ({rx['mode']})" if rx.get("mode") else "")
        res["estacion"]["antena"] = (pj.get("station") or {}).get("antenna") or res["estacion"]["antena"]

    # ---------------- SSTV
    if es_mt:
        cortes = res["cortes_memoria"] = []
        progreso(0.1, "Meteor: imagen LRPT")
        if not lrpt.es_iq(destino):
            aviso = ("Para decodificar Meteor hace falta la grabación I/Q ancha del SDR (WAV estéreo de 140 kHz o más, "
                     "como *_137900kHz_160ksps.wav). El audio FM no sirve.")
            res["avisos_datos"].append(aviso); log("AVISO: " + aviso)
        else:
            az0, az1 = tabla[0]["az"], tabla[-1]["az"]
            norte = np.cos(np.radians(az1)) > np.cos(np.radians(az0))         # de sur a norte: la imagen sale al reves
            try:
                d = lrpt.decodificar(destino, res_dir / "Meteor", rotar=bool(norte), log=log,
                                     progreso=lambda p: progreso(0.1 + 0.72 * p, f"Meteor LRPT: {p * 100:.0f} % (varios minutos, no cierres la app)"))
                d["imagenes"] = [_rel(Path(v)) for v in d["imagenes"]]
                res["meteor"] = d
                if d["motivo"]:
                    res["avisos_datos"].append("Meteor: " + d["motivo"]); log("Meteor: " + d["motivo"])
            except Exception as e:
                res["avisos_datos"].append(f"Meteor: la decodificación falló ({e})"); log(f"Meteor: error {e}")

    progreso(0.12, "Buscando SSTV (Robot 36)")
    segs = [] if es_mt else sstv.detectar(x, progreso=lambda p: progreso(0.12 + 0.35 * p, "Buscando SSTV"))
    sstv_t = []
    iq_sstv = None                                              # I/Q del pase SSTV: ayuda con las imágenes ruidosas
    if segs and not ruta_iq and not es_mt:                     # cualquier satélite: la I/Q junto al audio ayuda
        ruta_iq = entrada.iq_de(ruta_audio)
    if (es_sstv or segs) and ruta_iq and not es_mt:
        try:
            iqd = leer_iq(ruta_iq)
            if iqd and iqd[0] == FS:
                iq_sstv = iqd[1].astype(np.complex64)
            del iqd
        except Exception as e:
            log(f"SSTV: no se pudo leer la I/Q ({e})")
    for k, (a, b, z) in enumerate(segs):
        r = sstv.decodificar_tramo(x, a, b)
        if not r or r["lineas_ok"] < 12:
            continue
        pref = f"sstv_{k + 1}"; files, nrep = sstv.guardar_imagenes(r, res_dir / "sstv", pref)
        con_iq = False
        if iq_sstv is not None and r["lineas_ok"] / sstv.LINEAS < 0.85:      # con ruido: brillo y color desde la I/Q
            try:
                progreso(0.46, "SSTV: mejorando la imagen con la I/Q")
                mj = sstv_debil.mejorar(iq_sstv, r)
                if mj:
                    propios = sstv_debil.guardar_imagenes(mj, res_dir / "sstv", f"{pref}_iq")
                    files.update({kk: propios[kk] for kk in ("color", "gris", "mejorada_640", "publicar")})
                    r["lineas_ok"] = max(r["lineas_ok"], mj["lineas_ok"]); con_iq = True
                    log(f"SSTV #{k + 1}: color y brillo mejorados con la I/Q")
            except Exception as e:
                log(f"SSTV #{k + 1}: no se pudo mejorar con la I/Q ({e})")
        u_ini = utc0 + dt.timedelta(seconds=r["t_inicio"]); u_fin = utc0 + dt.timedelta(seconds=r["t_fin"])
        e1, d1, _ = sat.en_instante(tle, u_ini, perfil); e2, d2, _ = sat.en_instante(tle, u_fin, perfil)
        mejorado = audio.exportar_filtrado(destino, res_dir / f"mejorado_SSTV_{k + 1}.wav", hp=900, lp=2600, ganancia_db=6, ss=r["t_inicio"] - 6, dur=r["t_fin"] - r["t_inicio"] + 12)
        pct = r["lineas_ok"] / sstv.LINEAS
        res["sstv"].append({"n": k + 1, "t_inicio": round(r["t_inicio"], 1), "t_fin": round(r["t_fin"], 1), "utc_ini": u_ini.isoformat(), "utc_fin": u_fin.isoformat(),
                            "lineas_ok": r["lineas_ok"], "lineas_total": sstv.LINEAS, "pct": round(pct, 2), "clase": sstv.clasificar(pct), "z": round(r["z"], 1),
                            "elev_ini": round(e1), "elev_fin": round(e2), "dist_ini_km": round(d1), "dist_fin_km": round(d2), "reparadas": nrep,
                            "archivos": {kk: _rel(v) for kk, v in files.items()}, "audio_mejorado": _rel(mejorado), "t_audio_ini": max(0, round(r["t_inicio"] - 6, 1)),
                            **({"con_iq": True} if con_iq else {})})
        sstv_t.append((r["t_inicio"], r["t_fin"]))
        log(f"SSTV #{k + 1}: {r['lineas_ok']}/240 lineas claras ({sstv.clasificar(pct)}), {u_ini:%H:%M:%S}-{u_fin:%H:%M:%S} UTC, elevacion {e1:.0f}°→{e2:.0f}°")

    # ---------------- SSTV muy débil, desde la I/Q (solo si el pase era de SSTV)
    if iq_sstv is not None and not any(q["pct"] >= 0.5 for q in res["sstv"]):
        try:
                progreso(0.47, "SSTV débil: buscando en la I/Q (puede tardar unos minutos)")
                z = iq_sstv
                flojas = 0
                for d in sstv_debil.buscar(z, log=log, saltar=sstv_t, progreso=lambda p: progreso(0.47 + 0.05 * p, "SSTV débil: buscando")):
                    if d["rgb"] is None:
                        flojas += 1; continue
                    k = len(res["sstv"]) + 1
                    files = sstv_debil.guardar_imagenes(d, res_dir / "sstv", f"sstv_{k}_iq")
                    u_ini = utc0 + dt.timedelta(seconds=d["t_inicio"]); u_fin = utc0 + dt.timedelta(seconds=d["t_fin"])
                    e1, d1, _ = sat.en_instante(tle, u_ini, perfil); e2, d2, _ = sat.en_instante(tle, u_fin, perfil)
                    ini_aud = max(0.0, d["t_inicio"] - 6)
                    mejorado = res_dir / f"mejorado_SSTV_{k}.wav"
                    cw.guardar_wav(sstv_debil.audio_limpio(z, ini_aud, d["t_fin"] + 6, d["fc"]), mejorado)
                    pct = d["lineas_ok"] / sstv.LINEAS
                    res["sstv"].append({"n": k, "t_inicio": round(d["t_inicio"], 1), "t_fin": round(d["t_fin"], 1), "utc_ini": u_ini.isoformat(), "utc_fin": u_fin.isoformat(),
                                        "lineas_ok": d["lineas_ok"], "lineas_total": sstv.LINEAS, "pct": round(pct, 2), "clase": "debil", "z": d["puntuacion"], "metodo": "iq",
                                        "elev_ini": round(e1), "elev_fin": round(e2), "dist_ini_km": round(d1), "dist_fin_km": round(d2), "reparadas": 0,
                                        "archivos": {kk: _rel(v) for kk, v in files.items()}, "audio_mejorado": _rel(mejorado), "t_audio_ini": round(ini_aud, 1)})
                    sstv_t.append((d["t_inicio"], d["t_fin"]))
                if flojas:
                    res["avisos_datos"].append(f"SSTV: se oyeron {flojas} transmisión(es) más, demasiado débiles para armar la imagen.")
        except Exception as e:
            res["avisos_datos"].append(f"SSTV débil: la lectura desde la I/Q falló ({e})"); log(f"SSTV débil: error {e}")

    # ---------------- CW
    progreso(0.55, "Buscando CW")
    cw_f = None
    if cw_freq or not (res["sstv"] or sin_voz):
        cands = cw.buscar(x, forzar_freq=cw_freq if cw_freq else None)
        res["cw"]["candidatos"] = [{k: v for k, v in r.items() if k != "lista_marcas"} for _, _, r in cands[:3]]
        if cw_freq and cands:
            a, r = cands[0][1], cands[0][2]; cw_f = r["freq"]
            cw.guardar_wav(a, res_dir / "CW_limpio.wav")
            audio.exportar_filtrado(destino, res_dir / "CW_filtrado_amplificado.wav", banda_f=r["freq"], banda_w=60, ganancia_db=20)
            res["cw"]["analisis"] = r
            res["archivos"]["cw_limpio"] = _rel(res_dir / "CW_limpio.wav")
            log(f"CW en {r['freq']:.0f} Hz: {r['marcas']} marcas, ~{r['wpm']} ppm, lectura tentativa '{r['texto']}' (confianza {r['confianza']})")
        elif not cw_freq and res["cw"]["candidatos"]:
            log("Posibles tonos intermitentes (revisalos): " + ", ".join(f"{c['freq']:.0f} Hz" for c in res["cw"]["candidatos"]))

    # ---------------- baliza CW cuyo tono deriva (sintonia sin corregir Doppler): cw.py solo ve tonos fijos
    progreso(0.58, "Buscando CW con deriva")
    try:
        for k, g in enumerate([] if sin_voz else cwglide.buscar(x)):
            tt, ff = g.pop("_traza"); a0 = max(0.0, g["t0"] - 2); b0 = min(len(x) / FS, g["t1"] + 2)
            y = cwglide.bajar_tono(x, (tt, ff), a0, b0)
            wl = res_dir / f"cw_deriva_{k + 1}_tono_fijo.wav"; cw.guardar_wav(y, wl); mp = wl.with_suffix(".mp3")
            subprocess.run([C.FFMPEG, "-y", "-loglevel", "error", "-i", str(wl), "-b:a", "160k", str(mp)])
            u0 = utc0 + dt.timedelta(seconds=g["t0"]); e1, _, _ = sat.en_instante(tle, u0, perfil)
            g.update({"n": k + 1, "utc_ini": u0.isoformat(), "elev": round(e1), "archivos": {"tono_fijo_wav": _rel(wl), "tono_fijo_mp3": _rel(mp)}})
            res["cw_deriva"].append(g)
            log(f"CW CON DERIVA #{k + 1}: {g['t0']:.0f}-{g['t1']:.0f} s, tono {g['f_ini']}→{g['f_fin']} Hz, ~{g['wpm']} ppm, lectura tentativa '{g['texto']}'")
    except Exception as e:
        log(f"CW con deriva: error {e}")

    # ---------------- KOSTKA: baliza CW con sus campos y telemetria AX.25 9600 Bd
    if es_kos:
        progreso(0.59, "KOSTKA: CW y telemetria 9600 Bd")
        try:
            res["kostka"] = kostka_pase.analizar(x, ruta_iq, utc0, tle, perfil, res_dir, log=log, rx=audio.datos_pase(ruta_audio).get("receiver"), f_hz=f_sat,
                                                 progreso_debil=lambda p: progreso(0.59 + 0.01 * p, f"KOSTKA señal débil: {p * 100:.0f} % (tarda varios minutos, no cierres la app)"),
                                                 progreso=lambda p: progreso(0.59 + 0.05 * p, "KOSTKA: CW y telemetria 9600 Bd"))
        except Exception as e:
            log(f"KOSTKA: error {e}")

    # ---------------- satelites de datos (necesitan el IQ del SDR)
    if es_fc or es_tm or es_opt or es_tm2:
        sat_nom = "AO-73" if es_fc else "OptiSat" if es_opt else f"T.MicroSat-{num_tm}"
        iqd = leer_iq(ruta_iq) if ruta_iq else None
        if not iqd or iqd[0] != FS:
            aviso = (f"Para decodificar {sat_nom} hace falta la grabación IQ (banda base, 48 kHz) del SDR: carga ese WAV (48 kHz, con el nombre terminado en _IQ) o un ZIP que lo incluya. "
                     + ("El audio FM solo no sirve." if es_datos else "Sin ella solo se busca la melodía en el audio."))
            res["avisos_datos"].append(aviso); log("AVISO: " + aviso)
        else:
            del iqd
            prog_d = lambda p: progreso(0.6 + 0.23 * p, f"{sat_nom}: {p * 100:.0f} % (tarda varios minutos, no cierres la app)")
            try:
                if es_fc:
                    d = funcube.analizar(ruta_iq, utc0, tle, res_dir / "AO73", log=log, progreso=prog_d)
                elif es_opt:
                    d = optisat.analizar(ruta_iq, utc0, tle, perfil, float(freq_mhz) * 1e6, res_dir / "OptiSat", rx=rx, log=log, progreso=prog_d)
                else:
                    d = tmicrosat.analizar(ruta_iq, utc0, tle, perfil, f_sat, res_dir / f"TMicroSat{num_tm}", rx=rx, log=log, progreso=prog_d, num=num_tm)
                d["archivos"] = {k: _rel(v) for k, v in (d.get("archivos") or {}).items()}
                res["funcube" if es_fc else "tmicrosat"] = d
                res["avisos_datos"] += d.get("avisos") or []
            except Exception as e:
                res["avisos_datos"].append(f"{sat_nom}: la decodificación falló ({e})"); log(f"{sat_nom}: error {e}")

    # ---------------- NIGHTJAR
    if es_nj:
        progreso(0.59, "Paquetes NIGHTJAR 4800")
        try:
            d = nightjar.analizar(ruta_iq, utc0, tle, perfil, f_sint, res_dir / "NIGHTJAR", rx=rx, log=log,
                                  progreso=lambda p: progreso(0.59 + 0.01 * p, f"NIGHTJAR: {p * 100:.0f} % (un par de minutos)"))
            d["archivos"] = {k: _rel(v) for k, v in (d.get("archivos") or {}).items()}
            res["nightjar"] = d; res["avisos_datos"] += d.get("avisos") or []
        except Exception as e:
            res["avisos_datos"].append(f"NIGHTJAR: la decodificación falló ({e})"); log(f"NIGHTJAR: error {e}")

    # ---------------- CubeBel-2
    if es_cb:
        progreso(0.59, "Balizas CubeBel-2 9600")
        try:
            d = cubebel.analizar(ruta_iq, utc0, tle, perfil, f_sint, res_dir / "CubeBel-2", rx=rx, log=log,
                                 progreso=lambda p: progreso(0.59 + 0.01 * p, f"CubeBel-2: {p * 100:.0f} % (unos minutos)"))
            d["archivos"] = {k: _rel(v) for k, v in (d.get("archivos") or {}).items()}
            res["cubebel"] = d; res["avisos_datos"] += d.get("avisos") or []
        except Exception as e:
            res["avisos_datos"].append(f"CubeBel-2: la decodificación falló ({e})"); log(f"CubeBel-2: error {e}")

    # ---------------- trama Geoscan (RTU MIREA1)
    if num_gs:
        progreso(0.59, "Paquetes Geoscan 9600")
        try:
            d = geoscan.analizar(num_gs, ruta_iq, x, utc0, tle, perfil, f_sint, res_dir / "Geoscan", rx=rx, log=log,
                                 progreso=lambda p: progreso(0.59 + 0.01 * p, f"Paquetes Geoscan: {p * 100:.0f} %"))
            d["archivos"] = {k: _rel(v) for k, v in (d.get("archivos") or {}).items()}
            res["geoscan"] = d; res["avisos_datos"] += d.get("avisos") or []
        except Exception as e:
            res["avisos_datos"].append(f"Geoscan: la decodificación falló ({e})"); log(f"Geoscan: error {e}")

    # ---------------- trama USP (Luca-1)
    if num_usp:
        progreso(0.59, "Telemetria USP 9600")
        try:
            d = usp.analizar(num_usp, ruta_iq, utc0, tle, perfil, f_sint, res_dir / "USP", rx=rx, log=log,
                             progreso=lambda p: progreso(0.59 + 0.01 * p, f"Telemetría USP: {p * 100:.0f} % (alrededor de un minuto)"))
            d["archivos"] = {k: _rel(v) for k, v in (d.get("archivos") or {}).items()}
            res["usp"] = d; res["avisos_datos"] += d.get("avisos") or []
        except Exception as e:
            res["avisos_datos"].append(f"USP: la decodificación falló ({e})"); log(f"USP: error {e}")

    # ---------------- datos de SO-127 (HADES-SA): imagen, telemetria y voz
    if num_so:
        progreso(0.59, "Datos de SO-127")
        try:
            d = so127.analizar(num_so, ruta_iq, res_dir / "SO127", log=log, progreso=lambda p: progreso(0.59 + 0.01 * p, f"SO-127: {p * 100:.0f} %"))
            d["archivos"] = {k: _rel(v) for k, v in (d.get("archivos") or {}).items()}
            res["so127"] = d; res["avisos_datos"] += d.get("avisos") or []
        except Exception as e:
            res["avisos_datos"].append(f"SO-127: la decodificación falló ({e})"); log(f"SO-127: error {e}")

    # ---------------- UNNE-1B / HADES-L
    if num_hd:
        progreso(0.59, "Datos HADES")
        try:
            d = hades.analizar(num_hd, ruta_iq, res_dir / "HADES", log=log, progreso=lambda p: progreso(0.59 + 0.01 * p, f"HADES: {p * 100:.0f} % (varios minutos)"))
            d["archivos"] = {k: _rel(v) for k, v in (d.get("archivos") or {}).items()}
            res["hades"] = d; res["avisos_datos"] += d.get("avisos") or []
        except Exception as e:
            res["avisos_datos"].append(f"HADES: la decodificación falló ({e})"); log(f"HADES: error {e}")

    # ---------------- Out of the Box
    if es_ob:
        progreso(0.59, "Paquetes de Out of the Box")
        try:
            d = ootb.analizar(ruta_iq, utc0, tle, perfil, f_sint, res_dir / "OOTB", rx=rx, log=log,
                              progreso=lambda p: progreso(0.59 + 0.01 * p, f"Out of the Box: {p * 100:.0f} %"))
            d["archivos"] = {k: _rel(v) for k, v in (d.get("archivos") or {}).items()}
            res["ootb"] = d; res["avisos_datos"] += d.get("avisos") or []
        except Exception as e:
            res["avisos_datos"].append(f"Out of the Box: la decodificación falló ({e})"); log(f"Out of the Box: error {e}")

    # ---------------- MARINA: baliza en Morse y telemetria AX.25
    if es_ma:
        progreso(0.58, "MARINA: baliza y telemetría")
        try:
            d = marina.analizar(ruta_iq, res_dir / "MARINA", log=log, progreso=lambda p: progreso(0.58 + 0.01 * p, f"MARINA: {p * 100:.0f} %"))
            d["archivos"] = {k: _rel(v) for k, v in (d.get("archivos") or {}).items()}
            for im in d.get("imagenes") or []:
                im["archivo"] = _rel(im["archivo"]) if im.get("archivo") else None
            res["marina"] = d; res["avisos_datos"] += d.get("avisos") or []
            if ruta_iq:
                res["iq"] = _rel(ruta_iq)
        except Exception as e:
            res["avisos_datos"].append(f"MARINA: la decodificación falló ({e})"); log(f"MARINA: error {e}")

    # ---------------- ARICA-2: baliza en Morse
    if es_ar:
        progreso(0.58, "Baliza Morse de ARICA-2")
        try:
            d = arica2.analizar(ruta_iq, res_dir / "ARICA2", log=log, progreso=lambda p: progreso(0.58 + 0.01 * p, f"ARICA-2 CW: {p * 100:.0f} %"))
            d["archivos"] = {k: _rel(v) for k, v in (d.get("archivos") or {}).items()}
            res["arica2"] = d; res["avisos_datos"] += d.get("avisos") or []
        except Exception as e:
            res["avisos_datos"].append(f"ARICA-2: la lectura del Morse falló ({e})"); log(f"ARICA-2: error {e}")

    # ---------------- UVSQ-SAT NG
    if es_uv:
        progreso(0.59, "Paquetes de UVSQ-SAT NG")
        try:
            d = uvsq.analizar(ruta_iq, utc0, tle, perfil, f_sint, res_dir / "UVSQ", rx=rx, log=log,
                              progreso=lambda p: progreso(0.59 + 0.01 * p, f"UVSQ-SAT NG: {p * 100:.0f} %"))
            d["archivos"] = {k: _rel(v) for k, v in (d.get("archivos") or {}).items()}
            res["uvsq"] = d; res["avisos_datos"] += d.get("avisos") or []
        except Exception as e:
            res["avisos_datos"].append(f"UVSQ-SAT NG: la decodificación falló ({e})"); log(f"UVSQ-SAT NG: error {e}")

    if es_cv:
        progreso(0.59, "Balizas de CANVAS")
        try:
            d = canvas.analizar(ruta_iq, utc0, res_dir / "CANVAS", log=log, progreso=lambda p: progreso(0.59 + 0.01 * p, f"CANVAS: {p * 100:.0f} % (varios minutos)"))
            d["archivos"] = {k: _rel(v) for k, v in (d.get("archivos") or {}).items()}
            res["canvas"] = d; res["avisos_datos"] += d.get("avisos") or []
        except Exception as e:
            res["avisos_datos"].append(f"CANVAS: la decodificación falló ({e})"); log(f"CANVAS: error {e}")

    # ---------------- cualquier otro satelite FSK/GMSK: desde la IQ
    if pares_iq and ruta_iq and not (res.get("usp") or {}).get("n_tramas"):
        progreso(0.59, "Paquetes desde la IQ")
        try:
            d = iq_generico.analizar(nombre, pares_iq, ruta_iq, utc0, tle, perfil, f_sint, f_sat, res_dir / "IQ", rx=rx, log=log,
                                     progreso=lambda p: progreso(0.59 + 0.01 * p, f"Paquetes desde la IQ: {p * 100:.0f} % (varios minutos)"))
            d["archivos"] = {k: _rel(v) for k, v in (d.get("archivos") or {}).items()}
            res["iqfsk"] = d; res["avisos_datos"] += d.get("avisos") or []
        except Exception as e:
            res["avisos_datos"].append(f"Paquetes desde la IQ: la decodificación falló ({e})"); log(f"IQ genérica: error {e}")

    if num_or:
        progreso(0.59, "Baliza CW de FO-126")
        try:
            d = origami.analizar(num_or, ruta_iq, utc0, res_dir / "OrigamiSat2", log=log, progreso=lambda p: progreso(0.59 + 0.01 * p, f"FO-126 CW: {p * 100:.0f} %"))
            d["archivos"] = {k: _rel(v) for k, v in (d.get("archivos") or {}).items()}
            res["origami"] = d; res["avisos_datos"] += d.get("avisos") or []
        except Exception as e:
            res["avisos_datos"].append(f"FO-126: la lectura CW falló ({e})"); log(f"FO-126: error {e}")

    if num_cs:
        progreso(0.59, "Baliza CW de CAS-2T")
        try:
            d = camsat.analizar(num_cs, ruta_iq, utc0, res_dir / "CAS2T", log=log, progreso=lambda p: progreso(0.59 + 0.01 * p, f"CAS-2T CW: {p * 100:.0f} %"))
            d["archivos"] = {k: _rel(v) for k, v in (d.get("archivos") or {}).items()}
            res["camsat"] = d; res["avisos_datos"] += d.get("avisos") or []
        except Exception as e:
            res["avisos_datos"].append(f"CAS-2T: la lectura CW falló ({e})"); log(f"CAS-2T: error {e}")

    # ---------------- melodias de baliza (secuencias de notas)
    progreso(0.60, "Buscando melodias")
    try:
        if es_kos:
            log("KOSTKA: no se buscan melodias (los escalones del Doppler por software las imitan)")
        halladas = []                                      # [(audio, melodia, origen)]
        if tm2_iq:                                         # el audio FM de la app no esta centrado en el satelite: se demodula el IQ
            d = res.get("tmicrosat") or {}
            desf = d.get("desfase_hz")
            if desf is None:
                desf = float(pj.get("detected_offset_hz") or 0.0) if isinstance(pj.get("detected_offset_hz"), (int, float)) else 0.0
            if abs(desf) <= 12000:
                y = tmicrosat.audio_del_iq(ruta_iq, desf)
                if y is not None:
                    halladas = [(y, m, "iq") for m in melodia.detectar_iq(y)]
        d = res.get("ootb") or {}                          # la melodia sale en FM alrededor de la portadora medida
        if es_ob and d.get("desfase_hz") is not None:
            y = tmicrosat.audio_del_iq(ruta_iq, d["desfase_hz"])
            if y is not None:
                halladas = [(y, m, "iq") for m in ootb.melodias(y)]
        if not (es_kos or es_datos or es_mt or es_ob or num_or or num_cs or halladas):      # el morse de FO-126 y CAS-2T no es una melodia
            halladas = [(x, m, "audio") for m in melodia.detectar(x)]
        for k, (senal, m, origen) in enumerate(halladas):
            out = melodia.procesar(senal, m, res_dir, pref=f"melodia_{k + 1}")
            u0 = utc0 + dt.timedelta(seconds=m["t0"]); u1 = utc0 + dt.timedelta(seconds=m["t1"]); e1, _, _ = sat.en_instante(tle, u0, perfil)
            res["melodias"].append({"n": k + 1, "origen": origen, "t0": m["t0"], "t1": m["t1"], "n_notas": m["n_notas"], "alturas": m["alturas"], "notas": m["notas"], "sensibilidad": m.get("sensibilidad", "normal"),
                                    "t_clip_ini": out["t_ini"], "t_clip_fin": out["t_fin"], "utc_ini": u0.isoformat(), "utc_fin": u1.isoformat(), "elev": round(e1),
                                    "archivos": {"limpia_wav": _rel(out["limpia_wav"]), "limpia_mp3": _rel(out["limpia_mp3"]), "filtrada_wav": _rel(out["filtrada_wav"]),
                                                 "espectrograma": _rel(out["espectrograma"])}})
            log(f"MELODIA #{k + 1}: {m['n_notas']} notas, {m['alturas']} alturas, {m['t0']:.0f}-{m['t1']:.0f} s ({u0:%H:%M:%S} UTC), elevacion {e1:.0f}°")
    except Exception as e:
        log(f"Melodias: error {e}")

    # ---------------- repetidor FM: solo las voces, sin ruido
    if es_fm:
        progreso(0.88, "Limpiando las voces del repetidor")
        try:
            d = voz_fm.analizar(ruta_iq, res_dir / "VOCES_FM", log=log, progreso=lambda p: progreso(0.88 + 0.01 * p, f"Voces: {p * 100:.0f} %"))
            d["archivos"] = {k: _rel(v) for k, v in (d.get("archivos") or {}).items()}
            d["detalle"] = senal.get("detail") or ""
            res["voz_fm"] = d; res["avisos_datos"] += d.get("avisos") or []
        except Exception as e:
            res["avisos_datos"].append(f"Repetidor FM: la limpieza de voces falló ({e})"); log(f"Repetidor FM: error {e}")

    # ---------------- motor general: paquetes, imagenes, Morse y voz para cualquier satelite
    if ruta_iq and not es_mt:
        progreso(0.89, "Motor general")
        try:
            universal.analizar(res, ruta_iq, utc0, tle, perfil, f_sint, f_sat, res_dir, _rel, rx=rx, log=log,
                               progreso=lambda p: progreso(0.89 + 0.07 * p, f"Motor general: {p * 100:.0f} %"),
                               propio=bool(dedicado or num_usp or es_ar))
            if res.get("ssdv") or (res.get("iqfsk") or {}).get("general"):
                res["iq"] = _rel(ruta_iq)
        except Exception as e:
            res["avisos_datos"].append(f"Motor general: falló ({e})"); log(f"Motor general: error {e}")

    # ---------------- ventana de sintonia (radios FM sin Doppler) y portadoras FM presentes en el audio
    try:
        if es_mt:
            raise LookupError("no aplica a LRPT")
        res["fm"] = {"ventana_sintonia": [list(v) for v in fm_ventanas.ventana_sintonia(tabla)], "episodios": fm_ventanas.episodios(x)}
        for e in res["fm"]["episodios"]:
            log(f"Portadora FM presente {e['t0']:.0f}-{e['t1']:.0f} s (ruido -{e['caida_db']} dB)" + (f", tono fijo {e['tono_hz']} Hz" if e["tono_hz"] else ""))
        log("Ventana de sintonia (satelite dentro de ±5 kHz de tu frecuencia): " + (", ".join(f"{a:.0f}-{b:.0f} s" for a, b, _ in res["fm"]["ventana_sintonia"]) or "ninguna"))
    except Exception as e:
        res["fm"] = {"ventana_sintonia": [], "episodios": []}
        if not es_mt:
            log(f"Ventana de sintonia: error {e}")

    # ---------------- digital (opcional, lento)
    if digital_on:
        progreso(0.65, "Decodificacion digital")
        ns = sat.norads_de(s); d, hexd = digital.decodificar(x, ns, nombre, txs, f_sint, res_dir, log=log)
        res["digital"] = d; (res_dir / "decodificacion_hexdump.txt").write_text(hexd, encoding="utf-8")

    # ---------------- figuras y audios
    progreso(0.85, "Espectrograma y audios")
    titulo = f"{perfil['indicativo']} {C.grid_publico(perfil)} · {nombre} · {loc0:%Y-%m-%d %H:%M:%S} local ({utc0:%H:%M:%S} UTC) · sintonia {freq_mhz:.4f} MHz"
    if es_mt and lrpt.es_iq(destino):                  # cascada de la I/Q completa; el "audio mejorado" no tiene sentido aqui
        lrpt.cascada(destino, res_dir / "espectrograma.png", titulo)
        res["archivos"]["espectrograma"] = _rel(res_dir / "espectrograma.png")
    else:
        _espectrograma(x, res_dir / "espectrograma.png", titulo, tabla, f_sat, f_sint, tle, utc0, perfil, cortes, sstv_t, cw_f)
        audio.exportar_filtrado(destino, res_dir / "mejorado_completo.wav", hp=250, lp=4500)
        res["archivos"].update({"espectrograma": _rel(res_dir / "espectrograma.png"), "mejorado_completo": _rel(res_dir / "mejorado_completo.wav")})

    # ---------------- ficha del satelite (imagen informativa con su fotografia), guardada junto a los resultados
    try:
        from . import ficha
        res["archivos"]["ficha"] = _rel(ficha.crear(res, res_dir / "ficha_satelite.png"))
    except Exception as e:
        log(f"Ficha del satelite: error {e}")

    fuertes = [f for r in res["digital"].values() for f in r["fuertes"]]
    if not visible:
        res["veredicto"] = "SIN SEÑAL POSIBLE: el satélite estaba bajo el horizonte"
    elif es_mt:
        res["veredicto"] = lrpt.veredicto(res.get("meteor"))
    elif (res.get("funcube") or {}).get("n_tramas"):
        res["veredicto"] = f"AO-73: TELEMETRÍA DECODIFICADA ({res['funcube']['n_tramas']} tramas)"
    elif (res.get("tmicrosat") or {}).get("n_tramas"):
        res["veredicto"] = f"{res['tmicrosat']['nombre']}: TRAMAS AX.25 CON CRC ({res['tmicrosat']['n_tramas']})"
        if res["melodias"]:
            res["veredicto"] += f" + MELODÍA ({res['melodias'][0]['n_notas']} notas)"
    elif (res.get("nightjar") or {}).get("n_tramas"):
        nj = res["nightjar"]
        res["veredicto"] = f"NIGHTJAR: PAQUETES CON CRC ({nj['n_tramas']})" + (" · MENSAJE RECIBIDO" if any(k == "Mensaje" for k, _ in nj["resumen"]) else "")
    elif (res.get("cubebel") or {}).get("n_tramas"):
        cb = res["cubebel"]
        res["veredicto"] = f"CubeBel-2: BALIZAS CON CRC ({cb['n_tramas']})" + (f" · {cb['corregidas']} TRAS CORREGIR BITS" if cb["corregidas"] else "")
    elif (res.get("marina") or {}).get("n_tramas"):
        ma = res["marina"]; partes = (["BALIZA CW"] if ma["balizas"] else []) + ([f"TRAMAS CON CRC ({len(ma['paquetes'])})"] if ma["paquetes"] else [])
        res["veredicto"] = f"MARINA: {' Y '.join(partes)}"
        for im in ma.get("imagenes") or []:
            if im.get("archivo"):
                res["veredicto"] += " · IMAGEN COMPLETA" if im["completa"] else f" · PARTE DE UNA IMAGEN ({len(im['tengo'])}/{im['total']} fragmentos)"
    elif (res.get("arica2") or {}).get("n_tramas") and not (res.get("iqfsk") or {}).get("n_tramas"):
        ar = res["arica2"]; partes = (["INDICATIVO"] if ar["indicativo"] else []) + ([f"{len(ar['bloques'])} BLOQUE(S) DE TELEMETRÍA"] if ar["bloques"] else [])
        res["veredicto"] = f"ARICA-2: BALIZA CW · {' Y '.join(partes)} (sin suma de comprobación)"
    elif (res.get("uvsq") or {}).get("n_tramas"):
        res["veredicto"] = f"UVSQ-SAT NG: TRAMAS AX.25 CON CRC ({res['uvsq']['n_tramas']})"
    elif (res.get("ootb") or {}).get("n_tramas"):
        ob = res["ootb"]
        res["veredicto"] = f"Out of the Box: TRAMAS CON CRC ({ob['n_tramas']})" + (f" · {ob['corregidas']} TRAS CORREGIR 1 SÍMBOLO" if ob["corregidas"] else "")
        if res["melodias"]:
            res["veredicto"] += f" + MELODÍA ({res['melodias'][0]['n_notas']} notas)"
    elif (res.get("geoscan") or {}).get("n_tramas"):
        res["veredicto"] = f"{res['geoscan']['nombre']}: TRAMAS GEOSCAN CON CRC ({res['geoscan']['n_tramas']})"
        if res["geoscan"].get("foto_en_curso") and not res["geoscan"].get("fotos"):
            res["veredicto"] += " · FOTO EN CAMINO (sin armar)"
    elif (res.get("geoscan") or {}).get("foto_en_curso"):
        res["veredicto"] = f"{res['geoscan']['nombre']}: PARECE UNA FOTO EN CAMINO, NINGÚN TROZO PASÓ EL CRC"
    elif any((res.get("so127") or {}).get(k) for k in ("n_paquetes", "n_tm", "voz")):
        s7 = res["so127"]; partes = []
        if s7["n_paquetes"]: partes.append(f"IMAGEN SSDV ({s7['n_paquetes']} paquetes con CRC32, {s7['n_mcus']}/{s7['mcus_total']} bloques)")
        if s7["n_tm"]: partes.append(f"TELEMETRÍA DECODIFICADA ({s7['n_tm']} paquetes con CRC)")
        if s7["voz"]: partes.append(f"VOZ CODEC2 ({s7['voz']['n_paquetes']} paquetes sin comprobación)")
        res["veredicto"] = f"{s7['nombre']}: " + " + ".join(partes)
    elif (res.get("origami") or {}).get("n_tramas"):
        res["veredicto"] = f"{res['origami']['nombre']}: TELEMETRÍA CW ({res['origami']['n_tramas']} tramas, sin suma de comprobación)"
    elif (res.get("camsat") or {}).get("n_tramas"):
        res["veredicto"] = f"{res['camsat']['nombre']}: TELEMETRÍA CW ({res['camsat']['n_tramas']} transmisiones, sin suma de comprobación)"
    elif (res.get("usp") or {}).get("n_tramas"):
        res["veredicto"] = f"{res['usp']['nombre']}: TELEMETRÍA DECODIFICADA ({res['usp']['n_tramas']} tramas USP)" + (" + SSTV" if res["sstv"] else "")
    elif (res.get("canvas") or {}).get("n_tramas"):
        cv = res["canvas"]
        res["veredicto"] = f"CANVAS: TELEMETRÍA DECODIFICADA ({cv['n_balizas']} balizas, {cv['n_tramas']} paquetes con CRC)" + (" + SSTV" if res["sstv"] else "")
    elif (res.get("hades") or {}).get("n_tm"):
        res["veredicto"] = f"{res['hades']['nombre']}: TELEMETRÍA DECODIFICADA ({res['hades']['n_tm']} paquetes con CRC)" + (" + VOZ CODEC2" if res["hades"]["voz"] else "")
    elif (res.get("iqfsk") or {}).get("cabeceras") and not res["iqfsk"]["n_tramas"] and not res["sstv"]:
        res["veredicto"] = f"{res['iqfsk']['nombre']}: SEÑAL IDENTIFICADA ({', '.join(res['iqfsk']['cabeceras'])}), SIN PAQUETES CON CRC"
    elif (res.get("so127") or {}).get("senal_oida") and not res["sstv"]:
        res["veredicto"] = f"{res['so127']['nombre']}: SEÑAL OÍDA (FSK 800 Bd), SIN PAQUETES"
    elif (res.get("iqfsk") or {}).get("n_tramas") and not res["iqfsk"]["controles"]:
        res["veredicto"] = f"{res['iqfsk']['nombre']}: TRAMAS CON CRC ({res['iqfsk']['n_tramas']})" + (" + SSTV" if res["sstv"] else "")
    elif (res.get("hades") or {}).get("voz"):
        res["veredicto"] = f"{res['hades']['nombre']}: VOZ CODEC2 ({res['hades']['voz']['n_paquetes']} paquetes sin comprobación)"
    elif (res.get("tmicrosat") or {}).get("n_cabeceras", 0) >= 3 and not res["melodias"]:
        res["veredicto"] = f"{res['tmicrosat']['nombre']}: PAQUETES RECONOCIDOS, NINGUNO PASÓ EL CRC (cabecera en {res['tmicrosat']['n_cabeceras']} ráfagas)"
    elif es_datos and res["avisos_datos"] and not ("funcube" in res or "tmicrosat" in res or "nightjar" in res or "cubebel" in res):
        res["veredicto"] = "SIN DECODIFICAR: falta la IQ o falló el proceso (mira los avisos)"
    elif res.get("kostka") and kostka_pase.veredicto(res["kostka"]):
        res["veredicto"] = kostka_pase.veredicto(res["kostka"])
    elif res["sstv"]:
        mj = max(res["sstv"], key=lambda r: r["pct"])
        res["veredicto"] = f"SSTV RECIBIDA ({mj['clase']}, {mj['lineas_ok']}/240 líneas)"
    elif res["melodias"]:
        res["veredicto"] = f"MELODÍA DE BALIZA RECIBIDA ({res['melodias'][0]['n_notas']} notas)"
    elif res["cw_deriva"]:
        res["veredicto"] = "BALIZA CW RECIBIDA (tono con deriva, lectura tentativa)"
    elif fuertes:
        res["veredicto"] = "POSIBLE TRAMA DIGITAL: revisar"
    elif res["cw"]["analisis"]:
        res["veredicto"] = "CW analizado (lectura tentativa)"
    elif res["cw"]["candidatos"]:
        res["veredicto"] = "INDICIOS: tonos intermitentes por revisar"
    elif res["fm"]["episodios"]:
        res["veredicto"] = "SEÑAL FM PRESENTE (tono o portadora, sin melodía ni datos reconocibles)"
    else:
        res["veredicto"] = "SIN RESULTADOS"
    if res.get("kostka"):
        try:
            rep = kostka_pase.crear_reporte(res, res_dir / "reporte_KOSTKA")
            if rep:
                res["kostka"]["reporte"] = _rel(rep)
        except Exception as e:
            log(f"Reporte KOSTKA: error {e}")
    vf = res.get("voz_fm") or {}                        # las voces mandan salvo que haya imagenes o paquetes
    if vf.get("n_voces", 0) >= 2 and not res["sstv"] and not (res.get("iqfsk") or {}).get("n_tramas"):
        res["cw_deriva"] = []                            # el habla se confunde con Morse: no es una baliza
        res["veredicto"] = f"REPETIDOR FM: VOCES RECIBIDAS ({vf['n_voces']} intervenciones, {vf['segundos_voz']:.0f} s)"
    g = res.get("grsat")
    if g:
        base = "" if res["veredicto"] in ("SIN RESULTADOS", "INDICIOS: tonos intermitentes por revisar") or res["veredicto"].startswith("SEÑAL FM") else res["veredicto"] + " + "
        res["veredicto"] = base + f"TRAMAS DE DATOS COMPROBADAS ({g['n_tramas']})"
    imgs = (res.get("ssdv") or {}).get("imagenes") or []
    if imgs:
        base = "" if res["veredicto"] in ("SIN RESULTADOS", "INDICIOS: tonos intermitentes por revisar") or res["veredicto"].startswith("SEÑAL FM") else res["veredicto"] + " + "
        res["veredicto"] = base + f"IMAGEN SSDV ({sum(i['paquetes'] for i in imgs)} paquetes con CRC32)"
    elif res.get("cw_iq") and (res["veredicto"] in ("SIN RESULTADOS", "INDICIOS: tonos intermitentes por revisar") or res["veredicto"].startswith("SEÑAL FM")):
        res["veredicto"] = "BALIZA CW RECIBIDA (lectura tentativa desde la I/Q)"
    try:                                                 # mensajes de texto dentro de las tramas comprobadas
        from . import mensajes
        res["mensajes"] = mensajes.buscar(res)
        if res["mensajes"]:
            res["veredicto"] += " + MENSAJE DE TEXTO"
            if ruta_iq and ruta_iq.is_file():                  # el paquete dibuja la ráfaga desde la I/Q
                res["iq"] = _rel(ruta_iq)
            for m in res["mensajes"]:
                log(f"Mensaje de texto recibido: {' '.join(m['texto'].split())}")
    except Exception as e:
        log(f"Mensajes: error {e}")
    try:                                                 # búsqueda estadística en las tramas (campos, textos, fotos)
        from . import patrones
        progreso(0.97, "Buscando patrones y textos escondidos en las tramas")
        pat = patrones.analizar(res, res_dir / "patrones", log=log)
        if pat:
            for x in pat["archivos"]:
                if x.get("archivo"):
                    x["archivo"] = _rel(x["archivo"])
            for g in pat["grupos"]:
                if g.get("mapa"):
                    g["mapa"] = _rel(g["mapa"])
            (res_dir / "patrones").mkdir(exist_ok=True)
            (res_dir / "patrones" / "informe.md").write_text(patrones.informe(pat, res["nombre"]), encoding="utf-8")
            pat["informe"] = _rel(res_dir / "patrones" / "informe.md")
            res["patrones"] = pat
            if pat["ocultos"]:
                res["veredicto"] += " + TEXTO ESCONDIDO"
    except Exception as e:
        log(f"Patrones: error {e}")
    res["resumen_md"] = _resumen(res, perfil)
    (res_dir / "resumen.md").write_text(res["resumen_md"], encoding="utf-8")
    if not (carpeta / "notas.md").exists():
        (carpeta / "notas.md").write_text(f"# {nombre} · {loc0:%Y-%m-%d %H:%M}\n\nRadio: {res['estacion']['radio']}\nAntena: {res['estacion']['antena']}\n\n## Notas\n\n", encoding="utf-8")
    (carpeta / "resultado.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    _registrar(res, loc0, utc0)
    # ---------------- imagen de MARINA: el paquete de Instagram se deja listo solo (no publica nada)
    try:
        from . import publicar_marina
        if publicar_marina.hay_imagen(res):
            progreso(0.99, "Imagen de MARINA: creando el paquete de Instagram")
            res["paquete_marina"] = publicar_marina.paquete(res, log=log)
            (carpeta / "resultado.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        log(f"Paquete de MARINA: error {e}")

    # ---------------- mensaje de texto de MARINA: su paquete de Instagram también se deja listo solo
    try:
        from . import publicar_marina
        if publicar_marina.hay_mensaje(res):
            progreso(0.99, "Mensaje de MARINA: creando el paquete de Instagram")
            res["paquete_marina_msg"] = publicar_marina.paquete_mensaje(res, log=log)
            (carpeta / "resultado.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        log(f"Paquete del mensaje de MARINA: error {e}")

    # ---------------- mensaje de texto de cualquier satélite: su paquete de Instagram (no publica nada)
    try:
        from . import publicar_texto
        if publicar_texto.hay_mensaje(res):
            progreso(0.99, "Mensaje recibido: creando el paquete de Instagram")
            res["paquete_texto"] = publicar_texto.paquete(res, log=log)
            (carpeta / "resultado.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        log(f"Paquete del mensaje: error {e}")

    # ---------------- telemetria y paquetes de datos: su paquete de Instagram tambien se deja listo solo (no publica nada)
    try:
        from . import publicar_datos
        if publicar_datos.tiene_datos(res):
            progreso(0.99, "Datos recibidos: creando el paquete de Instagram")
            res["paquete_datos"] = publicar_datos.publicar_datos(res["id"])
            (carpeta / "resultado.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        log(f"Paquete de datos: error {e}")

    # ---------------- imagen de Meteor: el paquete de Instagram se deja listo solo (no publica nada)
    try:
        from . import publicar_meteor
        if publicar_meteor.hay_imagen(res):
            progreso(0.99, "Imagen recibida: creando el paquete de Instagram")
            res["paquete_meteor"] = publicar_meteor.paquete(res, log=log)
            (carpeta / "resultado.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        log(f"Paquete de Meteor: error {e}")
    # ---------------- voces de un repetidor FM: el paquete de Instagram se deja listo solo (no publica nada)
    try:
        from . import publicar_fm
        if publicar_fm.hay_voces(res):
            progreso(0.99, "Voces recibidas: creando el paquete de Instagram")
            res["paquete_fm"] = publicar_fm.paquete(res, log=log)
            (carpeta / "resultado.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        log(f"Paquete del repetidor: error {e}")
    # ---------------- voz digital recibida: el paquete de Instagram se deja listo solo (no publica nada)
    try:
        from . import publicar_voz
        if publicar_voz.hay_voz(res):
            progreso(0.99, "Voz recibida: creando el paquete de Instagram")
            res["paquete_voz"] = publicar_voz.paquete(res, log=log)
            (carpeta / "resultado.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        log(f"Paquete de voz: error {e}")
    progreso(1.0, "Listo"); log("Veredicto: " + res["veredicto"])
    return res


def _resumen(r, p):
    L = [f"# {r['nombre']} · {r['inicio_local'][:16].replace('T', ' ')} local", "", f"**Veredicto: {r['veredicto']}**", "", "## Captura",
         f"- Estación: {p['indicativo']} · {C.grid_publico(p)} · radio {r['estacion']['radio']} · antena {r['estacion']['antena']}",
         f"- Audio: `{Path(r['audio']).name}` ({r['niveles']['duracion_s']} s, pico {r['niveles']['pico_dbfs']} dBFS, RMS {r['niveles']['rms_dbfs']} dBFS)",
         f"- Inicio UTC: {r['inicio_utc'][:19]} ({r['fuente_hora']})", *([f"- ⚠ {r['aviso_hora']}"] if r.get("aviso_hora") else []), f"- Sintonía: {r['freq_mhz']:.4f} MHz",
         f"- Elevación máxima durante la grabación: {r['elev_max']}°" + ("" if r["visible"] else " (BAJO EL HORIZONTE)"), "", "## Imágenes SSTV"]
    if r.get("mensajes"):                                   # van antes: son lo primero que se quiere leer
        i = L.index("## Imágenes SSTV")
        M = ["## Mensajes de texto recibidos"]
        for m in r["mensajes"]:
            M += ([f"De otra estación (vía repetidor), segundo {m['segundo']}:"] if m["terceros"] else [])
            M += ["```", m["texto"], "```"] + ([f"Traducción: {m['traduccion']}"] if m["traduccion"] else [])
        L[i:i] = M + [""]
    L += [f"- #{s['n']}: {s['lineas_ok']}/240 líneas {'con señal, leídas de la I/Q' if s.get('metodo') == 'iq' else 'claras'} ({s['clase']}) · {s['utc_ini'][11:19]}–{s['utc_fin'][11:19]} UTC · elevación {s['elev_ini']}°→{s['elev_fin']}°" for s in r["sstv"]] or ["- ninguna"]
    L += ["", "## Melodías de baliza"] + [f"- #{m['n']}: {m['n_notas']} notas ({m['alturas']} alturas){' · SEÑAL DÉBIL (detección sensible)' if str(m.get('sensibilidad','')).startswith('alta') else ''}{' · demodulada del IQ' if m.get('origen') == 'iq' else ''} · {m['utc_ini'][11:19]} UTC · elevación {m['elev']}° · audio limpio `{Path(m['archivos']['limpia_mp3']).name}`" for m in r.get("melodias", [])] or ["- ninguna"]
    L += ["", "## CW con deriva (tono que se desplaza por el audio)"] + [f"- #{g['n']}: {g['t0']:.0f}–{g['t1']:.0f} s · {g['utc_ini'][11:19]} UTC · elevación {g['elev']}° · tono {g['f_ini']}→{g['f_fin']} Hz · ~{g['wpm']} ppm · lectura TENTATIVA: `{g['texto']}` · audio a tono fijo `{Path(g['archivos']['tono_fijo_mp3']).name}`" for g in r.get("cw_deriva", [])] or ["- ninguna"]
    if r.get("meteor"):
        m = r["meteor"]
        L += ["", "## Meteor LRPT", f"- Modulación: {m.get('modulacion') or 'no detectada'} · tramas con Reed-Solomon correcto: {m.get('tramas', 0)}"]
        L += [f"- Canal APID {a}: {c} % de la imagen" for a, c in (m.get("cobertura") or {}).items()]
        L += [f"- {m['motivo']}"] if m.get("motivo") else []
    L += ["", "## CW"]
    if r["cw"]["analisis"]:
        a = r["cw"]["analisis"]; L.append(f"- {a['freq']:.0f} Hz · {a['marcas']} marcas · ~{a['wpm']} ppm · lectura TENTATIVA: `{a['texto']}` (confianza {a['confianza']})")
    else:
        L += [f"- candidato {c['freq']:.0f} Hz (puntaje {c['puntaje']}, {c['marcas']} marcas)" for c in r["cw"]["candidatos"]] or ["- ninguno"]
    fm = r.get("fm") or {}
    if fm:
        L += ["", "## Tu sintonía frente al Doppler (radio FM sin corrección)"]
        vs = fm.get("ventana_sintonia") or []
        L += [f"- El satélite estuvo dentro de ±5 kHz de {r['freq_mhz']:.4f} MHz solo en {a:.0f}–{b:.0f} s (elevación hasta {e}°). Fuera de ese tramo su señal quedaba fuera del filtro del radio salvo que resintonizaras a mano." for a, b, e in vs] or ["- El satélite no llegó a estar dentro de ±5 kHz de tu sintonía (si seguiste el Doppler a mano, ignora esto)."]
        L += [f"- Portadora FM presente {e['t0']:.0f}–{e['t1']:.0f} s (ruido −{e['caida_db']} dB)" + (f", tono fijo {e['tono_hz']} Hz" + (f" con {e['armonicos']} armónico(s)" if e["armonicos"] else "") if e["tono_hz"] else "") + ". Es una señal en el audio, no necesariamente del satélite." for e in fm.get("episodios", [])]
    L += ["", "## Otros satélites cerca de la sintonía"] + [f"- {v['nombre']} ({v['norad']}) {v['mhz']} MHz {v['modo']}: máx {v['elev_max']}° desfase {v['desfase_khz']:+} kHz" for v in r["vecinos"]]
    if not r["vecinos"]:
        L.append("- ninguno")
    if (r.get("geoscan") or {}).get("fotos"):
        L += ["", "## Fotos recibidas (tramas Geoscan con CRC)"] + [f"- `{Path(r['geoscan']['archivos'][f['archivo']]).name}`: {f['trozos']} de {f['total']} trozos{', completa' if f['completa'] else ', incompleta (lo que falta no se rellena)'}" for f in r["geoscan"]["fotos"]]
    if (r.get("geoscan") or {}).get("tramas"):
        L += ["", f"## Paquetes Geoscan (con CRC, desde {r['geoscan']['fuente']})", "| n | bytes | indicativos | datos (hex) |", "|---|---|---|---|"]
        L += [f"| {t['n']} | {t['bytes']} | {t['indicativos']} | {t['hex']} |" for t in r["geoscan"]["tramas"]]
    if (r.get("usp") or {}).get("tramas"):
        L += ["", "## Telemetría USP (GMSK 9600, desde la IQ)", "| hora local | indicativos | bytes | batería (V) | amplificador (°C) | radio encendida (s) | datos (hex) |", "|---|---|---|---|---|---|---|"]
        for t in r["usp"]["tramas"]:
            m = t["telemetria"]; bat = f"{m['uab_mv'] / 1000:.2f}" if "uab_mv" in m else ""
            L.append(f"| {t['hora_local']} | {t['indicativos']} | {t['bytes']} | {bat} | {m.get('t_amp', '')} | {m.get('uptime_uhf', '')} | {t['hex']} |")
    ar = r.get("arica2") or {}
    if ar.get("n_tramas") or ar.get("parciales"):
        L += ["", "## Baliza en Morse de ARICA-2 (sin suma de comprobación)"]
        if ar.get("indicativo"):
            L.append(f"- Segundo {ar['indicativo']['segundo']}: `{ar['indicativo']['texto']}`")
        for bq in ar.get("bloques", []):
            L.append(f"- Segundo {bq['segundo']}: {bq['tipo']} `{bq['hex']}`")
            L += [f"  - {c}: {v}" for c, v in bq["campos"]]
        L += [f"- Segundo {p['segundo']}: lectura incompleta, no interpretada: `{p['lectura']}`" for p in ar.get("parciales", [])]
    ma = r.get("marina") or {}
    if ma.get("n_tramas") or ma.get("parciales"):
        L += ["", "## MARINA (baliza en Morse y telemetría, desde la IQ)",
              "El orden de los campos es el de satnogs-decoders; las unidades no están publicadas y van marcadas como supuestas."]
        for b in ma.get("balizas", []):
            L.append(f"- Segundo {b['segundo']} · Morse (sin suma de comprobación): `{b['texto']}`")
            L += [f"  - {c}: {v}" for c, v in b["campos"]]
        L += [f"- Segundo {p['segundo']} · Morse incompleto, no interpretado" + (f": `{p['lectura']}`" if p["lectura"] else "") for p in ma.get("parciales", [])]
        for q in ma.get("paquetes", []):
            L.append(f"- Segundo {q['segundo']} · {q['nombre']} (CRC correcto): `{q['texto'][:90]}`")
            L += [f"  - {c}: {v}" for c, v in q["campos"]]
    vf = r.get("voz_fm") or {}
    if vf.get("n_voces"):
        L += ["", "## Voces del repetidor FM (desde la IQ, sin ruido)",
              f"{vf['n_voces']} intervenciones de voz, {vf['segundos_voz']} s. Puede llevar indicativos y nombres de otras personas.", "",
              "| inicio (s) | fin (s) | calidad |", "|---|---|---|"]
        L += [f"| {t['t0']} | {t['t1']} | {t['calidad']} |" for t in vf["transmisiones"] if t["es_voz"]]
    uv = r.get("uvsq") or {}
    if uv.get("tramas"):
        L += ["", "## Paquetes de UVSQ-SAT NG (BPSK AX.25, desde la IQ)", "Campos de telemetría sin documentar.", "",
              "| segundo | bytes | indicativos | reloj de a bordo (UTC) | datos (hex) |", "|---|---|---|---|---|"]
        L += [f"| {t['segundo']} | {t['bytes']} | {t['indicativos']} | {t['reloj_utc']} | {t['hex']} |" for t in uv["tramas"]]
    ob = r.get("ootb") or {}
    if ob.get("tramas"):
        L += ["", "## Paquetes de Out of the Box (GMSK 9600, desde la IQ)", f"Portadora medida a {ob['desfase_hz']:+} Hz de la frecuencia nominal. Contenido sin documentar.", "",
              "| segundo | bytes | símbolos corregidos | longitud + datos + CRC (hex) |", "|---|---|---|---|"]
        L += [f"| {t['segundo']} | {t['bytes']} | {t['corregidos']} | {t['hex']} |" for t in ob["tramas"]]
    g = r.get("iqfsk") or {}
    if g.get("tramas"):
        L += ["", f"## Paquetes desde la IQ ({g['modo']})", f"Tramas de ruido de control: {g['controles']}.", "", "| n | bytes | indicativos | datos (hex) |", "|---|---|---|---|"]
        L += [f"| {t['n']} | {t['bytes']} | {t['indicativos']} | {t['hex']} |" for t in g["tramas"]]
    cv = r.get("canvas") or {}
    if cv.get("tramas"):
        L += ["", "## CANVAS (GMSK 9600, desde la IQ)", f"{cv['n_tramas']} paquetes con CRC ({cv['n_balizas']} balizas; {cv['n_corregidas']} con 1 o 2 bits corregidos y doble comprobación)."]
        if cv.get("estado"):
            L += ["", "| dato | valor |", "|---|---|"] + [f"| {a} | {c} |" for a, c in cv["estado"]]
        L += ["", "| segundo | tipo | bytes | bits corregidos | datos (hex) |", "|---|---|---|---|---|"]
        L += [f"| {t['segundo']} | {t['tipo']} | {t['bytes']} | {t['bits_corregidos']} | {t['hex']} |" for t in cv["tramas"]]
    h = r.get("hades") or {}
    if h.get("n_tm") or h.get("voz"):
        L += ["", f"## {h['nombre']} (FSK, desde la IQ)"]
        if h.get("voz"):
            L.append(f"- Voz CODEC2: {h['voz']['n_paquetes']} paquete(s), {h['voz']['segundos']} s. Sin suma de comprobación.")
        if h.get("telemetria"):
            L += ["", "| segundo | tipo | paquete | datos (hex) |", "|---|---|---|---|"]
            L += [f"| {t['segundo']} | {t['tipo']} | {t['nombre']} | {t['hex']} |" for t in h["telemetria"]]
        for t in h.get("telemetria") or []:
            if t.get("campos"):
                L += ["", f"### {t['nombre']} (segundo {t['segundo']})", "| campo | valor |", "|---|---|"]
                L += [f"| {k} | {v} |" for k, v in t["campos"]]
    gt = (r.get("geoscan") or {}).get("telemetria") or []
    if gt:
        L += ["", "## Telemetría Geoscan", "| trama | campo | valor |", "|---|---|---|"]
        L += [f"| {t['n']} | {a} | {b} |" for t in gt for a, b in t["campos"]]
    s7 = r.get("so127") or {}
    if any(s7.get(k) for k in ("n_paquetes", "n_tm", "voz")):
        L += ["", f"## SO-127 ({s7.get('modo', 'FSK')}; desde la IQ)"]
        if s7.get("n_paquetes"):
            L += [f"- Imagen SSDV: {s7['n_paquetes']} paquete(s) con CRC32 correcto; {s7['n_mcus']} de {s7['mcus_total']} bloques.",
                  "- Con corrección Reed-Solomon (y CRC32); la cuantización se supuso de calidad máxima (brillo y color pueden variar)."]
        if s7.get("voz"):
            L.append(f"- Voz CODEC2: {s7['voz']['n_paquetes']} paquete(s), {s7['voz']['segundos']} s. Sin suma de comprobación.")
        if s7.get("telemetria"):
            L += ["", "| segundo | paquete | campo | valor |", "|---|---|---|---|"]
            L += [f"| {t['segundo']} | {t['nombre']} | {a} | {b} |" for t in s7["telemetria"] for a, b in t["campos"]]
    if (r.get("origami") or {}).get("n_tramas"):
        L += ["", "## Telemetría CW de FO-126 (desde la IQ)", "Sin suma de comprobación; significado de los bytes deducido, no oficial.", "",
              "| segundo | batería (V) | temp. batería (°C) | transceptor / banda C (°C) | giro X / Y / Z (°/s) | bytes |", "|---|---|---|---|---|---|"]
        v = lambda x: "—" if x is None else x
        for t in r["origami"]["tramas"]:
            m = t["campos"]
            L.append(f"| {t['segundo']} | {v(m['bateria_v'])} | {v(m['temp_bateria_c'])} | {v(m['temp_transceptor_c'])} / {v(m['temp_banda_c_c'])} | "
                     f"{v(m['giro_x'])} / {v(m['giro_y'])} / {v(m['giro_z'])} | {t['bytes']} |")
    if (r.get("camsat") or {}).get("n_tramas"):
        cs = r["camsat"]; L += ["", "## Telemetría CW de CAS-2T (desde la IQ)", "Sin suma de comprobación; no se conoce qué mide cada grupo. El número es una hipótesis (abreviaturas morse habituales).", "",
                                "Por voto: `" + " ".join(c["valor"] for c in cs["consenso"]) + "`", "", "| grupo | leído | transmisiones que lo apoyan | número (hipótesis) |", "|---|---|---|---|"]
        L += [f"| {c['grupo']} | `{c['valor']}` | {c['ciclos']} | {camsat.numero(c['valor'])} |" for c in cs["consenso"]]
    if r.get("grsat"):
        L += ["", "## Tramas de datos (perfil del satélite en gr_satellites, con CRC o Reed-Solomon)"]
        L += [f"- {f['modo']} · {f['bytes']} bytes · `{f['hex'][:96]}…`" for f in r["grsat"]["tramas"]]
    if (r.get("ssdv") or {}).get("imagenes"):
        L += ["", "## Imágenes SSDV (CRC32 correcto)"]
        L += [f"- {i['indicativo']} · imagen {i['id']}: {i['paquetes']} paquetes, {i['bloques']} de {i['total']} bloques · `{Path(i['archivo']).name}`" for i in r["ssdv"]["imagenes"]]
        L += [f"  - Imagen {i['id']} sumando {i['sumada']['pases']} pases: {i['sumada']['bloques']} de {i['sumada']['total']} bloques · `{Path(i['sumada']['archivo']).name}`"
              for i in r["ssdv"]["imagenes"] if i.get("sumada")]
    if r.get("cw_iq"):
        L += ["", "## Baliza Morse leída desde la I/Q (lectura TENTATIVA, sin suma de comprobación)"]
        L += [f"- Segundo {g['segundo']}: `{g['texto']}`" for g in r["cw_iq"]["lecturas"]]
    if r["digital"]:
        L += ["", "## Decodificación digital", "| perfil | tramas | fuertes | controles de ruido |", "|---|---|---|---|"]
        L += [f"| {k} | {v['tramas']} | {len(v['fuertes'])} | {v['controles']} |" for k, v in r["digital"].items()]
    L += ["", "Nota: una trama AX.25 corta sin indicativo legible casi siempre es un falso positivo del ruido."]
    if r.get("kostka"):
        L += kostka_pase.resumen_md(r["kostka"])
    for titulo, lineas, ok in informe.hallazgos(r, "es"):
        if titulo.startswith(("Telemetría AO-73", "Tramas de T.MicroSat")):
            L += ["", f"## {titulo}"] + [f"- {x}" for x in lineas]
    L += [f"- ⚠ {a}" for a in r.get("avisos_datos", [])]
    return "\n".join(L) + "\n"


def _registrar(r, loc0, utc0):
    cab = ["fecha_local", "hora_local", "hora_utc", "satelite", "norad", "sintonia_mhz", "elev_max", "duracion_s", "veredicto", "carpeta"]
    filas = []
    if C.REGISTRO.exists():
        with open(C.REGISTRO, encoding="utf-8-sig", newline="") as fh:
            filas = [f for f in csv.reader(fh, delimiter=";")][1:]
    filas = [f for f in filas if f and f[-1] != r["id"]]          # reanalizar reemplaza la fila, no la duplica
    filas.append([f"{loc0:%Y-%m-%d}", f"{loc0:%H:%M:%S}", f"{utc0:%H:%M:%S}", r["nombre"], r["norad"], f"{r['freq_mhz']:.4f}", r["elev_max"], round(r["niveles"]["duracion_s"]), r["veredicto"], r["id"]])
    with open(C.REGISTRO, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh, delimiter=";"); w.writerow(cab); w.writerows([C.celda_csv(v) for v in f] for f in filas)


def listar():
    out = []
    for p in sorted(C.CAPTURAS.glob("*/resultado.json"), reverse=True):
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
            out.append({"id": r["id"], "nombre": r["nombre"], "inicio_local": r["inicio_local"], "elev_max": r["elev_max"], "veredicto": r["veredicto"],
                        "sstv": len(r["sstv"]), "norad": r["norad"]})
        except Exception:
            pass
    return out
