# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Repite todos los cálculos citados en la explicación de la yagi de 5 elementos.

    python -B antenas/yagi_uhf_5_perfil/verificar_diseno.py            (completo, unos 3 a 5 minutos)
    python -B antenas/yagi_uhf_5_perfil/verificar_diseno.py rapido     (solo el diseño base y la convergencia, ~1 min)

Usa el Python de radioconda (numpy). No escribe archivos."""
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import simulador_yagi as S

MARCAS_MM = [0, 105, 206, 321, 460]            # separaciones desde el reflector (el diseño empieza en 20 mm del extremo del perfil)
BASE_MM = [343, 318, 296, 296, 296]            # reflector, excitado, director 1, 2, 3
POS = np.array(MARCAS_MM) / 1000


def ev(largos_mm, pos=POS, f=437.6e6, nseg=96, zoff=None):
    return S.evaluar(np.array(largos_mm) / 1000, pos, f, nseg=nseg, zoff=zoff)


def linea(r):
    return "G %.1f dBi  F/B %.1f dB  Zin %.0f%+.0fj ohm  haz E %.0f° H %.0f°" % (r["G"], r["FB"], r["Zin"].real, r["Zin"].imag, r["wE"], r["wH"])


def main(rapido=False):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print("== 1. Convergencia: largo de resonancia de un dipolo de 5 mm a 437,6 MHz")
    for ns in (56, 72, 96, 128):
        print(f"   {ns:3d} segmentos: {S.resonancia_dipolo(nseg=ns) * 1000:.1f} mm")
    print("\n== 2. Diseño base (mm):", BASE_MM, " posiciones desde el reflector:", MARCAS_MM)
    for ns in (96, 128):
        print(f"   {ns} segmentos:", linea(ev(BASE_MM, nseg=ns)))
    if rapido:
        return
    print("\n== 3. Largo del elemento excitado (96 segmentos)")
    for de in (314, 316, 318, 320, 322):
        print(f"   {de} mm:", linea(ev([343, de, 296, 296, 296])))
    print("\n== 4. Banda")
    for f in (435, 436, 437, 437.625, 438, 439, 440):
        print(f"   {f:7.3f} MHz:", linea(ev(BASE_MM, f=f * 1e6)))
    print("\n== 5. Todos los elementos más cortos o más largos (error de corte o efecto del perfil)")
    for d in (-6, -4, -2, 2, 4, 6):
        print(f"   {d:+d} mm:", linea(ev([l + d for l in BASE_MM])))
    print("\n== 6. Monte Carlo: cada elemento ±1,5 mm y cada posición ±3 mm (20 muestras, semilla 1)")
    rng = np.random.default_rng(1)
    G, FB = [], []
    for _ in range(20):
        L = [l + rng.uniform(-1.5, 1.5) for l in BASE_MM]
        p = POS + rng.uniform(-0.003, 0.003, 5) * np.array([0, 1, 1, 1, 1])
        r = ev(L, p)
        G.append(r["G"]); FB.append(r["FB"])
    print("   ganancia mín/med/máx: %.1f %.1f %.1f dBi · F/B mín/med/máx: %.1f %.1f %.1f dB" % (min(G), np.median(G), max(G), min(FB), np.median(FB), max(FB)))
    print("\n== 7. Elemento excitado desplazado en vertical respecto a los demás (taco de plástico sobre el perfil)")
    for mm in (0, 10, 20, 30):
        print(f"   {mm:2d} mm:", linea(ev(BASE_MM, zoff=[0, mm / 1000, 0, 0, 0])))


if __name__ == "__main__":
    main(rapido=len(sys.argv) > 1 and sys.argv[1] == "rapido")
