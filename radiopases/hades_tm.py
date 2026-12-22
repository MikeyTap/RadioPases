# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
# Campos y formulas de telemetria segun AMSAT-EA/UNNE-1B (AMSAT EA), GPL-3.0, adaptados a Python. Ver CREDITOS.md.
"""Campos de la telemetría de UNNE-1B (HADES-E2 / SO-131).

Recibe el paquete ya descifrado y sin CRC (el byte 0 es tipo y dirección) y devuelve pares (nombre, valor).
Campos y fórmulas según el programa publicado por AMSAT EA para este satélite (AMSAT-EA/UNNE-1B, main.c y
genesis_util_transmission.h). El tipo 8 (antena) y los demás que no están aquí se quedan en hexadecimal."""

# bytes mínimos de cada tipo que se traduce (sin el CRC)
LARGOS = {1: 29, 2: 15, 3: 27, 4: 33, 5: 25, 10: 15, 14: 36}
CAUSAS = ["desconocida", "bajo consumo", "vigilante de ventana", "vigilante independiente", "por programa",
          "encendido o apagado", "patilla de reinicio", "caída de tensión"]
BATERIA = ["llena (4,2 V)", "cargada (3,55 a 4,2 V)", "a medias (3,3 a 3,55 V)", "baja (3,2 a 3,3 V)", "muy baja (2,5 a 3,2 V)",
           "dañada (menos de 2,5 V)"]
TRANSPONDEDOR = ["apagado", "repetidor FM", "FSK regenerativo"]
SERIES = [("Pico de señal recibida", "dB"), ("Ruido más frecuente", "dB"), ("Voltaje de batería", "V"),
          ("Temperatura del procesador", "°C"), ("Temperatura del panel A", "°C"), ("Temperatura media de los paneles", "°C")]
SENSORES = ["Panel A", "Panel B", "Panel C", "Panel D", None, "Fuente de energía", "Transmisor", "Transmisor (2.º sensor)",
            "Receptor", "Procesador"]


def _n(x, dec=0):
    return f"{x:.{dec}f}".replace(".", ",")


def _v(mv):
    return _n(mv / 1000, 2) + " V"


def _u16(b, i):
    return b[i] | b[i + 1] << 8


def _s12(v):
    v &= 0xFFF
    return v - 4096 if v & 0x800 else v


def _temp(raw):
    return None if raw == 255 else raw / 2 - 40


def _t(raw):
    t = _temp(raw)
    return "sin lectura" if t is None else _n(t, 1) + " °C"


def duracion(s):
    d, r = divmod(int(s), 86400)
    h, r = divmod(r, 3600)
    return f"{d} días y {h} h" if d else f"{h} h {r // 60} min"


