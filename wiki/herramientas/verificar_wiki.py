# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Comprueba el wiki contra el codigo.   python -B wiki/herramientas/verificar_wiki.py

1) Los nombres citados entre comillas invertidas existen en el codigo.
2) Fragmentos del codigo que respaldan los umbrales y reglas escritos a mano en las paginas siguen ahi.
3) Las rutas de la API documentadas son las del servidor (ni faltan ni sobran).
4) Todas las funciones tienen descripcion y no sobra ninguna.
5) Los enlaces entre paginas funcionan.
6) El wiki no contiene un locator de mas de 4 caracteres, correos o altitud personales.
No demuestra que cada explicacion sea correcta: si cambias un algoritmo, revisa su pagina."""
import json, re, sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import generar_wiki as G
from descripciones import DESCRIPCIONES

M = G.modulos(); APP = G.APP; WIKI = G.WIKI
CODIGO = {n: m["texto"] for n, m in M.items()}
WEB = {f.name: f.read_text(encoding="utf-8-sig") for f in (APP / "web").iterdir() if f.suffix in (".js", ".html", ".css")}
TODO = "\n".join(list(CODIGO.values()) + list(WEB.values()) + [(APP / "INICIAR.bat").read_text(encoding="utf-8", errors="replace")])
PAGINAS = {p["id"]: p["texto"] for p in G.paginas()}
fallos = []; cuentas = {}


def falla(grupo, texto):
    fallos.append(f"[{grupo}] {texto}")


def norm(s):
    return re.sub(r"\s+", " ", s)


# ---------------------------------------------------------------- 1) nombres citados
def existe_en(modulo, nombre):
    if any(f == nombre or f.endswith("." + nombre) for f, _ in G.funciones(M[modulo])):
        return True
    return any(c == nombre for c, _, _ in G.constantes(M[modulo])) or re.search(rf"\b{re.escape(nombre)}\b", CODIGO[modulo]) is not None


n = 0
for pid, t in PAGINAS.items():
    sin_bloques = re.sub(r"^```.*?^```[ \t]*$", " ", t, flags=re.M | re.S)
    for cita in re.findall(r"`([^`\n]+)`", sin_bloques):
        cita = cita.strip()
        m = re.fullmatch(r"([a-z_]+)\.([A-Za-z_]\w*)(\(.*\))?", cita)
        if m and m[1] in M and m[2] not in ("py", "json", "md", "txt", "csv"):
            n += 1
            if not existe_en(m[1], m[2]):
                falla("nombres", f"{pid}: no existe {cita}")
        elif re.fullmatch(r"_?[a-z]+(_[a-z0-9]+)+|_[a-z]+", cita):
            n += 1
            if not re.search(rf"(?<![A-Za-z0-9]){re.escape(cita)}(?![A-Za-z0-9])", TODO):
                falla("nombres", f"{pid}: «{cita}» no aparece en el código")
    for ref in re.findall(r"\{\{c:([\w.]+)\}\}", t):
        try:
            G.valor_constante(M, ref); n += 1
        except KeyError as e:
            falla("nombres", f"{pid}: {e}")
cuentas["nombres citados"] = n

# ---------------------------------------------------------------- 2) respaldo de reglas escritas a mano
RESPALDO = {
    "analyze": ["r[\"lineas_ok\"] < 12", "if cw_freq or not (res[\"sstv\"] or sin_voz)", "sin_voz = es_datos or tm2_iq", "not (\"funcube\" in res or \"tmicrosat\" in res or \"nightjar\" in res or \"cubebel\" in res)", "dist > 3", "hp=250, lp=4500", "vec[:6]", "hp=900, lp=2600"],
    "audio": ["0.25 <= d <= 0.6", "inicio_de_pase(datos_pase(ruta))", "creation_time", "loudnorm=I=-14:TP=-1.5"],
    "sat": ["time.time() - p.stat().st_mtime > 3 * 86400", "100e3 < s.elevation < 60000e3", "len(linea) != 69", "paso_s=30", "ancho_hz=30e3", "-s.range_velocity / 299792458"],
    "entrada": ["(\"_audio_raw\", \"_audio_clean\", \"\")", "MAX_BYTES = 2 * 1024 ** 3"],
    "config": ["[A-Ra-r]{2}[0-9]{2}", "[:4].upper()"],
    "sstv": ["T_SYNC, T_PORCH, T_Y, T_SEP, T_PORCH2, T_C = 0.009, 0.003, 0.088, 0.0045, 0.0015, 0.044", "btype=\"band\"", "[1000, 2600]", "np.ones(24)", "fi < 1350", "ventana=12.0, paso=4.0, umbral=4.2",
             "P_NOM - 0.00045, P_NOM + 0.00045, 7", "P_NOM - 0.0004, P_NOM + 0.0004, 81", "celdas=600", "len(q) < 20", "qs > 0.4", "len(buenas) < 12", "cal > 0.6", "pct >= 0.85", "pct >= 0.5",
             "umbral=0.6, maximo=14", "1.402 * cr", "0.344 * cb - 0.714 * cr", "1.772 * cb"],
    "cw": ["fmin=300, fmax=3200, umbral=16.0", "puntaje[i] < 2.0", "0.01 <= duty <= 0.7", "ancho=18", "_refer(x, f0, 75)", "(j - i) >= 5", "min(max(punto, 0.06), 0.25)", "r < 1.8", "gap > 2.2", "gap > 5.5",
           "1.2 / punto", "comunes < 0.4", "len(x) < FS * 8"],
    "cwglide": ["NPERSEG, HOP = 2048, 480", "FMIN, FMAX = 350, 2800", "np.arange(-150, 151, 5)", "ventana=10.0, paso_s=5.0, z_min=2.5, mov_min=40.0", "ancho=90.0, paso=2, pen=0.2", "len(marcas) < 12",
                "ok > 0.8 and (hi - lo) > 12 and 0.15 < duty < 0.75", "max(cont) < 12 or len(set(ls)) < 5", "0.65 * max(len(ls), 1)", "f_fijo=700.0", "len(x) < FS * 10"],
    "melodia": ["IQ_VENTANA, IQ_PASO, IQ_UMBRAL = 12000, 960, 20.0", "min_nota=0.2, hueco=2.0, min_notas=4, min_alturas=3", "t - cur[-1][0] <= 0.07", "umbral_db=14.0, min_nota=0.10, hueco=2.0, min_notas=4, min_alturas=3", "min_nota <= dur <= 2.5", "< 0.05", "np.median(dur_n) >= 0.2 and ritmo >= 0.5", "<= 1300", "< 4.5",
                "len(pasos) >= 3 and abs(sum(pasos)) >= 0.8 * len(pasos)", "n >= 6 and", "0.6 * n", "n >= 8 and juntas >= 5 and juntas >= 0.15 * n", "_detectar(x, 10.0, min_nota, hueco, 6, min_alturas)"],
    "fm_ventanas": ["ancho_khz=5.0", "b - a >= 5", "min_s=8.0, caida_db=3.0", "ref < -85", "(f >= 4000) & (f <= 8000)", "(f >= 300) & (f <= 1500)"],
    "digital": ["baud > 9600", "> 200e3", "controles=2", "\"USP\" in t[\"tx\"] or _indicativo_ax25"],
    "kostka": ["P.shape[1])] > 14.0", "0.6 * len(s)", "< 35", "(35.0, 45.0, 60.0, 80.0)", "(0.25, 0.32, 0.4, 0.5)", "if b - a < 4", "len(idx) < 15", "0.035 <= unidad <= 0.13", "regular < 0.7 or len(set(ls)) < 4",
               "n >= 2 and (len(orden) == 1 or n >= 2 * orden[1][1][0])", "0x8408", "d[12:] ^= niveles[:-12]; d[17:] ^= niveles[:-17]", "bloque_s=20.0", "int(1.5 * fs)", "(7500.0, 10000.0)", "(4800.0, 6000.0)",
               "(0, -60, 60)", "range(10)", "fs * 0.012", "144 <= n <= 3400", "abs(u[\"t\"] - t) < 1.0", "len(dirs) < 10", "val / 2 - 134", "normal(0, 0.01, 8 * fs)"],
    "kostka_debil": ["MAX_CANDIDATAS = 14", "UMBRAL_RAFAGA = 75", "UMBRAL_CABECERA = 35", "MARGEN_FALSO = 1.15", "ventana=0.16, salto=0.02", "> 1.0 for r in out", "range(0, 20, 5)", "_bits(bytes_cabecera(), 24)",
                     "np.arange(-25, 25.01, 0.25)", "ancho=3500, maxlen=130", "len(buenas) >= 3", "len(campos) < 3", "np.ceil(0.6 * total)", "np.ceil(0.8 * total)", "0 if i <= 8 else 1 if i <= 10 else 2",
                     "tolerancia=2.0", "umbral=2.0", "size=121"],
    "kostka_pase": ["ancho < 7000", "not baliza and ancho >= 7000", "fs < 38400", "doppler_correction"],
    "funcube": ["range(-3000, 3001, 500)", "(f > 1194) & (f < 1210)", "< 6.0", "range(600)", "abs(b) < 3", "< 8", "for alfa in (0.5, 0.35, 0.8)", "(\"coh\", 33)", "range(8)", "syncword_threshold=umbral", "\"--syncword_threshold\", \"12\"",
                "timeout=900", "np.clip(s, -4, 4)", "t[0] >> 6 != 2", "len(s) >= 8", "c < 20", "range(centro - 6, centro + 7)", "len(mejor) < 2"],
    "tmicrosat": ["MAX_CANDIDATAS = 60", "MAX_CANDIDATAS_2 = 100", "NORADS_2 = (68433,)", "firwin(511, 3600, fs=FS)", "firwin(1023, 1400, fs=FS)", "UMBRAL = 70", "max_desf=4500", "> 0.3 for j in sel", "sel[:10]", "(desf, desf + 120, desf - 130)", "(None, 6000, 7500)", "e[\"puntaje\"] >= 35", "(0, -2, 2, -4, 4)",
                  "(0.0, -2.0, 2.0)", "((0.02, 0.0002), (0.05, 0.001), (0.01, 0.00003), (0.0, 0.0))", ">= 8", "len(votos) >= 3", "< 1.2", "u[\"coherente\"] < 5", "dif < 50", "- 18)", "KP.ancho_iq(FS, z) < 7000"],
    "optisat": ["F_SAT = 400_356_000", "NORADS = (68418,)", "MAX_CANDIDATAS = 45", "UMBRAL_CABECERA = 45", "for bt in (0.3, 0.5, 1.0)", "(3600, 4400, 5200, 6200, 7500)",
                "range(-6, 7)", "cal[:14]", "d[17:20] == MARCA", "resample_poly(z, 1, 2)", "rx or {}).get(\"nominal_hz\")"],
    "informe": ["alto >= 45", "alto >= 20", "timeout=120", "n > 1000", "t['hex'][32:56]"],
    "correo": ["len(lineas) <= 8 else lineas[:6]", "X-Unsent", "shutil.rmtree(carpeta)"],
    "contactos": ["MAX_PAGINA = 2 * 1024 * 1024", "MAX_PAGINAS = 7", "timeout=15", "(None, 80, 443)", "is_global", "\"auto\": False", "ProxyHandler({})", "d.is_multicast"],
    "publish": ["tot + d > 88", "[:1]:", "[:2]:", "[:3]", "int(0.5 * FS)", "perfil.get('altitud_m', '')"],
    "sat#": [],
    "server": ["range(puerto, puerto + 20)", "puerto=8765", "(\"127.0.0.1\", pt)", "secrets.token_urlsafe(32)", "MAX_TERMINADOS = 20",
               "MAX_SUBIDA = 4 * 1024 ** 3", "MAX_JSON = 2 * 1024 ** 2", "HttpOnly; SameSite=Strict", "notas_historial.md", "borrador.eml"],
    "app.js": ["},900)", "/IMAGEN LRPT|SSTV RECIBIDA|TRAMA|TELEMETRÍA DECODIFICADA|IMAGEN SSDV|CW DECODIFICADA|TELEMETRÍA CW/", "cwA.confianza>=0.5", "c.correos.find(x=>x.auto!==false)", "t.length>1500", "<textarea id=\"notas\""],
}
n = 0
for mod, frags in RESPALDO.items():
    if mod.endswith("#"):
        continue
    fuente = WEB[mod] if mod in WEB else CODIGO[mod]
    for frag in frags:
        n += 1
        if norm(frag) not in norm(fuente):
            falla("respaldo", f"{mod}: ya no aparece «{frag}»")
cuentas["fragmentos de respaldo"] = n

# ---------------------------------------------------------------- 3) rutas de la API
reales = {r.rstrip("/") for r in re.findall(r"\"(/(?:api|datos)/[a-z_/]*)\"", CODIGO["server"])} - {"/api"}          # «/api» solo es el prefijo que exige clave
doc = {r.rstrip("/") for r in re.findall(r"^\| `(/(?:api|datos)/[a-z_/]*?)(?:/?<[^>]+>)?` \|", PAGINAS["15_servidor_api_web"], re.M)}
for r in sorted(reales - doc):
    falla("api", f"ruta del servidor sin documentar: {r}")
for r in sorted(doc - reales):
    falla("api", f"ruta documentada que no existe: {r}")
cuentas["rutas de la API"] = len(reales)

# ---------------------------------------------------------------- 4) descripciones
funcs = {f"{nom}.{f}" for nom, m in M.items() if nom != "__init__" for f, _ in G.funciones(m)}
for f in sorted(funcs - set(DESCRIPCIONES)):
    falla("referencia", f"sin descripción: {f}")
for f in sorted(set(DESCRIPCIONES) - funcs):
    falla("referencia", f"descripción de algo que no existe: {f}")
cuentas["funciones descritas"] = len(funcs)

# ---------------------------------------------------------------- 5) enlaces
n = 0
for carpeta, patron in ((WIKI / "html", r"(?:href|src)=\"([^\"#:]+\.(?:html|css|js|md))(?:#[^\"]*)?\""), (WIKI / "md", r"\]\(([^)#:]+\.md)(?:#[^)]*)?\)")):
    for f in carpeta.glob("*.html" if carpeta.name == "html" else "*.md"):
        for destino in re.findall(patron, f.read_text(encoding="utf-8")):
            n += 1
            if not (carpeta / destino).is_file():
                falla("enlaces", f"{carpeta.name}/{f.name} -> {destino}")
cuentas["enlaces internos"] = n

# ---------------------------------------------------------------- 6) privacidad
privados = [("locator de más de 4 caracteres", r"\b[A-R]{2}\d\d[a-x]{2}\b", 0),
            ("coordenadas", r"-?\b\d{1,3}\.\d{3,}\s*°?\s*[NSEW]\b", 0)]
perfiles = [APP / "datos" / "perfil.json"]
valores = set()
base = re.search(r"\"altitud_m\":\s*(\d+)", CODIGO["config"])
if base and int(base[1]):
    valores.add(base[1])
for f in perfiles:                                        # los valores se leen en el momento: no quedan escritos en este guion
    try:
        p = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        continue
    valores |= {str(p[k]).strip() for k in ("nombre", "correo", "ciudad", "altitud_m", "grid") if len(str(p.get(k) or "").strip()) > 4}
ciudad = re.search(r"\"ciudad\":\s*\"([^\",]+)", CODIGO["config"])
if ciudad:
    valores.add(ciudad[1])
for v in valores:
    privados.append(("dato personal del perfil", re.escape(v), re.I))
revisados = [f for c in ("fuente", "html", "md", "herramientas") for f in (WIKI / c).rglob("*") if f.suffix in (".md", ".html", ".js", ".css", ".py", ".svg")]
for f in revisados:
    t = f.read_text(encoding="utf-8")
    for que, patron, flags in privados:
        if re.search(patron, t, flags):
            falla("privacidad", f"{f.relative_to(WIKI)}: {que}")
cuentas["archivos revisados por privacidad"] = len(revisados)
if list(WIKI.rglob("__pycache__")):
    falla("limpieza", "hay carpetas __pycache__ dentro del wiki")

# ---------------------------------------------------------------- 7) geometria de los diagramas de flujo
def cajas_svg(svg):
    out = []
    for m in re.finditer(r'<rect class="nd (?!dat")\w+" x="([\d.-]+)" y="([\d.-]+)" width="([\d.]+)" height="([\d.]+)"', svg):
        x, y, w, h = map(float, m.groups()); out.append((x, y, x + w, y + h))
    for m in re.finditer(r'<polygon class="nd \w+" points="([^"]+)"', svg):
        p = [tuple(map(float, q.split(","))) for q in m[1].split()]
        out.append((min(a for a, _ in p), min(b for _, b in p), max(a for a, _ in p), max(b for _, b in p)))
    for m in re.finditer(r'<rect class="nd dat" x="([\d.-]+)" y="([\d.-]+)" width="([\d.]+)" height="([\d.]+)"', svg):
        x, y, w, h = map(float, m.groups()); out.append((x, y, x + w, y + h))
    return out


def cruza(a, b, c, margen):
    """el tramo horizontal o vertical a-b entra en la caja c"""
    x0, y0, x1, y1 = c[0] + margen, c[1] + margen, c[2] - margen, c[3] - margen
    return min(a[0], b[0]) < x1 and max(a[0], b[0]) > x0 and min(a[1], b[1]) < y1 and max(a[1], b[1]) > y0


n = 0
for pid, t in PAGINAS.items():
    for tipo, titulo, cuerpo in G.BLOQUE.findall(t):
        if tipo != "flujo":
            continue
        n += 1; svg = G.D.svg_flujo(cuerpo, titulo); cajas = cajas_svg(svg)
        ancho, alto = map(float, re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg).groups())
        lineas = [[tuple(map(float, q.split(","))) for q in m.split()] for m in re.findall(r'<polyline class="ar"[^>]*points="([^"]+)"', svg)]
        for pts in lineas:
            for a, b in zip(pts, pts[1:]):
                if any(cruza(a, b, c, 5) for c in cajas):
                    falla("diagramas", f"{pid} «{titulo}»: una flecha atraviesa una caja en {a}-{b}")
        for x, y, ancla, texto in re.findall(r'<text class="et" x="([\d.-]+)" y="([\d.-]+)" text-anchor="(\w+)">([^<]*)</text>', svg):
            w = 6.2 * len(texto); x = float(x); y = float(y)
            x0 = x - (w if ancla == "end" else w / 2 if ancla == "middle" else 0)
            if x0 < 0 or x0 + w > ancho + 2:
                falla("diagramas", f"{pid} «{titulo}»: la etiqueta «{texto}» se sale del dibujo")
            if any(cruza((x0, y - 8), (x0 + w, y - 1), c, 3) for c in cajas):
                falla("diagramas", f"{pid} «{titulo}»: la etiqueta «{texto}» tapa una caja")
cuentas["diagramas de flujo revisados"] = n

for k, v in cuentas.items():
    print(f"{v:5d}  {k}")
print()
if fallos:
    print(f"FALLOS ({len(fallos)}):"); print("\n".join(sorted(set(fallos))))
    sys.exit(1)
print("Sin fallos.")
