# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
"""Lee tramas USP con el lector de gr_satellites. Se ejecuta aparte, con el Python que tiene GNU Radio:

    python usp_deframe.py bloque1.f32 bloque2.f32 ...

Cada archivo son simbolos suaves en float32. Por cada uno escribe una linea 'USP <indice> <json con las tramas en hex>'.
Se ejecuta como programa suelto: no importa nada de RadioPases."""
import json
import sys
import numpy as np


def main(rutas):
    from gnuradio import gr, blocks
    import pmt
    from satellites.components.deframers import usp_deframer
    for k, ruta in enumerate(rutas):
        simbolos = np.fromfile(ruta, np.float32)
        tb = gr.top_block(); fuente = blocks.vector_source_f(simbolos.tolist(), False)
        lector = usp_deframer(syncword_threshold=13); buzon = blocks.message_debug()
        tb.connect(fuente, lector); tb.msg_connect((lector, "out"), (buzon, "store")); tb.run()
        tramas = [bytes(pmt.u8vector_elements(pmt.cdr(buzon.get_message(i)))).hex() for i in range(buzon.num_messages())]
        print("USP", k, json.dumps(sorted(set(tramas))), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
