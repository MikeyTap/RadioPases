# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Motor general: lo que se intenta con la I/Q de CUALQUIER satélite, tenga o no decodificador propio.

Orden: 1) paquetes con un barrido de modos comunes (solo si nadie sacó tramas), 2) imágenes SSDV y fragmentos «IMG»
dentro de las tramas y en la señal, 3) baliza en Morse (si no hubo tramas), 4) voces FM (si no hubo nada más).
Todo lo que se da por recibido pasa una comprobación (CRC o Reed-Solomon). El Morse no la tiene: se marca como tentativo."""
import collections
import re
import subprocess
from pathlib import Path
import tempfile
import concurrent.futures
import numpy as np
from scipy.io import wavfile
from . import config as C, camsat, digital, iq_generico, marina_imagen, mensajes, origami, patrones, perfiles as P, ssdv, voz_fm
from .audio import leer_iq

FS = 48000
# (baudios, desviación Hz, tramas): los modos corrientes en CubeSats de aficionado
MODOS = [(9600, 2400, ("AX.25 G3RUH", "AX.25", "AX100 ASM+Golay", "USP")), (9600, 4800, ("GEOSCAN",)),
         (4800, 1200, ("AX.25 G3RUH", "AX.25", "AX100 ASM+Golay")), (2400, 600, ("AX.25 G3RUH", "AX100 ASM+Golay")),
         (1200, 600, ("AX.25 G3RUH",))]
DEDICADOS_CW = ("kostka", "marina", "arica2", "camsat", "origami")


def _perfiles_ciegos(carpeta, f_hz):
    """Un perfil de gr_satellites por cada velocidad: [(ruta, transmisor)]."""
    carpeta.mkdir(parents=True, exist_ok=True)
    out = []
    for baud, dev, tramas in MODOS:
        L = ["name: Desconocido", "norad: 99999", "data:", "  &t Telemetry:", "    unknown", "transmitters:"]
        for k, trama in enumerate(tramas, 1):
            L += [f"  tx{k} {baud} {trama}:", f"    frequency: {f_hz:.0f}", "    modulation: FSK", f"    baudrate: {baud}",
                  f"    deviation: {dev}", f"    framing: {trama}"]
            if trama == "GEOSCAN":
                L.append("    frame size: 74")
            L += ["    data:", "    - *t"]
        ruta = carpeta / f"ciego_{baud}_{dev}.yml"
        ruta.write_text("\n".join(L) + "\n", encoding="utf-8")
        out += [(str(ruta), t) for t in iq_generico.transmisores(ruta)]
    return out


def _con_senal(z, pares):
    """Solo las velocidades en las que se ve alguna ráfaga FSK (ahorra muchos minutos)."""
    vistos, out = {}, []
    for ruta, t in pares:
        clave = (t["baud"], t["dev"])
        if clave not in vistos:
            vistos[clave] = iq_generico.desfase_rafagas(z, *clave) is not None
        if vistos[clave]:
            out.append((ruta, t))
    return out


CON_COMPROBACION = ("AX.25", "AX100", "CCSDS", "USP", "GEOSCAN", "Mobitex", "AO-40", "AALTO", "NGHam", "Reed Solomon")

PASADAS_MIN, PASADAS_MAX = 6, 12
DESFASES = (0, 3000, -3000, 1500, -1500, 4500)          # Hz; cada vuelta mira un poco al lado y aparecen otras tramas


def _perfiles_del_satelite(norad):
    """Perfiles de gr_satellites del satélite cuyos formatos comprueban la trama (CRC o Reed-Solomon)."""
    for pf in digital.perfiles_existentes([norad]):
        texto = open(pf, encoding="utf-8", errors="replace").read()
        if any(k in m for m in re.findall(r"^\s*framing:\s*(.+)$", texto, re.M) for k in CON_COMPROBACION):
            yield pf


def _correr_iq(pf, ruta_iq, desfase=0):
    r = subprocess.run([C.GRSAT, pf, "--wavfile", str(ruta_iq), "--samp_rate", str(FS), "--iq", "--hexdump", "--f_offset", str(desfase)],
                       env=C.entorno_gr(), capture_output=True, text=True, errors="replace", timeout=900)
    return digital.tramas_hexdump(r.stdout)


def ubicar(ruta_iq, norad, tramas, log=print, rafagas=8, ventana=4, paso=3):
    """Pone 'segundo' a tramas del perfil del satélite, para que las publicaciones usen su sonido real.

    Decodifica trozos cortos en paralelo y para cuando tiene 'rafagas' momentos distintos y todos los mensajes de texto."""
    iq = wavfile.read(str(ruta_iq), mmap=True)[1]
    faltan = {t["hex"]: t for t in tramas if t.get("segundo") is None}
    textos = {x for h in faltan if (x := mensajes.extraer(bytes.fromhex(h)))}
    perfiles, momentos = list(_perfiles_del_satelite(norad)), []
    with tempfile.TemporaryDirectory() as tmp, concurrent.futures.ThreadPoolExecutor(6) as hilos:
        def mirar(a, dur=ventana):
            ruta = Path(tmp) / f"{a}_{dur}.wav"
            wavfile.write(str(ruta), FS, np.asarray(iq[int(a * FS):int((a + dur) * FS)]))
            hallados = [t["bytes"].hex() for pf in perfiles for t in _correr_iq(pf, ruta)]
            ruta.unlink()
            return a, hallados
        inicios = list(range(0, max(1, len(iq) // FS - 1), paso))
        for k in range(0, len(inicios), 12):
            for a, hallados in hilos.map(mirar, inicios[k:k + 12]):
                nuevas = [h for h in hallados if h in faltan]
                if not nuevas:
                    continue
                # trozos de 1,5 s dentro del acierto: la trama está donde coinciden los que la vuelven a sacar.
                # (la señal más fuerte no sirve: en un repetidor puede ser una voz y no los datos)
                finos = list(hilos.map(lambda d: mirar(a + d, 1.5), (0, 0.5, 1, 1.5, 2, 2.5)))
                for h in nuevas:
                    donde = [ini for ini, hs in finos if h in hs]
                    if not donde:                          # no se deja ubicar con precisión: mejor sin hora que mal puesta
                        continue
                    lo, hi = max(donde), min(donde) + 1.5
                    segundo = round(lo if lo < hi else min(donde), 2)
                    faltan.pop(h)["segundo"] = segundo
                    textos.discard(mensajes.extraer(bytes.fromhex(h)))
                    if all(abs(segundo - m) > 1.5 for m in momentos):
                        momentos.append(segundo)
            if len(momentos) >= rafagas and not textos:
                break
    log(f"Motor general: ubicados {len(momentos)} momentos con tramas en la grabación")


def del_satelite(ruta_iq, norad, log=print):
    """El perfil propio del satélite en gr_satellites, directamente sobre la I/Q: vale para cualquier modulación (BPSK incluida).

    El audio FM no sirve para BPSK. Solo se admiten tramas de formatos con CRC o Reed-Solomon."""
    out, vistas = [], set()
    for pf in _perfiles_del_satelite(norad):
        log("Motor general: decodificando la I/Q con el perfil del satélite en gr_satellites")
        # gr_satellites no siempre saca las mismas tramas de la misma grabación: se repite y se juntan.
        # Se para cuando dos vueltas seguidas no traen nada nuevo (al menos PASADAS_MIN, como mucho PASADAS_MAX).
        sin_nada = 0
        for k in range(1, PASADAS_MAX + 1):
            antes = len(out)
            for t in _correr_iq(pf, ruta_iq, DESFASES[(k - 1) % len(DESFASES)]):
                h = t["bytes"].hex()
                if h and h not in vistas:
                    vistas.add(h)
                    out.append({"modo": t["tx"], "hex": h, "bytes": len(t["bytes"])})
            sin_nada = 0 if len(out) > antes else sin_nada + 1
            if k >= PASADAS_MIN and sin_nada >= 2:
                break
    return {"n_tramas": len(out), "tramas": out} if out else None


def _con_sentido(segundo, palabras):
    limpias = [w for w in palabras if w != "??" and "*" not in w]
    letras = "".join(limpias)
    # el ruido leído como Morse sale casi todo E, T e I, y en palabras sueltas
    if (len(limpias) >= 4 and len(letras) >= 12 and len(limpias) >= 0.7 * len(palabras)
            and sum(c not in "ETI" for c in letras) >= 0.6 * len(letras) and sum(len(w) >= 3 for w in limpias) >= 2):
        return {"segundo": round(segundo, 1), "texto": " ".join(palabras)}
    return None


def morse(z):
    """Baliza Morse leída desde la I/Q, sin saber de quién es. None si no hay una lectura con sentido.

    Se prueban dos ritmos: el lento (voto entre 16 ajustes) y el rápido (8 ajustes; se exige que dos coincidan)."""
    for hz in origami._portadoras(z):
        b, centro, _ = camsat._seguir(z, hz)
        buenos = [g for seg in origami._leer(b) if (g := _con_sentido(seg[0][0], [w for _, w in seg]))]
        if not buenos:
            lecturas = sorted((t, tuple(p)) for ancho, um in camsat.AJUSTES for t, p in camsat._transmisiones(b, ancho, um))
            comunes = collections.Counter(w for _, p in lecturas for w in set(p) if len(w) >= 3 and "*" not in w)
            # palabra «con letras de verdad» (un nombre o indicativo) oída igual muchas veces: el ruido no hace eso.
            # La telemetría puede ser casi toda T (cero abreviado), así que aquí no se mira la proporción de E/T/I.
            firmas = {w for w, n in comunes.items() if n >= 6 and len(w) >= 5 and len(set(w) - set("ETI")) >= 3}
            for t, p in sorted(lecturas, key=lambda r: -sum(comunes[w] >= 4 for w in r[1])):
                # de cada transmisión se queda la lectura que más coincide con las demás
                if firmas & set(p) and all(abs(t - g["segundo"]) > 20 for g in buenos):
                    buenos.append({"segundo": round(t, 1), "texto": " ".join(p)})
            buenos.sort(key=lambda g: g["segundo"])
        if buenos:
            veces = collections.Counter(w for g in buenos for w in g["texto"].split() if len(w) >= 3 and w != "??")
            return {"portadora_hz": round(centro), "lecturas": buenos, "repetidas": [w for w, n in veces.most_common(8) if n >= 2]}
    return None


def analizar(res, ruta_iq, utc0, tle, perfil, f_sintonia, f_sat, res_dir, rel, rx=None, log=print, progreso=lambda p: None, propio=False):
    """Completa 'res' con lo que el motor general encuentre. No sustituye nada de los decodificadores propios."""
    iq = leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != FS:
        return
    avisos, rx = res["avisos_datos"], rx or {}
    z = np.asarray(iq[1], np.complex64)
    z = z / (np.std(z) + 1e-20)
    sintonia = float(rx.get("nominal_hz") or f_sintonia)
    zc = iq_generico.centrar(z, tle, utc0, perfil, f_sat, sintonia, rx.get("doppler_correction"), 9600, 2400, [], res["nombre"])
    hay_tramas = bool(patrones.tramas_de(res) or (res.get("kostka") or {}).get("tramas"))

    # 1) paquetes: primero el perfil propio del satélite (si gr_satellites lo conoce)
    if not hay_tramas and C.GRSAT and res.get("norad"):
        try:
            d = del_satelite(ruta_iq, int(res["norad"]), log)
            if d:
                res["grsat"] = d
                hay_tramas = True
                ubicar(ruta_iq, int(res["norad"]), d["tramas"], log)
        except Exception as e:
            avisos.append(f"Motor general (perfil del satélite): falló ({e})"); log(f"Motor general, perfil: {e}")

    # 1b) barrido de modos corrientes
    # el barrido es lento (hasta 45 min en un pase con muchas ráfagas): solo para satélites sin decodificador ni perfil propio
    if (not propio and not hay_tramas and not res.get("sstv") and C.GRSAT and not (res.get("iqfsk") or {}).get("n_tramas")
            and not digital.perfiles_existentes([int(res.get("norad") or 0)])):
        try:
            pares = _con_senal(zc, _perfiles_ciegos(res_dir / "universal", f_sat))
            if pares:
                log("Motor general: se ven ráfagas FSK, se prueban los modos corrientes")
                d = iq_generico.analizar(res["nombre"], pares, ruta_iq, utc0, tle, perfil, f_sintonia, f_sat, res_dir / "IQ_general",
                                         rx=rx, log=log, progreso=lambda p: progreso(0.5 * p))
                if d["n_tramas"] and not d["controles"]:      # si el ruido de control también da tramas, no se aceptan
                    d["archivos"] = {k: rel(v) for k, v in (d.get("archivos") or {}).items()}
                    d["general"] = True
                    res["iqfsk"] = d; avisos += d["avisos"]
                    hay_tramas = True
        except Exception as e:
            avisos.append(f"Motor general (paquetes): falló ({e})"); log(f"Motor general, paquetes: {e}")

    # 2) imágenes: SSDV dentro de las tramas y directamente en la señal
    try:
        ya = (res.get("so127") or {}).get("n_paquetes") or ((res.get("kostka") or {}).get("imagen") or {}).get("imagenes")
        if not ya:
            tramas = [(round(t, 2), d) for t, d, _ in patrones.tramas_de(res)]
            paquetes, detectados = ssdv.en_tramas(tramas), 0
            if paquetes:
                d = ssdv.guardar(paquetes, detectados, res_dir / "SSDV", rel, log=log)
                if d["imagenes"]:
                    res["ssdv"] = d
    except Exception as e:
        avisos.append(f"Motor general (imágenes SSDV): falló ({e})"); log(f"Motor general, SSDV: {e}")

    # 2b) fragmentos «IMG,…» (imagen en texto base64) venga de quien venga
    try:
        if not res.get("marina"):
            textos = [t for f in mensajes._tramas({k: res.get(k) for k in mensajes.SECCIONES})
                      if "IMG," in (t := bytes.fromhex(f["hex"]).decode("latin-1"))]
            if textos:
                imgs, av = marina_imagen.armar([t[t.index("IMG,"):] for t in textos], res_dir / "IMG")
                avisos += av
                for im in imgs:
                    im["archivo"] = rel(im["archivo"]) if im.get("archivo") else None
                if imgs:
                    res["fragmentos_img"] = imgs
    except Exception as e:
        log(f"Motor general, fragmentos IMG: {e}")

    # 3) Morse desde la I/Q
    if not hay_tramas and not res.get("sstv") and not any(res.get(k) for k in DEDICADOS_CW):
        try:
            progreso(0.85)
            d = morse(zc)
            if d:
                res["cw_iq"] = d
                log(f"Motor general: baliza Morse (tentativa) en la portadora {d['portadora_hz']:+} Hz")
        except Exception as e:
            log(f"Motor general, Morse: {e}")

    # 4) voces FM en un satélite que no estaba marcado como repetidor
    if not hay_tramas and not res.get("sstv") and not res.get("ssdv") and not res.get("cw_iq") and not res.get("voz_fm") and not res.get("melodias"):
        try:
            progreso(0.92)
            d = voz_fm.analizar(ruta_iq, res_dir / "VOCES_FM", log=log, progreso=lambda p: progreso(0.92 + 0.07 * p))
            if d.get("n_voces", 0) >= 2:
                d["archivos"] = {k: rel(v) for k, v in (d.get("archivos") or {}).items()}
                res["voz_fm"] = d
        except Exception as e:
            log(f"Motor general, voces: {e}")
