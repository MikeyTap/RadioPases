# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Simulador de yagis de hilos paralelos por el método de los momentos (Python, solo numpy).

Es una herramienta propia y pequeña, no NEC-2. Sirve para comparar diseños de yagi de varillas delgadas en espacio libre.

Qué resuelve
- Elementos rectos, paralelos al eje x, a lo largo de una línea (el perfil, eje y); los directores van hacia +y.
- Ecuación de Pocklington, corriente con base triangular (cero en las puntas), prueba en los nodos, núcleo reducido.
- Un elemento se excita con una fuente de 1 V en un hueco de un segmento; los demás son parásitos.

Qué NO incluye
- El perfil metálico, los soportes, el cable coaxial, el suelo ni las pérdidas del aluminio.
- El diámetro de la varilla entra solo como radio del hilo.

Convergencia (lo que hay que saber antes de fiarse de un número)
- Con pocos segmentos por elemento el resultado se desplaza varios milímetros: el largo de resonancia de un dipolo
  de 5 mm a 437,6 MHz sale 360, 351, 338, 327, 323, 321 y 321 mm con 24, 32, 40, 56, 72, 96 y 128 segmentos.
- Por eso los diseños de esta carpeta se calculan con 96 segmentos (y se comprueban con 128).
- Resultado: ganancia ±0,3 dBi, frente/atrás ±2 dB, reactancia de entrada ±10 Ω entre 96 y 128 segmentos.
- No se ha contrastado con una antena construida."""
import numpy as np

C = 299792458.0
MU = 4e-7 * np.pi
EPS = 8.8541878128e-12
_GX, _GW = np.polynomial.legendre.leggauss(6)
NSUB = 8


def _impedancias(longitudes, posiciones, f, radio, nseg, zoff):
    k = 2 * np.pi * f / C
    w = 2 * np.pi * f
    ne = len(longitudes)
    nodos = [np.linspace(-L / 2, L / 2, nseg + 1) for L in longitudes]
    xm = np.concatenate([n[1:nseg] for n in nodos])
    ym = np.concatenate([[posiciones[e]] * (nseg - 1) for e in range(ne)])
    zt = np.concatenate([[zoff[e]] * (nseg - 1) for e in range(ne)])
    gid = -np.ones((ne, nseg + 1), int)
    c = 0
    for e in range(ne):
        for i in range(1, nseg):
            gid[e, i] = c
            c += 1
    M = len(xm)
    Z = np.zeros((M, M), complex)
    for e in range(ne):
        xs = nodos[e]
        dl = xs[1] - xs[0]
        dy = np.sqrt((ym - posiciones[e]) ** 2 + (zt - zoff[e]) ** 2)[:, None]
        for s in range(nseg):
            x0, x1 = xs[s], xs[s + 1]
            bordes = np.linspace(x0, x1, NSUB + 1)
            h = (bordes[1:] - bordes[:-1]) / 2
            mid = (bordes[1:] + bordes[:-1]) / 2
            xg = (mid[:, None] + h[:, None] * _GX[None, :]).ravel()
            wg = (h[:, None] * _GW[None, :]).ravel()
            R = np.sqrt((xm[:, None] - xg[None, :]) ** 2 + dy ** 2 + radio ** 2)
            g = np.exp(-1j * k * R) / (4 * np.pi * R) * wg[None, :]
            Ia = (g * ((x1 - xg) / dl)[None, :]).sum(1)     # peso del nodo s
            Ib = (g * ((xg - x0) / dl)[None, :]).sum(1)     # peso del nodo s+1
            R0 = np.sqrt((xm - x0) ** 2 + dy[:, 0] ** 2 + radio ** 2)
            R1 = np.sqrt((xm - x1) ** 2 + dy[:, 0] ** 2 + radio ** 2)
            dG = np.exp(-1j * k * R0) / (4 * np.pi * R0) - np.exp(-1j * k * R1) / (4 * np.pi * R1)
            for nodo, Iw, dq in ((s, Ia, -1.0 / dl), (s + 1, Ib, 1.0 / dl)):
                col = gid[e, nodo]
                if col < 0:
                    continue
                Z[:, col] += -1j * w * MU * Iw + (1 / EPS) * dq / (1j * w) * dG
    return Z, nodos, gid, k


def resolver(longitudes, posiciones, f, radio=0.0025, nseg=96, excitado=1, zoff=None):
    """Corrientes de cada elemento (nodos) para 1 V en el elemento «excitado». Devuelve (corrientes, nodos, Zin, k)."""
    ne = len(longitudes)
    zoff = [0.0] * ne if zoff is None else list(zoff)
    Z, nodos, gid, k = _impedancias(longitudes, posiciones, f, radio, nseg, zoff)
    ic = nseg // 2
    dl = nodos[excitado][1] - nodos[excitado][0]
    V = np.zeros(Z.shape[0], complex)
    col = gid[excitado, ic]
    V[col] = -1.0 / dl
    I = np.linalg.solve(Z, V)
    Zin = 1.0 / I[col]
    if Zin.real < 0:               # convención de signo de la fuente
        Zin, I = -Zin, -I
    cur = []
    for e in range(ne):
        cc = np.zeros(nseg + 1, complex)
        cc[1:nseg] = I[gid[e, 1:nseg]]
        cur.append(cc)
    return cur, nodos, Zin, k


def _patron(cur, nodos, posiciones, k, nth=61, nph=120):
    th = np.linspace(0, np.pi, nth)
    ph = np.linspace(0, 2 * np.pi, nph, endpoint=False)
    TH, PH = np.meshgrid(th, ph, indexing="ij")
    ux = np.sin(TH) * np.cos(PH)
    uy = np.sin(TH) * np.sin(PH)
    F = np.zeros_like(ux, complex)
    for c, xs, y in zip(cur, nodos, posiciones):
        xf = np.linspace(xs[0], xs[-1], 120)
        If = np.interp(xf, xs, c.real) + 1j * np.interp(xf, xs, c.imag)
        dx = xf[1] - xf[0]
        fase_y = np.exp(1j * k * y * uy)
        for xx, ii in zip(xf, If):
            F += ii * np.exp(1j * k * xx * ux) * fase_y * dx
    U = (1 - ux ** 2) * np.abs(F) ** 2          # elementos a lo largo de x
    dA = np.sin(TH) * (th[1] - th[0]) * (ph[1] - ph[0])
    D = 4 * np.pi * U / np.sum(U * dA)           # directividad
    return th, ph, TH, PH, D


def evaluar(longitudes, posiciones, f=437.6e6, radio=0.0025, nseg=96, excitado=1, zoff=None):
    """Diseño en metros. Devuelve ganancia (dBi, sin pérdidas), frente/atrás (dB), impedancia y anchos de haz (grados).

    Frente/atrás: dirección de avance (+y) contra el máximo del lóbulo trasero, a ±30° de la dirección opuesta.
    Ancho plano E: contiene los elementos y el perfil; plano H: perpendicular."""
    cur, nodos, Zin, k = resolver(longitudes, posiciones, f, radio, nseg, excitado, zoff)
    th, ph, TH, PH, D = _patron(cur, nodos, posiciones, k)
    i90 = np.argmin(abs(th - np.pi / 2))
    jf = np.argmin(abs(ph - np.pi / 2))
    uy = np.sin(TH) * np.sin(PH)
    Dtras = D[uy < -0.866].max()

    def ancho(vec, ang):
        m = vec >= vec.max() / 2
        return float(np.degrees(np.ptp(ang[m]))) if m.any() else 0.0
    jj = np.where((ph >= 0) & (ph <= np.pi))[0]
    return dict(G=float(10 * np.log10(D.max())), FB=float(10 * np.log10(D[i90, jf] / Dtras)), Zin=Zin,
                wE=ancho(D[i90, jj], ph[jj]), wH=ancho(D[:, jf], th))


def resonancia_dipolo(f=437.6e6, radio=0.0025, nseg=96):
    """Largo (m) de un dipolo suelto con reactancia cero, por bisección."""
    lo, hi = 0.28, 0.40
    for _ in range(24):
        mid = 0.5 * (lo + hi)
        Z = resolver([mid], [0.0], f, radio, nseg, 0)[2]
        lo, hi = (mid, hi) if Z.imag < 0 else (lo, mid)
    return 0.5 * (lo + hi)
