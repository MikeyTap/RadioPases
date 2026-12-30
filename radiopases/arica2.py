# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
# Campos y formulas de telemetria derivados de satnogs-decoders (Libre Space Foundation), AGPL-3.0. Ver CREDITOS.md.
"""ARICA-2 (NORAD 68796, JS1YSD, Universidad Aoyama Gakuin): baliza en Morse, leida desde la grabacion IQ.

La baliza envia por turnos el indicativo y tres bloques de datos en hexadecimal (CW1 de 8 bytes, CW2 de 6 y CW3
de 7). Aqui se demodula con un decodificador de Morse de duracion variable (Viterbi). El Morse no tiene suma de
comprobacion: un bloque solo se acepta si tiene la longitud exacta y dos demodulaciones distintas coinciden. El primer
caracter suele perderse bajo el arranque de la portadora y entonces se marca con «?».
La posicion de cada campo y sus formulas son las de arica2.ksy (satnogs-decoders, Libre Space Foundation)."""
import csv
import collections

import numpy as np
from scipy.signal import firwin, fftconvolve

from . import config as C
from .audio import leer_iq

FS = 48000
NORAD = 68796
PASO = 240                                  # 200 muestras por segundo en la envolvente
HEX = "0123456789ABCDEF"
MORSE = {"A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.", "G": "--.", "H": "....", "I": "..", "J": ".---",
         "K": "-.-", "L": ".-..", "M": "--", "N": "-.", "O": "---", "P": ".--.", "Q": "--.-", "R": ".-.", "S": "...", "T": "-",
         "U": "..-", "V": "...-", "W": ".--", "X": "-..-", "Y": "-.--", "Z": "--..", "0": "-----", "1": ".----", "2": "..---",
         "3": "...--", "4": "....-", "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----."}
LARGOS = {16: "CW1", 12: "CW2", 14: "CW3"}
VARIANTES = [(ancho, umbral) for ancho in (15, 25, 35) for umbral in (0.4, 0.55)]


def es_arica2(norad, nombre):
    n = "".join(ch for ch in str(nombre or "").upper() if ch.isalnum())
    return int(norad or 0) == NORAD or n == "ARICA2"


def transmisiones(z):
    """(desfase_hz, [(inicio_s, fin_s)]) de las transmisiones de portadora estrecha y con manipulacion."""
    n = FS // 10; m = len(z) // n
    f = np.fft.fftfreq(16384, 1 / FS); banda = np.flatnonzero(np.abs(f) < 6000); v = np.hanning(n)
    fuerza = np.zeros(m); freq = np.zeros(m)
    for i in range(m):
        p = np.abs(np.fft.fft(z[i * n:(i + 1) * n] * v, 16384))[banda] ** 2
        j = int(p.argmax()); fuerza[i] = p[j] / (np.median(p) + 1e-20); freq[i] = f[banda[j]]
    fuertes = freq[fuerza > 25]
    if len(fuertes) < 20:
        return None, []
    h, bordes = np.histogram(fuertes, bins=240, range=(-6000, 6000)); k = int(h.argmax())
    desfase = float(np.median(fuertes[(fuertes >= bordes[k] - 100) & (fuertes < bordes[k + 1] + 100)]))
    on = np.flatnonzero((fuerza > 12) & (np.abs(freq - desfase) < 150))
    grupos = []
    for i in on:
        if grupos and i - grupos[-1][-1] <= 25:
            grupos[-1].append(i)
        else:
            grupos.append([i])
    return desfase, [(max(g[0] / 10 - 0.5, 0), min(g[-1] / 10 + 0.8, len(z) / FS)) for g in grupos if len(g) >= 40]


def _envolvente(z, a, b, desfase, ancho):
    x = z[int(a * FS):int(b * FS)]; t = np.arange(len(x)) / FS; N = 1 << 20
    e = np.abs(np.fft.fft(x, N)); f = np.fft.fftfreq(N, 1 / FS); m = np.abs(f - desfase) < 150
    f0 = f[m][e[m].argmax()]
    return np.abs(fftconvolve(x * np.exp(-2j * np.pi * f0 * t), firwin(4801, ancho, fs=FS), "same")[::PASO])


