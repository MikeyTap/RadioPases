# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
# Mismo codigo Reed-Solomon CCSDS que usa SSDV (con la implementacion de Phil Karn, KA9Q); escrito aqui en Python.
"""Reed-Solomon (255,223) CCSDS en base convencional (polinomio 0x187, primera raiz 112, paso 11), el que usa SSDV.

Corrige hasta 16 bytes errados por bloque, o mas si se le dicen posiciones dudosas (borrados): 2·errores + borrados <= 32.
Quien llama debe comprobar despues el CRC: con muchos errores el algoritmo
puede entregar otra palabra valida."""
NROOTS, FCR, PRIM = 32, 112, 11

EXP = [0] * 512
LOG = [0] * 256
_x = 1
for _i in range(255):
    EXP[_i] = _x; LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= 0x187
for _i in range(255, 512):
    EXP[_i] = EXP[_i - 255]


def _mul(a, b):
    return EXP[LOG[a] + LOG[b]] if a and b else 0


def _raiz(i):
    return EXP[(PRIM * (FCR + i)) % 255]


def sindromes(bloque):
    out = []
    for i in range(NROOTS):
        lr = (PRIM * (FCR + i)) % 255; s = 0
        for b in bloque:
            s = (EXP[LOG[s] + lr] if s else 0) ^ b
        out.append(s)
    return out


def corregir(bloque, borrados=()):
    """(bloque corregido, numero de bytes corregidos) de un bloque de 255 bytes, o None si no se puede.
    borrados: posiciones (0 = primer byte) que se sabe que son dudosas."""
    S = sindromes(bloque)
    if not any(S):
        return bytes(bloque), 0
    # Berlekamp-Massey: polinomio localizador (coeficientes de menor a mayor grado)
    G = [1]                                                     # localizador de los borrados
    for p in borrados:
        X = EXP[(PRIM * (254 - p)) % 255]
        G = [a ^ _mul(X, c) for a, c in zip(G + [0], [0] + G)]
    e = len(borrados)
    C, B, L, m, b = G[:], G[:], e, 1, 1
    for n in range(e, NROOTS):
        d = 0
        for i in range(0, min(len(C), n + 1)):
            d ^= _mul(C[i], S[n - i])
        if not d:
            m += 1; continue
        coef = EXP[(LOG[d] - LOG[b]) % 255]
        T = C[:]
        C = C + [0] * max(0, len(B) + m - len(C))
        for i, v in enumerate(B):
            C[i + m] ^= _mul(coef, v)
        if 2 * L <= n + e:
            L, B, b, m = n + 1 + e - L, T, d, 1
        else:
            m += 1
    while C and not C[-1]:
        C.pop()
    if len(C) - 1 != L or 2 * (L - e) + e > NROOTS:
        return None
    # Chien: la posicion p (0 = primer byte) tiene localizador X = alpha^(PRIM*(254-p))
    pos = []
    for p in range(255):
        xi = (-PRIM * (254 - p)) % 255
        v = 0
        for i, c in enumerate(C):
            if c:
                v ^= EXP[(LOG[c] + xi * i) % 255]
        if not v:
            pos.append(p)
    if len(pos) != L:
        return None
    # Forney
    omega = [0] * NROOTS
    for i in range(NROOTS):
        for j in range(min(i + 1, len(C))):
            omega[i] ^= _mul(C[j], S[i - j])
    out = bytearray(bloque)
    for p in pos:
        lx = (PRIM * (254 - p)) % 255; xi = (255 - lx) % 255
        num = 0
        for i, c in enumerate(omega):
            if c:
                num ^= EXP[(LOG[c] + xi * i) % 255]
        den = 0
        for i in range(1, len(C), 2):
            if C[i]:
                den ^= EXP[(LOG[C[i]] + xi * (i - 1)) % 255]
        if not den:
            return None
        if num:
            e = EXP[(LOG[num] - LOG[den] + lx * (1 - FCR)) % 255]
            out[p] ^= e
    if any(sindromes(out)):
        return None
    return bytes(out), len(pos)
