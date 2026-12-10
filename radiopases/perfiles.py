# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Perfiles gr_satellites de satelites que la version instalada no trae.

Se escriben en datos/referencias/perfiles (nunca en la carpeta de radioconda). Si gr_satellites instalado ya trae un perfil
para el satelite, manda el suyo. De donde sale cada entramado, y con cuanta seguridad, esta en la wiki
(pagina de decodificacion desde la IQ)."""
from pathlib import Path
from . import config as C

G3 = "AX.25 G3RUH"
_GEOSCAN = [(9600, 2400, "GEOSCAN"), (9600, 4800, "GEOSCAN")]   # la desviacion real no esta publicada: se prueban dos

# norad: (nombre, MHz, [(baudios, desviacion Hz, trama)], tamano de trama o None)
EXTRA = {
    64880: ("Geoscan-1", 435.970, _GEOSCAN, 74),
    64890: ("Geoscan-2", 436.160, _GEOSCAN, 74),
    64893: ("Geoscan-3", 435.740, _GEOSCAN, 74),
    64892: ("Geoscan-4", 435.335, _GEOSCAN, 74),
    64891: ("Geoscan-5", 436.660, _GEOSCAN, 74),
    64879: ("Geoscan-6", 436.940, _GEOSCAN, 74),
    66653: ("INHA-RoSAT", 437.665, [(9600, 2400, G3)], None),
    66657: ("SPIRONE", 436.650, [(9600, 2400, G3)], None),
    68635: ("CANVAS", 437.250, [(9600, 2900, G3)], None),
    100610: ("FRAMSAT-1", 435.141, [(9600, 2400, G3)], None),
    68796: ("ARICA-2", 436.830, [(4800, 1200, G3), (4800, 1200, "AX.25")], None),
    49402: ("KOSEN-1", 435.525, [(9600, 2400, G3), (9600, 2400, "AX.25")], None),
    60535: ("NIGHTJAR", 435.350, [(4800, 1200, G3), (4800, 1200, "AX100 ASM+Golay"), (9600, 2400, G3)], None),
}


def carpeta_perfiles():
    return C.DATOS / "referencias" / "perfiles"


def escribir(norad, carpeta=None):
    """Ruta del perfil .yml propio de este satelite (lo escribe), o None si no hay uno."""
    if norad not in EXTRA:
        return None
    nombre, mhz, txs, tam = EXTRA[norad]
    carpeta = Path(carpeta or carpeta_perfiles()); carpeta.mkdir(parents=True, exist_ok=True)
    L = [f"name: {nombre}", f"norad: {norad}", "data:", "  &t Telemetry:", "    unknown", "transmitters:"]
    for k, (baud, dev, trama) in enumerate(txs, 1):
        L += [f"  tx{k} {baud} {trama}:", f"    frequency: {mhz}e+6", "    modulation: FSK", f"    baudrate: {baud}",
              f"    deviation: {dev}", f"    framing: {trama}"]
        if tam:
            L.append(f"    frame size: {tam}")
        L += ["    data:", "    - *t"]
    ruta = carpeta / f"{nombre}.yml"
    ruta.write_text("\n".join(L) + "\n", encoding="utf-8")
    return ruta
