# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Diagramas del wiki. Una sola descripcion produce SVG (para el HTML, sin internet) y Mermaid (para la copia .md).

Bloques admitidos en las paginas fuente:
  ```flujo Titulo        nodos:  id [columna,fila] forma: texto | otra linea
                         aristas: a -> b : etiqueta {hv|vh|izq|der}
                         formas: inicio, paso, decision, dato, externo, fin, alto
  ```secuencia Titulo    actores: A; B; C      /   A -> B: mensaje   /   A --> B: respuesta   /   nota A: texto
  ```campos Titulo       nombre | tamano | descripcion          (estructura de una trama o registro)
"""
import html, re, textwrap

CW, GX, GY, LH = 214, 56, 34, 15
COLORES = {"inicio": "ini", "paso": "pas", "decision": "dec", "dato": "dat", "externo": "ext", "fin": "fin", "alto": "alt"}
E = lambda s: html.escape(s, quote=True)


def _lineas(texto, ancho):
    out = []
    for parte in texto.split("|"):
        out += textwrap.wrap(parte.strip(), ancho, break_long_words=False) or [""]
    return out


# ------------------------------------------------------------------ flujo
def leer_flujo(cuerpo):
    nodos, aristas = {}, []
    for n, linea in enumerate(cuerpo.splitlines(), 1):
        s = linea.strip()
        if not s or s.startswith("#"):
            continue
        m = re.fullmatch(r"(\w+)\s+\[\s*([\d.]+)\s*,\s*(\d+)\s*\]\s+(\w+):\s*(.+)", s)
        if m:
            if m[4] not in COLORES:
                raise ValueError(f"forma desconocida: {s}")
            if m[1] in nodos:
                raise ValueError(f"nodo repetido: {m[1]}")
            nodos[m[1]] = {"col": float(m[2]), "fila": int(m[3]), "forma": m[4], "texto": m[5]}
            continue
        m = re.fullmatch(r"(\w+)\s*->\s*(\w+)(?:\s*:\s*([^{]*?))?\s*(?:\{(hv|vh|izq|der)\})?", s)
        if m:
            aristas.append((m[1], m[2], (m[3] or "").strip(), m[4]))
            continue
        raise ValueError(f"linea de diagrama no entendida ({n}): {s}")
    for a, b, *_ in aristas:
        if a not in nodos or b not in nodos:
            raise ValueError(f"arista con nodo inexistente: {a} -> {b}")
    usados = {x for a, b, *_ in aristas for x in (a, b)}
    sueltos = set(nodos) - usados
    if aristas and sueltos:
        raise ValueError(f"nodos sin conectar: {sorted(sueltos)}")
    celdas = [(v["col"], v["fila"]) for v in nodos.values()]
    if len(celdas) != len(set(celdas)):
        raise ValueError("dos nodos en la misma celda")
    return nodos, aristas


def svg_flujo(cuerpo, titulo=""):
    nodos, aristas = leer_flujo(cuerpo)
    for v in nodos.values():
        v["lineas"] = _lineas(v["texto"], 26 if v["forma"] == "decision" else 31)
        v["alto"] = max(36, len(v["lineas"]) * LH + (22 if v["forma"] == "decision" else 16))
    filas = max(v["fila"] for v in nodos.values()) + 1
    alturas = [max([v["alto"] for v in nodos.values() if v["fila"] == f] or [20]) for f in range(filas)]
    tops = []; y = 14
    for h in alturas:
        tops.append(y); y += h + GY
    minc = min(v["col"] for v in nodos.values())
    reserva = lambda lado: max([max(46, int(6.4 * len(a[2])) + 10) for a in aristas if a[3] == lado] or [14])    # sitio para la etiqueta lateral
    margen = reserva("izq")
    for v in nodos.values():
        v["cx"] = margen + (v["col"] - minc) * (CW + GX) + CW / 2
        v["cy"] = tops[v["fila"]] + alturas[v["fila"]] / 2
    ancho = int(max(v["cx"] for v in nodos.values()) + CW / 2 + reserva("der"))
    alto = int(y - GY + 14)
    S = [f'<svg class="dg" viewBox="0 0 {ancho} {alto}" width="{ancho}" role="img" aria-label="{E(titulo)}" xmlns="http://www.w3.org/2000/svg">',
         '<defs><marker id="fl" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" class="punta"/></marker></defs>']
    etiquetas = []
    for a, b, et, modo in aristas:
        p, q = nodos[a], nodos[b]
        abajo = q["cy"] > p["cy"]; der = q["cx"] > p["cx"]
        mp, mq = p["alto"] / 2, q["alto"] / 2
        if modo in ("izq", "der"):
            sg = -1 if modo == "izq" else 1
            x = (min if sg < 0 else max)(p["cx"], q["cx"]) + sg * (CW / 2 + 22)
            pts = [(p["cx"] + sg * CW / 2, p["cy"]), (x, p["cy"]), (x, q["cy"]), (q["cx"] + sg * CW / 2, q["cy"])]
            pos = (pts[0][0] + sg * 4, pts[0][1] - 6, "end" if sg < 0 else "start")
        elif abs(p["cx"] - q["cx"]) < 1:
            pts = [(p["cx"], p["cy"] + (mp if abajo else -mp)), (q["cx"], q["cy"] - (mq if abajo else -mq))]
            pos = (p["cx"] + 6, pts[0][1] + (14 if abajo else -8), "start")
        elif p["fila"] == q["fila"]:
            pts = [(p["cx"] + (CW / 2 if der else -CW / 2), p["cy"]), (q["cx"] - (CW / 2 if der else -CW / 2), q["cy"])]
            pos = ((pts[0][0] + pts[1][0]) / 2, p["cy"] - 6, "middle")
        else:
            modo = modo or ("hv" if p["forma"] == "decision" else "vh")
            if modo == "hv":
                x0 = p["cx"] + (CW / 2 if der else -CW / 2)
                pts = [(x0, p["cy"]), (q["cx"], p["cy"]), (q["cx"], q["cy"] - (mq if abajo else -mq))]
                pos = (x0 + (5 if der else -5), p["cy"] - 6, "start" if der else "end")
            else:
                y0 = p["cy"] + (mp if abajo else -mp)
                pts = [(p["cx"], y0), (p["cx"], q["cy"]), (q["cx"] + (-CW / 2 if der else CW / 2), q["cy"])]
                pos = (p["cx"] + 6, y0 + 14, "start")
        S.append('<polyline class="ar" marker-end="url(#fl)" points="' + " ".join(f"{x:.0f},{y:.0f}" for x, y in pts) + '"/>')
        if et:
            etiquetas.append(f'<text class="et" x="{pos[0]:.0f}" y="{pos[1]:.0f}" text-anchor="{pos[2]}">{E(et)}</text>')
    for v in nodos.values():
        x, y, w, h = v["cx"] - CW / 2, v["cy"] - v["alto"] / 2, CW, v["alto"]; c = COLORES[v["forma"]]; f = v["forma"]
        if f in ("inicio", "fin", "alto"):
            S.append(f'<rect class="nd {c}" x="{x:.0f}" y="{y:.0f}" width="{w}" height="{h}" rx="{h / 2:.0f}"/>')
        elif f == "decision":
            S.append(f'<polygon class="nd {c}" points="{x:.0f},{v["cy"]:.0f} {x + 16:.0f},{y:.0f} {x + w - 16:.0f},{y:.0f} {x + w:.0f},{v["cy"]:.0f} {x + w - 16:.0f},{y + h:.0f} {x + 16:.0f},{y + h:.0f}"/>')
        elif f == "dato":
            S.append(f'<polygon class="nd {c}" points="{x + 14:.0f},{y:.0f} {x + w:.0f},{y:.0f} {x + w - 14:.0f},{y + h:.0f} {x:.0f},{y + h:.0f}"/>')
        else:
            S.append(f'<rect class="nd {c}" x="{x:.0f}" y="{y:.0f}" width="{w}" height="{h}" rx="5"/>')
            if f == "externo":
                S.append(f'<rect class="nd2" x="{x + 4:.0f}" y="{y + 4:.0f}" width="{w - 8}" height="{h - 8}" rx="3"/>')
        y0 = v["cy"] - (len(v["lineas"]) - 1) * LH / 2 + 4
        for i, t in enumerate(v["lineas"]):
            S.append(f'<text class="tx" x="{v["cx"]:.0f}" y="{y0 + i * LH:.0f}" text-anchor="middle">{E(t)}</text>')
    S += etiquetas
    S.append("</svg>")
    return "".join(S)


def mermaid_flujo(cuerpo):
    nodos, aristas = leer_flujo(cuerpo)
    f = {"inicio": ('(["', '"])'), "fin": ('(["', '"])'), "alto": ('(["', '"])'), "paso": ('["', '"]'), "decision": ('{"', '"}'),
         "dato": ('[/"', '"/]'), "externo": ('[["', '"]]')}
    limpia = lambda s: s.replace('"', "'").replace("|", "<br/>")
    L = ["flowchart TD"]
    for k, v in nodos.items():
        a, b = f[v["forma"]]
        L.append(f"  n_{k}{a}{limpia(v['texto'])}{b}")
    for a, b, et, _ in aristas:
        L.append(f"  n_{a} -->" + (f'|"{limpia(et)}"|' if et else "") + f" n_{b}")
    return "\n".join(L)


# ------------------------------------------------------------------ secuencia
def leer_secuencia(cuerpo):
    actores, pasos = [], []
    for s in (l.strip() for l in cuerpo.splitlines()):
        if not s:
            continue
        if s.startswith("actores:"):
            actores = [a.strip() for a in s[8:].split(";")]
        elif m := re.fullmatch(r"nota (.+?):\s*(.+)", s):
            pasos.append(("nota", m[1], None, m[2]))
        elif m := re.fullmatch(r"(.+?)\s*(-->|->)\s*(.+?):\s*(.+)", s):
            pasos.append((m[2], m[1].strip(), m[3].strip(), m[4]))
        else:
            raise ValueError(f"linea de secuencia no entendida: {s}")
    for t, a, b, _ in pasos:
        for x in (a, b):
            if x and x not in actores:
                raise ValueError(f"actor no declarado: {x}")
    return actores, pasos


def svg_secuencia(cuerpo, titulo=""):
    actores, pasos = leer_secuencia(cuerpo)
    sep = 215; ancho = sep * len(actores) + 20
    X = {a: 10 + sep * i + sep / 2 for i, a in enumerate(actores)}
    for t, a, b, msg in pasos:      # la etiqueta de un mensaje a si mismo va a la derecha: hay que reservarle sitio
        if t != "nota" and a == b:
            ancho = max(ancho, int(X[a] + 40 + 6.4 * max(map(len, _lineas(msg, 28)))))
    cuerpo_svg = []; y = 62
    for t, a, b, msg in pasos:
        if t == "nota":
            L = _lineas(msg, 34); h = len(L) * LH + 12; w = 232
            x = min(max(X[a] - w / 2, 4), ancho - w - 4)
            cuerpo_svg.append(f'<rect class="nd dat" x="{x:.0f}" y="{y - 8:.0f}" width="{w}" height="{h}" rx="3"/>')
            cuerpo_svg += [f'<text class="tx" x="{x + w / 2:.0f}" y="{y + 8 + i * LH:.0f}" text-anchor="middle">{E(l)}</text>' for i, l in enumerate(L)]
            y += h + 14
            continue
        if a == b:
            L = _lineas(msg, 28)
            cuerpo_svg.append(f'<polyline class="ar" marker-end="url(#fl2)" points="{X[a]:.0f},{y:.0f} {X[a] + 30:.0f},{y:.0f} {X[a] + 30:.0f},{y + 18:.0f} {X[a] + 2:.0f},{y + 18:.0f}"/>')
            cuerpo_svg += [f'<text class="et" x="{X[a] + 36:.0f}" y="{y + 6 + i * LH:.0f}">{E(l)}</text>' for i, l in enumerate(L)]
            y += max(36, len(L) * LH + 14)
            continue
        L = _lineas(msg, max(28, int(abs(X[b] - X[a]) / 7.2)))
        y += (len(L) - 1) * LH
        for i, l in enumerate(L):
            cuerpo_svg.append(f'<text class="et" x="{(X[a] + X[b]) / 2:.0f}" y="{y - 6 - (len(L) - 1 - i) * LH:.0f}" text-anchor="middle">{E(l)}</text>')
        cuerpo_svg.append(f'<line class="ar{" punteada" if t == "-->" else ""}" marker-end="url(#fl2)" x1="{X[a]:.0f}" y1="{y:.0f}" x2="{X[b]:.0f}" y2="{y:.0f}"/>')
        y += 34
    alto = y + 8
    S = [f'<svg class="dg" viewBox="0 0 {ancho} {alto}" width="{ancho}" role="img" aria-label="{E(titulo)}" xmlns="http://www.w3.org/2000/svg">',
         '<defs><marker id="fl2" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z" class="punta"/></marker></defs>']
    for a in actores:
        S.append(f'<line class="vida" x1="{X[a]:.0f}" y1="40" x2="{X[a]:.0f}" y2="{alto - 6}"/>')
        S.append(f'<rect class="nd ini" x="{X[a] - 90:.0f}" y="8" width="180" height="32" rx="5"/><text class="tx" x="{X[a]:.0f}" y="29" text-anchor="middle">{E(a)}</text>')
    return "".join(S + cuerpo_svg + ["</svg>"])


def mermaid_secuencia(cuerpo):
    actores, pasos = leer_secuencia(cuerpo)
    ident = {a: f"A{i}" for i, a in enumerate(actores)}
    L = ["sequenceDiagram"] + [f"  participant {ident[a]} as {a}" for a in actores]
    for t, a, b, msg in pasos:
        msg = msg.replace(";", ",").replace("|", " ")
        L.append(f"  Note over {ident[a]}: {msg}" if t == "nota" else f"  {ident[a]}{'-->>' if t == '-->' else '->>'}{ident[b]}: {msg}")
    return "\n".join(L)


# ------------------------------------------------------------------ campos de una trama
def leer_campos(cuerpo):
    filas = [[c.strip() for c in l.split("|", 2)] for l in cuerpo.splitlines() if l.strip()]
    if any(len(f) != 3 for f in filas):
        raise ValueError("cada campo necesita: nombre | tamano | descripcion")
    return filas


def html_campos(cuerpo, titulo=""):
    filas = leer_campos(cuerpo)
    caja = "".join(f'<div class="campo c{i % 5}"><b>{E(n)}</b><span>{E(t)}</span></div>' for i, (n, t, _) in enumerate(filas))
    tabla = "".join(f"<tr><td><b>{E(n)}</b></td><td>{E(t)}</td><td>{E(d)}</td></tr>" for n, t, d in filas)
    return f'<div class="trama">{caja}</div><table><thead><tr><th>Campo</th><th>Tamaño</th><th>Contenido</th></tr></thead><tbody>{tabla}</tbody></table>'


def md_campos(cuerpo):
    filas = leer_campos(cuerpo)
    return "\n".join(["| Campo | Tamaño | Contenido |", "|---|---|---|"] + [f"| **{n}** | {t} | {d} |" for n, t, d in filas])
