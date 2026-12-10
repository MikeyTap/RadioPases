# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Baliza CW con deriva: la portadora manipulada (morse) se desplaza por el audio porque la sintonia no sigue el Doppler
(o porque se mueve la perilla). cw.py busca un tono fijo y no la ve. Aqui se buscan rampas de tono (suma de energia a lo
largo de rectas en el espectrograma), se sigue la cresta, se lee el morse de su envolvente y se puede bajar el tono a una
frecuencia fija. Solo desplaza y filtra: no sintetiza nada."""
import numpy as np
from scipy.signal import stft, butter, sosfiltfilt, hilbert
from .cw import MORSE, FS

NPERSEG, HOP = 2048, 480            # 23 Hz por bin, 10 ms por cuadro
DT = HOP / FS
FMIN, FMAX = 350, 2800


def _stft(x):
    f, t, Z = stft(x, FS, nperseg=NPERSEG, noverlap=NPERSEG - HOP, padded=False)
    b = (f >= FMIN - 150) & (f <= FMAX + 150)
    return f[b], t, np.abs(Z[b])


def _blanquear(A, f):
    """Log-espectro menos su fondo por frecuencia (lineas fijas del equipo) y por cuadro; fuera de FMIN..FMAX vale 0."""
    L = np.log(A + 1e-9); L = L - np.median(L, 1, keepdims=True); L = L - np.median(L, 0, keepdims=True)
    L = np.clip(L, 0, None); L[(f < FMIN) | (f > FMAX)] = 0
    return L


def _rampas(L, f, i0, i1, pend=np.arange(-150, 151, 5)):
    """Mejor recta (f0, pendiente Hz/s) en la ventana por suma de energia blanqueada. Devuelve (z, f_ini, pendiente)."""
    seg = L[:, i0:i1]; nb, n = seg.shape; df = f[1] - f[0]; tt = np.arange(n) * DT; fr = np.arange(nb)
    mejor = (-1e9, 0, 0); pun = []
    for s in pend:
        idx = fr[:, None] + np.round(s * tt[None, :] / df).astype(int)
        ok = (idx >= 0) & (idx < nb)
        v = np.where(ok, seg[np.clip(idx, 0, nb - 1), np.arange(n)[None, :]], 0).sum(1) / n
        v = np.where(ok.mean(1) >= 0.9, v, 0)
        j = int(v.argmax()); pun.append(v[j])
        if v[j] > mejor[0]: mejor = (v[j], j, s)
    pun = np.array(pun); z = (mejor[0] - np.median(pun)) / (np.median(np.abs(pun - np.median(pun))) * 1.4826 + 1e-9)
    return float(z), float(f[mejor[1]]), float(mejor[2])


def _cresta_en_banda(L, f, i0, i1, f_ini, pend, ancho=90.0, paso=2, pen=0.2):
    """Viterbi de la cresta dentro de +-ancho Hz de la recta hallada."""
    n = i1 - i0; tt = np.arange(n) * DT; centro = f_ini + pend * tt
    k = np.arange(len(f)); mask = np.abs(f[:, None] - centro[None, :]) <= ancho
    S = np.where(mask, L[:, i0:i1], -1e3); nb = len(f); C = np.empty_like(S); P = np.zeros(S.shape, np.int32); C[:, 0] = S[:, 0]
    for i in range(1, n):
        best = np.full(nb, -1e18); arg = k.copy()
        for d in range(-paso, paso + 1):
            sh = np.roll(C[:, i - 1], d)
            if d > 0: sh[:d] = -1e18
            if d < 0: sh[d:] = -1e18
            sh = sh - pen * abs(d); m = sh > best; best = np.where(m, sh, best); arg = np.where(m, k - d, arg)
        C[:, i] = best + S[:, i]; P[:, i] = arg
    j = int(C[:, -1].argmax()); path = np.empty(n, np.int32); path[-1] = j
    for i in range(n - 1, 0, -1):
        j = P[j, i]; path[i - 1] = j
    return path


def _env_db(A, path, i0):
    e = np.array([A[max(p - 1, 0):p + 2, i0 + i].max() for i, p in enumerate(path)])
    return 20 * np.log10((e + 1e-12) / (np.median(e) + 1e-12))


def _leer(e_db):
    """Umbral entre nivel bajo y alto -> marcas -> puntos/rayas -> texto. Devuelve (texto, marcas[(t0,dur)], wpm)."""
    e = np.convolve(e_db, np.ones(3) / 3, "same")
    lo, hi = np.percentile(e, 25), np.percentile(e, 90); on = e > (lo + hi) / 2
    runs = []; s = on[0]; n = 0; a = 0
    for i, v in enumerate(on):
        if v == s: n += 1
        else: runs.append((s, n * DT, a * DT)); a = i; s = v; n = 1
    runs.append((s, n * DT, a * DT))
    marcas = [(a, d) for s_, d, a in runs if s_ and d >= 0.03]
    if len(marcas) < 6:
        return "", marcas, None
    dur = np.array([d for _, d in marcas]); punto = float(np.median(dur[dur <= np.percentile(dur, 60)])); punto = min(max(punto, 0.04), 0.25)
    txt = ""; cur = ""
    for s_, d, a in runs:
        if d < 0.03: continue
        if s_: cur += "." if d < 2.0 * punto else "-"
        elif d >= 2.0 * punto:
            if cur: txt += MORSE.get(cur, "?"); cur = ""
            if d > 4.3 * punto: txt += " "
    if cur: txt += MORSE.get(cur, "?")
    return txt.strip(), marcas, round(1.2 / punto, 1)


def _manipulado(marcas, e_db):
    """Morse real: muchas marcas de 40-600 ms, el tono sube del ruido y esta encendido solo parte del tiempo."""
    if len(marcas) < 12: return False
    d = np.array([m[1] for m in marcas]); ok = float(((d >= 0.04) & (d <= 0.6)).mean())
    lo, hi = np.percentile(e_db, 25), np.percentile(e_db, 90); duty = float((e_db > (lo + hi) / 2).mean())
    return ok > 0.8 and (hi - lo) > 12 and 0.15 < duty < 0.75


def buscar(x, ventana=10.0, paso_s=5.0, z_min=2.5, mov_min=40.0):
    """Lista de balizas CW cuyo tono deriva: {t0,t1,texto,marcas,wpm,f_ini,f_fin,contraste_db,_traza}. Si el tono es fijo, lo cubre cw.py."""
    if len(x) < FS * 10: return []
    f, t, A = _stft(x); L = _blanquear(A, f); n = A.shape[1]; w = int(ventana / DT); st = int(paso_s / DT); hits = []
    for i0 in range(0, max(n - w // 2, 1), st):
        i1 = min(i0 + w, n)
        if i1 - i0 < w // 2: break
        z, f0, s = _rampas(L, f, i0, i1)
        if z < z_min or abs(s) * (i1 - i0) * DT < mov_min: continue
        path = _cresta_en_banda(L, f, i0, i1, f0, s); e = _env_db(A, path, i0); txt, marcas, wpm = _leer(e)
        if _manipulado(marcas, e): hits.append((i0, i1))
    res = []; g = []
    for h in hits:
        if g and h[0] <= g[-1][1]: g.append((g[-1][0], max(g[-1][1], h[1])))
        else: g.append(h)
    # fusionar ventanas contiguas
    fus = []
    for a, b in g:
        if fus and a <= fus[-1][1]: fus[-1] = (fus[-1][0], max(fus[-1][1], b))
        else: fus.append((a, b))
    w5 = int(5.0 / DT)
    for a, b in fus:
        # el tono puede reajustarse (cambio de sintonia): se ajusta una recta cada 5 s y se pega la envolvente de todos los tramos
        e_all = []; traza_t = []; traza_f = []; cont = []
        for i0 in range(a, b, w5):
            i1 = min(i0 + w5, n)
            if i1 - i0 < w5 // 2: break
            z, f0, s = _rampas(L, f, i0, i1); path = _cresta_en_banda(L, f, i0, i1, f0, s)
            e = _env_db(A, path, i0); e_all.append(e); traza_t.append(t[i0:i1]); traza_f.append(f[path])
            cont.append(float(np.percentile(e, 90) - np.percentile(e, 25)))
        e_all = np.concatenate(e_all); tt = np.concatenate(traza_t); ff = np.concatenate(traza_f)
        txt, marcas, wpm = _leer(e_all)
        ls = [c for c in txt if c not in " ?"]
        # el ruido solo da E, T, I, N: se exige variedad de letras y un contraste claro en algun tramo
        if max(cont) < 12 or len(set(ls)) < 5 or sum(c in "ETIN" for c in ls) > 0.65 * max(len(ls), 1):
            continue
        res.append({"t0": round(float(t[a]), 1), "t1": round(float(tt[-1]), 1), "texto": txt, "marcas": len(marcas), "wpm": wpm,
                    "f_ini": round(float(ff[:5].mean())), "f_fin": round(float(ff[-5:].mean())),
                    "contraste_db": round(float(max(cont)), 1), "_traza": (tt, ff)})
    return res


def bajar_tono(x, traza, t0, t1, f_fijo=700.0, ancho=60.0):
    """Mezcla el tono que deriva hasta f_fijo (solo cambio de frecuencia) y lo filtra. Devuelve audio float mono en [-1,1]."""
    tt, ff = traza; a = int(t0 * FS); b = int(t1 * FS); ts = np.arange(a, b) / FS
    fi = np.interp(ts, tt, ff); h = int(0.3 * FS); fi = np.convolve(np.pad(fi, h, mode="edge"), np.ones(h) / h, "same")[h:-h]
    ph = 2 * np.pi * np.cumsum(fi - f_fijo) / FS; y = np.real(hilbert(x[a:b]) * np.exp(-1j * ph))
    y = sosfiltfilt(butter(4, [f_fijo - ancho, f_fijo + ancho], "band", fs=FS, output="sos"), y)
    return y / (np.percentile(np.abs(y), 99.9) + 1e-12) * 0.9
