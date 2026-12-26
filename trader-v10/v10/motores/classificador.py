# -*- coding: utf-8 -*-
"""
Classificador: o oráculo de regime da V9, comprado nas seis moedas ou em caixa.

O modelo, as features e os indicadores são a cópia em `v9_congelada/`, e não a
pasta `trader-v9/`: assim, mexer na V9 não muda a V10 sem ninguém perceber.

De onde vem a previsão é trocável. Ao vivo, do modelo gravado; no replay, das
previsões fora da amostra guardadas em `referencia/` — usar o modelo gravado no
passado seria testá-lo nos dados em que foi treinado.
"""
from __future__ import annotations

import sys
import tomllib

import joblib
import numpy as np
import pandas as pd
import polars as pl
import sklearn

from v10.config import V9
from v10.mercado import Mercado


class ModeloGravado:
    def __init__(self, caminho=V9 / "modelos" / "oraculo_3d.joblib"):
        if str(V9) not in sys.path:
            sys.path.insert(0, str(V9))
        try:
            self.meta = joblib.load(caminho)
        except Exception as e:
            raise RuntimeError(
                f"não consegui carregar {caminho.name} com scikit-learn "
                f"{sklearn.__version__}. O arquivo não atravessa versões: use a "
                f"mesma em que ele foi gravado. Erro original: {e!r}") from e
        with open(V9 / "config" / "v9.toml", "rb") as f:
            self.indicadores = tomllib.load(f)["indicadores"]

    def probabilidade(self, m: Mercado, dias: pd.DatetimeIndex,
                      ativos: list[str]) -> pd.Series:
        from dados.visao import Historico
        from oraculo.features import montar_tabela

        h = {}
        for a in ativos:
            b = m.barras[a]
            b = b[b.ts <= dias[-1]]
            # A visão da V9 precisa de uma barra que COMECE em D para se situar;
            # ela só lê barras já encerradas, então o conteúdo é irrelevante.
            if b.ts.iloc[-1] < dias[-1]:
                marca = b.iloc[[-1]].copy()
                marca["ts"] = dias[-1]
                b = pd.concat([b, marca])
            h[a] = Historico(a, pl.from_pandas(b.reset_index(drop=True))
                             .with_columns(pl.col("ts").cast(pl.Datetime("us"))),
                             self.indicadores)
        t = montar_tabela(h, dias[0].to_pydatetime(), dias[-1].to_pydatetime(),
                          referencia=self.meta["referencia"]).to_pandas()
        x = t[self.meta["colunas"]].to_numpy(dtype=np.float64)
        p = self.meta["modelo"].predict_proba(x)[:, 1]
        return pd.Series(p, pd.DatetimeIndex(t["dia"])).reindex(dias)


class PrevisoesGuardadas:
    """Previsões prontas (0 a 1) por dia. Para replay e testes."""

    def __init__(self, serie: pd.Series):
        self.serie = serie

    def probabilidade(self, m, dias, ativos) -> pd.Series:
        return self.serie.reindex(dias)


class Classificador:
    nome = "classificador"

    def __init__(self, cfg: dict, previsor=None):
        self.c = cfg["classificador"]
        self.ativos = cfg["universo"]["todos"]
        self.compra = cfg["universo"]["classificador"]
        self.memoria = self.c["memoria_dias"]
        self.previsor = previsor or ModeloGravado()

    def decisoes(self, m: Mercado, dias: pd.DatetimeIndex) -> pd.DataFrame:
        p = self.previsor.probabilidade(m, dias, self.compra)
        alta = (p > self.c["limiar"]).astype(float).where(p.notna())
        return pd.DataFrame({a: alta / len(self.compra) if a in self.compra
                             else alta * 0.0 for a in self.ativos})
