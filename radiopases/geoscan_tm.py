# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
# Campos de telemetria derivados de satnogs-decoders (Libre Space Foundation), AGPL-3.0. Ver CREDITOS.md.
"""Baliza de telemetria de la plataforma Geoscan 3U.

Los campos, su orden y sus tipos siguen geoscan.ksy de satnogs-decoders (Libre Space Foundation). Es la estructura general
de la plataforma: se muestran los valores tal como llegan, con las unidades que esa fuente indica y sin otras escalas."""
import datetime as dt
import struct

FORMATO = "<BIBBHHHHHbbHBHHBbbbbBBBBBIBHHbbBBBBBbBH"
CAMPOS = ("beacon_id eps_timestamp eps_mode eps_switch_count consumo_ma paneles_ma celda_media_mv celda_total_mv sistemas "
          "t_celda1 t_celda2 eps_arranques calefactor eps_reserva obc_arranques obc_activos t_xp t_xn t_yp t_yn satelites_gnss "
          "adcs_modo adcs_reserva fotos camara_modo camara_reserva radio tension_bus_mv radio_arranques rssi rssi_min "
          "validos invalidos enviados radio_estado radio_modo t_radio qso radio_reserva").split()

ETIQUETAS = (("eps_mode", "Modo de energía", ""), ("consumo_ma", "Corriente de consumo", "mA"), ("paneles_ma", "Corriente de paneles", "mA"),
             ("celda_media_mv", "Tensión de media batería", "mV"), ("celda_total_mv", "Tensión de batería", "mV"),
             ("t_celda1", "Temperatura de celda 1", "°C"), ("t_celda2", "Temperatura de celda 2", "°C"), ("eps_arranques", "Arranques de energía", ""),
             ("obc_arranques", "Arranques del computador", ""), ("t_xp", "Temperatura +X", "°C"), ("t_xn", "Temperatura −X", "°C"),
             ("t_yp", "Temperatura +Y", "°C"), ("t_yn", "Temperatura −Y", "°C"), ("satelites_gnss", "Satélites GNSS", ""),
             ("adcs_modo", "Control de actitud", ""), ("fotos", "Fotos guardadas", ""), ("camara_modo", "Modo de cámara", ""),
             ("tension_bus_mv", "Tensión del bus de radio", "mV"), ("radio_arranques", "Arranques de radio", ""), ("rssi", "RSSI", "dBm"),
             ("rssi_min", "RSSI mínimo", "dBm"), ("validos", "Paquetes recibidos válidos", ""), ("invalidos", "Paquetes recibidos no válidos", ""),
             ("enviados", "Paquetes enviados", ""), ("t_radio", "Temperatura del radio", "°C"), ("qso", "Mensajes QSO recibidos", ""))
NOMBRES = {"eps_mode": {0: "inicio", 2: "seguro", 3: "normal"}, "adcs_modo": {0: "apagado", 1: "B-Dot", 2: "tres ejes"}}


def leer(trama):
    """{'reloj_utc', 'campos': [(etiqueta, texto)], 'valores': {}} si la trama es la baliza Geoscan; si no, None."""
    if len(trama) < 16 + struct.calcsize(FORMATO) or trama[:2] != b"\x84\x8a":
        return None
    v = dict(zip(CAMPOS, struct.unpack_from(FORMATO, trama, 16)))
    try:
        reloj = dt.datetime.fromtimestamp(v["eps_timestamp"], dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    except (OverflowError, OSError, ValueError):
        reloj = None
    campos = [("Reloj de a bordo (UTC)", reloj or "—")]
    for clave, etiqueta, unidad in ETIQUETAS:
        x = v[clave]
        campos.append((etiqueta, NOMBRES.get(clave, {}).get(x, f"{x} {unidad}".strip())))
    return {"reloj_utc": reloj, "campos": campos, "valores": v}
