# -*- coding: utf-8 -*-
"""
v10/carteira.py — junta os três motores numa carteira só
=========================================================

Os pesos são SOMADOS antes de virar ordem. Quando o classificador quer comprar
BTC e a tendência quer vender, a posição é a diferença: uma ordem pequena em
vez de duas grandes que se anulam pagando taxa.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from v10.mercado import UM_DIA, DadosIncompletos, Mercado, exigir_completo, finito
from v10.motores import Carry, Classificador, Tendencia


def montar_motores(cfg: dict, previsor=None) -> list:
    return [Classificador(cfg, previsor), Tendencia(cfg), Carry(cfg)]


def juntar(cfg: dict, pesos: dict[str, pd.DataFrame]) -> pd.DataFrame:
    partes = {n: cfg["carteira"][n] for n in pesos}
    total = sum(partes.values())
    return sum(pesos[n] * (partes[n] / total) for n in pesos)


def pesos_historicos(cfg: dict, m: Mercado, dias: pd.DatetimeIndex,
                     motores: list) -> dict[str, pd.DataFrame]:
    """Pesos por motor, mais a carteira. Dias sem decisão contam como caixa."""
    por_motor = {}
    for k in motores:
        antes = pd.date_range(dias[0] - (k.memoria - 1) * UM_DIA, dias[0] - UM_DIA)
        d = k.decisoes(m, antes.append(dias)).fillna(0.0)
        por_motor[k.nome] = d.rolling(k.memoria).mean().reindex(dias)
    return por_motor | {"carteira": juntar(cfg, por_motor)}


def pesos_do_dia(cfg: dict, m: Mercado, dia: pd.Timestamp, motores: list,
                 diario) -> dict[str, pd.Series]:
    """
    Pesos que valem em `dia`, usando o diário em disco como memória.

    Decisão já gravada nunca é recalculada. As que faltam (primeira execução,
    computador desligado) são refeitas com os dados da época.
    """
    por_motor = {}
    for k in motores:
        janela = pd.date_range(dia - (k.memoria - 1) * UM_DIA, dia)
        faltam = [d for d in janela if not diario.tem(k.nome, d)]
        for d in faltam:
            exigir_completo(m, d, max(cfg["tendencia"]["medias"]) + 1,
                            cfg["carry"]["janela_funding"])
            x = k.decisoes(m.ate_vespera(d), pd.DatetimeIndex([d]))
            if not finito(x):
                raise DadosIncompletos(f"{k.nome}: decisão indefinida em {d:%Y-%m-%d}")
            diario.gravar(k.nome, d, x.loc[d])
        usadas = pd.DataFrame([diario.ler(k.nome, d) for d in janela])
        por_motor[k.nome] = usadas.mean()
    diario.salvar()      # só chega aqui se os três motores decidiram
    return por_motor | {"carteira": juntar(cfg, por_motor)}


def apurar(w: pd.DataFrame, m: Mercado, custo: float) -> pd.Series:
    """Retorno líquido diário: posição x (retorno - funding) - custo da troca."""
    r = m.fechamento.pct_change(fill_method=None).reindex(w.index)[w.columns]
    f = m.funding.reindex(w.index)[w.columns].fillna(0.0)
    troca = w.diff().abs().sum(axis=1)
    troca.iloc[0] = w.iloc[0].abs().sum()
    return (w * (r - f)).sum(axis=1) - troca * custo


def medidas(r: pd.Series) -> dict[str, float]:
    k = (1 + r).cumprod()
    sharpe = r.mean() / r.std() * np.sqrt(365) if len(r) > 2 and r.std() > 0 else np.nan
    return {"retorno": k.iloc[-1] - 1, "sharpe": sharpe,
            "t": sharpe * np.sqrt(len(r) / 365),
            "queda": float((k / np.maximum(k.cummax(), 1) - 1).min())}
