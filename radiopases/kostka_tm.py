# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
# Campos de telemetria derivados de satnogs-decoders (Libre Space Foundation), AGPL-3.0. Ver CREDITOS.md.
"""KOSTKA: telemetria completa traducida (texto de Instagram e informe).

Toma lo que ya leyo la app (tramas con CRC o balizas de senal debil) y lo presenta campo por campo, con nombre en
espanol/ingles, unidad, que mide y si el valor es creible. Nada se inventa:
- el significado de cada campo viene de kostka.ksy / cubesat.cz (el mismo que usa kostka.parsear_telemetria);
- los valores fuera de rango fisico (p. ej. -255 C, tensiones negativas, 311 % de bateria) se marcan, no se corrigen;
- los valores con confianza 'dudoso' se separan de los demas.
Privacidad: el texto de Instagram no incluye indicativos de terceros (el ultimo usuario del digipeater)."""
import datetime as dt
import re

# etiqueta (espanol) -> (ingles, que mide en espanol, que mide en ingles)
CAMPOS = {
    "Tipo": ("Type", "Tipo de mensaje de la baliza", "Beacon message type"),
    "Encendido desde el último arranque": ("Uptime since last boot", "Tiempo que lleva encendido el transceptor desde su último arranque", "Time the transceiver has been on since its last boot"),
    "Encendido desde el arranque": ("Uptime since boot", "Tiempo que lleva encendido el computador de a bordo desde su último arranque", "Time the on-board computer has been on since its last boot"),
    "Encendido desde el reinicio": ("Uptime since reset", "Tiempo que lleva encendido el sistema de energía desde su último reinicio", "Time the power system has been on since its last reset"),
    "Encendido total": ("Total uptime", "Tiempo acumulado encendido en toda la vida del equipo", "Accumulated powered-on time over the unit's life"),
    "Reinicios": ("Resets", "Veces que se reinició el equipo", "Number of times the unit has reset"),
    "Reinicios del radio": ("Radio resets", "Veces que se reinició el radio", "Number of radio resets"),
    "Temperatura MCU": ("MCU temperature", "Temperatura del microcontrolador", "Microcontroller temperature"),
    "Temperatura radio": ("Radio temperature", "Temperatura del chip de radio", "Radio chip temperature"),
    "Temperatura amplificador": ("Power-amplifier temperature", "Temperatura del amplificador de potencia del transmisor", "Transmitter power-amplifier temperature"),
    "Temperatura de placa": ("Board temperature", "Temperatura de la placa del computador", "On-board computer board temperature"),
    "Mensajes repetidos (digipeater)": ("Digipeater messages", "Mensajes de otros radioaficionados que el satélite retransmitió", "Messages from other amateurs the satellite repeated"),
    "Último usuario del digipeater": ("Last digipeater user", "Indicativo del último usuario del digipeater", "Callsign of the last digipeater user"),
    "Paquetes recibidos": ("Packets received", "Paquetes que el satélite ha recibido desde tierra", "Packets the satellite has received from the ground"),
    "Paquetes transmitidos": ("Packets transmitted", "Paquetes que el satélite ha transmitido", "Packets the satellite has transmitted"),
    "RSSI instantáneo": ("Instantaneous RSSI", "Potencia de la última señal recibida por el satélite", "Power of the last signal received by the satellite"),
    "RSSI en el preámbulo": ("Preamble RSSI", "Potencia medida en el preámbulo de la última señal", "Power measured on the last signal's preamble"),
    "Estado del sistema": ("System status", "Código de estado del computador de a bordo", "On-board computer status code"),
    "Modo de operación": ("Operating mode", "Modo de operación del satélite (código)", "Satellite operating mode (code)"),
    "Uso de CPU": ("CPU load", "Carga del procesador", "Processor load"),
    "Hora Unix a bordo": ("On-board Unix time", "Hora del reloj del satélite (segundos desde 1970)", "Satellite clock (seconds since 1970)"),
    "Último error / causa de reinicio": ("Last error / reset cause", "Código del último error o causa del último reinicio", "Code of the last error or reset cause"),
    "Temperatura placa EPS (valor crudo)": ("EPS board temperature (raw)", "Sensor de la placa del sistema de energía; sin escala publicada", "Power-system board sensor; no published scale"),
    "Temperatura batería (valor crudo)": ("Battery temperature (raw)", "Sensor de la batería; sin escala publicada", "Battery sensor; no published scale"),
    "Carga de batería": ("Battery charge", "Carga de la batería", "Battery charge"),
    "Corriente de entrada batería": ("Battery input current", "Corriente que entra a la batería (la carga)", "Current flowing into the battery (charging)"),
    "Corriente de salida batería": ("Battery output current", "Corriente que sale de la batería (el consumo)", "Current drawn from the battery (load)"),
    "Bus sin regular": ("Unregulated bus", "Tensión del bus de energía sin regular", "Unregulated power-bus voltage"),
    "Temporizador de vigilancia de tierra": ("Ground watchdog", "Temporizador de seguridad que se rearma con órdenes desde tierra", "Safety timer re-armed by ground commands"),
}
for _i in range(1, 7):
    CAMPOS[f"Corriente canal {_i}"] = (f"Channel {_i} current", f"Corriente que alimenta el canal {_i} de salida del sistema de energía", f"Current feeding output channel {_i} of the power system")