def _arbol(letras):
    nodos = [""]; idx = {"": 0}
    for c in letras:
        for k in range(1, len(MORSE[c]) + 1):
            p = MORSE[c][:k]
            if p not in idx:
                idx[p] = len(nodos); nodos.append(p)
    return [(i, idx.get(p + "."), idx.get(p + "-")) for i, p in enumerate(nodos)], {idx[MORSE[c]]: c for c in letras}


def morse(e, letras, umbral, punto_ms=72):
    """(texto, puntuacion) mas probable de una envolvente a 200 muestras/s, usando solo esas letras."""
    hijos, fin = _arbol(letras); K = len(hijos); T = len(e)
    alto, bajo = np.percentile(e, 90), np.percentile(e, 30)
    llr = np.clip((e - (bajo + umbral * (alto - bajo))) / (0.25 * (alto - bajo) + 1e-9), -3, 3)
    ac = np.concatenate([[0.0], np.cumsum(llr)])
    u = punto_ms / 5

    def duraciones(nom, tol=0.35):
        d = np.arange(max(1, int(nom * (1 - tol))), int(np.ceil(nom * (1 + tol))) + 1)
        return list(zip(d.tolist(), (-0.5 * ((d - nom) / (0.18 * nom)) ** 2).tolist()))

    punto, raya, entre = duraciones(u), duraciones(3 * u, 0.3), duraciones(u)
    huecos = [(duraciones(3 * u, 0.3), "", 0.0), (duraciones(7 * u, 0.3), " ", -0.5)]
    marca = np.full((T + 1, K), -1e18); libre = np.full((T + 1, K), -1e18)   # termina una marca / termina un hueco
    de_marca = {}; de_libre = {}
    for t in range(1, T + 1):
        libre[t, 0] = -ac[t]                                                 # silencio inicial
        for ds, col in ((punto, 1), (raya, 2)):
            for d, pena in ds:
                s = t - d
                if s < 0:
                    continue
                suma = ac[t] - ac[s] + pena
                for h in hijos:
                    j = h[col]
                    if j is not None and libre[s, h[0]] + suma > marca[t, j]:
                        marca[t, j] = libre[s, h[0]] + suma; de_marca[t, j] = (s, h[0])
        for d, pena in entre:
            s = t - d
            if s < 0:
                continue
            v = marca[s] - (ac[t] - ac[s]) + pena
            for i in np.flatnonzero(v > libre[t]):
                if i:
                    libre[t, i] = v[i]; de_libre[t, int(i)] = (s, int(i), "")
        for ds, espacio, extra in huecos:
            for d, pena in ds:
                s = t - d
                if s < 0:
                    continue
                suma = -(ac[t] - ac[s]) + pena + extra
                for i, c in fin.items():
                    if marca[s, i] + suma > libre[t, 0]:
                        libre[t, 0] = marca[s, i] + suma; de_libre[t, 0] = (s, i, c + espacio)
    mejor = (-1e18, None)
    for t in range(1, T + 1):
        for i, c in fin.items():
            v = marca[t, i] - (ac[T] - ac[t])
            if v > mejor[0]:
                mejor = (v, (t, i, c))
    if mejor[1] is None:
        return "", 0.0
    t, i, texto = mejor[1]
    while True:
        s, previo = de_marca[t, i]
        b = de_libre.get((s, previo))
        if b is None:
            break
        t, i, c = b; texto = c + texto
    return texto, float(mejor[0] / T)


def acordar(lecturas):
    """Bloque hexadecimal de longitud exacta en el que coinciden dos lecturas (todo salvo el primer caracter), o None."""
    votos = collections.defaultdict(collections.Counter)
    for t in lecturas:
        largo = max(t.split() or [""], key=len)
        if len(largo) in LARGOS:
            votos[len(largo)][largo] += 1
    validos = []
    for n, c in votos.items():
        cuerpos = collections.Counter()
        for texto, k in c.items():
            cuerpos[texto[1:]] += k
        (cuerpo, k), resto = cuerpos.most_common(1)[0], cuerpos.most_common(2)[1:]
        if k >= 2 and (not resto or resto[0][1] < k):
            primeros = collections.Counter(t[0] for t in c.elements() if t[1:] == cuerpo)
            primero, p = primeros.most_common(1)[0]
            validos.append((k, n, (primero if p == k else "?") + cuerpo))
    return max(validos)[2] if validos else None


