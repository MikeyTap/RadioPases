# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Lo que el usuario carga: un audio suelto o el ZIP de SATCOM Tracker (audio crudo + IQ + pass.json)."""
import datetime as dt, re, shutil, subprocess, wave, zipfile
import numpy as np
from pathlib import Path
from . import audio, config as C, lrpt

MAX_BYTES = 2 * 1024 ** 3


def ruta_entrada(nombre):
    r = (C.ENTRADA / nombre).resolve()
    if C.ENTRADA.resolve() not in r.parents:
        raise ValueError("Ruta de entrada no permitida")
    return r


PARTE = re.compile(r"^(.*?)_\d+_(datos|audio|baseband)(?: ?\(\d+\))?$", re.I)   # ZIP partido de SATCOM Tracker


def abrir_zip(ruta):
    """Extrae solo WAV y _pass.json (nombres planos, sin rutas internas) y devuelve el audio que se debe analizar."""
    ruta = Path(ruta); m = PARTE.match(ruta.stem)
    if m:                                       # varias partes de la misma captura: van a una sola carpeta
        base = m.group(1); partes = sorted(p for p in ruta.parent.glob("*.zip") if (q := PARTE.match(p.stem)) and q.group(1) == base)
    else:
        base = ruta.stem; partes = [ruta]
    dest = ruta.with_name(base + "_zip"); dest.mkdir(exist_ok=True); sacados = []
    for parte in partes:
        sacados += _extraer(parte, dest)
    wavs = sorted({p for p in sacados if p.suffix.lower() == ".wav"})
    for patron in ("_audio_raw", "_audio_clean", ""):
        for w in wavs:
            if patron in w.stem and not re.search(r"IQ$", w.stem, re.I):
                return w
    if wavs:
        return wavs[0]
    raise ValueError("No hay ningún WAV todavía. Si tu captura viene en varios ZIP (datos, audio, baseband), selecciónalos todos a la vez.")


def _extraer(ruta, dest):
    sacados = []
    try:
        with zipfile.ZipFile(ruta) as z:
            utiles = [i for i in z.infolist() if not i.is_dir() and re.search(r"(\.wav|_pass\.json)$", i.filename, re.I)]
            if sum(i.file_size for i in utiles) > MAX_BYTES:
                raise ValueError("El ZIP es demasiado grande (más de 2 GB descomprimido).")
            for i in utiles:
                nombre = re.sub(r"[^A-Za-z0-9._ -]", "_", i.filename.replace("\\", "/").split("/")[-1]).lstrip(". ")
                if nombre.split(".")[0].strip().upper() in {"CON", "PRN", "AUX", "NUL"} | {f"{p}{n}" for p in ("COM", "LPT") for n in range(1, 10)}:
                    nombre = "_" + nombre                  # Windows trata esos nombres como dispositivos
                with z.open(i) as a, open(dest / nombre, "wb") as b:
                    shutil.copyfileobj(a, b, 1 << 20)
                sacados.append(dest / nombre)
    except zipfile.BadZipFile:
        raise ValueError(f"El ZIP {ruta.name} está dañado o incompleto (no se pudo abrir). Vuelve a copiarlo desde el equipo que grabó.")
    return sacados


def es_iq_estereo(ruta):
    """True si el WAV estereo es una I/Q de SDR aunque el nombre no termine en IQ.

    Se exige 96 kHz o mas (o 'ksps'/'baseband' en el nombre) y dos canales de potencia parecida y casi independientes:
    una grabacion de audio en estereo trae los dos canales iguales, o uno en silencio."""
    ruta = Path(ruta)
    try:
        with wave.open(str(ruta)) as w:
            if w.getnchannels() != 2 or w.getsampwidth() != 2:
                return False
            fs, n = w.getframerate(), w.getnframes()
            if fs < 48000 or (fs < 96000 and not re.search(r"ksps|baseband", ruta.stem, re.I)):
                return False
            trozos = []
            for parte in (0.25, 0.5, 0.75):
                w.setpos(int(n * parte)); trozos.append(np.frombuffer(w.readframes(min(fs, n - int(n * parte))), np.int16))
    except (wave.Error, EOFError, OSError):
        return False
    a = np.concatenate(trozos).reshape(-1, 2).astype(np.float64)
    if len(a) < 1000:
        return False
    a -= a.mean(0); p = (a ** 2).mean(0)
    if p.min() <= 0 or p.max() / p.min() > 10:
        return False
    return abs(float((a[:, 0] * a[:, 1]).mean()) / float(np.sqrt(p[0] * p[1]))) < 0.5


def iq_a_48k(ruta, carpeta):
    """Copia de una I/Q a 48 kHz (la tasa de los decodificadores) dentro de carpeta. La original no se toca."""
    ruta = Path(ruta)
    base = re.sub(r"_?(baseband.*|IQ)$", "", ruta.stem, flags=re.I)
    sal = Path(carpeta) / f"{base}_baseband_48k_IQ.wav"
    if sal.resolve() == ruta.resolve():
        return ruta
    r = subprocess.run([C.FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(ruta), "-ar", "48000", "-c:a", "pcm_s16le", str(sal)],
                       capture_output=True)
    if r.returncode or not sal.is_file():
        raise RuntimeError("No pude convertir la I/Q a 48 kHz: " + r.stderr.decode(errors="replace")[-300:])
    return sal


def iq_de(ruta):
    """IQ que acompaña al audio: el propio archivo si es IQ, o el _baseband_..._IQ.wav del mismo prefijo."""
    ruta = Path(ruta)
    if re.search(r"IQ$", ruta.stem, re.I) and not re.search(r"_audio_desde_IQ$", ruta.stem, re.I):
        return ruta
    pref = re.sub(r"_(audio_raw|audio_clean|audio_desde_IQ)$", "", ruta.stem, flags=re.I)
    c = sorted(p for p in ruta.parent.glob("*.wav") if p.stem.startswith(pref + "_") and re.search(r"IQ$", p.stem, re.I) and not re.search(r"_audio_desde_IQ$", p.stem, re.I))
    return c[0] if c else None


def inspeccionar(nombre):
    """Lo que la app reconoce al cargar: archivo a analizar, hora (UTC y local), satelite y frecuencia."""
    p = ruta_entrada(nombre)
    if p.suffix.lower() == ".zip":
        p = abrir_zip(p)
    off = float(C.cargar_perfil().get("utc_offset_h", 0))
    utc, fuente = audio.hora_inicio(p, {"utc_offset_h": off})
    info = {"archivo": p.resolve().relative_to(C.ENTRADA.resolve()).as_posix(), "iq": bool(iq_de(p)) or es_iq_estereo(p) or lrpt.es_iq(p), "fuente_hora": fuente}
    if utc:
        info["inicio_utc"] = utc.isoformat(sep=" ", timespec="seconds")
        info["inicio_local"] = (utc + dt.timedelta(hours=off)).isoformat(sep=" ", timespec="seconds")
        info["utc_offset_h"] = off; info["venia_en_utc"] = "UTC" in fuente
    pj = audio.datos_pase(p); s = pj.get("satellite") or {}
    if s.get("norad"):
        info.update({"norad": int(s["norad"]), "satelite": str(s.get("id") or s.get("name") or ""), "freq_mhz": pj.get("frequency_mhz")})
    elif lrpt.satelite_en_nombre(p.name):
        info.update(lrpt.satelite_en_nombre(p.name))
    elif "KOSTKA" in p.name.upper():
        info.update({"norad": 69935, "satelite": "KOSTKA", "freq_mhz": 436.87})
    return info