for _a in ("XP", "XN", "YP", "YN", "ZP"):
    CAMPOS[f"Temperatura {_a}"] = (f"Panel {_a} temperature", f"Temperatura del panel solar de la cara {_a}", f"Temperature of the {_a}-face solar panel")
    CAMPOS[f"Voltaje {_a}"] = (f"Panel {_a} voltage", f"Tensión del panel solar de la cara {_a}", f"Voltage of the {_a}-face solar panel")

TIPOS = {"U": ("Transceptor UHF (U)", "UHF transceiver (U)", "📡"), "MRG": ("Transceptor UHF (MRG)", "UHF transceiver (MRG)", "📡"),
         "OBC": ("Computador de a bordo (OBC)", "On-board computer (OBC)", "💻"), "EPS": ("Sistema de energía (EPS)", "Power system (EPS)", "🔋"),
         "SOL": ("Paneles solares (SOL)", "Solar panels (SOL)", "☀️")}
ORDEN = ["U", "MRG", "OBC", "EPS", "SOL"]
EN_VALOR = {"firme": "firm", "probable": "probable", "dudoso": "doubtful", "verificada": "CRC-verified"}


def _evaluar(etq, val, uni, confianza):
    """('ok'|'dudoso'|'invalido', motivo_es, motivo_en)"""
    if confianza == "dudoso":
        return "dudoso", "lectura dudosa: el ruido pudo cambiarla", "doubtful reading: noise may have altered it"
    num = isinstance(val, (int, float))
    if etq == "Último usuario del digipeater":
        return "ok", "", ""
    if etq == "Temporizador de vigilancia de tierra":
        if not isinstance(val, str) or not re.fullmatch(r"[0-9A-Fa-f]+", val):
            return "invalido", "texto con caracteres que no son hexadecimales: dañado por el ruido", "contains non-hex characters: corrupted by noise"
        return "ok", "", ""
    if etq.startswith("Campo "):
        return "dudoso", "campo sin definición publicada", "field without a published definition"
    if etq not in ("Tipo", "Último usuario del digipeater") and not num:
        return "invalido", "debía ser un número y llegó texto: dañado por el ruido", "should be a number but text arrived: corrupted by noise"
    if uni == "°C" and num:
        if val == -255.0:
            return "invalido", "-255 °C es el valor de «sin lectura»: sensor ausente o desconectado", "-255 °C is the 'no reading' value: sensor missing or disconnected"
        if not -60 <= val <= 100:
            return "invalido", "fuera de lo físicamente posible", "physically impossible"
    if uni == "V" and num and not 0 <= val <= 6:
        return "invalido", "una tensión de panel no puede ser negativa ni tan alta: lectura dañada o escala distinta", "a panel voltage cannot be negative or this high: corrupted reading or different scale"
    if etq in ("Carga de batería", "Uso de CPU") and num and not 0 <= val <= 100:
        return "invalido", "un porcentaje no puede pasar de 100: lectura dañada o escala distinta", "a percentage cannot exceed 100: corrupted reading or different scale"
    if etq in ("Corriente de entrada batería", "Corriente de salida batería") and num and val > 5000:
        return "invalido", "valor fuera de lo esperable para una batería de cubesat: lectura dañada o unidades distintas", "implausible for a cubesat battery: corrupted reading or different units"
    return "ok", "", ""


