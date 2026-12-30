# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Banco de pruebas repetible de los decodificadores con senales sinteticas.

    python pruebas/banco.py            (con el Python de radioconda)

Cada caso dice cuantas tramas salieron de las enviadas y falla si bajan del minimo. No usa grabaciones reales."""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("RADIOPASES_DATOS", tempfile.mkdtemp(prefix="rp_banco_"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
import senales as S
from radiopases import config as C, digital, iq_generico as G, perfiles as P, sat

N = 20
FALLOS = []


def caso(nombre, salieron, enviadas, minimo):
    ok = salieron >= minimo
    print(f"{'ok ' if ok else 'MAL'} {nombre}: {salieron}/{enviadas} (mínimo {minimo})", flush=True)
    if not ok:
        FALLOS.append(nombre)


def ax25(origen="TEST1", destino="CQ", g3ruh=True, baud=9600, dev=2400):
    esperadas = [S.trama_ax25(destino, origen, f"trama de prueba {k:02d} 0123456789".encode()) for k in range(N)]
    return esperadas, [S.modular_gfsk(S.bits_ax25(t, g3ruh), baud, dev) for t in esperadas]


def geoscan(dev=2400):
    esperadas = [(f"BEACON {k:02d} ".encode() * 8)[:72] for k in range(N)]
    return esperadas, [S.modular_gfsk(S.bits_geoscan(d), 9600, dev) for d in esperadas]


def perfil(nombre, baud, dev, trama, extra=""):
    ruta = Path(os.environ["RADIOPASES_DATOS"]) / f"{nombre}.yml"
    ruta.write_text(f"name: {nombre}\nnorad: 99000\ndata:\n  &t Telemetry:\n    unknown\ntransmitters:\n  tx:\n    frequency: 436.0e+6\n"
                    f"    modulation: FSK\n    baudrate: {baud}\n    deviation: {dev}\n    framing: {trama}\n{extra}    data:\n    - *t\n", encoding="utf-8")
    return str(ruta)


def contar(z, ruta, esperadas):
    tmp = Path(os.environ["RADIOPASES_DATOS"]) / "_tmp.raw"
    pares = G.utiles([ruta], 436.0e6)
    unicas = G.decodificar(z / np.std(z), pares, tmp, log=lambda *a: None)[0]
    tmp.unlink(missing_ok=True)
    return sum(any(u.startswith(e) for u in unicas) for e in esperadas)


def iq_generico():
    for nombre, gen, trama, baud, dev, cn0, extra in (
            ("AX.25 G3RUH 9600", ax25(), "AX.25 G3RUH", 9600, 2400, 60, ""),
            ("AX.25 4800", ax25(baud=4800, dev=1200), "AX.25 G3RUH", 4800, 1200, 56, ""),
            ("GEOSCAN 9600", geoscan(), "GEOSCAN", 9600, 2400, 60, "    frame size: 74\n")):
        esperadas, rafagas = gen
        ruta = perfil(nombre.replace(" ", "_"), baud, dev, trama, extra)
        z = S.mezcla(rafagas, cn0, desfase_hz=5200)
        caso(f"{nombre}, fuerte, desfase +5,2 kHz", contar(z, ruta, esperadas), N, 18)
    esperadas, rafagas = ax25()
    z = S.mezcla(rafagas, 54, desfase_hz=5200)
    caso("AX.25 G3RUH 9600, débil (54 dBHz), desfase +5,2 kHz", contar(z, perfil("debil", 9600, 2400, "AX.25 G3RUH"), esperadas), N, 12)


def solo_ruido():
    """Ruido blanco con un perfil AX.25: no debe salir ninguna trama aceptada (con indicativos legibles)."""
    rng = np.random.default_rng(7)
    z = (rng.standard_normal(48000 * 40) + 1j * rng.standard_normal(48000 * 40)).astype(np.complex64)
    ruta = perfil("ruido", 9600, 2400, "AX.25 G3RUH")
    tmp = Path(os.environ["RADIOPASES_DATOS"]) / "_tmp.raw"
    unicas = G.decodificar(z, G.utiles([ruta], 436.0e6), tmp, log=lambda *a: None)[0]
    tmp.unlink(missing_ok=True)
    aceptadas = sum(not G.es_dudosa(d, "AX.25 G3RUH") for d in unicas)
    caso("Ruido solo: tramas aceptadas (debe ser 0)", int(aceptadas == 0), 1, 1)


def afsk():
    """El perfil que genera la app para un transmisor AFSK debe decodificar."""
    esperadas = [S.trama_ax25("CQ", "TEST1", f"afsk {k:02d}".encode()) for k in range(N)]
    z = S.mezcla([S.modular_afsk_fm(S.bits_ax25(t, g3ruh=False)) for t in esperadas], 60)
    ruta = str(Path(os.environ["RADIOPASES_DATOS"]) / "afsk.yml")
    digital.generar_perfil("prueba", 99000, [{"baud": 1200, "mode": "AFSK", "downlink_low": 436.0e6, "description": "AX.25"}], ruta, 436.0e6)
    caso("Perfil AFSK 1200 generado", contar(z, ruta, esperadas), N, 18)


def indicativos():
    malos = [f"{o}>{d}" for d, o in (("CQ", "JS1YSD"), ("RoSat1", "ABCDXO"), ("BEACON", "RS92S6"), ("CANVAS", "LASP"))
             if not digital._indicativo_ax25(S.trama_ax25(d, o, b"datos"))]
    caso("Indicativos cortos y en minúsculas", 4 - len(malos), 4, 4)


def geoscan_framing():
    caso("SatNOGS «Geoscan framing» usa GEOSCAN", int(digital._framings({"description": "AX.25 Beacon and Ham Payload (Geoscan framing)", "mode": "GFSK"}) == ["GEOSCAN"]), 1, 1)


def propios():
    """Todos los perfiles propios los carga gr_satellites."""
    import subprocess
    tmp = Path(os.environ["RADIOPASES_DATOS"]) / "_cero.raw"
    np.zeros(4800, np.float32).tofile(tmp)
    bien = 0
    for n in P.EXTRA:
        r = subprocess.run([C.GRSAT, str(P.escribir(n)), "--rawfile", str(tmp), "--samp_rate", "48000"], env=C.entorno_gr(), capture_output=True, timeout=120)
        bien += r.returncode == 0
    tmp.unlink()
    caso("Perfiles propios cargados por gr_satellites", bien, len(P.EXTRA), len(P.EXTRA))


def hades():
    """UNNE-1B (200 Bd, sin byte de largo) y HADES-L (800 Bd, con byte de largo): telemetria con CRC."""
    from radiopases import hades as H, so127 as SO, so127_tm as TM
    for num, tipos in ((101101, (1, 2, 3, 9, 6)), (98206, (3, 8, 9, 12, 14))):
        m = H.SATELITES[num]["modos"][0]
        esperados, rafagas = [], []
        for k, t in enumerate(tipos):
            datos = bytes((k * 7 + i) % 256 for i in range(m.largos[t] - 3))
            bits = S.bits_hades(t, datos, m.direccion, m.con_largo)
            rafagas.append(S.modular_fsk_hades(bits, m.baud, m.sep))
            esperados.append(bytes([(t << 4) | m.direccion]) + datos)
        z = S.mezcla(rafagas, 50, desfase_hz=900, hueco_s=1.0)
        r = SO.rastrear(z, log=lambda *a: None, modo=m)
        leidos = {TM.abrir(c) for c in r["tm"]}
        # el scrambler no toca el bit 0, asi que lo descifrado debe ser identico a lo enviado
        caso(f"{H.SATELITES[num]['nombre']}, {m.baud} Bd", sum(e in leidos for e in esperados), len(esperados), len(esperados))


def geoscan_telemetria():
    import struct
    from radiopases import geoscan_tm as T
    v = [1] + [1765000000] + [0] * (len(T.CAMPOS) - 2)
    v[T.CAMPOS.index("celda_total_mv")] = 8100; v[T.CAMPOS.index("rssi")] = -97
    trama = S.trama_ax25("BEACON", "RS92S6", struct.pack(T.FORMATO, *v))
    d = T.leer(trama); campos = dict(d["campos"]) if d else {}
    caso("Telemetría Geoscan (72 bytes)", int(len(trama) == 72 and struct.calcsize(T.FORMATO) == 56 and campos.get("Tensión de batería") == "8100 mV" and campos.get("RSSI") == "-97 dBm"), 1, 1)


def _tle(numero):
    l1 = f"1 {numero}U 26001A   26340.50000000  .00001000  00000-0  50000-4 0  999"
    l2 = f"2 {numero}  97.4000 100.0000 0010000  90.0000 270.0000 15.2000000010000"
    suma = lambda s: str(sum(int(c) if c.isdigit() else (1 if c == "-" else 0) for c in s) % 10)
    return ("PRUEBA", l1 + suma(l1), l2 + suma(l2))


def tle():
    casos = (("99999", {101101}, True), ("A0610", {100610}, True), ("68796", {68796}, True), ("99999", {68796}, False), ("25544", {68796}, False))
    caso("TLE con NORAD > 99999 (99999 y alpha-5)", sum(sat.tle_valido(_tle(n), ns) == esperado for n, ns, esperado in casos), len(casos), len(casos))


def recorrido():
    """El ajuste del TLE con la portadora recupera un adelanto conocido y no inventa uno con ruido."""
    import numpy as np
    from radiopases import video_pase as V
    previsto = lambda t: -9000 * np.tanh((t - 300) / 120)
    ts = np.arange(0.5, 600); azar = np.random.default_rng(1)
    fr = previsto(ts + 30) - previsto(ts) - 900 + azar.normal(0, 30, len(ts))
    ok = V.ajustar_hora_tle(ts, fr, previsto, previsto) == 30
    nada = V.ajustar_hora_tle(ts, azar.uniform(-7000, 7000, len(ts)), previsto, previsto) is None
    caso("Recorrido: adelanto del TLE medido con la portadora", int(ok) + int(nada), 2, 2)


def geoscan_foto():
    """Una tanda de trozos de foto seguidos se reconoce y se lee; con puro ruido no se anuncia ninguna."""
    import numpy as np
    from radiopases import geoscan_foto as F
    azar = np.random.default_rng(3)
    cab = bytes.fromhex("0f98431cee316f6b6f")
    enviadas = [cab + (54 * k).to_bytes(4, "little") + b"\x02\x00" + azar.bytes(54) + bytes(3) for k in range(40)]
    iq = np.concatenate([S.modular_gfsk(S.bits_geoscan(d), 9600, 4800, bt=1.0) for d in enviadas])
    z = np.concatenate([np.zeros(96000), iq, np.zeros(96000)])
    ruido = lambda n: (azar.normal(0, 1, n) + 1j * azar.normal(0, 1, n)) * 0.45
    r = F.buscar(z + ruido(len(z)), log=lambda *a: None)
    buenas = {d for _, d, _ in r["tramas"]} if r else set()
    caso("Geoscan: trozos de foto seguidos con ruido", len(buenas & set(enviadas)), 40, 30)
    caso("Geoscan: ninguna trama de foto inventada", int(not buenas - set(enviadas)), 1, 1)
    caso("Geoscan: puro ruido no es una foto", int(F.buscar(ruido(len(z)), log=lambda *a: None) is None), 1, 1)


def mensajes_texto():
    """El detector de mensajes encuentra un dibujo de texto en una trama y no inventa nada en datos binarios."""
    import struct
    import numpy as np
    from radiopases import mensajes
    cab = bytes.fromhex("a464829c8c4060a4a67260a6406300f0")
    dibujo = "  *\r\n  HAPPY BIRTHDAY\r\n  TO ME!!!"
    usp = cab + struct.pack("<4H", 0xABBA, 2, 1, len(dibujo)) + dibujo.encode()
    res = {"usp": {"tramas": [{"hex": usp.hex(), "segundo": 4}]},
           "geoscan": {"tramas": [{"hex": (cab + b"Hello, this is a test.").hex()}]}}
    caso("Mensajes: se leen el dibujo USP y el texto AX.25", len(mensajes.buscar(res)), 2, 2)
    azar = np.random.default_rng(7)
    ruido = {"geoscan": {"tramas": [{"hex": (cab + azar.bytes(200)).hex()} for _ in range(2000)]}}
    caso("Mensajes: datos binarios no dan texto", int(not mensajes.buscar(ruido)), 1, 1)


def patrones_telemetria():
    """El buscador de patrones halla un texto escondido con XOR, el reloj y la comprobación; con ruido no inventa nada."""
    import struct
    import numpy as np
    from radiopases import patrones as P
    azar = np.random.default_rng(3)
    cab = bytes.fromhex("a464829c8c4060a4a67260a6406300f0")
    tramas = []
    for k in range(30):
        t = 1.8e9 + 17 * k
        d = cab + struct.pack("<I", int(t)) + azar.bytes(20) + bytes(b ^ 0x5A for b in b"Greetings from the satellite team")
        tramas.append((t, d + P._crc16(d, 0x1021, 0xFFFF, False).to_bytes(2, "big")))
    textos = P.textos_ocultos([d for _, d in tramas])[0]
    caso("Patrones: texto escondido con XOR", int(any("from the satellite" in x["texto"] and x["oculto"] for x in textos)), 1, 1)
    clases = {c["clase"] for c in P.campos(tramas)}
    caso("Patrones: reloj y comprobación reconocidos", len(clases & {"reloj", "comprobación"}), 2, 2)
    caso("Patrones: con ruido no hay texto", int(not P.textos_ocultos([cab + azar.bytes(90) for _ in range(150)])[0]), 1, 1)


def motor_general():
    """Imagen SSDV de cualquier indicativo y tamaño, y Morse: nada sale del ruido."""
    import zlib
    from radiopases import analyze, ssdv, universal
    def paquete(L, indic, n):
        v = 0
        for c in reversed(indic):
            v = v * 40 + (ord(c) - ord("0") + 1 if c.isdigit() else ord(c) - ord("A") + 14)
        p = bytearray(b"\x55\x66" + v.to_bytes(4, "big") + bytes([1]) + n.to_bytes(2, "big") + bytes([2, 2, 0, 0, 0, 0]))
        p += bytes((i * 7 + n) % 256 for i in range(L - 36 - len(p)))
        p += zlib.crc32(bytes(p[1:])).to_bytes(4, "big") + bytes(32)
        return bytes(p)
    tramas = [(k, b"cabecera-de-otro-satelite" + paquete(L, "XY9ABC", k)) for k, L in enumerate((256, 196, 160))]
    hallados = ssdv.en_tramas(tramas)
    caso("Motor general: SSDV de 256, 196 y 160 bytes dentro de tramas", len(hallados), 3, 3)
    caso("Motor general: indicativo SSDV leído", sum(ssdv.indicativo(v[0][:6]) == "XY9ABC" for v in hallados.values()), 3, 3)
    rng = np.random.default_rng(3)
    ruido = (rng.standard_normal(48000 * 60) + 1j * rng.standard_normal(48000 * 60)).astype(np.complex64)
    caso("Motor general: con ruido no hay Morse", int(universal.morse(ruido) is None), 1, 1)


def sstv_debil():
    """Una imagen Robot 36 enterrada en ruido se lee desde la I/Q; con puro ruido no sale ninguna."""
    import numpy as np
    from radiopases import sstv_debil as F
    fs, azar = 48000, np.random.default_rng(5)
    cuadros = np.tile(np.repeat([[0, 1], [1, 0]], 160, axis=1), (2, 1))          # ajedrez de 4 x 2 bloques
    Y = np.repeat(cuadros, 60, axis=0) * 170 + 40
    f, dur = [], []
    def tono(hz, s):
        f.append(hz); dur.append(s)
    for hz, s in ((1900, .3), (1200, .01), (1900, .3)) + tuple((v, .03) for v in (1200, 1300, 1300, 1300, 1100, 1300, 1300, 1300, 1100, 1200)):
        tono(hz, s)
    for k in range(240):
        tono(1200, .009); tono(1500, .003)
        for v in Y[k]:
            tono(1500 + v / 255 * 800, .088 / 320)
        tono(1500 if k % 2 == 0 else 2300, .0045); tono(1900, .0015); tono(1900, .044)
    fin = np.round(np.cumsum(dur) * fs).astype(int)
    hz = np.repeat(f, np.diff(np.concatenate([[0], fin])))
    audio = np.sin(2 * np.pi * np.cumsum(hz) / fs)
    z = np.exp(1j * (2 * np.pi * np.cumsum(3400 * audio) / fs - 2 * np.pi * 200 * np.arange(len(hz)) / fs))
    z = np.concatenate([np.zeros(8 * fs), z, np.zeros(8 * fs)])
    ruido = (azar.normal(0, 1, len(z)) + 1j * azar.normal(0, 1, len(z))) * np.sqrt(fs / 10 ** 3.2 / 2)
    r = [q for q in F.buscar(z + ruido, log=lambda *a: None) if q["rgb"] is not None]
    parecido = float(np.corrcoef(r[0]["gris"].astype(float).ravel(), Y.ravel())[0, 1]) if r else 0.0
    caso("SSTV débil: imagen leída desde la I/Q (parecido %)", int(100 * parecido), 100, 75)
    caso("SSTV débil: puro ruido no es una imagen", int(not F.buscar(ruido, log=lambda *a: None)), 1, 1)
    from radiopases import sstv                  # la señal se apaga antes del final: el inicio sale de la cabecera
    a = np.concatenate([np.zeros(8 * fs), audio[:int(26 * fs)], np.zeros(20 * fs)])
    a = a + azar.normal(0, 0.15, len(a))
    d = sstv.decodificar_tramo(a, 10.0, 30.0)
    ok = d is not None and abs(d["t_inicio"] - (8 + 0.91)) < 0.05
    caso("SSTV: foto cortada alineada por la cabecera", int(ok), 1, 1)


if __name__ == "__main__":
    quienes = sys.argv[1:] or ["indicativos", "geoscan_framing", "tle", "geoscan_telemetria", "propios", "afsk", "iq_generico", "solo_ruido", "hades", "recorrido", "geoscan_foto", "motor_general", "sstv_debil", "mensajes_texto", "patrones_telemetria"]
    for q in quienes:
        globals()[q]()
    print("TODO BIEN" if not FALLOS else f"FALLARON: {FALLOS}")
    sys.exit(bool(FALLOS))
