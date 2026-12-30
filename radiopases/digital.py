# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Decodificacion digital con gr_satellites (opcional) y controles de ruido para descartar falsos positivos."""
import os, re, subprocess
import numpy as np
from . import config as C, perfiles as P

FS = 48000


def perfiles_existentes(norads):
    """Perfiles de gr_satellites para esos NORAD; si la version instalada no trae ninguno, los propios de RadioPases."""
    d = C.satyaml_dir(); out = []
    if not d:
        return out
    for f in os.listdir(d):
        if f.endswith(".yml"):
            txt = (d / f).read_text(encoding="utf-8", errors="replace"); m = re.search(r"^norad:\s*(\d+)", txt, re.M)
            if m and int(m.group(1)) in norads:
                out.append(str(d / f))
    if not out:
        out = [str(r) for r in (P.escribir(n) for n in dict.fromkeys(norads)) if r]
    return out


def _framings(tx):
    d = f"{tx.get('description', '')} {tx.get('mode', '')}".upper()
    if "GEOSCAN" in d: return ["GEOSCAN"]            # su descripcion en SatNOGS tambien dice AX.25
    if "USP" in d: return ["USP"]
    if "G3RUH" in d: return ["AX.25 G3RUH"]
    if "AX.100" in d or "AX100" in d: return ["AX100 ASM+Golay", "AX100 Reed Solomon"]
    if "AX.25" in d or "AFSK" in d: return ["AX.25", "AX.25 G3RUH"]
    return ["AX.25 G3RUH", "AX.25", "AX100 ASM+Golay", "USP"]


def generar_perfil(nombre, norad, txs, salida, f_hz):
    """Perfil gr_satellites desde SatNOGS. Solo baud <= 9600 y a menos de 200 kHz (lo que cabe en el audio de un radio FM)."""
    L = [f"# Perfil generado para {nombre}", f"name: {nombre}", f"norad: {norad}", "data:", "  &ax25 AX.25:", "    telemetry: ax25",
         "  &raw Desconocido:", "    unknown", "transmitters:"]; n = 0
    for tx in txs:
        baud = tx.get("baud"); mode = (tx.get("mode") or "").upper()
        if not baud or baud > 9600 or abs(tx["downlink_low"] - f_hz) > 200e3 or not any(k in mode for k in ("FSK", "GMSK", "MSK", "AFSK")):
            continue
        afsk = "AFSK" in mode                         # AFSK sobre FM: dos tonos de audio, no la frecuencia de la portadora
        for fr in _framings(tx):
            n += 1
            L += [f"  {int(baud)}bd {fr} {n}:", f"    frequency: {tx['downlink_low']}", f"    modulation: {'AFSK' if afsk else 'FSK'}", f"    baudrate: {int(baud)}"]
            L += ["    af_carrier: 1700", "    deviation: -500"] if afsk else [f"    deviation: {int(baud) // 4}"]
            L += [f"    framing: {fr}"] + (["    frame size: 74"] if fr == "GEOSCAN" else []) + ["    data:", "    - *ax25" if "AX.25" in fr else "    - *raw"]
    if not n:
        return None
    open(salida, "w", encoding="utf-8").write("\n".join(L) + "\n"); return salida


def tramas_hexdump(salida):
    """Tramas de la salida --hexdump de gr_satellites: [{"tx", "bytes"}]."""
    tramas = []
    for bloque in salida.split("***** VERBOSE PDU DEBUG PRINT ******")[1:]:
        tx = re.search(r"transmitter \. ([^)]+)\)", bloque)
        hexs = re.findall(r"^[0-9a-f]{4}: ((?:[0-9a-f]{2} ?)+)", bloque, re.M)
        tramas.append({"tx": tx.group(1) if tx else "?", "bytes": bytes.fromhex("".join(h.replace(" ", "") for h in hexs))})
    return tramas


def _correr(perfil, x, tmp):
    x.astype("<f4").tofile(tmp)
    r = subprocess.run([C.GRSAT, perfil, "--rawfile", str(tmp), "--samp_rate", str(FS), "--hexdump"], env=C.entorno_gr(),
                       capture_output=True, text=True, errors="replace")
    return tramas_hexdump(r.stdout), r.stdout


def _indicativo_ax25(b):
    if len(b) < 16:
        return None
    def call(c):
        s = "".join(chr(v >> 1) for v in c[:6]).strip()
        return s if re.fullmatch(r"[A-Za-z0-9]{2,6}", s or "") else None
    d, o = call(b[0:7]), call(b[7:14])                  # en la trama va primero el destino
    return f"{o}>{d}" if d and o else None            # se muestra ORIGEN>DESTINO, como en el resto de la app


def decodificar(x, norads, nombre, txs, f_sint_hz, carpeta, controles=2, log=print):
    """Devuelve {perfil: {tramas, fuertes, controles}}. 'Fuerte' = trama USP o AX.25 con indicativos legibles."""
    if not C.GRSAT:
        log("gr_satellites no esta instalado: se omite la decodificacion digital."); return {}, ""
    tmp = carpeta / "_tmp.raw"; perfiles = perfiles_existentes(norads)
    g = generar_perfil(nombre, norads[0], txs, str(carpeta / "perfil_generado.yml"), f_sint_hz)
    if g: perfiles.append(g)
    rng = np.random.default_rng(1); X = np.fft.rfft(x) if controles else None; res = {}; hexd = []
    for pf in perfiles:
        et = os.path.basename(pf); log(f"gr_satellites · {et}")
        tr, out = _correr(pf, x, tmp); hexd.append(f"===== {et} =====\n{out}"); ctrl = []
        for _ in range(controles):
            ph = np.exp(2j * np.pi * rng.random(len(X))); ph[0] = ph[-1] = 1
            sc = np.fft.irfft(X * ph, len(x)); sc = sc / np.abs(sc).max() * np.abs(x).max()
            ctrl.append(len(_correr(pf, sc, tmp)[0]))
        fuertes = [{"tx": t["tx"], "indicativos": _indicativo_ax25(t["bytes"]), "bytes": len(t["bytes"]), "hex": t["bytes"][:48].hex(" ")}
                   for t in tr if "USP" in t["tx"] or _indicativo_ax25(t["bytes"])]
        res[et] = {"tramas": len(tr), "fuertes": fuertes, "controles": ctrl}
    if tmp.exists():
        tmp.unlink()
    return res, "\n".join(hexd)
