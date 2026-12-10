# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Contactos de los equipos que operan los satelites: directorio con fuente, contactos que guarda el usuario y un buscador
en la web publica del operador. La app NUNCA inventa direcciones ni envia nada. Las busquedas no llevan datos del usuario."""
import datetime as dt, html, http.client, ipaddress, json, re, socket, urllib.error, urllib.request
from urllib.parse import quote_plus, urljoin, urlparse
from . import config as C, sat

REVISADO = "2026-11-28"
_TRON = "tron_satellite@tronfuture.com"
_TRON_FUENTE = "https://community.libre.space/t/seeking-uhf-beacon-observations-for-newly-launched-t-microsat-1-98515/14070"

DIRECTORIO = [
    {"norads": [69935, 98395], "equipo": "KOSTKA · YSpace, Universidad Tecnológica de Brno",
     "correos": [{"correo": "YSpace@vut.cz", "uso": "Consultas generales del proyecto. La web no indica un correo exclusivo para reportes.", "fuente": "https://cubesat.cz/contacts"}],
     "canales": [{"nombre": "Web del proyecto", "url": "https://cubesat.cz/tech-info", "nota": "Información para recibir KOSTKA."}],
     "consejo": "Si alguien del equipo ya te escribió, responde a ese correo (puedes guardarlo aquí abajo como contacto tuyo)."},
    {"norads": [66766, 98515], "equipo": "T.MicroSat-1 (TRON 1) · Tron Future",
     "correos": [{"correo": _TRON, "uso": "Contacto del operador; firmó la publicación que pedía ayuda para recibir sus balizas (29-11-2025).", "fuente": _TRON_FUENTE}],
     "canales": [{"nombre": "Hilo de Tron Future en Libre Space", "url": _TRON_FUENTE, "nota": "Foro público: no publiques allí datos que delaten tu ubicación."}],
     "consejo": ""},
    {"norads": [68433, 98379, 101134, 101135], "equipo": "Familia T.MicroSat · Tron Future",
     "correos": [{"correo": _TRON, "uso": "Publicado para T.MicroSat-1; es el mismo operador, no verificado para este satélite en particular.", "fuente": _TRON_FUENTE}],
     "canales": [{"nombre": "Web del operador", "url": "https://www.tronfuture.com/contact/", "nota": "Formulario corporativo."}], "consejo": ""},
    {"norads": [39444], "equipo": "AO-73 / FUNcube-1 · AMSAT-UK y AMSAT-NL", "revisado": "2026-11-29",
     "correos": [{"correo": "operations@funcube.org.uk", "auto": False, "fuente": "https://funcube.org.uk/2019/11/21/happy-birthday-funcube-1/",
                  "uso": "Publicado por el equipo FUNcube (21-11-2019) para que los colegios pidieran mensajes en el satélite. NO está anunciado como buzón de reportes de recepción y no sé si todavía lo revisan."}],
     "canales": [{"nombre": "FUNcube Data Warehouse", "url": "http://warehouse.funcube.org.uk", "nota": "Aquí se recoge la telemetría (con FUNcube Dashboard). Es el canal principal."},
                 {"nombre": "Foro FUNcube", "url": "http://forum.funcube.org.uk", "nota": "La página de contacto remite aquí para ayuda con la recepción."},
                 {"nombre": "Página de contacto", "url": "https://funcube.org.uk/contact/", "nota": "Solo publica una dirección postal."}],
     "consejo": "La telemetría va por el Data Warehouse. Si escribes a la dirección de arriba, pide que te indiquen el lugar correcto; si no responden, usa el foro (sin publicar tu audio ni la IQ)."},
    {"norads": [68795], "equipo": "OrigamiSat-2 · Institute of Science Tokyo", "correos": [],
     "canales": [{"nombre": "Web del proyecto", "url": "http://www.origami.titech.ac.jp/archives/1958", "nota": "No pude abrirla al revisar (problema de certificado)."}],
     "consejo": "No encontré un correo publicado."},
    {"norads": [25544], "equipo": "ISS · ARISS", "correos": [],
     "canales": [{"nombre": "Formulario ARISS SSTV", "url": "https://ariss-usa.org/ARISS_SSTV/submit.php", "nota": "ARISS recibe las imágenes SSTV por formulario, no por correo."}], "consejo": ""},
]
CORREO = re.compile(r"[A-Za-z0-9][A-Za-z0-9._%+-]{0,63}@(?:[A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,24}")
BASURA = re.compile(r"(@example\.|@sentry|wixpress|\.(png|jpe?g|gif|svg|webp|css|js)$|^(noreply|no-reply)@)", re.I)
PISTAS = re.compile(r"contact|kontakt|about|ham|amateur|radio|receive|reception|report|beacon|team", re.I)
MAX_PAGINA = 2 * 1024 * 1024
MAX_PAGINAS = 7


def _ruta_guardados():
    return C.DATOS / "contactos_guardados.json"


def guardados():
    try:
        return json.loads(_ruta_guardados().read_text(encoding="utf-8"))
    except Exception:
        return {}


def guardar(norad, correo, uso="", fuente=""):
    correo = (correo or "").strip()
    if not CORREO.fullmatch(correo):
        raise ValueError("Ese correo no tiene un formato válido.")
    g = guardados(); lista = [c for c in g.get(str(int(norad)), []) if c["correo"].lower() != correo.lower()]
    lista.append({"correo": correo, "uso": (uso or "")[:200], "fuente": (fuente or "guardado por ti")[:300], "fecha": dt.date.today().isoformat()})
    g[str(int(norad))] = lista
    _ruta_guardados().write_text(json.dumps(g, indent=2, ensure_ascii=False), encoding="utf-8")
    return lista


def _ficha_satnogs(norad):
    try:
        s, _, _ = sat.buscar_satelite(int(norad))
        return s
    except Exception:
        return {}


def info(norad, nombre=""):
    norad = int(norad); e = next((d for d in DIRECTORIO if norad in d["norads"]), None)
    s = _ficha_satnogs(norad); nombre = nombre or s.get("name") or str(norad)
    web = s.get("website") or ""
    enlaces = [{"nombre": "Ficha en SatNOGS DB", "url": f"https://db.satnogs.org/satellite/{norad}"}]
    if web.startswith("http"):
        enlaces.append({"nombre": "Web del operador (según SatNOGS)", "url": web})
    for t, q in (("Buscar el correo del equipo", f'"{nombre}" satellite team contact email reception report'),
                 ("Buscar reporte o QSL", f'"{nombre}" cubesat beacon reception report QSL')):
        enlaces.append({"nombre": t, "url": "https://duckduckgo.com/?q=" + quote_plus(q)})
    enlaces.append({"nombre": "Buscar en la comunidad Libre Space", "url": "https://community.libre.space/search?q=" + quote_plus(nombre)})
    return {"norad": norad, "satelite": nombre, "equipo": e["equipo"] if e else "", "correos": e["correos"] if e else [], "canales": e["canales"] if e else [],
            "consejo": e["consejo"] if e else "Este satélite no está en el directorio. Usa el buscador y comprueba cada dirección en su página.",
            "revisado": e.get("revisado", REVISADO) if e else "", "guardados": guardados().get(str(norad), []), "enlaces": enlaces, "web_operador": web}


# ---------------------------------------------------------------- buscador en la web del operador
def _publica(url):
    """solo http(s) hacia direcciones publicas: nada de este computador ni de la red local"""
    try:
        u = urlparse(url)
        if u.scheme not in ("http", "https") or not u.hostname or u.username or u.port not in (None, 80, 443):
            return False
        _direcciones(u.hostname, u.port or 80)
    except (OSError, ValueError):
        return False
    return True


def _direcciones(host, puerto):
    """IP de un nombre, solo si TODAS son publicas."""
    ips = [r[4][0] for r in socket.getaddrinfo(host, puerto, type=socket.SOCK_STREAM)]
    for i in ips:
        d = ipaddress.ip_address(i.split("%")[0])
        if not d.is_global or d.is_multicast:
            raise OSError("dirección no permitida")
    if not ips:
        raise OSError("sin dirección")
    return ips


def _conectar(host, puerto, espera, origen=None):
    """Resuelve el nombre una sola vez, lo comprueba y conecta a esa misma IP: el DNS no puede cambiarla entre medio."""
    fallo = None
    for ip in _direcciones(host, puerto):
        try:
            return socket.create_connection((ip, puerto), espera, origen)
        except OSError as e:
            fallo = e
    raise fallo


class _HTTP(http.client.HTTPConnection):
    def connect(self):
        self.sock = _conectar(self.host, self.port, self.timeout, self.source_address)


class _HTTPS(http.client.HTTPSConnection):
    def connect(self):
        s = _conectar(self.host, self.port, self.timeout, self.source_address)
        self.sock = self._context.wrap_socket(s, server_hostname=self.host)      # el certificado se comprueba contra el nombre


class _AbrirHTTP(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_HTTP, req)


class _AbrirHTTPS(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_HTTPS, req)


class _Redir(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _publica(newurl):
            raise urllib.error.URLError("redirección no permitida")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _bajar(url):
    if not _publica(url):
        raise ValueError("dirección no permitida")
    req = urllib.request.Request(url, headers={"User-Agent": "RadioPases/7 (buscador de contactos)", "Accept": "text/html"})
    abridor = urllib.request.build_opener(urllib.request.ProxyHandler({}), _AbrirHTTP, _AbrirHTTPS, _Redir)   # sin proxy: no se podria comprobar el destino
    with abridor.open(req, timeout=15) as r:
        if "html" not in (r.headers.get("Content-Type") or "").lower():
            return "", r.url
        return r.read(MAX_PAGINA).decode(r.headers.get_content_charset() or "utf-8", "replace"), r.url


def extraer(pagina_html, url):
    """direcciones escritas tal cual en la pagina, con un trozo de contexto (no se reconstruyen direcciones ofuscadas)"""
    sin = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", pagina_html)
    texto = re.sub(r"\s+", " ", html.unescape(re.sub(r"(?s)<[^>]+>", " ", sin)))
    enlaces = [html.unescape(m) for m in re.findall(r'(?i)href\s*=\s*["\']mailto:([^"\'?]+)', pagina_html)]
    out = {}
    for c in enlaces + CORREO.findall(texto):
        c = c.strip()
        if CORREO.fullmatch(c) and not BASURA.search(c) and c.lower() not in out:
            i = texto.lower().find(c.lower())
            out[c.lower()] = {"correo": c, "pagina": url, "contexto": texto[max(0, i - 90):i + len(c) + 40].strip() if i >= 0 else "enlace de correo en la página"}
    return list(out.values())


def buscar_en_web(norad):
    s = _ficha_satnogs(norad); web = s.get("website") or ""
    if not web.startswith("http"):
        return {"resultados": [], "paginas": [], "errores": ["SatNOGS no tiene la web de este operador. Usa los enlaces de búsqueda."]}
    dominio = (urlparse(web).hostname or "").removeprefix("www.")
    cola = [web]; vistas = []; hallados = {}; errores = []
    while cola and len(vistas) < MAX_PAGINAS:
        url = cola.pop(0)
        if url in vistas:
            continue
        vistas.append(url)
        try:
            cuerpo, final = _bajar(url)
        except Exception as e:
            errores.append(f"{url}: {getattr(e, 'reason', e)}"); continue
        for r in extraer(cuerpo, final):
            hallados.setdefault(r["correo"].lower(), r)
        for h, t in re.findall(r'(?is)<a\b[^>]*?href\s*=\s*["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', cuerpo):
            v = urljoin(final, html.unescape(h)); host = (urlparse(v).hostname or "").removeprefix("www.")
            if host == dominio and PISTAS.search(v + " " + t) and v not in vistas and v not in cola and not re.search(r"\.(pdf|zip|png|jpe?g)$", v, re.I):
                cola.append(v)
    return {"resultados": list(hallados.values()), "paginas": vistas, "errores": errores}