def _bits(texto):
    return "".join("????" if c == "?" else f"{int(c, 16):04b}" for c in texto)


def _campos(bits, plan):
    out = {}; i = 0
    for nombre, ancho in plan:
        trozo = bits[i:i + ancho]; i += ancho
        if nombre and "?" not in trozo:
            out[nombre] = int(trozo, 2)
    return out


CW1 = ([("mando", 4), ("configurado", 1), ("antena", 1)] + [(f"s1_{i}", 1) for i in (1, 2, 3, 4, 5)] + [(f"s2_{i}", 1) for i in (1, 2, 3, 5)]
       + [(f"error_{k}", 1) for k in ("eps", "sbd", "stx3", "uhf", "spr2")] + [("ir1_dormido", 1), ("ir2", 1), ("adc", 1), ("motor", 1), ("imu", 1),
          ("ahorros", 4), ("reinicios1", 3), ("reinicios2", 3), ("enlace", 1), ("wx", 5), ("wy", 5), ("wz", 5), ("ve2", 1), ("ve1", 1),
          (None, 2), ("actitudes", 3), ("modo1", 3), ("modo2", 3)])
CW2 = [(None, 4), ("miniatura", 1), ("jpeg", 1), ("gps_nuevo", 1), ("hora", 5), ("minuto", 6), ("segundo", 6), (None, 1), (None, 7), (None, 1), (None, 8), (None, 7)]
CW3 = [("t_bateria", 9), ("calefactor", 1), ("flujo", 1)] + [(None, 8), ("ultimo_mando", 4), ("t_uhf", 9), ("subidas", 4), ("v_recibido", 9), (None, 3), ("v_bateria", 8)]


def interpretar(tipo, texto):
    """[(campo, valor)] en palabras. Los campos que caen en el caracter perdido no se incluyen."""
    bits = _bits(texto); si = lambda v: "Sí" if v else "No"; n = lambda x: f"{x:.2f}".replace(".", ",")
    out = []
    if tipo == "CW1":
        d = _campos(bits, CW1)
        if "antena" in d: out.append(("Antena desplegada", si(d["antena"])))
        if "configurado" in d: out.append(("Puesta en marcha completada", si(d["configurado"])))
        errores = [k.upper() for k in ("eps", "sbd", "stx3", "uhf", "spr2") if d.get(f"error_{k}")]
        if "error_eps" in d: out.append(("Equipos marcados con error", ", ".join(errores) or "Ninguno"))
        for k, e in (("imu", "Sensor de movimiento encendido"), ("motor", "Motores de orientación encendidos"), ("adc", "Control de actitud posible")):
            if k in d: out.append((e, si(d[k])))
        for k, e in (("reinicios1", "Reinicios del computador 1"), ("reinicios2", "Reinicios del computador 2"), ("ahorros", "Entradas en modo ahorro"),
                     ("actitudes", "Maniobras de actitud"), ("modo1", "Modo del computador 1"), ("modo2", "Modo del computador 2")):
            if k in d: out.append((e, str(d[k])))
        if "wz" in d: out.append(("Giro X, Y, Z (crudo)", f"{d['wx']}, {d['wy']}, {d['wz']}"))
    elif tipo == "CW2":
        d = _campos(bits, CW2)
        if "segundo" in d and d["hora"] < 24 and d["minuto"] < 60 and d["segundo"] < 60:
            out.append(("Hora de su GPS (UTC)", f"{d['hora']:02d}:{d['minuto']:02d}:{d['segundo']:02d}"))
        for k, e in (("miniatura", "Miniatura de foto preparada"), ("jpeg", "Foto JPEG preparada")):
            if k in d: out.append((e, si(d[k])))
    elif tipo == "CW3":
        d = _campos(bits, CW3)
        if "v_bateria" in d: out.append(("Tensión de batería", n(d["v_bateria"] * 0.008978 + 6.1) + " V"))
        if "t_uhf" in d: out.append(("Temperatura del radio UHF", n((1.0331 - d["t_uhf"] * 5.04 / 1023) / 0.0056) + " °C"))
        if "v_recibido" in d: out.append(("Tensión de la señal recibida", n(d["v_recibido"] * 5.04 / 1023) + " V"))
        if "t_bateria" in d: out.append(("Temperatura junto a la batería", n(d["t_bateria"] * 0.7952 - 238.57 + 0.1988) + " °C"))
        if "subidas" in d: out.append(("Órdenes recibidas por UHF", str(d["subidas"])))
    return out


