# -*- coding: utf-8 -*-
"""
Tendência: o BTC dita o lado, a volatilidade de cada moeda dita o tamanho.

Quatro médias em vez de uma: com uma só (100 dias), o resultado dependia de um
número escolhido olhando o passado.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from v10.mercado import UM_DIA, Mercado, retorno_diario


class Tendencia:
    nome = "tendencia"

    def __init__(self, cfg: dict):
        self.c = cfg["tendencia"]
        self.ativos = cfg["universo"]["todos"]
        self.memoria = self.c["memoria_dias"]

    def decisoes(self, m: Mercado, dias: pd.DatetimeIndex) -> pd.DataFrame:
        btc = m.fechamento[self.c["referencia"]]
        sinal = sum(np.sign(btc - btc.rolling(n).mean())
                    for n in self.c["medias"]) / len(self.c["medias"])
        vol = (retorno_diario(m)[self.ativos]
               .rolling(self.c["volatilidade_janela"]).std() * np.sqrt(365))
        escala = (self.c["volatilidade_alvo"] / vol).clip(upper=self.c["escala_maxima"])
        no_fechamento = escala.mul(sinal, axis=0) / len(self.ativos)
        # O que se sabe no fechamento de D-1 decide o dia D.
        return no_fechamento.reindex(dias - UM_DIA).set_axis(dias)