def _duracion(s, en):
    s = int(s); d, r = divmod(s, 86400); h, r = divmod(r, 3600); m = r // 60
    return f"{d} d {h} h {m} min" if en else f"{d} días {h} h {m} min"


def _derivado(etq, val, utc_rx, en):
    if not isinstance(val, (int, float)):
        return ""
    if etq.startswith("Encendido"):
        return _duracion(val, en)
    if etq == "Hora Unix a bordo":
        hora = dt.datetime(1970, 1, 1) + dt.timedelta(seconds=int(val))
        d = (hora - utc_rx).total_seconds() if utc_rx else None
        txt = hora.strftime("%Y-%m-%d %H:%M:%S") + " UTC"
        if d is not None:
            txt += (f" (differs {abs(d):.0f} s from the reception time)" if en else f" (difiere {abs(d):.0f} s de la hora de recepción)")
        return txt
    return ""


def _fila(c, utc_rx, tipo):
    etq = c["etiqueta"]; val = c.get("mostrado", c.get("valor")); uni = c.get("unidad", "")
    conf = c.get("confianza", "verificada")
    est, mot_es, mot_en = _evaluar(etq, val, uni, conf)
    en, des_es, des_en = CAMPOS.get(etq, (etq, "", ""))
    return {"etiqueta": etq, "etiqueta_en": en, "valor": val, "unidad": uni, "confianza": conf, "estado": est,
            "descr": des_es, "descr_en": des_en, "motivo": mot_es, "motivo_en": mot_en,
            "derivado": _derivado(etq, val, utc_rx, False), "derivado_en": _derivado(etq, val, utc_rx, True)}


def bloques(r):
    """Lista de mensajes de telemetria: [{utc, tipo, titulo, titulo_en, icono, verificado, filas:[...]}], de menor a mayor hora."""
    k = r.get("kostka") or {}
    ini = dt.datetime.fromisoformat(r["inicio_utc"]).replace(tzinfo=None)
    out = []
    for f in k.get("tramas", []):
        tm = f.get("telemetria") or {}
        if not tm.get("campos"):
            continue
        cod = {"Transceptor UHF": "U", "Computador de a bordo (OBC)": "OBC", "Sistema de energía (EPS)": "EPS", "Paneles solares (SOL)": "SOL"}.get(tm.get("tipo"), "?")
        utc = dt.datetime.fromisoformat(f["utc"]).replace(tzinfo=None) if f.get("utc") else ini + dt.timedelta(seconds=f.get("t", 0))
        t = TIPOS.get(cod, (tm.get("tipo", "Telemetría"), tm.get("tipo", "Telemetry"), "📊"))
        out.append({"utc": utc, "tipo": cod, "titulo": t[0], "titulo_en": t[1], "icono": t[2], "verificado": True,
                    "filas": [_fila(c, utc, cod) for c in tm["campos"] if c["etiqueta"] != "Tipo"]})
    for b in (k.get("debil") or {}).get("rafagas", []):
        utc = ini + dt.timedelta(seconds=b["t"]); cod = b["tipo"]
        t = TIPOS.get(cod, (f"Baliza {cod}", f"Beacon {cod}", "📊"))
        out.append({"utc": utc, "tipo": cod, "titulo": t[0], "titulo_en": t[1], "icono": t[2], "verificado": False,
                    "filas": [_fila(c, utc, cod) for c in b["campos"] if c["etiqueta"] != "Tipo"]})
    out.sort(key=lambda b: b["utc"])
    return out


