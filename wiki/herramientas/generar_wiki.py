# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Genera el wiki de RadioPases a partir de wiki/fuente/*.md.

    python wiki/herramientas/generar_wiki.py

Salidas:  wiki/html/  (sitio navegable sin internet; abrir index.html)   y   wiki/md/  (Markdown con diagramas Mermaid).
Sustituciones en las paginas fuente:
    {{c:modulo.NOMBRE}}   valor de una constante leida del codigo (asi no se copia a mano)
    {{REFERENCIA}}        referencia de todas las funciones, leida del codigo + herramientas/descripciones.py
    {{CONSTANTES}}        todas las constantes de modulo, con su linea
    {{VERSION}}           fecha de generacion
"""
import ast, datetime as dt, html, re, shutil, sys
from pathlib import Path
import markdown

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import diagramas as D
from descripciones import DESCRIPCIONES, MODULOS

WIKI = Path(__file__).resolve().parent.parent; APP = WIKI.parent; FUENTE = WIKI / "fuente"


def modulos():
    rutas = [APP / "run.py"] + sorted((APP / "radiopases").glob("*.py"))
    out = {}
    for r in rutas:
        nombre = r.stem
        texto = r.read_text(encoding="utf-8-sig")
        out[nombre] = {"ruta": r, "rel": r.relative_to(APP).as_posix(), "texto": texto, "arbol": ast.parse(texto), "lineas": len(texto.splitlines())}
    return out


def constantes(m):
    """[(nombre, linea, codigo)] de las asignaciones en MAYUSCULAS a nivel de modulo"""
    out = []
    for n in m["arbol"].body:
        if isinstance(n, ast.Assign):
            nombres = []
            for t in n.targets:
                nombres += [e.id for e in (t.elts if isinstance(t, ast.Tuple) else [t]) if isinstance(e, ast.Name)]
            for i, nom in enumerate(nombres):
                if not re.fullmatch(r"_?[A-Z][A-Z0-9_]*", nom):
                    continue
                valor = n.value
                if len(nombres) > 1 and isinstance(valor, ast.Tuple) and len(valor.elts) == len(nombres):
                    valor = valor.elts[i]
                out.append((nom, n.lineno, ast.get_source_segment(m["texto"], valor)))
    return out


def valor_constante(M, ref):
    mod, nom = ref.split(".", 1)
    for n, _, codigo in constantes(M[mod]):
        if n == nom:
            return " ".join(codigo.split())
    raise KeyError(f"constante no encontrada: {ref}")


def funciones(m):
    """[(nombre_calificado, nodo)] funciones y metodos de primer nivel"""
    out = []
    for n in m["arbol"].body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out.append((n.name, n))
        elif isinstance(n, ast.ClassDef):
            out.append((n.name, n))
            out += [(f"{n.name}.{f.name}", f) for f in n.body if isinstance(f, ast.FunctionDef)]
    return out


def firma(nombre, nodo):
    if isinstance(nodo, ast.ClassDef):
        return f"class {nombre}"
    return f"{nombre}({ast.unparse(nodo.args)})"


def referencia(M):
    L = []
    for nom, m in M.items():
        if nom == "__init__":
            continue
        L.append(f"## `{m['rel']}`\n\n{MODULOS[nom]} *({m['lineas']} líneas)*\n")
        L.append("| Función (línea) | Qué hace |\n|---|---|")
        for f, nodo in funciones(m):
            desc = DESCRIPCIONES.get(f"{nom}.{f}", "**SIN DESCRIPCIÓN**")
            sig = firma(f, nodo).replace("|", "\\|")
            L.append(f"| `{sig}` ({nodo.lineno}) | {desc} |")
        L.append("")
    return "\n".join(L)


def tabla_constantes(M):
    L = []
    for nom, m in M.items():
        cs = constantes(m)
        if not cs:
            continue
        L.append(f"## `{m['rel']}`\n\n| Constante | Línea | Valor en el código |\n|---|---|---|")
        for n, ln, codigo in cs:
            v = " ".join(codigo.split())
            if n == "PERFIL_BASE":        # lleva datos de la estacion: no se copian al wiki
                v = "(perfil de ejemplo de la estación; sus valores se omiten en el wiki)"
            v = v if len(v) <= 110 else v[:107] + "…"
            L.append(f"| `{n}` | {ln} | <code>{html.escape(v).replace('|', '&#124;')}</code> |")
        L.append("")
    return "\n".join(L)


def sustituir(texto, M):
    texto = re.sub(r"\{\{c:([\w.]+)\}\}", lambda m: valor_constante(M, m[1]), texto)
    texto = texto.replace("{{VERSION}}", f"{dt.date.today().isoformat()}")
    texto = texto.replace("{{REFERENCIA}}", referencia(M)).replace("{{CONSTANTES}}", tabla_constantes(M))
    return texto


BLOQUE = re.compile(r"^```(flujo|secuencia|campos)[ \t]*(.*?)\n(.*?)^```[ \t]*$", re.M | re.S)


def paginas():
    out = []
    for f in sorted(FUENTE.glob("*.md")):
        t = f.read_text(encoding="utf-8")
        titulo = re.search(r"^# (.+)$", t, re.M)[1]
        grupo = re.search(r"<!--\s*grupo:\s*(.+?)\s*-->", t)
        out.append({"id": f.stem, "titulo": titulo, "grupo": grupo[1] if grupo else "General", "texto": t})
    return out


CSS = """
:root{--bg:#fbfaf7;--fg:#1c1d22;--mu:#5d6170;--ln:#dcd8cc;--pan:#fff;--ac:#9a6b00;--cod:#f1eee4;
--ini:#e4eefb;--iniS:#3b6fb6;--pas:#ffffff;--pasS:#6d7283;--dec:#fff3d1;--decS:#b98900;--dat:#ecf6ec;--datS:#4d8a52;--ext:#f1eafb;--extS:#7a55b0;--fin:#e0f3ec;--finS:#23856a;--alt:#fde8e4;--altS:#b8493a}
@media(prefers-color-scheme:dark){:root{--bg:#14151a;--fg:#e7e6e1;--mu:#a2a6b4;--ln:#33353f;--pan:#1b1d24;--ac:#e0b44a;--cod:#23252e;
--ini:#1d2d45;--iniS:#6fa0e0;--pas:#22242d;--pasS:#8b90a3;--dec:#3a3118;--decS:#d9a915;--dat:#1d3222;--datS:#72b878;--ext:#2c2340;--extS:#ab8ae0;--fin:#17352d;--finS:#4fc0a0;--alt:#3d221e;--altS:#e0786a}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.6 'Segoe UI',system-ui,Arial,sans-serif;display:flex;min-height:100vh}
nav{width:262px;flex:none;border-right:1px solid var(--ln);padding:16px 14px;position:sticky;top:0;height:100vh;overflow:auto;background:var(--pan)}
nav .marca{font-weight:700;letter-spacing:.06em;color:var(--ac);margin-bottom:6px}nav h4{margin:14px 0 4px;font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:var(--mu)}
nav a{display:block;padding:3px 8px;border-radius:5px;color:var(--fg);text-decoration:none;font-size:13.5px}nav a:hover{background:var(--cod)}nav a.act{background:var(--cod);font-weight:600}
nav input{width:100%;padding:6px 8px;border:1px solid var(--ln);border-radius:6px;background:var(--bg);color:var(--fg)}
main{flex:1;min-width:0;padding:26px 40px 70px;max-width:1120px}
h1{font-size:27px;line-height:1.25;margin:.1em 0 .6em}h2{font-size:20px;border-bottom:2px solid var(--ac);padding-bottom:3px;margin-top:1.8em}h3{font-size:16.5px;margin-top:1.4em}
a{color:var(--ac)}main img{max-width:100%;height:auto;border:1px solid var(--ln);border-radius:8px}table{border-collapse:collapse;margin:10px 0;display:block;overflow-x:auto;max-width:100%}td,th{border:1px solid var(--ln);padding:5px 10px;text-align:left;vertical-align:top;font-size:13.8px}th{background:var(--cod)}
code{background:var(--cod);padding:1px 5px;border-radius:4px;font:12.8px Consolas,'Cascadia Mono',monospace}pre{background:var(--cod);padding:12px 14px;border-radius:7px;overflow-x:auto}pre code{padding:0}
blockquote{margin:12px 0;padding:8px 14px;border-left:4px solid var(--decS);background:var(--dec);border-radius:0 6px 6px 0}blockquote p{margin:4px 0}
figure{margin:16px 0;border:1px solid var(--ln);border-radius:9px;background:var(--pan);padding:10px 10px 6px}figure .lienzo{overflow-x:auto;text-align:center}figcaption{font-size:12.5px;color:var(--mu);padding-top:6px;text-align:center}
svg.dg{max-width:100%;height:auto;min-width:min(640px,100%)}
.nd{stroke-width:1.4}.nd2{fill:none;stroke:var(--extS);stroke-width:.8}
.ini{fill:var(--ini);stroke:var(--iniS)}.pas{fill:var(--pas);stroke:var(--pasS)}.dec{fill:var(--dec);stroke:var(--decS)}.dat{fill:var(--dat);stroke:var(--datS)}.ext{fill:var(--ext);stroke:var(--extS)}.fin{fill:var(--fin);stroke:var(--finS)}.alt{fill:var(--alt);stroke:var(--altS)}
.tx{fill:var(--fg);font:12.3px 'Segoe UI',Arial,sans-serif}.et{fill:var(--mu);font:600 11.5px 'Segoe UI',Arial,sans-serif;paint-order:stroke;stroke:var(--pan);stroke-width:4px;stroke-linejoin:round}
.ar{fill:none;stroke:var(--pasS);stroke-width:1.5}.punteada{stroke-dasharray:6 4}.vida{stroke:var(--ln);stroke-width:1.2;stroke-dasharray:3 4}.punta{fill:var(--pasS)}
.trama{display:flex;flex-wrap:wrap;gap:3px;margin:12px 0 4px}.campo{flex:1 1 105px;border:1.4px solid;border-radius:5px;padding:5px 7px;text-align:center}.campo b{display:block;font-size:12.5px}.campo span{font-size:11.5px;color:var(--mu)}
.c0{background:var(--ini);border-color:var(--iniS)}.c1{background:var(--dec);border-color:var(--decS)}.c2{background:var(--dat);border-color:var(--datS)}.c3{background:var(--ext);border-color:var(--extS)}.c4{background:var(--fin);border-color:var(--finS)}
.pie{display:flex;justify-content:space-between;margin-top:40px;border-top:1px solid var(--ln);padding-top:12px;font-size:13.5px}
.leyenda span{display:inline-block;padding:1px 10px;border:1.4px solid;border-radius:5px;margin:2px 6px 2px 0;font-size:12.5px}
.leyenda .ini{background:var(--ini);border-color:var(--iniS)}.leyenda .pas{background:var(--pas);border-color:var(--pasS)}.leyenda .dec{background:var(--dec);border-color:var(--decS)}.leyenda .dat{background:var(--dat);border-color:var(--datS)}.leyenda .ext{background:var(--ext);border-color:var(--extS)}.leyenda .fin{background:var(--fin);border-color:var(--finS)}.leyenda .alt{background:var(--alt);border-color:var(--altS)}
@media(max-width:820px){body{display:block}nav{position:static;width:auto;height:auto;max-height:40vh}main{padding:16px}}
@media print{nav,.pie{display:none}body{display:block}main{max-width:none;padding:0}figure{break-inside:avoid}svg.dg{min-width:0}}
"""

JS = """
const q=document.getElementById('buscar'),r=document.getElementById('hallazgos');
q.addEventListener('input',()=>{const t=q.value.trim().toLowerCase();r.textContent='';if(t.length<3)return;
for(const p of INDICE){const i=p.x.toLowerCase().indexOf(t);if(i<0)continue;const a=document.createElement('a');a.href=p.u;a.textContent=p.t+' — …'+p.x.slice(Math.max(0,i-30),i+50)+'…';r.appendChild(a)}
if(!r.children.length)r.textContent='Sin resultados'});
"""


def nav(P, actual):
    L = ['<nav><div class="marca">WIKI · RADIOPASES</div><input id="buscar" placeholder="Buscar (3 letras o más)" aria-label="Buscar"><div id="hallazgos"></div>']
    grupo = None
    for p in P:
        if p["grupo"] != grupo:
            grupo = p["grupo"]; L.append(f"<h4>{html.escape(grupo)}</h4>")
        L.append(f'<a href="{p["id"]}.html"{" class=act" if p["id"] == actual else ""}>{html.escape(p["titulo"])}</a>')
    return "".join(L) + "</nav>"


def a_html(texto):
    figuras = []

    def reemplazo(m):
        tipo, titulo, cuerpo = m[1], m[2].strip(), m[3]
        try:
            contenido = {"flujo": D.svg_flujo, "secuencia": D.svg_secuencia, "campos": D.html_campos}[tipo](cuerpo, titulo)
        except ValueError as e:
            raise ValueError(f"[{titulo}] {e}")
        dentro = contenido if tipo == "campos" else f'<div class="lienzo">{contenido}</div>'
        figuras.append(f"<figure>{dentro}<figcaption>{html.escape(titulo)}</figcaption></figure>")
        return f"\n@@FIG{len(figuras) - 1}@@\n"
    t = BLOQUE.sub(reemplazo, texto)
    h = markdown.markdown(t, extensions=["tables", "fenced_code", "toc", "sane_lists"])
    for i, f in enumerate(figuras):
        h = h.replace(f"<p>@@FIG{i}@@</p>", f)
    return re.sub(r'href="([\w-]+)\.md(#[\w-]*)?"', lambda m: f'href="{m[1]}.html{m[2] or ""}"', h)


def a_md(texto):
    def reemplazo(m):
        tipo, titulo, cuerpo = m[1], m[2].strip(), m[3]
        if tipo == "campos":
            return f"**{titulo}**\n\n{D.md_campos(cuerpo)}"
        mm = D.mermaid_flujo(cuerpo) if tipo == "flujo" else D.mermaid_secuencia(cuerpo)
        return f"**{titulo}**\n\n```mermaid\n{mm}\n```"
    return BLOQUE.sub(reemplazo, re.sub(r"<!--\s*grupo:.*?-->\n?", "", texto))


def main():
    M = modulos(); P = paginas()
    for d in ("html", "md"):
        shutil.rmtree(WIKI / d, ignore_errors=True); (WIKI / d).mkdir()
    if (FUENTE / "anexos").is_dir():                      # imagenes, PDF y tablas de antenas y satelites
        for d in ("html", "md"):
            shutil.copytree(FUENTE / "anexos", WIKI / d / "anexos")
    indice = []
    for p in P:
        p["final"] = sustituir(p["texto"], M)
        plano = BLOQUE.sub(lambda m: m[2] + " " + re.sub(r"\[[\d., ]+\]|->|[{}]", " ", m[3]), p["final"])
        indice.append({"t": p["titulo"], "u": p["id"] + ".html", "x": " ".join(re.sub(r"<!--.*?-->|[#*`|>]", " ", plano, flags=re.S).split())})
    import json
    (WIKI / "html" / "indice.js").write_text("const INDICE=" + json.dumps(indice, ensure_ascii=False) + ";" + JS, encoding="utf-8")
    (WIKI / "html" / "estilo.css").write_text(CSS, encoding="utf-8")
    for i, p in enumerate(P):
        ant = f'<a href="{P[i - 1]["id"]}.html">← {html.escape(P[i - 1]["titulo"])}</a>' if i else "<span></span>"
        sig = f'<a href="{P[i + 1]["id"]}.html">{html.escape(P[i + 1]["titulo"])} →</a>' if i + 1 < len(P) else "<span></span>"
        doc = (f'<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
               f'<title>{html.escape(p["titulo"])} · Wiki RadioPases</title><link rel="stylesheet" href="estilo.css"></head><body>{nav(P, p["id"])}'
               f'<main>{a_html(p["final"])}<div class="pie">{ant}{sig}</div></main><script src="indice.js"></script></body></html>')
        (WIKI / "html" / f"{p['id']}.html").write_text(doc, encoding="utf-8")
        (WIKI / "md" / f"{p['id']}.md").write_text(a_md(p["final"]), encoding="utf-8")
    shutil.copy2(WIKI / "html" / f"{P[0]['id']}.html", WIKI / "html" / "index.html")
    print(f"Wiki generado: {len(P)} páginas en {WIKI / 'html'} y {WIKI / 'md'}")


if __name__ == "__main__":
    main()