def _energia(b):
    w1, w2, w3, w4, w5, w6, w7 = (_u16(b, i) for i in range(11, 25, 2))
    vcpu = ((w2 << 4) & 0x0FF0) | (w3 >> 12)
    ibat = _s12((w5 << 8) | (w6 >> 8))
    out = [(f"Panel {p}, pico de 3 min", f"{b[5 + i] << 1} mW") for i, p in enumerate("ABCD")]
    out += [("Potencia total de paneles", f"{_u16(b, 9) << 1} mW"),
            ("Batería", _v((((w1 << 8) & 0x0F00) | ((w2 >> 8) & 0xFF)) * 1400 // 1000)),
            ("Batería (2.º sensor)", _v((((w4 << 8) & 0x0F00) | (w5 >> 8)) * 4)),
            ("Línea de alimentación", _v((w3 & 0x0FFF) * 4)),
            ("Corriente de batería", f"{ibat} mA" + (" (cargando)" if ibat < 0 else " (gastando)" if ibat > 0 else "")),
            ("Consumo del procesador", f"{abs(_s12(((w6 << 4) & 0x0FF0) | (w7 >> 12)))} mA"),
            ("Consumo de la carga útil", f"{_s12(w7)} mA")]
    if b[25] or b[26]:
        out += [("Señal recibida, pico", f"{b[25]} dB"), ("Ruido recibido", f"{b[26]} dB")]
    if vcpu:
        out.insert(8, ("Tensión del procesador", _v(1210 * 4096 // vcpu)))
    return out


def _temperaturas(b):
    return [(n, _t(v)) for n, v in zip(SENSORES, b[5:15]) if n]


def _estado(b):
    fallos, causa = b[14] >> 4, b[14] & 0x0F
    bat, modo = b[15] >> 4, b[15] & 0x0F
    antena = {0: "todavía no", 1: "sí", 2: "no se sabe"}.get(b[17], str(b[17]))
    return [("Tiempo desde el último reinicio", duracion(int.from_bytes(b[5:9], "little"))),
            ("Veces que arrancó", str(_u16(b, 9))), ("Veces que activó la carga útil", str(b[11])),
            ("Intentos de abrir la antena", str(b[12])), ("Veces que activó el repetidor", str(b[13])),
            ("Fallos de la carga útil", str(fallos)), ("Causa del último reinicio", CAUSAS[causa] if causa < len(CAUSAS) else str(causa)),
            ("Estado de la batería", BATERIA[bat] if bat < len(BATERIA) else str(bat)),
            ("Modo del repetidor", TRANSPONDEDOR[modo] if modo < len(TRANSPONDEDOR) else str(modo)),
            ("Tareas sin ejecutar", str(b[16])), ("Antena desplegada", antena), ("Errores de memoria", str(b[18])),
            ("Mensajería", "apagada" if b[20] == 255 else f"activa, {b[20]} mensajes guardados")]


def _energia_estadisticas(b):
    out = []
    for i, nombre in ((5, "mínimo"), (16, "máximo")):
        u1, u2 = _u16(b, i), _u16(b, i + 2)
        out += [(f"Batería, {nombre}", _v((((u1 << 8) & 0x0F00) | ((u2 >> 8) & 0xFF)) * 1400 // 1000)),
                (f"Batería (2.º sensor), {nombre}", _v(b[i + 7] * 64))]
    out += [("Corriente máxima entrando a la batería", f"{b[12]} mA"), ("Corriente máxima saliendo de la batería", f"{b[23]} mA")]
    for k, nombre in enumerate(("sin transmitir", "transmitiendo en baja", "transmitiendo en alta")):
        out += [(f"Carga {nombre}", f"{b[27 + 2 * k]} mA"), (f"Descarga {nombre}", f"{b[28 + 2 * k]} mA")]
    return out


def _temperatura_estadisticas(b):
    out = []
    for nombre, mn, mx in zip(SENSORES, b[5:15], b[15:25]):
        if nombre:
            lo, hi = _temp(mn), _temp(mx)
            out.append((f"{nombre}, mín. y máx.", "sin lectura" if lo is None or hi is None else f"{_n(lo, 1)} a {_n(hi, 1)} °C"))
    return out


def _juego(b):
    return [("Semana del juego", str(b[5])), ("Estado guardado", str(b[6])),
            ("Datos de la pista", " ".join(str(x) for x in b[7:15]))]


def _serie(b):
    var, datos = b[5], list(b[6:36])
    if var >= len(SERIES):
        return [("Variable", f"{var} (desconocida)"), ("Muestras", " ".join(map(str, datos)))]
    nombre, unidad = SERIES[var]
    if var == 2:
        x, dec = [((v << 4) * 1400 // 1000) / 1000 for v in datos if v], 2
    elif var >= 3:
        x, dec = [v / 2 - 40 for v in datos if v != 255], 1
    else:
        x, dec = datos, 0
    out = [("Historial de", nombre), ("Muestras", "30, una cada 3 minutos (90 minutos)")]
    if not x:
        out.append(("Valores", "ninguna lectura"))
    elif var < 2 and not any(x):
        out.append(("Valores", "todas en 0 dB"))
    else:
        out += [("Más bajo y más alto", f"{_n(min(x), dec)} a {_n(max(x), dec)} {unidad}"), ("Más reciente", f"{_n(x[-1], dec)} {unidad}")]
    return out


FUNCIONES = {1: _energia, 2: _temperaturas, 3: _estado, 4: _energia_estadisticas, 5: _temperatura_estadisticas, 10: _juego, 14: _serie}


def campos(tipo, claro):
    """Lista de (nombre, valor) del paquete descifrado; vacía si el tipo no se traduce o viene corto."""
    if tipo not in FUNCIONES or len(claro) < LARGOS[tipo]:
        return []
    reloj = int.from_bytes(claro[1:5], "little")
    return [("Reloj del satélite", duracion(reloj))] + FUNCIONES[tipo](claro)


def destacados(telemetria):
    """Hasta cuatro datos claros para la tarjeta de publicación, con el último paquete de cada tipo."""
    ult = {t["tipo"]: dict(t.get("campos") or []) for t in telemetria}
    out = []
    e, tm, es, j = (ult.get(k) or {} for k in (1, 2, 3, 10))
    if "Batería" in e:
        out.append(("Batería", e["Batería"] + (" · cargando" if "cargando" in e.get("Corriente de batería", "") else "")))
    if "Potencia total de paneles" in e:
        out.append(("Paneles solares", e["Potencia total de paneles"]))
    if tm.get("Transmisor", "sin lectura") != "sin lectura":
        out.append(("Temperatura del transmisor", tm["Transmisor"]))
    reloj = next((c.get("Reloj del satélite") for c in ult.values() if c.get("Reloj del satélite")), None)
    if reloj:
        out.append(("Tiempo encendido", reloj))
    if "Semana del juego" in j:
        out.append(("Juego Nebrija", "semana " + j["Semana del juego"]))
    if "Estado de la batería" in es and not e:
        out.insert(0, ("Batería", es["Estado de la batería"]))
    return out[:4]
