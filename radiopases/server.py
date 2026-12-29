# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Servidor local (solo 127.0.0.1) que sirve la interfaz y la API. Todo ocurre en tu computador."""
import json, mimetypes, os, re, secrets, threading, traceback, uuid, webbrowser
import datetime as dt
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse
from . import analyze, audio, config as C, contactos, correo, entrada, informe, publish, sat, publicar_datos, publicar_canvas, publicar_origami, publicar_so127, publicar_camsat, publicar_voz, publicar_fm, publicar_meteor, publicar_marina, publicar_texto, video_pase

WEB = C.RAIZ / "web"; WIKI = C.RAIZ / "wiki" / "html"; TRABAJOS = {}; CANDADO = threading.Lock()
CLAVE = secrets.token_urlsafe(32)                 # cambia cada vez que se abre la app
MAX_TERMINADOS = 20
MAX_SUBIDA = 4 * 1024 ** 3; MAX_JSON = 2 * 1024 ** 2
EXT_SUBIDA = {".wav", ".m4a", ".mp3", ".mp4", ".flac", ".ogg", ".oga", ".opus", ".aac", ".wma", ".amr", ".3gp", ".webm", ".mkv", ".mov",
              ".avi", ".aif", ".aiff", ".caf", ".zip"}
RESERVADOS = {"CON", "PRN", "AUX", "NUL"} | {f"{p}{n}" for p in ("COM", "LPT") for n in range(1, 10)}
SIN_CLAVE = "Falta la clave de esta sesión. Cierra esta pestaña y abre el enlace que muestra la ventana negra de RadioPases."


def _json(h, obj, code=200):
    b = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
    h.send_response(code); h.send_header("Content-Type", "application/json; charset=utf-8"); h.send_header("Content-Length", str(len(b))); h.end_headers(); h.wfile.write(b)


def _archivo(h, ruta, rango=None):
    if not ruta.is_file():
        return _json(h, {"error": "no existe"}, 404)
    n = ruta.stat().st_size; tipo = mimetypes.guess_type(str(ruta))[0] or "application/octet-stream"; a, b = 0, n - 1
    if rango and (m := re.match(r"bytes=(\d*)-(\d*)", rango)):
        a = int(m.group(1) or 0); b = min(int(m.group(2)) if m.group(2) else n - 1, n - 1)
        if a > b:
            h.send_response(416); h.send_header("Content-Range", f"bytes */{n}"); h.send_header("Content-Length", "0"); h.end_headers(); return
        h.send_response(206); h.send_header("Content-Range", f"bytes {a}-{b}/{n}")
    else:
        h.send_response(200)
    h.send_header("Content-Type", tipo); h.send_header("Accept-Ranges", "bytes"); h.send_header("Content-Length", str(b - a + 1)); h.end_headers()
    with open(ruta, "rb") as f:
        f.seek(a); resto = b - a + 1
        while resto > 0:
            c = f.read(min(1 << 20, resto))
            if not c:
                break
            h.wfile.write(c); resto -= len(c)


def _galleta(h):
    return f"rp_clave_{h.server.server_address[1]}"             # una por puerto: dos copias abiertas no se pisan


def _igual(a, b):
    return secrets.compare_digest(str(a).encode("utf-8"), b.encode("utf-8"))


def _autorizado(h):
    for trozo in (h.headers.get("Cookie") or "").split(";"):
        nombre, _, valor = trozo.strip().partition("=")
        if nombre == _galleta(h) and _igual(valor, CLAVE):
            return True
    return False


def _nombre_subida(nombre):
    n = re.sub(r"[^A-Za-z0-9._ -]", "_", nombre).strip(". ")
    if Path(n).suffix.lower() not in EXT_SUBIDA:
        raise ValueError("Tipo de archivo no admitido. Carga una grabación de audio o video, o el ZIP de tu captura SDR.")
    if n.split(".")[0].strip().upper() in RESERVADOS:           # nombres que Windows trata como dispositivos
        n = "_" + n
    return n


def _audio_de(r):
    p = (C.DATOS / str(r["audio"])).resolve()
    if C.DATOS.resolve() not in p.parents or not p.is_file():
        raise ValueError("No encuentro el audio de esta captura")
    return p


def _inicio_de_reanalisis(r, au):
    """Hora para reanalizar. Si vino del pass.json se devuelve None para releerla de alli; si no, la guardada completa."""
    if str(r.get("fuente_hora", "")).startswith("pass.json") and audio.inicio_de_pase(audio.datos_pase(au)):
        return None
    return str(r["inicio_local"]).replace("T", " ")


