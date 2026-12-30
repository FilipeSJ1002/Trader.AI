# -*- coding: utf-8 -*-
"""
python -m ia_noticias finbert   → dá nota aos títulos (no ambiente ia_noticias/venv)
python -m ia_noticias validar   → referências, modelo leve e FinBERT na validação

O teste não abre por aqui.
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import finbert
from .validar import referencias, sentimento, texto


def main() -> int:
    if sys.argv[1:2] == ["finbert"]:
        print("títulos novos com nota:", finbert.atualizar()); return 0
    if sys.argv[1:2] != ["validar"]:
        print(__doc__); return 2
    with ProcessPoolExecutor(3) as ex:
        t = {"referencias": ex.submit(referencias)}
        for v in ("livre", "estudo"):
            t[f"texto {v}"] = ex.submit(texto, v)
            if finbert.NOTAS.exists():
                t[f"finbert {v}"] = ex.submit(sentimento, v)
        s = {nome: x.result() for nome, x in t.items()}
    saida = json.dumps(s, ensure_ascii=False, indent=1, default=float)
    print(saida)
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(saida, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