def cw(r):
    """Campos de la baliza CW (si hay): [(nombre_es, nombre_en, valor, unidad)] por mensaje."""
    nombres = {"uptime_min": ("Encendido (minutos)", "Uptime (minutes)", "min"), "reinicios": ("Reinicios", "Resets", ""),
               "temp_mcu_c": ("Temperatura MCU", "MCU temperature", "°C"), "temp_pa_c": ("Temperatura amplificador", "Power-amplifier temperature", "°C")}
    out = []
    for m in (r.get("kostka") or {}).get("cw", []):
        campos = [(nombres[c][0], nombres[c][1], v, nombres[c][2]) for c, v in m.get("campos", {}).items() if c in nombres]
        if campos:
            out.append({"utc": m["utc"], "campos": campos, "wpm": m.get("wpm")})
    return out


def _n(v, dec=2):
    if isinstance(v, float):
        s = f"{v:.{dec}f}".rstrip("0").rstrip(".")
        return s.replace(".", ",")
    return str(v)


def resumen_por_tipo(bs):
    """{tipo: {etiqueta: [valores validos de todas las rafagas]}} solo con valores creibles."""
    d = {}
    for b in bs:
        for f in b["filas"]:
            if f["estado"] == "ok":
                d.setdefault(b["tipo"], {}).setdefault(f["etiqueta"], []).append(f["valor"])
    return d


# ------------------------------------------------------------------ Instagram
OCULTOS = ("Último usuario del digipeater", "Tipo", "Temporizador de vigilancia de tierra")   # sin indicativos de terceros ni datos en hex


def _valor(bs, etq, vs):
    uni = next((f["unidad"] for b in bs for f in b["filas"] if f["etiqueta"] == etq), "")
    u = f" {uni}" if uni else ""
    if etq.startswith("Encendido"):
        return _duracion(vs[-1], False)
    if len(set(vs)) == 1:
        return f"{_n(vs[0])}{u}"
    if all(isinstance(x, (int, float)) for x in vs):
        return f"{_n(min(vs))} → {_n(max(vs))}{u}"
    return _n(vs[-1])


def _reloj_ok(bs):
    desf = []
    for b in bs:
        for f in b["filas"]:
            if f["etiqueta"] == "Hora Unix a bordo" and f["estado"] == "ok" and isinstance(f["valor"], (int, float)):
                h = dt.datetime(1970, 1, 1) + dt.timedelta(seconds=int(f["valor"]))
                desf.append(abs((h - b["utc"]).total_seconds()))
    return bool(desf) and max(desf) <= 5


def items_tipo(bs, res, cod, agrupar=False):
    """[(campo, texto)] creibles de un subsistema. agrupar=True junta las corrientes de los canales 1-6 en una fila (para el video)."""
    items = []; canales = []
    for etq, vs in res[cod].items():
        if etq in OCULTOS:
            continue
        if etq == "Hora Unix a bordo":
            if _reloj_ok(bs):
                items.append(("Reloj a bordo", "coincide con la hora real"))
            continue
        if agrupar and etq.startswith("Corriente canal "):
            canales.append((etq[-1], _valor(bs, etq, vs).replace(" mA", ""))); continue
        items.append((etq, _valor(bs, etq, vs)))
    if canales:
        items.append(("Corriente de los canales " + "·".join(c[0] for c in canales), " · ".join(c[1] for c in canales) + " mA"))
    return items


def escenas(r):
    """Una escena por subsistema para el video: [{cod, titulo, n_mensajes, items, utc}] con la hora del primer mensaje de ese tipo."""
    bs = bloques(r)
    if not bs:
        return [], 0
    res = resumen_por_tipo(bs)
    out = []
    for cod in ORDEN:
        if cod not in res:
            continue
        items = items_tipo(bs, res, cod, agrupar=True)
        if items:
            out.append({"cod": cod, "titulo": TIPOS[cod][0], "n_mensajes": sum(1 for b in bs if b["tipo"] == cod), "items": items,
                        "utc": next(b["utc"] for b in bs if b["tipo"] == cod)})
    return out, sum(1 for b in bs for f in b["filas"] if f["estado"] != "ok")