def _abrible(ruta):
    """Lo unico que la interfaz necesita abrir: carpetas dentro de datos/ y el borrador de correo."""
    r = (C.DATOS / str(ruta)).resolve()
    if C.DATOS.resolve() in r.parents:
        if r.is_dir():
            return str(r) + os.sep                      # la barra final obliga a tratarlo como carpeta
        if r.is_file() and r.name == "borrador.eml" and r.parent.name == "correo" and r.parent.parent.parent == C.CAPTURAS.resolve():
            return str(r)
    raise ValueError("Solo se pueden abrir carpetas de RadioPases y el borrador de correo.")


def _leer_notas(i):
    p = C.carpeta_captura(i) / "notas.md"
    if not p.is_file():
        return ""
    crudo = p.read_bytes()
    try:
        s = crudo.decode("utf-8-sig")
    except UnicodeDecodeError:                  # editado a mano en otra codificacion
        s = crudo.decode("cp1252", "replace")
    return s.replace("\r\n", "\n")


def _guardar_notas(i, texto):
    """Antes de reemplazar las notas, la version anterior se agrega a notas_historial.md: nada se pierde."""
    if not isinstance(texto, str):
        raise ValueError("Faltan las notas")
    carpeta = C.carpeta_captura(i); p = carpeta / "notas.md"
    with CANDADO:
        texto = texto.replace("\r\n", "\n"); antes = _leer_notas(i)
        copia = bool(antes.strip()) and antes != texto
        if copia:
            with open(carpeta / "notas_historial.md", "a", encoding="utf-8") as f:
                f.write(f"\n===== Versión reemplazada el {dt.datetime.now():%Y-%m-%d %H:%M:%S} =====\n{antes.rstrip()}\n")
        temp = carpeta / "notas.md.parte"; temp.write_text(texto, encoding="utf-8"); os.replace(temp, p)
    return {"ok": True, "copia": copia}


def _local(h):
    """solo la propia pagina de la app puede usar la API (ninguna web abierta en el navegador)"""
    anfitrion = (h.headers.get("Host") or "").split(":")[0]
    origen = h.headers.get("Origin")
    return anfitrion in ("127.0.0.1", "localhost") and (not origen or urlparse(origen).netloc == h.headers.get("Host"))


