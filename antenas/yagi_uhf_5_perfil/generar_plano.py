# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Dibuja el plano en PDF (2 hojas A4) y sus dos imágenes para el wiki.

    python -B antenas/yagi_uhf_5_perfil/generar_plano.py

Escribe wiki/fuente/anexos/pdf/Yagi-UHF-5-perfil-metalico.pdf y wiki/fuente/anexos/img/Yagi-UHF-5-perfil-metalico_p1.png y _p2.png.
Necesita matplotlib (radioconda lo trae). El PDF sale sin autor ni datos de la estación."""
import sys, textwrap
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle, FancyArrowPatch

ANEXOS = Path(__file__).resolve().parents[2] / "wiki" / "fuente" / "anexos"
NOMBRE = "Yagi-UHF-5-perfil-metalico"
SAL = ANEXOS / "pdf" / f"{NOMBRE}.pdf"
W, H = 297.0, 210.0
MARCAS = [20, 125, 226, 341, 480]
LARGOS = [343, 318, 296, 296, 296]
NOMB = ["Reflector", "Excitado", "Director 1", "Director 2", "Director 3"]
CORTO = ["R", "DE", "D1", "D2", "D3"]
NEGRO, GRIS, AZUL, NAR = "#111111", "#888888", "#1f4e9c", "#c8590a"
_n = [0]


def hoja():
    fig = plt.figure(figsize=(W / 25.4, H / 25.4))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
    return fig, ax


def marco(ax, titulo, pie):
    ax.add_patch(Rectangle((6, 6), W - 12, H - 12, fill=False, lw=1.0, ec=NEGRO))
    ax.text(12, H - 14, titulo, fontsize=15, fontweight="bold", va="center")
    ax.plot([6, W - 6], [H - 21, H - 21], color=NEGRO, lw=0.8)
    ax.text(12, 10.5, pie, fontsize=7, va="center", color="#333333")


def cota_h(ax, x1, x2, y, txt, fs=7.5, col=NEGRO):
    ax.annotate("", xy=(x1, y), xytext=(x2, y), arrowprops=dict(arrowstyle="<|-|>", lw=0.7, color=col, mutation_scale=7, shrinkA=0, shrinkB=0))
    ax.text((x1 + x2) / 2, y + 1.3, txt, ha="center", va="bottom", fontsize=fs, color=col)


def guardar(pdf, fig):
    pdf.savefig(fig)
    _n[0] += 1
    fig.savefig(ANEXOS / "img" / f"{NOMBRE}_p{_n[0]}.png", dpi=110)
    plt.close(fig)


def hoja1(pdf):
    fig, ax = hoja()
    marco(ax, "Yagi UHF de 5 elementos · 437,6 MHz · solo recepción",
          "Vista superior, escala 1:3 · medidas en milímetros · varilla de 5 mm · cálculo con simulador propio, sin medición real · hoja 1 de 2")
    s = 1 / 3; x0 = 148.5 - 250 * s; yc = 100.0
    ancho_perfil = 20 * s
    ax.add_patch(Rectangle((x0, yc - ancho_perfil / 2), 500 * s, ancho_perfil, fc="#e6e6e6", ec=NEGRO, lw=1.0))
    ax.text(x0 + 410 * s, yc, "PERFIL DE ALUMINIO · 500", ha="center", va="center", fontsize=6.5, color="#444444")
    ybase = 30.0; ysep = 19.5
    for m, L, n, c in zip(MARCAS, LARGOS, CORTO, [NEGRO, NAR, NEGRO, NEGRO, NEGRO]):
        x = x0 + m * s; h = L * s / 2; d = 5 * s
        if n == "DE":
            hueco = 10 * s / 2
            ax.add_patch(Rectangle((x - d / 2, yc + hueco), d, h - hueco, fc=c, ec=c))
            ax.add_patch(Rectangle((x - d / 2, yc - h), d, h - hueco, fc=c, ec=c))
            ax.add_patch(Rectangle((x - 5, yc - ancho_perfil / 2 - 1.5), 10, ancho_perfil + 3, fc="none", ec=c, lw=0.8, ls="--"))
            ax.text(x + 7, yc - ancho_perfil / 2 - 4.5, "taco de plástico", fontsize=6, color=c, ha="left")
        else:
            ax.add_patch(Rectangle((x - d / 2, yc - h), d, 2 * h, fc=c, ec=c))
        ax.text(x, yc + h + 3, f"{n}  {L}", ha="center", va="bottom", fontsize=9, fontweight="bold", color=c)
        ax.text(x, yc + h + 8.5, NOMB[CORTO.index(n)], ha="center", va="bottom", fontsize=6.5, color="#444444")
        ax.text(x, yc - h - 2.5, f"{L/2:g} + {L/2:g}".replace(".", ","), ha="center", va="top", fontsize=7, color=c)
        ax.plot([x, x], [yc - 343 * s / 2 - 6, ysep - 1.5], color=GRIS, lw=0.4, ls=":")
    # regla de marcas desde el extremo
    ax.plot([x0, x0 + 500 * s], [ybase, ybase], color=AZUL, lw=0.8)
    for m in [0] + MARCAS + [500]:
        x = x0 + m * s
        ax.plot([x, x], [ybase - 1.8, ybase + 1.8], color=AZUL, lw=0.8)
        ax.text(x, ybase + 2.4, f"{m}", ha="center", va="bottom", fontsize=7.5, color=AZUL, fontweight="bold" if m in MARCAS else "normal")
    ax.text(x0 - 3, ybase, "marca desde\nel extremo", ha="right", va="center", fontsize=6.5, color=AZUL)
    ax.plot([x0, x0], [yc - ancho_perfil / 2, ybase - 2], color=GRIS, lw=0.4, ls=":")
    ax.plot([x0 + 500 * s] * 2, [yc - ancho_perfil / 2, ybase - 2], color=GRIS, lw=0.4, ls=":")
    # separaciones
    ax.text(x0 - 3, ysep, "separación entre\nelementos", ha="right", va="center", fontsize=6.5)
    for a, b in zip(MARCAS[:-1], MARCAS[1:]):
        cota_h(ax, x0 + a * s, x0 + b * s, ysep, f"{b - a}")
    # sentido
    ax.add_patch(FancyArrowPatch((x0 + 300 * s, 177), (x0 + 480 * s, 177), arrowstyle="-|>", mutation_scale=14, lw=1.3, color=NEGRO))
    ax.text(x0 + 390 * s, 180, "hacia el satélite (directores)", ha="center", fontsize=8)
    ax.text(x0 + 20 * s, 180, "cola (reflector)", ha="left", fontsize=8)
    # notas (columna izquierda) y resultados (derecha)
    ax.text(10, 168, "Notas", fontsize=8, fontweight="bold")
    notas = ["Todas las marcas se miden desde el MISMO extremo del perfil.",
             "Reflector y directores atraviesan el perfil; el excitado va sobre un taco de plástico.",
             "Los elementos van perpendiculares al perfil y paralelos entre sí (usa escuadra).",
             "El cable coaxial sale por la cola, con un choque (ver hoja 2)."]
    yy = 163
    for t in notas:
        for k, ln in enumerate(textwrap.wrap(t, 34)):
            ax.text(10, yy, ("• " if k == 0 else "  ") + ln, fontsize=6.8); yy -= 3.8
        yy -= 1.5
    ax.text(W - 10, 168, "Resultado calculado", fontsize=8, fontweight="bold", ha="right")
    res = ["Ganancia 10,6 dBi", "Delante-detrás ≈ 20 dB", "Haz −3 dB ≈ 48° × 60°", "Impedancia ≈ 19 Ω"]
    for i, t in enumerate(res):
        ax.text(W - 10, 163 - i * 4.2, t, fontsize=7, ha="right")
    guardar(pdf, fig)


def hoja2(pdf):
    fig, ax = hoja()
    marco(ax, "Lista de corte, elemento excitado y montaje",
          "Medidas en milímetros · varilla de 5 mm · cálculo con simulador propio, sin medición real · hoja 2 de 2")
    y = 176
    ax.text(12, y, "Tabla de elementos", fontsize=10, fontweight="bold")
    cab = ["Elemento", "Marca", "Largo total", "Cada lado"]
    xs = [12, 52, 76, 104]
    y -= 8
    for c, x in zip(cab, xs):
        ax.text(x, y, c, fontsize=8, fontweight="bold")
    ax.plot([12, 138], [y - 2, y - 2], color=NEGRO, lw=0.6)
    for n, m, L in zip(NOMB, MARCAS, LARGOS):
        y -= 6
        lado = "154 (hueco central 10)" if n == "Excitado" else f"{L/2:g}".replace(".", ",")
        for t, x in zip([n, str(m), str(L), lado], xs):
            ax.text(x, y, t, fontsize=8, color=NAR if n == "Excitado" else NEGRO)
    ax.plot([12, 138], [y - 2.5, y - 2.5], color=NEGRO, lw=0.6)
    y -= 11
    ax.text(12, y, "Lista de corte", fontsize=10, fontweight="bold")
    corte = [("1", "343", "reflector"), ("2", "154", "mitades del dipolo"), ("3", "296", "directores 1, 2 y 3")]
    y -= 6
    for q, l, d in corte:
        ax.text(12, y, f"{q} ×", fontsize=8); ax.text(24, y, f"{l} mm", fontsize=8, fontweight="bold"); ax.text(46, y, d, fontsize=8); y -= 6
    ax.text(12, y, "Total de varilla: 1 539 mm (una varilla de 2 m alcanza).", fontsize=7.5, color="#333333")
    # detalle del dipolo
    ax.text(150, 176, "Elemento excitado (escala 1:2,5)", fontsize=10, fontweight="bold")
    s = 0.4; cx = 217; cy = 150
    h = 154 * s
    ax.add_patch(Rectangle((cx - 5 * s - h, cy - 1.25), h, 2.5, fc=NAR, ec=NAR)); ax.add_patch(Rectangle((cx + 5 * s, cy - 1.25), h, 2.5, fc=NAR, ec=NAR))
    ax.add_patch(Rectangle((cx - 9, cy - 7), 18, 14, fc="#dddddd", ec=NEGRO, lw=0.8))
    ax.text(cx, cy - 10.5, "taco de plástico (PVC o ABS)\natornillado al perfil", ha="center", va="top", fontsize=6.5)
    cota_h(ax, cx - 5 * s - h, cx - 5 * s, cy + 9, "154"); cota_h(ax, cx + 5 * s, cx + 5 * s + h, cy + 9, "154")
    cota_h(ax, cx - 5 * s, cx + 5 * s, cy + 15, "10")
    cota_h(ax, cx - 5 * s - h, cx + 5 * s + h, cy + 21, "318 en total")
    ax.annotate("coaxial: malla a una mitad,\nconductor central a la otra", xy=(cx, cy - 1.5), xytext=(cx + 22, cy - 22), fontsize=7, ha="left",
                arrowprops=dict(arrowstyle="-", lw=0.6, color=NEGRO))
    ax.text(150, 118, "El dipolo queda a una altura de entre 1 y 3 cm sobre el plano de los demás elementos:\nel cálculo muestra que ese desplazamiento casi no cambia el resultado.", fontsize=7, va="top")
    # montaje
    y = 94
    ax.text(12, y, "Montaje", fontsize=10, fontweight="bold")
    pasos = ["1. Marca 20, 125, 226, 341 y 480 mm sobre la línea central de una cara, siempre desde el mismo extremo.",
             "2. Perfora de lado a lado con broca de 5,5 mm en 20, 226, 341 y 480 mm (taladro de columna o guía, para que queden alineados).",
             "3. Corta las varillas con ±1 mm de error, lima las puntas y marca el centro de cada una.",
             "4. Pasa reflector y directores centrados (mitad de largo a cada lado) y fíjalos con un punto de pegamento epoxi.",
             "5. En 125 mm atornilla el taco de plástico y fija en él las dos mitades del dipolo con 10 mm de hueco.",
             "6. Suelda el coaxial: malla a una mitad, conductor central a la otra. Dirígelo por detrás, hacia la cola.",
             "7. Choque en el cable, junto al dipolo: 5 o 6 vueltas del coaxial en un aro de unos 10 cm, o ferritas.",
             "8. Comprueba con escuadra que todos los elementos son perpendiculares al perfil y paralelos entre sí."]
    for i, t in enumerate(pasos):
        ax.text(12, y - 6.3 - i * 4.7, t, fontsize=7.4)
    y = 46
    ax.text(12, y, "Tolerancias y límites", fontsize=10, fontweight="bold")
    lim = ["• Probado de 435 a 440 MHz: ganancia 10,4 a 10,7 dBi.",
           "• Con todos los elementos 4 mm más cortos o más largos, o errores al azar de ±1,5 mm, la ganancia no baja de 10,2 dBi",
           "   y el delante-detrás se mantiene sobre 14 dB.",
           "• Impedancia ≈ 19 Ω: conectada a 50 Ω (ROE ≈ 2,6) se pierde ≈ 1 dB. Para recibir sirve; no usar para transmitir.",
           "• No incluye el efecto del perfil, soportes, cable ni de quien la sujeta. Es un cálculo, no una medición.",
           "• Polarización lineal: puede haber desvanecimientos. Esta antena no los corrige."]
    for i, t in enumerate(lim):
        ax.text(12, y - 6.0 - i * 4.2, t, fontsize=7.4)
    guardar(pdf, fig)


with PdfPages(SAL, metadata={"Title": "Plano yagi UHF 5 elementos", "Author": "", "Creator": "", "Producer": "", "CreationDate": None}) as pdf:
    hoja1(pdf); hoja2(pdf)
print("listo:", SAL)