def descripcion(campo):
    """Que mide un campo (espanol); para las filas agrupadas del video y del carrusel."""
    if campo.startswith("Corriente de los canales"):
        return "Corriente que alimenta cada canal de salida del sistema de energía"
    if campo == "Reloj a bordo":
        return "El reloj del satélite coincide con la hora real de recepción"
    return CAMPOS.get(campo, ("", "", ""))[1]


def descartados(r):
    """[(motivo, cantidad)] de los valores que no se muestran, sin valores ni horas."""
    cuenta = {}
    for b in bloques(r):
        for f in b["filas"]:
            if f["estado"] != "ok":
                m = f["motivo"]
                cuenta[m] = cuenta.get(m, 0) + 1
    return sorted(cuenta.items(), key=lambda x: -x[1])


def texto_instagram(r, maximo=1500):
    """Lineas de Instagram con TODA la telemetria creible, por subsistema. Sin indicativos de terceros.
    Devuelve (lineas, n_omitidos). Si no cabe en 'maximo' caracteres, reduce a rangos de una linea por subsistema."""
    bs = bloques(r)
    if not bs:
        return [], 0
    omit = sum(1 for b in bs for f in b["filas"] if f["estado"] != "ok")
    res = resumen_por_tipo(bs)

    def armar(compacto):
        L = []
        for cod in ORDEN:
            if cod not in res:
                continue
            t = TIPOS[cod]; n = sum(1 for b in bs if b["tipo"] == cod)
            L.append(f"{t[2]} {t[0]} ({n} {'mensaje' if n == 1 else 'mensajes'})")
            items = items_tipo(bs, res, cod)
            if compacto:
                L.append("• " + " · ".join(f"{a} {b}" for a, b in items))
            else:
                L += [f"• {a}: {b}" for a, b in items]
            L.append("")
        return L

    for compacto in (False, True):
        L = armar(compacto)
        if sum(len(x) + 1 for x in L) <= maximo:
            break
    while L and L[-1] == "":
        L.pop()
    return L, omit


