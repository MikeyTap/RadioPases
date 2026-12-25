# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
# Formato adaptado de AMSAT EA (CC BY 4.0), modificado, y de HADESx-Decoder de N6RFM (MIT). Ver CREDITOS.md.
"""Telemetria de SO-127 (HADES-SA): descifrado, comprobacion y lectura de campos.

Formato del aire (despues de la sincronia BF35): byte de largo, byte tipo/direccion (HADES-SA = 3), datos revueltos y
CRC-16/CCITT-FALSE (calculado sobre lo recibido, sin descifrar). El formato y las conversiones siguen el decodificador
de AMSAT EA (HADES-SA_SpinnyONE, CC BY 4.0, AMSAT EA) y HADESx-Decoder de N6RFM (codigo MIT).
Un paquete solo se acepta si su CRC cierra tal como llego: no se cambia ningun bit."""
import re
import struct

LARGOS = {1: 31, 2: 17, 3: 41, 4: 35, 5: 27, 6: 135, 7: 45, 8: 31, 9: 123, 10: 251, 11: 37, 12: 64, 13: 249, 14: 38, 15: 73}
DIRECCION = 3
NOMBRES = {1: "Energía", 2: "Temperaturas", 3: "Estado", 4: "Máximos y mínimos de energía", 5: "Máximos y mínimos de temperatura",
           6: "Tipo 6", 7: "Experimento", 8: "Despliegue de antena", 9: "Energía detallada", 12: "Efemérides", 14: "Historia (30 muestras)", 15: "Mensajes (buzón)"}
SENSORES = ("panel A", "panel B", "panel C", "panel D", "panel E", "fuente", "transmisor", "transmisor 2", "receptor", "procesador")
SERIES = {0: ("Señal máxima oída", "dB"), 1: ("Ruido oído", "dB"), 2: ("Batería", "V"), 3: ("Temperatura del procesador", "°C"),
          4: ("Temperatura de panel", "°C"), 5: ("Temperatura media de paneles", "°C")}


def crc16(d, c=0xFFFF):
    for b in d:
        c ^= b << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021 if c & 0x8000 else c << 1) & 0xFFFF
    return c


def descifrar(d):
    """Scrambler multiplicativo 1 + x^-12 + x^-17 de AMSAT EA: el bit 0 de cada byte viaja sin revolver."""
    reg = 0x2C350000; out = bytearray(d)
    for j, b in enumerate(d):
        o = b & 1
        for i in range(7, 0, -1):
            entra = (b >> i) & 1
            o |= (entra ^ ((reg >> 16) & 1) ^ ((reg >> 11) & 1)) << i
            reg = ((reg << 1) | entra) & 0x1FFFF
        out[j] = o
    return bytes(out)


def abrir(cuerpo):
    """Paquete en claro (tipo + datos) si el CRC cierra; cuerpo = desde el byte tipo hasta el CRC inclusive."""
    if len(cuerpo) < 4 or crc16(cuerpo[:-2]) != int.from_bytes(cuerpo[-2:], "big"):
        return None
    return cuerpo[:1] + descifrar(cuerpo[1:-2])


def _temp(v):
    return None if v == 255 else v / 2 - 40


def _n(v, dec=1):
    return f"{v:.{dec}f}".replace(".", ",")


def texto_buzon(datos):
    """Lo legible de un paquete de mensajes: las rayas se resumen y las repeticiones se cuentan."""
    t = "".join(chr(b) if 32 <= b < 127 else " " for b in datos)
    t = re.sub(r"-{4,}", " ", t).strip()
    t = re.sub(r"(.{3,40}?)\1+", lambda m: f"{m.group(1)} (×{len(m.group(0)) // len(m.group(1))})", t)
    return t or "(sin texto)"


def leer(p):
    """{'tipo', 'nombre', 'reloj_s', 'campos': [(etiqueta, texto)], 'serie'?} de un paquete en claro."""
    tipo = p[0] >> 4
    out = {"tipo": tipo, "nombre": NOMBRES.get(tipo, f"Tipo {tipo}"), "campos": []}
    F = out["campos"]
    if tipo == 15:
        F.append(("Texto del buzón", texto_buzon(p[1:])))
    elif tipo != 12 and len(p) >= 5:
        out["reloj_s"] = struct.unpack("<I", p[1:5])[0]
        F.append(("Reloj del satélite", f"{_n(out['reloj_s'] / 86400, 2)} días"))
    if tipo == 1 and len(p) >= 29:
        W = struct.unpack("<7H", p[11:25])
        vbat = ((((W[0] << 8) & 0x0F00) | ((W[1] >> 8) & 0xFF)) * 1400) / 1000
        vbat2 = (((W[3] << 8) & 0x0F00) | (W[4] >> 8)) * 4
        ib = ((W[4] << 8) | (W[5] >> 8)) & 0x0FFF
        ib = ib - 4096 if ib & 0x800 else ib
        F += [("Batería", f"{_n(vbat / 1000, 2)} V"), ("Batería (2ª medida)", f"{_n(vbat2 / 1000, 2)} V"), ("Corriente de batería (+ descarga)", f"{ib} mA"),
              ("Potencia de paneles A-D", " / ".join(str(v * 2) for v in p[5:9]) + " mW")]
    elif tipo == 2 and len(p) >= 15:
        F += [(f"Temperatura {n}", f"{_n(_temp(v))} °C") for n, v in zip(SENSORES, p[5:15]) if _temp(v) is not None]
    elif tipo == 3 and len(p) >= 28:
        up = struct.unpack("<I", p[5:9])[0]
        F += [("Encendido sin reiniciar", f"{_n(up / 86400, 2)} días"), ("Arranques", str(struct.unpack('<H', p[9:11])[0])),
              ("Antena", {0: "desplegada", 1: "sin desplegar"}.get(p[18], "desconocido")), ("Estado de batería (código 0-6)", str(p[15] >> 4)),
              ("Modo del transpondedor (código)", str(p[15] & 15)), ("Amplificador", "activado" if p[16] & 1 else "apagado"), ("Errores de memoria externa", str(p[19]))]
    elif tipo == 5 and len(p) >= 25:
        for n, a, b in zip(SENSORES, p[5:15], p[15:25]):
            if _temp(a) is not None and _temp(b) is not None and n != "panel E":
                F.append((f"Temperatura {n} (mín / máx)", f"{_n(_temp(a))} / {_n(_temp(b))} °C"))
    elif tipo == 14 and len(p) >= 36:
        var, crudas = p[5], list(p[6:36])
        nombre, unidad = SERIES.get(var, (f"Variable {var}", ""))
        if var == 2:
            vals = [((v << 4) * 1400) // 1000 / 1000 for v in crudas]
        elif var in (3, 4, 5):
            vals = [v / 2 - 40 for v in crudas]
        else:
            vals = crudas
        dec = 2 if var == 2 else 1
        out["serie"] = {"variable": var, "nombre": nombre, "unidad": unidad, "minutos_entre_muestras": 3, "valores": vals}
        F.append((nombre, f"{_n(min(vals), dec)} a {_n(max(vals), dec)} {unidad} (últimos 90 min)"))
    return out
