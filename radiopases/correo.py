# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Redacta el correo para el equipo del satelite. SOLO crea un borrador (.eml y .txt): la app no envia nada."""
import mimetypes, shutil, zipfile
from email.message import EmailMessage
from email.policy import SMTP
from urllib.parse import quote
from . import config as C, informe
from .contactos import CORREO


def redactar(r, perfil, idioma="en", elevacion=False):
    en = idioma == "en"; hs = informe.hallazgos(r, idioma)
    fecha = r["inicio_utc"][:10]; ind = perfil["indicativo"]; grid = C.grid_publico(perfil)
    asunto = (f"{r['nombre']} reception report - {fecha} - {ind} ({grid})" if en else f"Reporte de recepción {r['nombre']} - {fecha} - {ind} ({grid})")
    L = [(f"Dear {r['nombre']} team," if en else f"Estimado equipo de {r['nombre']}:"), ""]
    L.append(f"My name is {perfil.get('nombre') or '[YOUR NAME]'}, amateur radio station {ind}, locator {grid}. I would like to share a reception of your satellite." if en
             else f"Soy {perfil.get('nombre') or '[TU NOMBRE]'}, estación de radioaficionado {ind}, locator {grid}. Quiero compartir una recepción de su satélite.")
    L += ["", (f"Pass: {fecha}, recording started {r['inicio_utc'][11:19]} UTC, {r['niveles']['duracion_s']:.0f} s, {r['freq_mhz']:.4f} MHz, " if en
               else f"Pase: {fecha}, grabación desde las {r['inicio_utc'][11:19]} UTC, {r['niveles']['duracion_s']:.0f} s, {r['freq_mhz']:.4f} MHz, ")
          + (f"max elevation {r['elev_max']} deg." if en and elevacion else f"elevación máxima {r['elev_max']}°." if elevacion else informe.calidad(r, idioma) + "."),
          (f"Receiver: {r['estacion'].get('radio', '')}. Antenna: {r['estacion'].get('antena', '')}." if en else f"Receptor: {r['estacion'].get('radio', '')}. Antena: {r['estacion'].get('antena', '')}.")]
    if hs:
        L += ["", "What I obtained:" if en else "Lo que obtuve:"]
        for titulo, lineas, ok in hs:
            L.append(f"\n* {titulo}" + ("" if ok else (" (tentative / unverified)" if en else " (tentativo / sin verificar)")))
            muestra = lineas if len(lineas) <= 8 else lineas[:6] + ([f"... ({len(lineas) - 6} more in the attached report)"] if en else [f"... ({len(lineas) - 6} más en el informe adjunto)"])
            L += [f"  - {x}" for x in muestra]
    else:
        L += ["", "I could not decode any data from this recording." if en else "No logré decodificar datos en esta grabación."]
    L += ["", ("Most results come from processing the recording after the pass with software written with AI assistance. The attached report states what is verified and what is not." if en
               else "La mayoría de los resultados salen de procesar la grabación después del pase, con un programa escrito con ayuda de una IA. El informe adjunto indica qué está verificado y qué no."),
          ("I would be grateful if you could tell me whether the data is useful or correct. If it qualifies for a QSL card, I would be happy to receive one. I can send the raw recording if you wish." if en
           else "Les agradecería saber si los datos les sirven o son correctos. Si califica para una tarjeta QSL, me encantaría recibirla. Puedo enviar la grabación original si la desean."),
          "", "Best regards and 73," if en else "Saludos y 73,"]
    L += [x for x in (perfil.get("nombre"), ind, perfil.get("correo")) if x]
    return asunto, "\n".join(L) + "\n"


def _datos_adjuntos(r, carpeta):
    rutas = []
    for clave in ("funcube", "tmicrosat", "usp", "origami", "camsat", "so127", "iqfsk", "hades", "geoscan", "nightjar", "cubebel"):
        for v in ((r.get(clave) or {}).get("archivos") or {}).values():
            p = C.DATOS / v
            if p.is_file() and p.suffix.lower() in (".csv", ".kss"):
                rutas.append(p)
    rep = (r.get("kostka") or {}).get("reporte")
    if rep and (C.DATOS / rep).is_dir():
        rutas += [p for p in sorted((C.DATOS / rep).glob("*")) if p.suffix.lower() in (".csv", ".kss")]
    if not rutas:
        return None
    z = carpeta / f"data_{r['id']}.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in rutas:
            zf.write(p, p.name)
    return z


def crear(r, para="", idioma="en", elevacion=False, adjuntar_datos=True, perfil=None):
    perfil = perfil or C.cargar_perfil(); idioma = "es" if idioma == "es" else "en"
    para = (para or "").strip()
    if para and not CORREO.fullmatch(para):
        raise ValueError("El correo del destinatario no tiene un formato válido.")
    rep = informe.crear(r, idioma, elevacion, perfil)
    asunto, cuerpo = redactar(r, perfil, idioma, elevacion)
    _, revision = redactar(r, perfil, "es", elevacion)
    carpeta = C.CAPTURAS / r["id"] / "correo"
    if carpeta.exists():
        shutil.rmtree(carpeta)
    carpeta.mkdir(parents=True)
    adj = [rep["pdf"] or rep["html"]]
    if adjuntar_datos:
        z = _datos_adjuntos(r, carpeta)
        if z:
            adj.append(z)
    m = EmailMessage()
    if para:
        m["To"] = para
    m["Subject"] = asunto; m["X-Unsent"] = "1"              # Outlook lo abre como borrador
    m.set_content(cuerpo)
    for p in adj:
        tipo = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        m.add_attachment(p.read_bytes(), maintype=tipo.split("/")[0], subtype=tipo.split("/")[1], filename=p.name)
    eml = carpeta / "borrador.eml"; eml.write_bytes(m.as_bytes(policy=SMTP))
    (carpeta / "correo.txt").write_text(f"Para: {para or '[ESCRIBE EL DESTINATARIO]'}\nAsunto: {asunto}\nAdjuntar: {', '.join(p.name for p in adj)}\n\n{cuerpo}", encoding="utf-8")
    if idioma == "en":
        (carpeta / "para_que_revises_en_espanol.txt").write_text("Traducción para que revises (NO se envía):\n\n" + revision, encoding="utf-8")
    for p in adj:
        if p.parent != carpeta:
            shutil.copy2(p, carpeta / p.name)
    corto = cuerpo if len(cuerpo) < 1500 else cuerpo[:1400] + "\n[... copy the full text from correo.txt ...]\n"
    return {"carpeta": carpeta, "para": para, "asunto": asunto, "cuerpo": cuerpo, "revision_es": revision if idioma == "en" else "", "adjuntos": [p.name for p in adj],
            "mailto": f"mailto:{quote(para, safe='@')}?subject={quote(asunto)}&body={quote(corto)}", "sin_datos": not informe.hallazgos(r, idioma), "pdf_ok": bool(rep["pdf"])}