# ------------------------------------------------------------------ informe completo (Markdown, espanol o ingles)
def markdown(r, idioma="es"):
    en = idioma == "en"; T = (lambda a, b: b if en else a)
    bs = bloques(r); cws = cw(r); k = r.get("kostka") or {}
    L = [f"# {T('KOSTKA · informe de telemetría completo', 'KOSTKA · full telemetry report')} · {r['inicio_utc'][:10]}", ""]
    ver = [b for b in bs if b["verificado"]]
    L += [f"**{T('Satélite', 'Satellite')}:** {r['nombre']} (NORAD {r['norad']}) · **{T('Inicio de la grabación (UTC)', 'Recording start (UTC)')}:** {r['inicio_utc'][:19].replace('T', ' ')}", ""]
    L += [f"## {T('1. Cómo leer este informe', '1. How to read this report')}", "",
          T("Cada mensaje de telemetría se separa campo por campo y se traduce a lenguaje claro. El nombre de cada campo y su unidad vienen de la definición pública de KOSTKA (cubesat.cz / satnogs-decoders); el equipo de KOSTKA no ha publicado todos los significados, así que conviene que ellos los confirmen.",
            "Each telemetry message is split field by field and translated into plain language. Field names and units come from the public KOSTKA definition (cubesat.cz / satnogs-decoders); the KOSTKA team has not published every meaning, so they should confirm them."), ""]
    if ver:
        L += [T(f"- {len(ver)} mensaje(s) llegaron en paquetes AX.25 con CRC correcto.", f"- {len(ver)} message(s) arrived in AX.25 packets with a valid CRC.")]
    deb = [b for b in bs if not b["verificado"]]
    if deb:
        L += [T(f"- {len(deb)} mensaje(s) se leyeron con señal débil **sin CRC verificado de forma independiente**: no son paquetes válidos hasta que el equipo los confirme. Las pruebas de coherencia (contadores que avanzan igual que el reloj, temperaturas con la escala documentada) los respaldan, pero no son una prueba definitiva.",
                f"- {len(deb)} message(s) were read from a weak signal **without an independently verified CRC**: they are not valid packets until the team confirms them. Consistency checks (counters advancing like the clock, temperatures on the documented scale) support them but are not conclusive.")]
    L += [T("- Estado de cada valor: **ok** = creíble; **dudoso** = el decodificador no lo leyó igual en suficientes intentos; **inválido** = imposible físicamente o con texto dañado por el ruido (se muestra pero no debe usarse).",
            "- Value status: **ok** = plausible; **dudoso/doubtful** = the decoder did not read it the same way in enough attempts; **inválido/invalid** = physically impossible or text corrupted by noise (shown but not to be used)."), ""]
    coh = (k.get("debil") or {}).get("coherencia") or []
    L += [f"## {T('2. Resumen', '2. Summary')}", ""]
    tot = sum(len(b["filas"]) for b in bs); ok = sum(1 for b in bs for f in b["filas"] if f["estado"] == "ok")
    L += [T(f"{len(bs)} mensajes de telemetría, {tot} campos leídos, **{ok} creíbles** y {tot - ok} dudosos o inválidos.", f"{len(bs)} telemetry messages, {tot} fields read, **{ok} plausible** and {tot - ok} doubtful or invalid.")]
    por = {}
    for b in bs:
        por[b["tipo"]] = por.get(b["tipo"], 0) + 1
    L += ["", "| " + T("Subsistema", "Subsystem") + " | " + T("Mensajes", "Messages") + " |", "|---|---|"]
    for cod in ORDEN + [c for c in por if c not in ORDEN]:
        if cod in por:
            t = TIPOS.get(cod, (cod, cod, "")); L.append(f"| {t[1] if en else t[0]} | {por[cod]} |")
    for c in coh:
        L += ["", T(f"Comprobación de reloj: entre dos balizas U, el contador avanzó {c['contador_s']} s y la grabación {c['grabacion_s']} s → {'coincide' if c['coincide'] else 'NO coincide'}.",
                    f"Clock check: between two U beacons the counter advanced {c['contador_s']} s and the recording {c['grabacion_s']} s → {'matches' if c['coincide'] else 'does NOT match'}.")]
    L += ["", f"## {T('3. Telemetría mensaje por mensaje', '3. Telemetry, message by message')}", ""]
    for n, b in enumerate(bs, 1):
        L += [f"### {n}. {b['titulo_en'] if en else b['titulo']} · {b['utc'].strftime('%H:%M:%S')} UTC" + ("" if b["verificado"] else T(" · sin CRC verificado", " · no verified CRC")), "",
              "| " + T("Campo", "Field") + " | " + T("Valor", "Value") + " | " + T("Qué mide", "What it measures") + " | " + T("Estado", "Status") + " |", "|---|---|---|---|"]
        for f in b["filas"]:
            v = f"{_n(f['valor'])} {f['unidad']}".strip()
            d = f["derivado_en"] if en else f["derivado"]
            if d:
                v += f" ({d})"
            est = {"ok": "ok", "dudoso": T("dudoso", "doubtful"), "invalido": T("inválido", "invalid")}[f["estado"]]
            mot = f["motivo_en"] if en else f["motivo"]
            L.append(f"| {f['etiqueta_en'] if en else f['etiqueta']} | {v} | {f['descr_en'] if en else f['descr']} | {est}{(': ' + mot) if mot else ''} |")
        L.append("")
    if cws:
        L += [f"## {T('4. Baliza CW', '4. CW beacon')}", "", T("Lectura automática por mayoría; conviene verificarla de oído.", "Automatic majority-vote reading; please verify by ear."), ""]
        for m in cws:
            L += [f"- {m['utc'][11:19]} UTC" + (f", ~{m['wpm']} wpm" if m.get("wpm") else "") + ": " + ", ".join(f"{(c[1] if en else c[0])} = {c[2]} {c[3]}".strip() for c in m["campos"])]
        L.append("")
    invalidos = [(b, f) for b in bs for f in b["filas"] if f["estado"] == "invalido"]
    L += [f"## {T('5. Valores que no deben usarse', '5. Values that must not be used')}", ""]
    if invalidos:
        for b, f in invalidos:
            L.append(f"- {b['utc'].strftime('%H:%M:%S')} UTC, {b['tipo']} · {f['etiqueta_en'] if en else f['etiqueta']} = {_n(f['valor'])} {f['unidad']}: " + (f["motivo_en"] if en else f["motivo"]))
    else:
        L.append(T("Ninguno.", "None."))
    L += ["", f"## {T('6. Límites', '6. Limits')}", "",
          T("- La telemetría de señal débil se recuperó con decodificación de secuencias; un valor puede estar mal aunque coincida con los demás mensajes.", "- Weak-signal telemetry was recovered by sequence decoding; a value can be wrong even if it agrees with the other messages."),
          T("- Las temperaturas usan la escala de 0,01 °C de la documentación; las tensiones de los paneles, 0,00001 V por unidad. Si KOSTKA usa otra escala, las cifras cambian.", "- Temperatures use the documented 0.01 °C scale; panel voltages use 0.00001 V per unit. If KOSTKA uses another scale the numbers change."),
          T("- Los campos del sistema de energía (EPS) con valor «crudo» no tienen escala publicada.", "- EPS fields marked 'raw' have no published scale."),
          T("- El último usuario del digipeater es lo que anuncia el satélite, no un contacto de la estación.", "- The last digipeater user is what the satellite announces, not a contact of this station."), ""]
    return "\n".join(L) + "\n"


