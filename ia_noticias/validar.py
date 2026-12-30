# -*- coding: utf-8 -*-
"""ia_noticias/validar.py — referências e modelo leve, só com treino e validação."""
from __future__ import annotations

import pandas as pd

from . import dados, finbert, medida, modelos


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
    for nome, p in (("resposta fixa", modelos.fixa(yt, dv)), ("so preco", modelos.por_numeros(x.drop(columns="retorno"), yt, dv, dados.CFG["preco"]["C"]))):
        s[nome] = {"perda": modelos.perda(p, yv), **medida.avaliar(modelos.posicao(p, dv), x.retorno)}
    s["comprar e segurar"] = medida.avaliar(pd.Series(1, index=dv), x.retorno)
    return s


def sentimento(versao: str) -> dict:
    x, y, dv, _ = preparar()
    yt, yv = y[y.index < dv[0]], y.loc[dv]
    s = finbert.media_do_dia(dados.noticias(versao), pd.read_parquet(finbert.NOTAS))
    p = modelos.por_numeros(s, yt, dv, dados.CFG["finbert"]["C"])
    return {"nota_media_treino": s.sentimento[s.index.isin(yt.index)].mean(), "nota_media_validacao": s.sentimento.loc[dv].mean(),
            "perda": modelos.perda(p, yv), **medida.avaliar(modelos.posicao(p, dv), x.retorno)}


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
