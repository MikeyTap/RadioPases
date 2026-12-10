# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
# Campos de telemetria derivados de satnogs-decoders (Libre Space Foundation), AGPL-3.0. Ver CREDITOS.md.
"""OptiSat: estructura de la telemetria dentro de las tramas AX.25 (sin significado fisico confirmado).

Lo que se comprobo con el pase del 1-12-2026 (28 tramas, dos rafagas de datos):
- La informacion de cada trama empieza por [contador][11][01][33][contador2][05][01]. Los dos contadores suben de 1 en 1
  entre tramas consecutivas. Por eso NO son tension ni corriente: el decodificador de SatNOGS (optisat.ksy) los lee como
  «battery_voltage_mv» y «current_ma», y su «tension de 4,35 a 4,60 V» es solo ese contador de 8 bits (0x1100 a 0x11FF).
- El resto es una secuencia de registros [id][00][marca][largo] + datos. Un registro largo se reparte entre tramas: cada
  trama repite el encabezado con lo que RESTA del registro. Al juntar los trozos, el total coincide exacto con el largo
  declarado, y eso comprueba la estructura. Falta el trozo de las tramas que no se recibieron.
- Que significan los registros (ids 0x01, 0x06 ... 0x64) no esta publicado: aqui solo se separan y se guardan en hex.
  Hay valores que cambian entre las dos rafagas (contadores o medidas) y otros constantes; no se interpretan."""
import csv
import datetime as dt

MARCA = b"\x11\x01\x33"
ENCABEZADO = 7                       # contador, 11 01 33, contador2, 05, 01
SALTO_RAFAGA_S = 5.0


def _trozos(info):
    """[(id, marca, resta_declarada, bytes)] de la informacion de una trama; None si no tiene la forma esperada."""
    if len(info) < ENCABEZADO + 4 or info[1:4] != MARCA or info[5:7] != b"\x05\x01":
        return None
    i = ENCABEZADO; out = []
    while i + 4 <= len(info):
        rid, cero, marca, resta = info[i], info[i + 1], info[i + 2], info[i + 3]
        if cero != 0:
            return None
        i += 4; datos = info[i:i + resta]; i += len(datos)
        out.append((rid, marca, resta, datos))
    return out


def estructurar(tramas):
    """tramas: [{"utc": iso, "hex": str}, ...] de OptiSat. Devuelve registros reensamblados y la cuenta de tramas perdidas."""
    filas = []
    for t in tramas:
        d = bytes.fromhex(t["hex"])
        if len(d) < 16:
            continue
        info = d[16:]; tz = _trozos(info)
        if tz is not None:
            filas.append((dt.datetime.fromisoformat(t["utc"]), info[0], info[4], tz))
    filas.sort(key=lambda f: f[0])
    out = {"n_tramas": len(filas), "rafagas": [], "registros": [], "ids": [], "avisos": []}
    if not filas:
        return out
    # rafagas: separadas por un hueco de tiempo grande
    grupos = [[filas[0]]]
    for f in filas[1:]:
        if (f[0] - grupos[-1][-1][0]).total_seconds() > SALTO_RAFAGA_S:
            grupos.append([])
        grupos[-1].append(f)
    for k, g in enumerate(grupos, 1):
        esperadas = ((g[-1][1] - g[0][1]) % 256) + 1
        out["rafagas"].append({"n": k, "utc_ini": g[0][0].isoformat(timespec="seconds"), "utc_fin": g[-1][0].isoformat(timespec="seconds"),
                               "recibidas": len(g), "esperadas": esperadas, "perdidas": max(0, esperadas - len(g)),
                               "contador_ini": g[0][1], "contador_fin": g[-1][1]})
        abierto = None; previo = None
        for utc, c1, c2, tz in g:
            consecutivo = previo is not None and c1 == (previo + 1) & 255
            primero = True
            for rid, marca, resta, datos in tz:
                if primero and abierto is not None and consecutivo and abierto["id"] == rid and abierto["resta"] == resta and resta > 0:
                    abierto["datos"] += datos; abierto["resta"] = resta - len(datos); abierto["contadores"].append(c1)
                else:
                    abierto = {"rafaga": k, "utc": utc.isoformat(timespec="seconds"), "id": rid, "total": resta, "datos": bytearray(datos),
                               "resta": resta - len(datos), "contadores": [c1]}
                    out["registros"].append(abierto)
                primero = False
            previo = c1
    regs = []
    for r in out["registros"]:
        completo = r["resta"] == 0 and len(r["datos"]) == r["total"]
        regs.append({"rafaga": r["rafaga"], "utc": r["utc"], "id": r["id"], "id_hex": f"0x{r['id']:02x}", "tamano": r["total"], "recibido": len(r["datos"]),
                     "completo": completo, "contadores": r["contadores"], "hex": bytes(r["datos"]).hex()})
    out["registros"] = regs; out["ids"] = sorted({r["id"] for r in regs})
    out["n_completos"] = sum(r["completo"] for r in regs)
    perdidas = sum(b["perdidas"] for b in out["rafagas"])
    if perdidas:
        out["avisos"].append(f"OptiSat: faltan {perdidas} trama(s) dentro de las ráfagas (contador salteado); sus trozos de registro no se pueden recuperar.")
    return out


def guardar_csv(est, ruta):
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.writer(fh)
        wr.writerow(["rafaga", "utc", "id", "id_hex", "tamano_bytes", "recibido_bytes", "completo", "contadores_de_trama", "hex"])
        for r in est["registros"]:
            wr.writerow([r["rafaga"], r["utc"], r["id"], r["id_hex"], r["tamano"], r["recibido"], "si" if r["completo"] else "no", " ".join(map(str, r["contadores"])), r["hex"]])
    return ruta
