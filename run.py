# RadioPases · Copyright (C) 2026 HJ8MEC (proyecto original)
# SPDX-License-Identifier: GPL-3.0-or-later
# Software libre sin garantía. Conserva la atribución de origen: ver NOTICE y LICENSE.
import os, sys
os.environ.setdefault("PYTHONUTF8", "1")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from radiopases import server
if __name__ == "__main__":
    print("RadioPases, proyecto original de HJ8MEC · GPL-3.0-or-later · sin ninguna garantia (ver LICENSE y NOTICE)")
    server.main(abrir="--sin-navegador" not in sys.argv)