def _trabajo(fn, **kw):
    tid = uuid.uuid4().hex[:10]; est = {"estado": "corriendo", "log": [], "progreso": 0.0, "mensaje": "", "resultado": None, "error": None}
    with CANDADO:                                       # se conservan los que corren y los ultimos terminados
        hechos = [k for k, v in TRABAJOS.items() if v["estado"] != "corriendo"]
        for k in hechos[:-MAX_TERMINADOS]:
            del TRABAJOS[k]
        TRABAJOS[tid] = est

    def log(m): est["log"].append(str(m))
    def prog(p, m=""): est["progreso"] = p; est["mensaje"] = m or est["mensaje"]

    def run():
        try:
            est["resultado"] = fn(log=log, progreso=prog, **kw); est["estado"] = "listo"; est["progreso"] = 1.0
        except Exception as e:
            est["estado"] = "error"; est["error"] = str(e); est["log"].append("ERROR: " + str(e)); traceback.print_exc()
    threading.Thread(target=run, daemon=True).start()
    return tid


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def handle(self):
        # el navegador cancela descargas (audio/video al saltar de tramo, pestana cerrada): no es un error
        try:
            super().handle()
        except (ConnectionError, TimeoutError):
            pass

    def _cuerpo(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not 0 <= n <= MAX_JSON:
            raise ValueError("Petición demasiado grande")
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def _descartar(self):
        """Lee y tira el cuerpo de una peticion rechazada, para que el navegador alcance a recibir la respuesta."""
        n = int(self.headers.get("Content-Length") or 0)
        if not 0 <= n <= MAX_SUBIDA:
            self.close_connection = True; return
        while n > 0:
            c = self.rfile.read(min(1 << 20, n))
            if not c:
                break
            n -= len(c)

    def _subir(self, nombre):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            nombre = _nombre_subida(nombre)
            if not 0 < n <= MAX_SUBIDA:
                raise ValueError("El archivo está vacío o pesa más de 4 GB.")
        except ValueError:
            self._descartar(); raise
        temp = C.ENTRADA / f"{uuid.uuid4().hex}.parte"; resto = n
        try:
            with open(temp, "wb") as f:
                while resto > 0:
                    c = self.rfile.read(min(1 << 20, resto))
                    if not c:
                        break
                    f.write(c); resto -= len(c)
            if resto:
                raise ValueError("La carga se interrumpió; vuelve a cargar el archivo.")
            os.replace(temp, C.ENTRADA / nombre)
        finally:
            temp.unlink(missing_ok=True)
        return nombre

    def do_GET(self):
        u = urlparse(self.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}; p = unquote(u.path)
        try:
            if not _local(self): return _json(self, {"error": "origen no permitido"}, 403)
            if p == "/" and "k" in q and _igual(q["k"], CLAVE):      # enlace de arranque: la clave pasa a una cookie y sale de la direccion
                self.send_response(303); self.send_header("Set-Cookie", f"{_galleta(self)}={CLAVE}; Path=/; HttpOnly; SameSite=Strict")
                self.send_header("Location", "/"); self.send_header("Content-Length", "0"); self.end_headers(); return
            if p.startswith(("/api/", "/datos/")) and not _autorizado(self): return _json(self, {"error": SIN_CLAVE}, 401)
            if p == "/api/notas": return _json(self, {"texto": _leer_notas(q.get("id"))})
            if p == "/api/contactos": return _json(self, contactos.info(int(q["norad"]), q.get("nombre", "")))
            if p == "/api/perfil":
                pf = C.cargar_perfil(); pf["_herramientas"] = {"ffmpeg": bool(C.FFMPEG), "gr_satellites": bool(C.GRSAT)}; return _json(self, pf)
            if p == "/api/satelites": return _json(self, sat.buscar(q.get("q", "")))
            if p == "/api/capturas": return _json(self, analyze.listar())
            if p.startswith("/api/captura/"):
                return _json(self, C.leer_captura(p[len("/api/captura/"):]))
            if p.startswith("/api/trabajo/"):
                t = TRABAJOS.get(p.split("/")[-1]); return _json(self, t if t else {"error": "trabajo desconocido"}, 200 if t else 404)
            if p == "/api/inspeccionar": return _json(self, entrada.inspeccionar(q.get("archivo", "")))
            if p == "/api/pases":
                pf = C.cargar_perfil(); ns = [int(n) for n in q.get("norads", "").split(",") if n] or pf.get("favoritos", [25544])
                return _json(self, sat.proximos_pases(ns, float(q.get("horas", 24)), pf, float(q.get("min_elev", 10))))
            if p.startswith("/datos/"):
                r = (C.DATOS / p[7:]).resolve()
                if C.DATOS.resolve() not in r.parents: return _json(self, {"error": "ruta no permitida"}, 403)
                return _archivo(self, r, self.headers.get("Range"))
            if p in ("/wiki", "/wiki/"):                             # con la barra y la pagina, los enlaces relativos del wiki funcionan
                self.send_response(303); self.send_header("Location", "/wiki/index.html"); self.send_header("Content-Length", "0"); self.end_headers(); return
            if p.startswith("/wiki/"):
                r = (WIKI / p[6:]).resolve()
                if WIKI.resolve() not in r.parents: return _json(self, {"error": "no"}, 403)
                return _archivo(self, r)
            r = (WEB / ("index.html" if p == "/" else p.lstrip("/"))).resolve()
            if WEB.resolve() not in r.parents: return _json(self, {"error": "no"}, 403)
            return _archivo(self, r)
        except Exception as e:
            return _json(self, {"error": str(e)}, 500)

    def do_POST(self):
        u = urlparse(self.path); p = u.path; q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if not _local(self): self._descartar(); return _json(self, {"error": "origen no permitido"}, 403)
            if not _autorizado(self): self._descartar(); return _json(self, {"error": SIN_CLAVE}, 401)
            if p == "/api/subir":
                return _json(self, {"ok": True, "archivo": self._subir(q.get("nombre", "audio.wav"))})
            b = self._cuerpo()
            if p == "/api/perfil": return _json(self, C.guardar_perfil(b))
            if p == "/api/actualizar": return _json(self, {"ok": sat.actualizar()})
            if p == "/api/analizar":
                return _json(self, {"trabajo": _trabajo(analyze.analizar, ruta_audio=entrada.ruta_entrada(b["archivo"]), inicio_zona=b.get("zona") or "local", norad=int(b["norad"]), freq_mhz=float(b["freq"]), nombre=b.get("nombre") or None,
                                                          inicio_local=b.get("inicio") or None, cw_freq=float(b["cw_freq"]) if b.get("cw_freq") else None, digital_on=bool(b.get("digital")))})
            if p == "/api/reanalizar_cw":
                r = C.leer_captura(b["id"]); au = _audio_de(r)
                return _json(self, {"trabajo": _trabajo(analyze.analizar, ruta_audio=au, norad=r["norad"], freq_mhz=r["freq_mhz"], nombre=r["nombre"],
                                                          inicio_local=_inicio_de_reanalisis(r, au), cw_freq=float(b["cw_freq"]), digital_on=False)})
            if p == "/api/publicar":
                if b["tipo"] == "recorrido": return _json(self, {"carpeta": video_pase.publicar_video_pase(b["id"])})
                if b["tipo"] == "sstv": return _json(self, {"carpeta": publish.publicar_sstv(b["id"], int(b.get("n", 1)), b.get("correo_op", ""))})
                if b["tipo"] == "melodia": return _json(self, {"carpeta": publish.publicar_melodia(b["id"], int(b.get("n", 1)), b.get("correo_op", ""))})
                if b["tipo"] == "datos": return _json(self, {"carpeta": publicar_datos.publicar_datos(b["id"])})
                if b["tipo"] == "canvas": return _json(self, {"carpeta": publicar_canvas.publicar_canvas(b["id"])})
                if b["tipo"] == "origami": return _json(self, {"carpeta": publicar_origami.publicar_origami(b["id"])})
                if b["tipo"] == "so127": return _json(self, {"carpeta": publicar_so127.publicar_so127(b["id"])})
                if b["tipo"] == "voz": return _json(self, {"carpeta": publicar_voz.publicar_voz(b["id"])})
                if b["tipo"] == "fm": return _json(self, {"carpeta": publicar_fm.publicar_fm(b["id"])})
                if b["tipo"] == "marina": return _json(self, {"carpeta": publicar_marina.publicar_marina(b["id"])})
                if b["tipo"] == "texto": return _json(self, {"carpeta": publicar_texto.publicar_texto(b["id"])})
                if b["tipo"] == "marina_msg": return _json(self, {"carpeta": publicar_marina.publicar_marina_mensaje(b["id"])})
                if b["tipo"] == "meteor": return _json(self, {"carpeta": publicar_meteor.publicar_meteor(b["id"])})
                if b["tipo"] == "camsat": return _json(self, {"carpeta": publicar_camsat.publicar_camsat(b["id"])})
                if b["tipo"] == "pase": return _json(self, {"carpeta": publish.publicar_pase(b["id"], 1, b.get("correo_op", ""))})
                if b["tipo"] == "cw_deriva": return _json(self, {"carpeta": publish.publicar_cw_deriva(b["id"], int(b.get("n", 1)), b.get("correo_op", ""))})
                return _json(self, {"carpeta": publish.publicar_cw(b["id"], b.get("correo_op", ""))})
            if p == "/api/contactos/buscar": return _json(self, contactos.buscar_en_web(int(b["norad"])))
            if p == "/api/contactos/guardar": return _json(self, {"guardados": contactos.guardar(int(b["norad"]), b.get("correo", ""), b.get("uso", ""), b.get("fuente", ""))})
            if p == "/api/informe":
                d = informe.crear(C.leer_captura(b["id"]), b.get("idioma", "en"), bool(b.get("elevacion")))
                return _json(self, {k: (analyze._rel(v) if v else None) for k, v in d.items()})
            if p == "/api/correo":
                d = correo.crear(C.leer_captura(b["id"]), b.get("para", ""), b.get("idioma", "en"), bool(b.get("elevacion")), bool(b.get("adjuntar_datos", True)))
                d["carpeta"] = analyze._rel(d["carpeta"])
                return _json(self, d)
            if p == "/api/notas":
                return _json(self, _guardar_notas(b.get("id"), b.get("texto")))
            if p == "/api/abrir":
                r = _abrible(b["ruta"])
                if hasattr(os, "startfile"): os.startfile(r)
                return _json(self, {"ok": True})
            return _json(self, {"error": "ruta desconocida"}, 404)
        except Exception as e:
            traceback.print_exc(); return _json(self, {"error": str(e)}, 400)


class Servidor(ThreadingHTTPServer):
    # En Windows, reutilizar la direccion deja que dos copias escuchen en el mismo puerto y se crucen las peticiones.
    allow_reuse_address = os.name != "nt"


def main(puerto=8765, abrir=True):
    srv = None
    for pt in range(puerto, puerto + 20):
        try:
            srv = Servidor(("127.0.0.1", pt), H); break
        except OSError:
            continue
    if not srv: raise SystemExit("No hay puertos libres")
    url = f"http://127.0.0.1:{pt}/?k={CLAVE}"; print(f"RadioPases escuchando en el puerto {pt}  (Ctrl+C para cerrar)")
    print(f"Si el navegador no se abre, o la app pide la clave, abre este enlace (no lo compartas):\n  {url}", flush=True)
    if not C.FFMPEG: print("AVISO: ffmpeg no encontrado; instala radioconda.")
    if abrir: threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
