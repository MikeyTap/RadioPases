# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Rutas, perfil de la estacion y herramientas externas (ffmpeg, gr_satellites)."""
import json, os, re, shutil
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATOS = Path(os.environ.get("RADIOPASES_DATOS", RAIZ / "datos"))
CAPTURAS = DATOS / "capturas"; PUBLICACIONES = DATOS / "publicaciones"; ENTRADA = DATOS / "entrada"
REFS = DATOS / "referencias" / "satnogs"; REGISTRO = DATOS / "registro_capturas.csv"; PERFIL = DATOS / "perfil.json"
for d in (CAPTURAS, PUBLICACIONES, ENTRADA, REFS):
    d.mkdir(parents=True, exist_ok=True)


def carpeta_captura(i):
    """Carpeta de una captura. Solo acepta el nombre de una carpeta que este directamente en datos/capturas/."""
    s = str(i or "")
    if s not in ("", ".", "..") and not any(c in s for c in '/\\:\0'):
        p = CAPTURAS / s
        if p.resolve().parent == CAPTURAS.resolve() and (p / "resultado.json").is_file():
            return p
    raise ValueError("captura desconocida")


def leer_captura(i):
    p = carpeta_captura(i)
    r = json.loads((p / "resultado.json").read_text(encoding="utf-8"))
    r["id"] = p.name          # las salidas se escriben segun el id: manda la carpeta real, no lo que diga el archivo
    return r


def celda_csv(v):
    """Texto que una hoja de calculo tomaria como formula se guarda con un apostrofo delante. Los numeros no cambian."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        try:
            float(v)
        except ValueError:
            return "'" + v
    return v


PERFIL_BASE = {
    "indicativo": "N0CALL", "grid": "JJ00", "altitud_m": 0, "utc_offset_h": 0,
    "nombre": "", "correo": "", "ciudad": "",
    "radios": [{"nombre": "Radio FM de mano", "notas": ""}],
    "radio_activo": 0,
    "antenas": [{"nombre": "Antena direccional, apuntada a mano"}],
    "antena_activa": 0,
    "cable_m": "", "preamplificador": "no", "grabador": "",
    "favoritos": [25544],
}


def cargar_perfil():
    p = dict(PERFIL_BASE)
    if PERFIL.exists():
        try:
            p.update(json.loads(PERFIL.read_text(encoding="utf-8")))
        except Exception:
            pass
    return p


def guardar_perfil(nuevo):
    p = cargar_perfil()
    if not isinstance(nuevo, dict):
        raise ValueError("Perfil no válido")
    for k, v in nuevo.items():
        if k not in PERFIL_BASE:
            continue
        base = PERFIL_BASE[k]
        if isinstance(base, list):                      # radios, antenas y favoritos
            ok = isinstance(v, list) and all(isinstance(x, int if k == "favoritos" else dict) and (k == "favoritos" or isinstance(x.get("nombre"), str)) for x in v)
        elif isinstance(base, str):
            ok = isinstance(v, str)
        else:
            ok = isinstance(v, (int, float)) and not isinstance(v, bool)
        if not ok:
            raise ValueError(f"Valor no válido en «{k}»")
        p[k] = v
    if not -14 <= p["utc_offset_h"] <= 14:
        raise ValueError("La diferencia con UTC debe estar entre -14 y +14 horas")
    grid_a_latlon(p["grid"])          # valida
    PERFIL.write_text(json.dumps(p, indent=2, ensure_ascii=False), encoding="utf-8")
    return p


def grid_a_latlon(g):
    g = (g or "").strip()
    if not re.fullmatch(r"[A-Ra-r]{2}[0-9]{2}([A-Xa-x]{2}([0-9]{2})?)?", g):
        raise ValueError("Grid invalido (ejemplo: JJ00)")
    lon = -180 + (ord(g[0].upper()) - 65) * 20 + int(g[2]) * 2
    lat = -90 + (ord(g[1].upper()) - 65) * 10 + int(g[3])
    if len(g) >= 6:
        lon += (ord(g[4].lower()) - 97) * 5 / 60 + 2.5 / 60
        lat += (ord(g[5].lower()) - 97) * 2.5 / 60 + 1.25 / 60
    else:
        lon += 1; lat += 0.5
    return lat, lon


def grid_publico(p):
    """Locator que sale en publicaciones e informes: solo 4 caracteres, por privacidad."""
    return (p.get("grid") or "")[:4].upper()


def hashtags(satelite=""):
    """Los 5 hashtags de los textos de Instagram (siempre 5). Con la ISS, #ISS en lugar de #CubeSat."""
    tipo = "#ISS" if "ISS" in str(satelite).upper().split() or str(satelite).upper().startswith("ISS") else "#CubeSat"
    return f"#hamradio {tipo} #SDR #satellite #radioaficion"


def radio_activo(p):
    r = p.get("radios") or [{"nombre": "?"}]
    return r[min(int(p.get("radio_activo", 0)), len(r) - 1)]["nombre"]


def antena_activa(p):
    a = p.get("antenas") or [{"nombre": "?"}]
    return a[min(int(p.get("antena_activa", 0)), len(a) - 1)]["nombre"]


def _buscar(nombres, subrutas):
    for n in nombres:
        w = shutil.which(n)
        if w:
            return w
    bases = [os.environ.get("RADIOCONDA", ""), r"C:\ProgramData\radioconda", str(Path.home() / "radioconda"),
             str(Path.home() / "AppData/Local/radioconda"), r"C:\ProgramData\miniforge3", str(Path.home() / "miniforge3")]
    for b in bases:
        for s in subrutas:
            if b and (Path(b) / s).exists():
                return str(Path(b) / s)
    return None


FFMPEG = _buscar(["ffmpeg"], [r"Library\bin\ffmpeg.exe", "bin/ffmpeg"])
FFPROBE = _buscar(["ffprobe"], [r"Library\bin\ffprobe.exe", "bin/ffprobe"])
GRSAT = _buscar(["gr_satellites"], [r"Library\bin\gr_satellites.exe", "bin/gr_satellites"])


def _raiz_gr():
    """Carpeta de radioconda. En Windows gr_satellites esta en <raiz>/Library/bin; en otros sistemas en <raiz>/bin."""
    r = Path(GRSAT).parent.parent
    return r.parent if r.name.lower() == "library" else r


def entorno_gr():
    env = dict(os.environ)
    if GRSAT:
        raiz = _raiz_gr()
        env["PATH"] = os.pathsep.join([str(raiz), str(raiz / "Library" / "bin"), str(raiz / "Scripts"), env.get("PATH", "")])
    return env


def satyaml_dir():
    if not GRSAT:
        return None
    raiz = _raiz_gr()
    for c in (raiz / "Lib/site-packages/satellites/satyaml", raiz / "lib/python3.12/site-packages/satellites/satyaml"):
        if c.exists():
            return c
    return None
