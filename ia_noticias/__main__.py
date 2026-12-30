# -*- coding: utf-8 -*-
"""python -m ia_noticias validar  → referências e modelo leve na validação. O teste não abre por aqui."""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .validar import referencias, texto


def main() -> int:
    if sys.argv[1:2] != ["validar"]:
        print(__doc__); return 2
    with ProcessPoolExecutor(3) as ex:
        r, l, e = ex.submit(referencias), ex.submit(texto, "livre"), ex.submit(texto, "estudo")
        s = {"referencias": r.result(), "texto livre": l.result(), "texto estudo": e.result()}
    saida = json.dumps(s, ensure_ascii=False, indent=1, default=float)
    print(saida)
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(saida, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
