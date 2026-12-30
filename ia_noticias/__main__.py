# -*- coding: utf-8 -*-
"""python -m ia_noticias validar  → referências e modelo leve na validação. O teste não abre por aqui."""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from . import dados, medida, modelos


def preparar() -> tuple[pd.DataFrame, pd.Series, pd.DatetimeIndex, float]:
    x = dados.precos()
    dt, dv = dados.dias_da_parte("treino"), dados.dias_da_parte("validacao")
    limite = dados.limite_neutro(x.retorno.loc[dt])
    return x, dados.classes(x.retorno, limite).loc[dt.append(dv)], dv, limite


def referencias() -> dict:
    x, y, dv, limite = preparar()
    yt, yv = y[y.index < dv[0]], y.loc[dv]
    s = {"limite_neutro_%": 100 * limite, "dias_treino": len(yt), "classes_treino": yt.value_counts().to_dict(),
         "classes_validacao": yv.value_counts().to_dict()}
    for nome, p in (("resposta fixa", modelos.fixa(yt, dv)), ("so preco", modelos.so_preco(x, yt, dv))):
        s[nome] = {"perda": modelos.perda(p, yv), **medida.avaliar(modelos.posicao(p, dv), x.retorno)}
    s["comprar e segurar"] = medida.avaliar(pd.Series(1, index=dv), x.retorno)
    return s


def texto(versao: str) -> dict:
    x, y, dv, _ = preparar()
    yt, yv = y[y.index < dv[0]], y.loc[dv]
    n = dados.noticias(versao)
    tx = modelos.Texto(n, yt.index)
    s = {"noticias_treino": int(n.dia.isin(yt.index).sum()), "noticias_validacao": int(n.dia.isin(dv).sum()),
         "palavras": tx.x.shape[1]}
    for C in dados.CFG["texto"]["C"]:
        p, m = tx.prever(yt, dv, C)
        treino = m.score(tx.de(yt.index[yt.index.isin(tx.dias)]), yt[yt.index.isin(tx.dias)])
        s[f"C={C:g}"] = {"perda": modelos.perda(p, yv), "acerto_no_treino_%": 100 * treino,
                         **medida.avaliar(modelos.posicao(p, dv), x.retorno)}
    s["C_escolhido"] = min(dados.CFG["texto"]["C"], key=lambda C: s[f"C={C:g}"]["perda"])
    return s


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
