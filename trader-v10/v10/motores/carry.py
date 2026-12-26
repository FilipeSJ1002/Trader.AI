# -*- coding: utf-8 -*-
"""
Carry de funding: compra as moedas de menor funding, vende as de maior.

Neutro em dinheiro: 50% comprado, 50% vendido. Ganha se quem está pagando caro
para ficar comprado estiver, em média, errado.
"""
from __future__ import annotations

import pandas as pd

from v10.mercado import UM_DIA, Mercado


class Carry:
    nome = "carry"

    def __init__(self, cfg: dict):
        self.c = cfg["carry"]
        self.ativos = cfg["universo"]["todos"]
        self.memoria = self.c["memoria_dias"]

    def decisoes(self, m: Mercado, dias: pd.DatetimeIndex) -> pd.DataFrame:
        c = self.c
        media = m.funding[self.ativos].rolling(c["janela_funding"]).mean()
        media = media.where(m.fechamento[self.ativos].notna())
        posto = (-media).rank(axis=1)                 # maior posto = menor funding
        n = media.notna().sum(axis=1)
        w = (posto.gt(n - c["compra"], axis=0) * 0.5 / c["compra"]
             - posto.le(c["vende"]) * 0.5 / c["vende"])
        w[n < c["minimo_moedas"]] = 0.0
        return w.reindex(dias - UM_DIA).set_axis(dias)