def html_tablas(r, en):
    """Tablas HTML por mensaje para el informe en PDF."""
    import html
    E = html.escape; T = (lambda a, b: b if en else a)
    bs = bloques(r)
    if not bs:
        return ""
    h = [f"<h2>{T('Telemetría completa traducida', 'Full telemetry, translated')}</h2>",
         f"<p class='n'>{T('Campo por campo, con unidad y lo que mide. «inválido» = imposible físicamente o dañado por el ruido: no usar.', 'Field by field, with unit and meaning. “invalid” = physically impossible or corrupted by noise: do not use.')}</p>"]
    for n, b in enumerate(bs, 1):
        marca = "" if b["verificado"] else f" <span class='w'>· {T('sin CRC verificado', 'no verified CRC')}</span>"
        h.append(f"<h3>{n}. {E(b['titulo_en'] if en else b['titulo'])} · {b['utc'].strftime('%H:%M:%S')} UTC{marca}</h3><table class='k'>"
                 f"<tr><th>{T('Campo', 'Field')}</th><th>{T('Valor', 'Value')}</th><th>{T('Qué mide', 'Meaning')}</th><th>{T('Estado', 'Status')}</th></tr>")
        for f in b["filas"]:
            v = f"{_n(f['valor'])} {f['unidad']}".strip(); d = f["derivado_en"] if en else f["derivado"]
            if d:
                v += f" ({d})"
            est = {"ok": "ok", "dudoso": T("dudoso", "doubtful"), "invalido": T("inválido", "invalid")}[f["estado"]]
            mot = f["motivo_en"] if en else f["motivo"]
            cls = "" if f["estado"] == "ok" else " class='w'"
            h.append(f"<tr><td>{E(f['etiqueta_en'] if en else f['etiqueta'])}</td><td>{E(v)}</td><td>{E(f['descr_en'] if en else f['descr'])}</td><td{cls}>{E(est + (': ' + mot if mot else ''))}</td></tr>")
        h.append("</table>")
    return "".join(h)
