# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Informe de recepcion de un pase en PDF (ingles para enviar al equipo, o espanol para revisarlo).

El PDF se genera con Microsoft Edge en modo oculto (viene con Windows). Si no esta, queda el HTML para imprimirlo.
Privacidad: locator de 4 caracteres y, salvo que se pida, sin elevacion ni graficas de elevacion."""
import base64, datetime as dt, html, os, re, shutil, subprocess, tempfile, time
from pathlib import Path
from . import config as C
from . import kostka_tm

E = html.escape


def calidad(r, idioma):
    """descripcion gruesa del pase que no sirve para ubicar la estacion"""
    alto = r.get("elev_max", 0)
    if idioma == "en":
        return "high pass" if alto >= 45 else "medium-elevation pass" if alto >= 20 else "low pass"
    return "pase alto" if alto >= 45 else "pase de altura media" if alto >= 20 else "pase bajo"


_SO_EN = (("Reloj del satélite", "Satellite clock"), ("Encendido sin reiniciar", "Uptime"), ("Arranques", "Boot count"), ("Antena", "Antenna"),
          ("sin desplegar", "not deployed"), ("desplegada", "deployed"), ("desconocido", "unknown"), ("Estado de batería (código 0-6)", "Battery state (code 0-6)"),
          ("Modo del transpondedor (código)", "Transponder mode (code)"), ("Amplificador", "Amplifier"), ("activado", "on"), ("apagado", "off"),
          ("Errores de memoria externa", "External memory errors"), ("Batería (2ª medida)", "Battery (2nd reading)"), ("Corriente de batería (+ descarga)", "Battery current (+ discharge)"),
          ("Potencia de paneles A-D", "Panel power A-D"), ("Señal máxima oída", "Peak signal heard"), ("Ruido oído", "Noise heard"), ("Temperatura media de paneles", "Mean panel temperature"),
          ("Temperatura de panel", "Panel temperature"), ("Temperatura del procesador", "CPU temperature"), ("Temperatura panel", "Temperature, panel"), ("Temperatura fuente", "Temperature, power supply"),
          ("Temperatura transmisor", "Temperature, transmitter"), ("Temperatura receptor", "Temperature, receiver"), ("Temperatura procesador", "Temperature, CPU"), ("Batería", "Battery"),
          ("(mín / máx)", "(min / max)"), ("(últimos 90 min)", "(last 90 min)"), ("días", "days"), (" a ", " to "), ("Historia (30 muestras)", "History (30 samples)"),
          ("Máximos y mínimos de energía", "Power extremes"), ("Máximos y mínimos de temperatura", "Temperature extremes"), ("Temperaturas", "Temperatures"), ("Energía detallada", "Detailed power"),
          ("Energía", "Power"), ("Estado", "Status"), ("Experimento", "Experiment"), ("Despliegue de antena", "Antenna deployment"), ("Efemérides", "Ephemeris"), ("Mensajes (buzón)", "Messages (mailbox)"))


def _so_txt(t, en):
    """Traduce al ingles las etiquetas y valores de la telemetria de SO-127."""
    if en:
        for a, b in _SO_EN:
            t = t.replace(a, b)
        t = re.sub(r"(\d),(\d)", r"\1.\2", t)
    return t


def hallazgos(r, idioma="en"):
    """[(titulo, [frases], verificado)] de lo que de verdad se obtuvo; lo usan el PDF y el correo"""
    en = idioma == "en"; out = []
    fc = r.get("funcube") or {}
    if fc.get("n_tramas"):
        n, g = fc["n_tramas"], fc.get("n_grsat")
        l = [(f"{n} distinct 256-byte frames accepted by Reed-Solomon decoding." if en else f"{n} tramas distintas de 256 bytes aceptadas por Reed-Solomon.")]
        if g is not None:
            l.append((f"{g} of them were also produced by a plain gr-satellites run; the rest come from our own demodulator feeding the gr-satellites FEC decoder." if en
                      else f"{g} salieron también con gr-satellites directo; el resto, con el demodulador propio y el corrector de errores de gr-satellites."))
        l += [(f'Fitter message ({m["trama"]}): "{m["texto"]}"' if en else f'Mensaje ({m["trama"]}): "{m["texto"]}"') for m in fc.get("mensajes", [])]
        h = fc.get("historia")
        if h:
            l.append((f"Whole Orbit data: {h['registros']} consecutive one-minute records." if en else f"Historia de órbita: {h['registros']} registros seguidos de un minuto."))
            if h.get("con_sombra") and "coinciden" in h:
                l.append((f"Measured eclipse matches the TLE prediction in {h['coinciden']} of {h['registros']} minutes (time alignment fitted by us)." if en
                          else f"La sombra medida coincide con la calculada en {h['coinciden']} de {h['registros']} minutos (alineando la hora)."))
        out.append(("AO-73 / FUNcube-1 telemetry" if en else "Telemetría AO-73 / FUNcube-1", l, True))
    tm = r.get("tmicrosat") or {}
    if tm.get("n_tramas"):
        o = sorted({f"{t['origen']} > {t['destino']}" for t in tm["tramas"]})
        l = [(f"{tm['n_tramas']} distinct AX.25 frames with valid CRC ({', '.join(o)}), {tm.get('modo', 'GFSK 9600 G3RUH')}." if en else f"{tm['n_tramas']} tramas AX.25 distintas con CRC correcto ({', '.join(o)}), {tm.get('modo', 'GFSK 9600 G3RUH')}."),
             (f"{tm['n_normal']} with a standard decoder and {tm['n_coherente']} only with a coherent demodulator that uses the known 16-byte header for synchronisation. No symbols were corrected; the CRC is checked at the end."
              if en else f"{tm['n_normal']} con el decodificador normal y {tm['n_coherente']} solo con el demodulador coherente, que usa la cabecera conocida para sincronizar. No se corrigieron símbolos; el CRC se mira al final.")]
        debiles = sum(t.get("debil", False) for t in tm["tramas"])
        if debiles:
            l.append((f"{debiles} frame(s) were obtained by fewer than 5 processing variants: treat them with more caution (many variants are tried, so a chance 16-bit CRC match is possible)." if en
                      else f"{debiles} trama(s) salieron en menos de 5 variantes: tómalas con más cautela (se prueban muchas variantes y un acierto casual del CRC es posible)."))
        if tm.get("modelo") == "optisat":
            l.append("The 16-byte header was learned from the operator's own recording by bit voting across bursts. A frame is accepted only if the CRC passes and information bytes 2-4 are 11 01 33. ABCDEF looks like a placeholder callsign: the satellite is attributed by frequency and Doppler." if en
                     else "La cabecera de 16 bytes se aprendió de la propia grabación votando bits entre ráfagas. Solo se acepta una trama si pasa el CRC y los bytes 2 a 4 del campo de información son 11 01 33. ABCDEF parece un indicativo genérico: el satélite se atribuye por frecuencia y Doppler.")
        for k, g in enumerate(tm.get("gps", []), 1):
            l.append((f"GNSS block #{k} ({g['utc'][11:19]} UTC), field layout interpreted by us: differs {g['diferencia_km']} km from the TLE prediction." if en
                      else f"Bloque GPS #{k} ({g['utc'][11:19]} UTC), campos interpretados por la app: difiere {g['diferencia_km']} km de la órbita calculada."))
        out.append((f"{tm.get('nombre', 'T.MicroSat-1')} frames" if en else f"Tramas de {tm.get('nombre', 'T.MicroSat-1')}", l, True))
    us = r.get("usp") or {}
    if us.get("tramas"):
        pares = ", ".join(sorted({t["indicativos"] for t in us["tramas"] if t["indicativos"]}))
        l = [(f"{us['n_tramas']} distinct USP frames ({pares}), GMSK 9600, decoded with Viterbi and Reed-Solomon error correction (gr-satellites USP deframer fed by our own coherent demodulator)."
              if en else f"{us['n_tramas']} tramas USP distintas ({pares}), GMSK 9600, con corrección de errores Viterbi y Reed-Solomon (lector USP de gr-satellites con demodulador coherente propio).")]
        for t in us["tramas"]:
            m = t["telemetria"]; extra = []
            if "uab_mv" in m: extra.append(f"{'battery' if en else 'batería'} {m['uab_mv'] / 1000:.2f} V")
            if "t_amp" in m: extra.append(f"{'PA' if en else 'amplificador'} {m['t_amp']} C")
            if "uptime_uhf" in m: extra.append(f"{'radio uptime' if en else 'radio encendida'} {m['uptime_uhf']} s")
            l.append(f"{t['utc']} UTC, {t['bytes']} bytes" + (": " + ", ".join(extra) if extra else ""))
        l.append("Field names follow the generic sputnixusp.ksy structure from satnogs-decoders; please check them against your own definitions."
                 if en else "Los nombres de los campos siguen la estructura general sputnixusp.ksy de satnogs-decoders; conviene contrastarlos con las definiciones del equipo.")
        out.append(("USP telemetry" if en else "Telemetría USP", l, True))
    ig = r.get("iqfsk") or {}
    if ig.get("tramas"):
        pares = ", ".join(sorted({t["indicativos"] for t in ig["tramas"] if t["indicativos"]}))
        l = [(f"{ig['n_tramas']} distinct frames with valid CRC or error correction ({ig['modo']}){' - ' + pares if pares else ''}, read from the I/Q recording: Doppler removed, residual offset estimated"
              f"{' (' + str(ig['desfase_hz']) + ' Hz)' if ig.get('desfase_hz') is not None else ''}, FM demodulation with three filters, frame check by gr-satellites." if en
              else f"{ig['n_tramas']} tramas distintas con CRC correcto o corrección de errores ({ig['modo']}){' - ' + pares if pares else ''}, leídas de la grabación IQ: Doppler quitado, desfase restante estimado"
              f"{' (' + str(ig['desfase_hz']) + ' Hz)' if ig.get('desfase_hz') is not None else ''}, demodulación FM con tres filtros y comprobación de la trama por gr-satellites."),
             (f"Noise-control runs (same spectrum, random phase): {ig['controles']} frame(s) accepted by the same rules." if en else f"Controles de ruido (mismo espectro, fase al azar): {ig['controles']} trama(s) aceptadas con las mismas reglas.")]
        if ig.get("dudosas"):
            l.append(f"{ig['dudosas']} AX.25 frame(s) without readable callsigns were set aside as doubtful." if en else f"{ig['dudosas']} trama(s) AX.25 sin indicativos legibles se apartaron como dudosas.")
        out.append(("Frames read from the I/Q recording" if en else "Tramas leídas de la grabación IQ", l, True))
    nj = r.get("nightjar") or {}
    if nj.get("n_tramas"):
        en_nombres = {"Mensaje": "Message", "Indicativo": "Callsign", "Contador de segundos": "Seconds counter", "Equivale a (¿desde el reinicio?)": "Equals (since last reset?)"}
        l = [f"{nj['n_tramas']} AX.25 packets with valid CRC (FSK 4800, G3RUH), read from the I/Q recording." if en
             else f"{nj['n_tramas']} paquetes AX.25 con CRC correcto (FSK 4800, G3RUH), leídos de la grabación IQ."]
        l += [f"{en_nombres.get(k, k) if en else k}: {v.replace('días', 'days') if en else v}" for k, v in nj.get("resumen", [])]
        for s in (nj.get("censo") or {}).get("series", []):
            l.append(f"The 4-packet cycle was heard {s['oidas']} times out of {s['huecos']} slots, about every {s['cada_s']} s; {s['leidas']} cycles gave packets with valid CRC." if en
                     else f"El ciclo de 4 paquetes se oyó {s['oidas']} de {s['huecos']} veces, cada {s['cada_s']} s aproximadamente; {s['leidas']} ciclos dieron paquetes con CRC correcto.")
        l.append("The packet format is not documented; no other field is interpreted here." if en else "El formato de los paquetes no está documentado; no se interpreta ningún otro campo.")
        out.append(("NIGHTJAR packets" if en else "Paquetes de NIGHTJAR", l, True))
    ob = r.get("ootb") or {}
    if ob.get("n_tramas"):
        l = [f"{ob['n_tramas']} packet(s) with valid CRC (GMSK 9600, EnduroSat framing), read from the I/Q recording; carrier measured {ob['desfase_hz']:+} Hz from nominal." if en
             else f"{ob['n_tramas']} paquete(s) con CRC correcto (GMSK 9600, trama EnduroSat), leídos de la grabación IQ; portadora medida a {ob['desfase_hz']:+} Hz de la nominal."]
        if ob.get("corregidas"):
            l.append(f"{ob['corregidas']} of them pass the CRC only after flipping one doubtful symbol; they also match the known header. This is less certain than a direct CRC." if en
                     else f"{ob['corregidas']} de ellos solo pasan el CRC tras invertir un símbolo dudoso; además coinciden con la cabecera conocida. Es menos seguro que un CRC directo.")
        l.append("The packet contents are not documented; no field is interpreted here." if en else "El contenido de los paquetes no está documentado; no se interpreta ningún campo.")
        out.append(("Out of the Box packets" if en else "Paquetes de Out of the Box", l, True))
    cb = r.get("cubebel") or {}
    if cb.get("n_tramas"):
        l = [f"{cb['n_tramas']} AX.25 beacon(s) with valid CRC (FSK 9600, G3RUH), read from the I/Q recording." if en
             else f"{cb['n_tramas']} baliza(s) AX.25 con CRC correcto (FSK 9600, G3RUH), leídas de la grabación IQ."]
        if cb.get("corregidas"):
            l.append(f"{cb['corregidas']} of them pass the CRC only after flipping one or two doubtful bits; several independent demodulations give the same frame. This is less certain than a direct CRC." if en
                     else f"{cb['corregidas']} de ellas solo pasan el CRC tras invertir uno o dos bits dudosos; varias demodulaciones distintas dan la misma trama. Es menos seguro que un CRC directo.")
        # los nombres salen en español tambien en el informe en ingles: son los campos tal como los muestra la app
        l += [f"{k}: {v}" for k, v in cb.get("resumen", [])]
        l.append("Field layout from cubebel2.ksy (satnogs-decoders); units marked «aprox.» are inferred." if en
                 else "Estructura de los campos según cubebel2.ksy (satnogs-decoders); las unidades marcadas «aprox.» son deducidas.")
        out.append(("CubeBel-2 beacons" if en else "Balizas de CubeBel-2", l, True))
    gf = (r.get("geoscan") or {}).get("fotos") or []
    if gf:
        l = [(f"JPEG image rebuilt from frames passing CRC: {f['trozos']} of {f['total']} chunks{' (complete)' if f['completa'] else ' (incomplete)'}." if en
              else f"Imagen JPEG armada con tramas que pasan el CRC: {f['trozos']} de {f['total']} trozos{' (completa)' if f['completa'] else ' (incompleta)'}.") for f in gf]
        out.append(("Geoscan image" if en else "Foto Geoscan", l, False))
    gt = (r.get("geoscan") or {}).get("telemetria") or []
    if gt:
        l = [f"{len(gt)} beacon frame(s) of the Geoscan platform; fields follow geoscan.ksy (satnogs-decoders), values as received." if en
             else f"{len(gt)} baliza(s) de la plataforma Geoscan; los campos siguen geoscan.ksy (satnogs-decoders), con los valores tal como llegan."]
        l += ["; ".join(f"{a}: {b}" for a, b in t["campos"]) for t in gt]
        out.append(("Geoscan telemetry" if en else "Telemetría Geoscan", l, True))
    cs = (r.get("geoscan") or {}).get("censo") or {}
    if cs.get("series"):
        l = [(f"{'Telemetry beacon' if s['clave'] == 'baliza' else 'Image chunks' if (r.get('geoscan') or {}).get('fotos') else 'Second packet (undocumented)'}: {s['oidas']} transmissions heard, {s['leidas']} passing CRC, about one every {s['cada_s']} s." if en
              else f"{s['nombre']}: {s['oidas']} transmisiones oídas, {s['leidas']} con CRC correcto, una cada {s['cada_s']} s aproximadamente.") for s in cs["series"]]
        l.append("Heard-only transmissions are recognised by their header; their contents are not used." if en else "Las que solo se oyeron se reconocen por su cabecera; su contenido no se usa.")
        out.append(("Transmissions heard" if en else "Transmisiones oídas", l, True))
    hd = r.get("hades") or {}
    if hd.get("n_tm"):
        l = [f"{hd['n_tm']} telemetry packets whose CRC-16 matches as received (no bits changed), read from the I/Q recording ({hd['modo'].split(':')[0]})." if en
             else f"{hd['n_tm']} paquetes de telemetría con el CRC-16 correcto tal como llegaron (sin cambiar bits), leídos de la grabación IQ ({hd['modo'].split(':')[0]})."]
        l += [f"{t.get('nombre_en', t['nombre'])} (type {t['tipo']}), {t['bytes']} bytes, descrambled: {t['hex']}" if en else f"{t['nombre']} (tipo {t['tipo']}), {t['bytes']} bytes, descifrado: {t['hex']}" for t in hd["telemetria"]]
        l.append("Frame layout, scrambler and CRC follow AMSAT EA's documents (CC BY 4.0) and N6RFM's HADESx-Decoder; the meaning of each field is not interpreted here." if en
                 else "El formato de trama, el scrambler y el CRC siguen los documentos de AMSAT EA (CC BY 4.0) y HADESx-Decoder de N6RFM; aquí no se interpreta el significado de cada campo.")
        out.append((f"{hd['nombre']} telemetry" if en else f"Telemetría de {hd['nombre']}", l, True))
    if hd.get("voz"):
        v = hd["voz"]
        out.append((f"{hd['nombre']} CODEC2 voice" if en else f"Voz CODEC2 de {hd['nombre']}",
                    [f"{v['n_paquetes']} CODEC2 700C voice packets ({v['segundos']} s). Voice packets carry no checksum; audio available on request." if en
                     else f"{v['n_paquetes']} paquetes de voz CODEC2 700C ({str(v['segundos']).replace('.', ',')} s). La voz no tiene suma de comprobación; el audio está disponible."], False))
    og = r.get("origami") or {}
    if og.get("n_tramas"):
        n, ok = og["n_tramas"], og.get("n_hora_ok", 0)
        l = [(f"{n} CW telemetry frames ('JS1YRU ORIGAMI2' + 28 bytes) read from the I/Q recording; carrier {og.get('portadora_hz', 0):+d} Hz from the Doppler-corrected centre." if en
              else f"{n} tramas CW de telemetría ('JS1YRU ORIGAMI2' + 28 bytes) leídas de la grabación IQ; portadora a {og.get('portadora_hz', 0):+d} Hz del centro con Doppler corregido."),
             (f"In {ok} of them the on-board Unix time (bytes 19-22, our interpretation) agrees with the reception time within 120 s." if en
              else f"En {ok} de ellas la hora Unix de a bordo (bytes 19-22, interpretación nuestra) coincide con la de recepción dentro de 120 s.")]
        for nom_en, nom_es, claves, uni in (("Battery voltage", "Tensión de batería", ("bateria_v",), "V"), ("Battery temperature", "Temperatura de batería", ("temp_bateria_c",), "°C"),
                                            ("Transmitter temperatures", "Temperatura de transmisores", ("temp_transceptor_c", "temp_banda_c_c"), "°C"),
                                            ("Angular velocity (any axis)", "Velocidad angular (cualquier eje)", ("giro_x", "giro_y", "giro_z"), "deg/s")):
            v = [t["campos"][c] for t in og["tramas"] for c in claves if t["campos"].get(c) is not None]
            if v:
                l.append(f"{nom_en if en else nom_es}: {min(v)} {'to' if en else 'a'} {max(v)} {uni}")
        l.append("The frames carry no checksum, unreliable bytes are shown as ??, and the byte map is NOT official: we inferred it from a decoded example posted by another amateur on the Libre Space forum. Please check it against your format definition." if en
                 else "Las tramas no traen suma de comprobación, los bytes dudosos salen como ??, y el mapa de bytes NO es oficial: se dedujo de un ejemplo decodificado que otro radioaficionado publicó en el foro Libre Space. Conviene que lo contrasten con su formato.")
        out.append(("FO-126 / OrigamiSat-2 CW telemetry" if en else "Telemetría CW de FO-126 / OrigamiSat-2", l, False))
    so = r.get("so127") or {}
    if so.get("n_paquetes") or so.get("n_tm"):
        l = []
        if so.get("n_tm"):
            l.append(f"{so['n_tm']} telemetry packets whose CRC-16 matches as received (no bits changed), read from the I/Q recording (FSK 800 Bd)." if en
                     else f"{so['n_tm']} paquetes de telemetría con el CRC-16 correcto tal como llegaron (sin cambiar bits), leídos de la grabación IQ (FSK 800 Bd).")
            l += [f"{_so_txt(t['nombre'], en)}: " + "; ".join(f"{_so_txt(a, en)} {_so_txt(b, en)}" for a, b in t["campos"]) for t in so["telemetria"]]
        if so.get("n_paquetes"):
            l.append(f"{so['n_paquetes']} SSDV packets with valid CRC32 ({so.get('n_con_rs', 0)} of them needed Reed-Solomon correction); {so['n_mcus']} of {so['mcus_total']} image blocks. JPEG quality assumed." if en
                     else f"{so['n_paquetes']} paquetes SSDV con CRC32 correcto ({so.get('n_con_rs', 0)} necesitaron Reed-Solomon); {so['n_mcus']} de {so['mcus_total']} bloques de la imagen. La calidad JPEG se supuso.")
        l.append("Packet layout and conversions follow AMSAT EA's HADES-SA_SpinnyONE decoder (CC BY 4.0) and N6RFM's HADESx-Decoder." if en
                 else "El formato y las conversiones siguen el decodificador HADES-SA_SpinnyONE de AMSAT EA (CC BY 4.0) y HADESx-Decoder de N6RFM.")
        out.append(("SO-127 / HADES-SA data" if en else "Datos de SO-127 / HADES-SA", l, True))
    if so.get("voz"):
        v = so["voz"]
        out.append(("SO-127 CODEC2 voice" if en else "Voz CODEC2 de SO-127",
                    [f"{v['n_paquetes']} CODEC2 700C voice packets ({v['segundos']} s). Voice packets carry no checksum; audio available on request." if en
                     else f"{v['n_paquetes']} paquetes de voz CODEC2 700C ({str(v['segundos']).replace('.', ',')} s). La voz no tiene suma de comprobación; el audio está disponible."], False))
    cs = r.get("camsat") or {}
    if cs.get("n_tramas"):
        voto = " ".join(c["valor"] for c in cs["consenso"])
        l = [(f"{cs['n_tramas']} CW beacon transmissions identified (CAS2T / CAMSAT) in the I/Q recording; carrier about {cs.get('portadora_hz', 0):+d} Hz from the Doppler-corrected centre." if en
              else f"{cs['n_tramas']} transmisiones de la baliza CW identificadas (CAS2T / CAMSAT) en la grabación IQ; portadora a unos {cs.get('portadora_hz', 0):+d} Hz del centro con Doppler corregido."),
             (f"13 telemetry groups, as keyed, by vote over repetitions: {voto}" if en else f"13 grupos de telemetría, tal como se manipulan, por voto entre repeticiones: {voto}"),
             (f"{cs.get('n_grupos_repetidos', 0)} of 13 groups repeat in at least two transmissions." if en else f"{cs.get('n_grupos_repetidos', 0)} de 13 grupos se repiten en al menos dos transmisiones."),
             ("No checksum, and we do not have the CAS-2T format definition, so the groups are not converted into physical values. '*' is a symbol that is not a Morse character." if en
              else "Sin suma de comprobación y sin el documento de formato de CAS-2T, así que no se convierten a valores físicos. '*' es un símbolo que no es un carácter Morse.")]
        out.append(("CAS-2T CW telemetry" if en else "Telemetría CW de CAS-2T", l, False))
    k = r.get("kostka") or {}
    if k.get("tramas"):
        out.append(("KOSTKA AX.25 packets (CRC valid)" if en else "Paquetes AX.25 de KOSTKA (con CRC)",
                    [f"{f['utc'][11:19]} UTC · {f['origen']} > {f['destino']}: {f['info_texto']}" for f in k["tramas"]], True))
    if k.get("cw"):
        l = []
        for m in k["cw"]:
            campos = ", ".join(f"{c}={v}" for c, v in m.get("campos", {}).items())
            l.append(f"{m['utc'][11:19]} UTC, CW ~{m['wpm']} wpm: {campos or m.get('texto_literal', '')}")
        l.append("Automatic CW reading (majority vote); please verify." if en else "Lectura CW automática (por mayoría); conviene verificarla.")
        out.append(("KOSTKA CW beacon" if en else "Baliza CW de KOSTKA", l, False))
    for i in (k.get("imagen") or {}).get("imagenes") or []:
        out.append(("KOSTKA SSDV image (CRC-32 valid)" if en else "Imagen SSDV de KOSTKA (con CRC32)",
                    [f"#{i['id']}, {i['utc'][11:19]} UTC: {i['paquetes']} packets, {i['bloques']}/{i['total']} blocks; grey areas were not received" if en
                     else f"N.º {i['id']}, {i['utc'][11:19]} UTC: {i['paquetes']} paquetes, {i['bloques']}/{i['total']} bloques; lo gris no llegó"], True))
    d = k.get("debil") or {}
    if d.get("rafagas"):
        l = [f"{x['utc'][11:19]} UTC: {x['texto']}" for x in d["rafagas"]]
        l.append("Weak-signal sequence decoding WITHOUT an independently verified CRC. Not a valid packet; please compare with your data." if en
                 else "Lectura de señal débil SIN CRC verificado por separado. No es un paquete válido; falta confirmarla.")
        out.append(("KOSTKA 9600 weak-signal reading (unverified)" if en else "KOSTKA 9600, lectura débil (sin verificar)", l, False))
    if r.get("sstv"):
        out.append(("SSTV images (Robot 36)" if en else "Imágenes SSTV (Robot 36)",
                    [(f"{s['utc_ini'][11:19]} UTC: {s['lineas_ok']}/{s['lineas_total']} clear lines" if en else f"{s['utc_ini'][11:19]} UTC: {s['lineas_ok']}/{s['lineas_total']} líneas claras") for s in r["sstv"]], True))
    if r.get("melodias"):
        out.append(("Beacon melody" if en else "Melodía de baliza", [(f"{m['utc_ini'][11:19]} UTC: {m['n_notas']} note segments detected in the {'audio demodulated from the I/Q' if m.get('origen') == 'iq' else 'audio'}" if en else f"{m['utc_ini'][11:19]} UTC: {m['n_notas']} tramos de nota detectados en el {'audio demodulado del IQ' if m.get('origen') == 'iq' else 'audio'}") for m in r["melodias"]], False))
    if r.get("cw_deriva"):
        out.append(("CW beacon (drifting tone)" if en else "Baliza CW (tono con deriva)", [f"{g['utc_ini'][11:19]} UTC: ~{g['wpm']} wpm, '{g['texto']}' ({'tentative' if en else 'tentativa'})" for g in r["cw_deriva"]], False))
    return out


def _img(ruta, ancho="100%"):
    p = C.DATOS / ruta
    if not p.is_file():
        return ""
    return f'<img style="max-width:{ancho}" src="data:image/png;base64,{base64.b64encode(p.read_bytes()).decode()}">'


def _html(r, perfil, idioma, elevacion):
    en = idioma == "en"; T = (lambda a, b: a if en else b)
    est = r["estacion"]; utc = r["inicio_utc"][:19].replace("T", " ")
    filas = [(T("Satellite", "Satélite"), f"{r['nombre']} (NORAD {r['norad']})"), (T("Station", "Estación"), f"{perfil['indicativo']} · {C.grid_publico(perfil)}" + (f" · {perfil.get('ciudad')}" if perfil.get("ciudad") else "")),
             (T("Recording start (UTC)", "Inicio de la grabación (UTC)"), utc), (T("Duration", "Duración"), f"{r['niveles']['duracion_s']:.0f} s"),
             (T("Tuned frequency", "Frecuencia"), f"{r['freq_mhz']:.4f} MHz"), (T("Receiver", "Receptor"), est.get("radio", "")), (T("Antenna", "Antena"), est.get("antena", "")),
             (T("Pass", "Pase"), f"{r['elev_max']}° " + T("maximum elevation", "de elevación máxima") if elevacion else calidad(r, idioma))]
    tl = r.get("tle")
    if tl:
        d = tl["edad_dias"]
        filas.append((T("Orbital elements (TLE)", "Elementos orbitales (TLE)"), T("epoch ", "fecha ") + f"{tl['epoca_utc'][:16].replace('T', ' ')} UTC, " +
                      T(f"{abs(d)} days {'before' if d >= 0 else 'after'} the recording", f"{abs(d)} días {'antes' if d >= 0 else 'después'} de la grabación")))
    h = [f"<h1>{T('Satellite reception report', 'Informe de recepción de satélite')}</h1><h2 class='s'>{E(r['nombre'])} · {E(utc[:10])} · {E(perfil['indicativo'])}</h2>",
         "<table class='d'>" + "".join(f"<tr><th>{E(a)}</th><td>{E(str(b))}</td></tr>" for a, b in filas) + "</table>"]
    hs = hallazgos(r, idioma)
    h.append(f"<h2>{T('Results', 'Resultados')}</h2>")
    if not hs:
        h.append(f"<p class='w'>{T('No data was decoded from this recording.', 'No se decodificaron datos en esta grabación.')}</p>")
    for titulo, lineas, ok in hs:
        marca = "" if ok else f" <span class='w'>· {T('tentative / unverified', 'tentativo / sin verificar')}</span>"
        h.append(f"<h3>{E(titulo)}{marca}</h3><ul>" + "".join(f"<li>{E(x)}</li>" for x in lineas) + "</ul>")
    if r.get("kostka"):
        for i in (r["kostka"].get("imagen") or {}).get("imagenes") or []:
            h.append(_img(i["archivo"], "70%"))
        h.append(kostka_tm.html_tablas(r, en))
    so = r.get("so127") or {}
    if so.get("telemetria"):
        ini = dt.datetime.fromisoformat(r["inicio_utc"]).replace(tzinfo=None)
        h.append(f"<h2>{T('SO-127 telemetry packets', 'Paquetes de telemetría de SO-127')}</h2><table class='m'><tr><th>{T('Received (UTC, approx.)', 'Recibido (UTC, aprox.)')}</th><th>{T('Type', 'Tipo')}</th><th>{T('Packet as read, descrambled (hex)', 'Paquete leído y descifrado (hex)')}</th></tr>" +
                 "".join(f"<tr><td>{(ini + dt.timedelta(seconds=t['segundo'])):%H:%M:%S}</td><td>{t['tipo']}</td><td style='overflow-wrap:anywhere'>{E(t['hex'])}</td></tr>" for t in so["telemetria"]) + "</table>")
    if (so.get("archivos") or {}).get("imagen"):
        h.append(f"<h3>{T('SSDV image (partial; missing blocks are grey)', 'Imagen SSDV (parcial; lo que falta queda gris)')}</h3>" + _img(so["archivos"]["imagen"], "60%"))
    og = r.get("origami") or {}
    if og.get("tramas"):
        ini = dt.datetime.fromisoformat(r["inicio_utc"]).replace(tzinfo=None)
        v = lambda x: "—" if x is None else x
        h.append(f"<h2>{T('CW frame list', 'Lista de tramas CW')}</h2><table class='k'><tr><th>{T('Received (UTC, approx.)', 'Recibida (UTC, aprox.)')}</th><th>{T('On-board time', 'Hora de a bordo')}</th><th>{T('Battery V', 'Batería V')}</th><th>{T('Batt. °C', 'Bat. °C')}</th><th>{T('TRX / C-band °C', 'Transc. / banda C °C')}</th><th>{T('Rate X / Y / Z (deg/s)', 'Giro X / Y / Z (°/s)')}</th></tr>")
        for t in og["tramas"]:
            m = t["campos"]
            h.append(f"<tr><td>{(ini + dt.timedelta(seconds=t.get('t_inicio', t['segundo']))):%H:%M:%S}</td><td>{E((m['hora_satelite_utc'] or '—')[11:19] or '—')}</td><td>{v(m['bateria_v'])}</td><td>{v(m['temp_bateria_c'])}</td>"
                     f"<td>{v(m['temp_transceptor_c'])} / {v(m['temp_banda_c_c'])}</td><td>{v(m['giro_x'])} / {v(m['giro_y'])} / {v(m['giro_z'])}</td></tr>")
        h.append(f"</table><h3>{T('Raw bytes as read (?? = unreliable)', 'Bytes tal como se leyeron (?? = no fiable)')}</h3><table class='m'>" +
                 "".join(f"<tr><td>{n}</td><td>JS1YRU ORIGAMI2 {E(t['bytes'])}</td></tr>" for n, t in enumerate(og["tramas"], 1)) + "</table>")
        h.append(f"<p class='n'>{T('Interpretation used: battery = byte1/16 V; temperatures = byte - 128; angular rates = (byte - 127)/10; bytes 19-22 = Unix time. Byte index starts at 0 after the satellite name.', 'Interpretación usada: batería = byte1/16 V; temperaturas = byte − 128; giro = (byte − 127)/10; bytes 19-22 = hora Unix. El byte 0 es el primero después del nombre.')}</p>")
    fc = r.get("funcube") or {}
    if fc.get("campos"):
        h.append(f"<h2>{T('AO-73 real-time telemetry (range over decoded frames)', 'AO-73: telemetría (rango en las tramas)')}</h2><table>" +
                 "".join(f"<tr><td>{E(c['en'] if en else c['nombre'])}</td><td>{E(c['valor_en'] if en else c['valor'])} {E(c['unidad'])}</td></tr>" for c in fc["campos"]) + "</table>")
        h.append(f"<p class='n'>{T('Converted with the FUNcube definitions shipped with gr-satellites.', 'Convertida con las definiciones de FUNcube incluidas en gr-satellites.')}</p>")
        fig = (fc.get("archivos") or {}).get("historia_png")
        if fig:
            h.append(f"<h3>{T('Whole Orbit history (axis labels in Spanish)', 'Historia de la órbita')}</h3>" + _img(fig, "82%"))
    tm = r.get("tmicrosat") or {}
    if tm.get("tramas"):
        nom_tm = E(tm.get('nombre', 'T.MicroSat-1'))
        h.append(f"<h2>{T(nom_tm + ' frame list', 'Lista de tramas de ' + nom_tm)}</h2><table class='m'><tr><th>UTC</th><th>{T('Bytes', 'Bytes')}</th><th>{T('Method', 'Método')}</th><th>{T('Start of information field (hex)', 'Inicio del campo de información (hex)')}</th></tr>" +
                 "".join(f"<tr><td>{E(t['utc'][11:21])}</td><td>{t['bytes']}</td><td>{E(t['metodo'] if not en else {'normal': 'standard', 'coherente': 'coherent'}[t['metodo']])}{' *' if t.get('debil') else ''}</td><td>{E(t['hex'][32:56])}</td></tr>" for t in tm["tramas"]) + "</table>")
    for s in r.get("sstv", []):
        h.append(_img(s["archivos"]["original_640"], "70%"))
    h.append(f"<h2>{T('Notes', 'Notas')}</h2><ul><li>{T('Times come from the recording computer and may be off by a few seconds.', 'Las horas son las del equipo que grabó y pueden tener un error de unos segundos.')}</li>"
             f"<li>{T('Only the 4-character grid locator is given on purpose.', 'A propósito solo se indica el locator de 4 caracteres.')}</li>"
             f"<li>{T('Processed with RadioPases, a program written with AI assistance. Raw data is available on request.', 'Procesado con RadioPases, un programa escrito con ayuda de una IA. Los datos originales están disponibles.')}</li></ul>")
    firma = " · ".join(x for x in (perfil.get("nombre"), perfil.get("indicativo"), perfil.get("correo")) if x)
    h.append(f"<p>73,<br>{E(firma)}</p>")
    css = ("@page{size:A4;margin:16mm}body{font:10.5pt/1.4 'Segoe UI',Arial,sans-serif;color:#16161d;margin:0}h1{font-size:19pt;margin:0}h2{font-size:13pt;border-bottom:2px solid #c9a227;padding-bottom:2px;margin:14px 0 6px}"
           "h2.s{border:0;color:#555;margin:2px 0 10px;font-weight:normal}h3{font-size:11.5pt;margin:9px 0 3px}table{border-collapse:collapse;width:100%;margin:4px 0}td,th{border:1px solid #ccc;padding:3px 7px;text-align:left;vertical-align:top}"
           "table.d th{width:32%;background:#f3efe0}table.m{font-size:8.5pt}table.m td:last-child{font-family:Consolas,monospace}table.k{font-size:8.5pt}.w{color:#a14a00;font-weight:600}.n{color:#666;font-size:9pt}img{display:block;margin:6px auto}li{margin:2px 0}tr,img{page-break-inside:avoid}")
    return f"<!doctype html><html lang='{idioma}'><head><meta charset='utf-8'><title>{E(r['nombre'])}</title><style>{css}</style></head><body>{''.join(h)}</body></html>"


def _edge():
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        for sub in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
            if base and (Path(base) / sub).is_file():
                return str(Path(base) / sub)
    return shutil.which("msedge") or shutil.which("chromium") or shutil.which("google-chrome")


def _esperar_archivo(ruta, limite=30.0, paso=0.5):
    """Edge en Windows puede devolver el control antes de escribir el PDF: se espera a que exista y deje de crecer."""
    fin, antes = time.monotonic() + limite, -1
    while True:
        n = ruta.stat().st_size if ruta.is_file() else 0
        if n > 1000 and n == antes:
            return True
        if time.monotonic() >= fin:
            return False
        antes = n
        time.sleep(paso)


def a_pdf(ruta_html, ruta_pdf):
    nav = _edge()
    if not nav:
        return False
    tmp = tempfile.mkdtemp(prefix="rp_pdf_")
    try:
        if ruta_pdf.exists():
            ruta_pdf.unlink()
        subprocess.run([nav, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={tmp}", "--no-pdf-header-footer",
                        f"--print-to-pdf={ruta_pdf}", ruta_html.resolve().as_uri()], capture_output=True, timeout=120)
        return _esperar_archivo(ruta_pdf)
    except Exception:
        return False
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def crear(r, idioma="en", elevacion=False, perfil=None):
    """Genera el informe en la carpeta de la captura. Devuelve {'carpeta', 'html', 'pdf' o None}."""
    perfil = perfil or C.cargar_perfil(); idioma = "es" if idioma == "es" else "en"
    carpeta = C.CAPTURAS / r["id"] / "informe"; carpeta.mkdir(parents=True, exist_ok=True)
    seguro = "".join(c if c.isalnum() or c in "-." else "-" for c in r["nombre"])
    base = f"{perfil['indicativo']}_{seguro}_{r['inicio_utc'][:10]}_{'reception_report' if idioma == 'en' else 'informe'}"
    h = carpeta / (base + ".html"); p = carpeta / (base + ".pdf")
    h.write_text(_html(r, perfil, idioma, elevacion), encoding="utf-8")
    if kostka_tm.bloques(r):
        (carpeta / (base + "_telemetria_completa.md")).write_text(kostka_tm.markdown(r, idioma), encoding="utf-8")
    return {"carpeta": carpeta, "html": h, "pdf": p if a_pdf(h, p) else None}
