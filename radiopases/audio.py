# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Lectura de audio (ffmpeg), hora de inicio de la grabacion, cortes de memoria y mejoras de audio."""
import datetime as dt, json, re, subprocess
from pathlib import Path
import numpy as np
from . import config as C
from scipy.io import wavfile

FS = 48000


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, creationflags=0x08000000 if hasattr(subprocess, "CREATE_NO_WINDOW") else 0)


def leer(ruta):
    """Devuelve el audio como mono float64 a 48 kHz."""
    if not C.FFMPEG:
        raise RuntimeError("No encuentro ffmpeg. Instala radioconda (https://github.com/ryanvolz/radioconda) o agrega ffmpeg al PATH.")
    r = _run([C.FFMPEG, "-hide_banner", "-loglevel", "error", "-i", str(ruta), "-map", "0:a:0", "-ac", "1", "-ar", str(FS), "-f", "f32le", "-"])
    if r.returncode or not r.stdout:
        raise RuntimeError("ffmpeg no pudo leer el audio: " + r.stderr.decode(errors="replace")[-300:])
    return np.frombuffer(r.stdout, dtype="<f4").astype("f8")


def metadatos(ruta):
    if not C.FFPROBE:
        return {}
    r = _run([C.FFPROBE, "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(ruta)])
    try:
        return json.loads(r.stdout)
    except Exception:
        return {}


_NOMBRE = re.compile(r"(20\d{2})[-_]?(\d{2})[-_]?(\d{2})[T_ -]?(\d{2})[-_:h]?(\d{2})[-_:m]?(\d{2})(?:\.\d+)?\s?(Z(?![A-Za-z])|[_ -]?UTC(?![A-Za-z])|[+]00:?00)?", re.I)


def leer_nombre(ruta):
    """(hora, es_utc) segun el nombre del archivo, o None. Es UTC si la hora va seguida de Z, UTC o +00:00."""
    n = str(ruta).replace("\\", "/").split("/")[-1]
    m = _NOMBRE.search(n)
    if not m:
        return None
    try:
        t = dt.datetime(*(int(v) for v in m.groups()[:6]))
    except ValueError:
        return None
    return t, bool(m.group(7)) or bool(re.search(r"(?<![A-Za-z])UTC(?![A-Za-z])", n, re.I))


def hora_en_nombre(ruta, off_h):
    """Hora LOCAL de inicio segun el nombre. Si el nombre dice que es UTC (Z o UTC) se convierte. None si no hay."""
    r = leer_nombre(ruta)
    if not r:
        return None
    t, utc = r
    return t + dt.timedelta(hours=off_h) if utc else t


def hora_manual(texto, off_h, zona="local"):
    """Hora escrita en el formulario -> (inicio_utc, era_utc). Acepta 'AAAA-MM-DD HH:MM:SS' con Z / UTC al final, o zona='utc'."""
    s = str(texto).strip()
    utc = zona == "utc" or bool(re.search(r"(Z|UTC|[+]00:?00)\s*$", s, re.I))
    s = re.sub(r"\s*(Z|UTC|[+]00:?00)\s*$", "", s, flags=re.I)
    s = s.replace("T", " ").replace("/", "-")
    try:
        t = dt.datetime.fromisoformat(s[:19])
    except ValueError:
        raise ValueError("No entiendo la hora de inicio. Escríbela así: AAAA-MM-DD HH:MM:SS")
    fraccion = re.match(r".{19}\.(\d{1,6})", s)            # sin esto se perdian las decimas al reanalizar
    if fraccion:
        t = t.replace(microsecond=int(fraccion.group(1).ljust(6, "0")))
    return (t if utc else t - dt.timedelta(hours=off_h)), utc


def datos_pase(ruta):
    """Contenido del _pass.json de SATCOM Tracker que acompaña al audio (misma carpeta y mismo prefijo), o {}."""
    ruta = Path(ruta)
    pref = re.sub(r"_(audio_raw|audio_clean|audio_desde_IQ|baseband[^.]*IQ)$", "", ruta.stem, flags=re.I)
    f = ruta.with_name(pref + "_pass.json")
    try:
        p = json.loads(f.read_text(encoding="utf-8-sig")) if f.is_file() else {}
    except Exception:
        return {}
    if not isinstance(p, dict):                       # archivo externo: un bloque con el tipo equivocado se ignora
        return {}
    for k in ("receiver", "satellite", "station", "summary", "tle"):
        if k in p and not isinstance(p[k], dict):
            del p[k]
    return p


def _hora_iso(v):
    """Texto ISO -> UTC sin zona; None si no se entiende."""
    try:
        t = dt.datetime.fromisoformat(str(v).replace("Z", "+00:00"))
        return t.astimezone(dt.timezone.utc).replace(tzinfo=None) if t.tzinfo else t
    except (ValueError, OverflowError):
        return None


def _hora_ms(v):
    """Milisegundos desde 1970 (UTC) -> hora; None si no es un numero utilizable."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    try:
        return dt.datetime(1970, 1, 1) + dt.timedelta(milliseconds=v)
    except (ValueError, OverflowError):
        return None


def inicio_de_pase(p):
    """Hora UTC de inicio segun el pass.json. start_utc suele venir en segundos enteros: se afina con first_sample_utc o con
    summary.start_ms, pero solo si concuerdan con el (si no, se ignoran)."""
    if not isinstance(p, dict):
        return None
    s = p.get("summary") if isinstance(p.get("summary"), dict) else {}
    base = _hora_iso(s.get("start_utc") or p.get("start_utc"))
    primera = _hora_iso(p.get("first_sample_utc") or s.get("first_sample_utc"))
    if base is None:
        return primera
    for fina, margen_s in ((primera, 10.0), (_hora_ms(s.get("start_ms")), 1.0)):
        if fina is not None and abs((fina - base).total_seconds()) <= margen_s:
            return fina
    return base


def hora_inicio(ruta, perfil, manual_local=None, zona="local"):
    """(inicio_utc, fuente). Prioridad: hora manual, _pass.json (UTC), nombre del archivo (UTC si lleva Z/UTC; si no, local),
    metadato creation_time (UTC) menos la duracion."""
    off = float(perfil.get("utc_offset_h", 0))
    if manual_local:
        t, utc = hora_manual(manual_local, off, zona)
        return t, f"hora indicada por ti ({'UTC' if utc else 'local'})"
    t = inicio_de_pase(datos_pase(ruta))
    if t:
        return t, "pass.json del grabador (UTC, convertida a tu hora local)"
    r = leer_nombre(ruta)
    if r:
        t, utc = r
        return (t, "nombre del archivo (UTC, convertida a tu hora local)") if utc else (t - dt.timedelta(hours=off), "nombre del archivo (hora local)")
    md = metadatos(ruta); tag = ((md.get("format") or {}).get("tags") or {}).get("creation_time")
    if tag:
        try:
            fin = dt.datetime.fromisoformat(tag.replace("Z", "+00:00")).replace(tzinfo=None)
            dur = float((md.get("format") or {}).get("duration") or 0)
            return fin - dt.timedelta(seconds=dur), "metadato creation_time menos la duracion (UTC)"
        except Exception:
            pass
    return None, "desconocida"


def cortes_memoria(x):
    """Silencios bruscos de 250-600 ms: el radio calla al cambiar de memoria (Doppler)."""
    env = np.sqrt(np.convolve(x * x, np.ones(240) / 240, "same"))
    q = env < np.median(env) * 0.06; ev = []; st = None
    for i in np.flatnonzero(np.diff(q.astype(np.int8)) != 0):
        if q[i + 1]:
            st = i + 1
        elif st is not None:
            d = (i - st) / FS
            if 0.25 <= d <= 0.6:
                ev.append(round(st / FS, 2))
            st = None
    return ev


def niveles(x):
    return {"duracion_s": round(len(x) / FS, 1), "pico_dbfs": round(float(20 * np.log10(np.abs(x).max() + 1e-12)), 1),
            "rms_dbfs": round(float(20 * np.log10(np.sqrt((x * x).mean()) + 1e-12)), 1), "recortadas": int((np.abs(x) > 0.999).sum())}


def exportar_filtrado(entrada, salida, hp=250, lp=4500, ss=None, dur=None, ganancia_db=0, banda_f=None, banda_w=None, flac=False):
    """Audio mejorado con ffmpeg: filtro paso banda + normalizacion. banda_f/banda_w = filtro estrecho (CW)."""
    filtros = []
    if banda_f:
        filtros.append(f"bandpass=f={banda_f}:width_type=h:w={banda_w or 60}")
    else:
        filtros += [f"highpass=f={hp}", f"lowpass=f={lp}"]
    if ganancia_db:
        filtros.append(f"volume={ganancia_db}dB")
    filtros.append("loudnorm=I=-14:TP=-1.5")
    cmd = [C.FFMPEG, "-y", "-loglevel", "error"]
    if ss is not None:
        cmd += ["-ss", str(max(0, ss))]
    if dur is not None:
        cmd += ["-t", str(dur)]
    cmd += ["-i", str(entrada), "-map", "0:a:0", "-af", ",".join(filtros)]
    if flac:
        cmd += ["-c:a", "flac"]
    cmd += [str(salida)]
    r = _run(cmd)
    if r.returncode:
        raise RuntimeError(r.stderr.decode(errors="replace")[-300:])
    return str(salida)


def a_flac(entrada, salida):
    r = _run([C.FFMPEG, "-y", "-loglevel", "error", "-i", str(entrada), "-map", "0:a:0", "-c:a", "flac", str(salida)])
    return not r.returncode


def leer_iq(ruta):
    """(fs, IQ complejo) de un WAV estereo I=izquierda Q=derecha, o None."""
    try:
        fs, q = wavfile.read(str(ruta), mmap=True)
    except Exception:
        return None
    if q.ndim != 2 or q.shape[1] != 2 or fs < 38400:
        return None
    return fs, q[:, 0].astype(np.float32) + 1j * q[:, 1].astype(np.float32)
