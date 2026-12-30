# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Piezas que usan varios decodificadores."""


def crc_x25(datos):
    """CRC-16/X-25: la comprobación de las tramas AX.25."""
    c = 0xFFFF
    for b in datos:
        c ^= b
        for _ in range(8):
            c = (c >> 1) ^ 0x8408 if c & 1 else c >> 1
    return c ^ 0xFFFF
