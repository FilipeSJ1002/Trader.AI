# -*- coding: utf-8 -*-
"""
v10/replay.py — a V10 no passado, com o código que roda ao vivo
================================================================

Usa os dados de `referencia/` e as previsões FORA DA AMOSTRA do classificador
(cada dia previsto por um modelo que não o viu). Funciona sem internet.
"""
from __future__ import annotations

from decimal import Decimal

import pandas as pd

from v10.carteira import apurar, medidas, montar_motores, pesos_historicos
from v10.config import REFERENCIA, ler_config
from v10.mercado import Mercado
from v10.motores.classificador import PrevisoesGuardadas
from v10.ordens import aplicar, planejar

DE, ATE = pd.Timestamp("2022-04-10"), pd.Timestamp("2026-12-23")
PERIODOS = (("até 2024", "2022-04-10", "2024-12-31"),
            ("jan/25 a jul/26", "2025-01-01", "2026-07-25"),
            ("jul a dez/26", "2026-07-26", "2026-12-23"))


def ler(nome: str) -> pd.DataFrame:
    return pd.read_csv(REFERENCIA / f"{nome}.csv.gz", index_col=0,
                       parse_dates=True, float_precision="round_trip")


def carregar() -> tuple[dict, Mercado, PrevisoesGuardadas]:
    return (ler_config(), Mercado(ler("fechamento"), ler("funding")),
            PrevisoesGuardadas(ler("previsoes")["alta"]))


def rodar() -> tuple[dict, Mercado, dict[str, pd.DataFrame]]:
    cfg, m, prev = carregar()
    return cfg, m, pesos_historicos(cfg, m, pd.date_range(DE, ATE),
                                    montar_motores(cfg, prev))


def executar(w: pd.DataFrame, m: Mercado, capital: float, regras: dict,
             custo: float) -> tuple[pd.Series, float]:
    """
    A mesma carteira com quantidades inteiras e valor mínimo de ordem.
    Capital fixo, sem reinvestir: isola o efeito do tamanho da conta.
    """
    r = m.fechamento.pct_change(fill_method=None) - m.funding.fillna(0.0)
    preco = m.fechamento.shift(1)
    pos: dict[str, Decimal] = {}
    saida, n = {}, 0
    for dia, pesos in w.iterrows():
        ordens = planejar(pesos, pos, preco.loc[dia], capital, regras)
        pos, n = aplicar(pos, ordens), n + len(ordens)
        ganho = sum(float(q) * preco.at[dia, a] * r.at[dia, a] for a, q in pos.items())
        saida[dia] = (ganho - custo * sum(o.valor for o in ordens)) / capital
    return pd.Series(saida), n / len(w)


def relatorio() -> None:
    cfg, m, w = rodar()
    custo = cfg["custo"]["por_perna"]
    print(f"Replay de {DE:%d/%m/%Y} a {ATE:%d/%m/%Y}, custo {custo:.2%} por perna\n")
    print(f"{'':16}{'retorno':>9}{'Sharpe':>8}{'queda':>8}", end="")
    print("".join(f"{n:>17}" for n, _, _ in PERIODOS))
    for nome, p in w.items():
        r = apurar(p, m, custo)
        k = medidas(r)
        print(f"{nome:16}{k['retorno']:>+9.0%}{k['sharpe']:>8.2f}{k['queda']:>8.1%}"
              + "".join(f"{medidas(r[a:b])['retorno']:>+17.1%}" for _, a, b in PERIODOS))
    print("\nAs peças foram escolhidas olhando este período: o ganho está inflado.")