def analizar(ruta_iq, carpeta, log=print, progreso=lambda p: None):
    out = {"nombre": "ARICA-2", "modo": "CW (Morse)", "n_tramas": 0, "indicativo": None, "bloques": [], "parciales": [], "desfase_hz": None, "avisos": []}
    iq = leer_iq(ruta_iq) if ruta_iq else None
    if not iq or iq[0] != FS:
        out["avisos"].append("ARICA-2: su baliza en Morse se lee desde la grabación IQ (banda base, 48 kHz) del SDR: carga ese WAV o un ZIP que lo incluya.")
        return out
    z = np.asarray(iq[1], np.complex64)
    desfase, lista = transmisiones(z)
    if desfase is not None:
        out["desfase_hz"] = round(desfase)
    log(f"ARICA-2: {len(lista)} transmisión(es) en Morse")
    for k, (a, b) in enumerate(lista, 1):
        b = min(b, a + 26)
        env = {w: _envolvente(z, a, b, desfase, w) for w in (15, 25, 35)}
        libres = [morse(env[w], "".join(MORSE), u)[0] for w, u in ((25, 0.4), (35, 0.4), (35, 0.55))]
        if sum("JS1YSD" in t for t in libres) >= 2:
            texto = max(libres, key=lambda t: ("ARICA2" in t, "JS1YSD" in t))
            i = texto.find("DE JS1YSD")
            limpio = "DE JS1YSD ARICA2" if "DE JS1YSD ARICA2" in texto else "DE JS1YSD" if i >= 0 else "JS1YSD"
            out["indicativo"] = out["indicativo"] or {"segundo": round(a, 2), "fin": round(b, 2), "texto": limpio}
        else:
            lecturas = [morse(env[w], HEX, u)[0] for w, u in VARIANTES]
            bloque = acordar(lecturas)
            if bloque:
                tipo = LARGOS[len(bloque)]
                out["bloques"].append({"segundo": round(a, 2), "fin": round(b, 2), "tipo": tipo, "hex": bloque, "campos": interpretar(tipo, bloque)})
            else:
                partes = collections.Counter(max(t.split() or [""], key=len) for t in lecturas)
                largo = max(partes, key=len)
                if len(largo) >= 5:
                    out["parciales"].append({"segundo": round(a, 2), "lectura": largo})
        progreso(k / len(lista))
        log(f"ARICA-2: transmisión {k}/{len(lista)}")
    out["n_tramas"] = len(out["bloques"]) + bool(out["indicativo"])
    if not out["n_tramas"]:
        out["avisos"].append("ARICA-2: no se pudo leer entera ninguna transmisión en Morse. Conserva la grabación.")
        return out
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / "ARICA-2_morse.csv"
    with open(ruta, "w", newline="", encoding="utf-8-sig") as fh:
        wr = csv.writer(fh); wr.writerow(["segundo", "tipo", "lectura", "campo", "valor"])
        if out["indicativo"]:
            wr.writerow([out["indicativo"]["segundo"], "indicativo", out["indicativo"]["texto"], "", ""])
        for bq in out["bloques"]:
            for campo, valor in bq["campos"] or [("", "")]:
                wr.writerow([C.celda_csv(x) for x in (bq["segundo"], bq["tipo"], bq["hex"], campo, valor)])
        for p in out["parciales"]:
            wr.writerow([p["segundo"], "parcial", p["lectura"], "", ""])
    out["archivos"] = {"csv": ruta}
    return out
