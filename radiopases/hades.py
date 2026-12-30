# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
# Formato adaptado de AMSAT EA (CC BY 4.0), modificado, y de HADESx-Decoder de N6RFM (MIT). Ver CREDITOS.md.
"""UNNE-1B (HADES-E2 / SO-131) y HADES-L, de AMSAT EA: telemetria y voz por FSK desde la IQ.

Comparten con SO-127 la sincronia BF35, el scrambler y el CRC-16, asi que se usa el mismo demodulador (so127.rastrear).
UNNE-1B: 200 Bd, tonos separados unos 1640 Hz, sin byte de largo en la telemetria, direccion 0xC, voz tipo 15.
HADES-L: 800 Bd, 1600 Hz, con byte de largo, direccion 5, voz tipo 11.
Un paquete de telemetria solo se acepta si su CRC-16 cierra. Los campos de UNNE-1B se traducen en hades_tm.py; de HADES-L
se muestran el tipo y los bytes descifrados. Formato segun HADESx-Decoder de N6RFM (MIT) y AMSAT EA (CC BY 4.0)."""
import csv
from . import so127 as SO, so127_tm as TM, so127_voz as VOZ, publicar_voz, hades_tm
from .audio import leer_iq

NOMBRES_UNNE = {1: "Energía", 2: "Temperaturas", 3: "Estado", 4: "Estadísticas de energía", 5: "Estadísticas de temperatura",
                6: "Sensores solares", 8: "Despliegue de antena", 9: "Energía detallada", 10: "Juego Nebrija (Space Cowboy II)",
                12: "Efemérides", 14: "Series de tiempo", 15: "Voz"}
NOMBRES_L = {3: "Estado", 7: "Experimento Lofith", 8: "Despliegue de antena", 9: "Energía detallada", 12: "Efemérides", 14: "Series de tiempo", 15: "Mensaje ICM"}
NOMBRES_EN = {1: "Power", 2: "Temperatures", 3: "Status", 4: "Power statistics", 5: "Temperature statistics", 6: "Sun sensors", 7: "Lofith experiment",
              8: "Antenna deployment", 9: "Extended power", 10: "Nebrija game payload", 12: "Ephemeris", 14: "Time series", 15: "Voice / ICM message"}
LARGOS_UNNE = {1: 31, 2: 17, 3: 29, 4: 35, 5: 27, 6: 135, 8: 31, 9: 123, 10: 17, 12: 64, 14: 38}
LARGOS_L = {1: 31, 2: 17, 3: 41, 4: 35, 5: 27, 7: 23, 8: 31, 9: 123, 11: 37, 12: 64, 14: 38, 15: 101}

SATELITES = {
    101101: {"nombre": "UNNE-1B (SO-131)", "base": "UNNE-1B", "alias": ("UNNE1B", "HADESE2", "SO131"), "f_hz": 436_888_000, "nombres": NOMBRES_UNNE,
             "modos": (SO.Modo(200, 1640.0, 0xC, LARGOS_UNNE, con_largo=False, voz_tipo=15, umbral=3.5),)},
    98206: {"nombre": "HADES-L", "base": "HADES-L", "alias": ("HADESL",), "f_hz": 436_665_000, "nombres": NOMBRES_L,
            "modos": (SO.Modo(800, 1600.0, 5, LARGOS_L, con_largo=True, voz_tipo=11),)},
}


def es_hades(norad, nombre=""):
    if int(norad) in SATELITES:
        return int(norad)
    n = "".join(ch for ch in str(nombre or "").upper() if ch.isalnum())
    return next((k for k, v in SATELITES.items() if n and any(a in n for a in v["alias"])), None)


def analizar(num, ruta_iq, carpeta, log=print, progreso=lambda p: None):
    info = SATELITES[num]; nom = info["nombre"]
    m = info["modos"][0]
    out = {"nombre": nom, "modo": f"FSK {m.baud} Bd: telemetría y voz", "n_tm": 0, "telemetria": [], "voz": None, "avisos": [], "archivos": {}}
    iq = leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != SO.FS:
        out["avisos"].append(f"{nom}: para leer sus datos hace falta la grabación IQ (banda base, 48 kHz) del SDR: carga ese WAV (48 kHz, con el nombre terminado en _IQ) o un ZIP que lo incluya. El audio solo no sirve.")
        return out
    r = SO.buscar_paquetes(iq[1], log=log, progreso=progreso, modo=m, nombre=nom)
    out["ventanas_con_senal"] = r["activas"]
    for cuerpo, seg in sorted(r["tm"].items(), key=lambda a: a[1]):
        claro = TM.abrir(cuerpo); tipo = claro[0] >> 4
        out["telemetria"].append({"segundo": seg, "tipo": tipo, "nombre": info["nombres"].get(tipo, f"Tipo {tipo}"), "nombre_en": NOMBRES_EN.get(tipo, f"Type {tipo}"), "bytes": len(claro), "hex": claro.hex(), "campos": hades_tm.campos(tipo, claro) if num == 101101 else []})
    out["n_tm"] = len(out["telemetria"])
    if r["tm"] or r["voz_grupos"]:
        carpeta.mkdir(parents=True, exist_ok=True)
    if out["n_tm"]:
        tabla = carpeta / f"{info['base']}_telemetria.csv"
        with open(tabla, "w", newline="", encoding="utf-8-sig") as fh:
            wr = csv.DictWriter(fh, list(out["telemetria"][0])); wr.writeheader()
            wr.writerows([{**t, "campos": "; ".join(f"{k}: {v}" for k, v in t["campos"])} for t in out["telemetria"]])
        out["archivos"]["csv"] = tabla
        out["avisos"].append(f"{nom}: {out['n_tm']} paquete(s) de telemetría con CRC correcto. "
                             + ("Sus campos se muestran traducidos." if any(t["campos"] for t in out["telemetria"]) else "Se muestran en hexadecimal: sus campos aún no se interpretan."))
    if r["voz_grupos"]:
        n = sum(c is not None for g in r["voz_grupos"] for c in g)
        wav = carpeta / f"{info['base']}_voz_codec2.wav"
        try:
            dur = VOZ.a_wav(r["voz_grupos"], wav)
        except Exception as e:
            dur = 0.0; out["avisos"].append(f"{nom}: la voz CODEC2 no se pudo decodificar ({e}).")
        out["voz"] = {"n_paquetes": n, "segundos": dur, "mensajes": len(r["voz_grupos"]), "inicios": r["voz_inicios"], "mensaje": publicar_voz.reconocer(r["voz_grupos"])}
        if dur:
            out["archivos"]["voz"] = wav
            out["avisos"].append(f"{nom}: voz CODEC2 ({n} paquetes, {dur} s). No tiene suma de comprobación: puede oírse deformada.")
        else:
            out["avisos"].append(f"{nom}: se vieron {n} paquetes de voz, pero falta el programa c2dec para oírlos.")
    if not (out["n_tm"] or out["voz"]):
        out["avisos"].append(f"{nom}: no se leyó ningún paquete" + (f" (hubo {r['activas']} ventana(s) con dos tonos separados {m.sep:.0f} Hz)." if r["activas"] else ".")
                             + " Eso no demuestra que no transmitiera: conserva la grabación.")
    log(f"{nom}: {out['n_tm']} paquete(s) de telemetría, voz {(out['voz'] or {}).get('n_paquetes', 0)}")
    return out
