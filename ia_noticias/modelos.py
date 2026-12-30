# -*- coding: utf-8 -*-
"""ia_noticias/modelos.py — referências e modelo leve. Aprendem só com os dias de treino que recebem."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler, normalize

from .dados import CFG

ORDEM = [-1, 0, 1]


def perda(prob: np.ndarray, y: pd.Series) -> float:
    return float(log_loss(y, prob, labels=ORDEM))


def fixa(y_treino: pd.Series, dias: pd.DatetimeIndex) -> np.ndarray:
    """Probabilidade de cada resposta no treino, igual para todos os dias."""
    return np.tile([(y_treino == c).mean() for c in ORDEM], (len(dias), 1))


def por_numeros(x: pd.DataFrame, y_treino: pd.Series, dias: pd.DatetimeIndex, C: float) -> np.ndarray:
    """Regressão logística sobre as colunas de x. Dia que não está em x: neutro."""
    y = y_treino[y_treino.index.isin(x.index)]
    m = make_pipeline(StandardScaler(), LogisticRegression(C=C, max_iter=5000)).fit(x.loc[y.index], y)
    p = np.tile([0.0, 1.0, 0.0], (len(dias), 1))
    tem = dias.isin(x.index)
    p[tem] = m.predict_proba(x.loc[dias[tem]])
    return p


class Texto:
    """Cada dia vira a média das palavras dos seus títulos, com tamanho 1: a quantidade não conta."""

    def __init__(self, noticias: pd.DataFrame, dias_treino: pd.DatetimeIndex):
        c = CFG["texto"]
        self.v = TfidfVectorizer(token_pattern=r"(?u)\b[a-z]{2,}\b", stop_words="english", sublinear_tf=True,
                                 min_df=c["minimo_titulos"], max_features=c["maximo_palavras"])
        self.v.fit(noticias.n[noticias.dia.isin(dias_treino)])
        self.dias = pd.DatetimeIndex(np.sort(noticias.dia.unique()))
        quem = self.dias.get_indexer(noticias.dia)
        soma = sparse.csr_matrix((np.ones(len(quem)), (quem, np.arange(len(quem)))))
        self.x = normalize(soma @ self.v.transform(noticias.n)).tocsr()

    def de(self, dias: pd.DatetimeIndex) -> sparse.csr_matrix:
        return self.x[self.dias.get_indexer(dias)]

    def prever(self, y_treino: pd.Series, dias: pd.DatetimeIndex, C: float) -> tuple[np.ndarray, LogisticRegression]:
        y = y_treino[y_treino.index.isin(self.dias)]
        m = LogisticRegression(C=C, max_iter=5000).fit(self.de(y.index), y)
        p = np.tile([0.0, 1.0, 0.0], (len(dias), 1))                 # dia sem notícia: neutro
        tem = dias.isin(self.dias)
        p[tem] = m.predict_proba(self.de(dias[tem]))
        return p, m


def posicao(prob: np.ndarray, dias: pd.DatetimeIndex) -> pd.Series:
    return pd.Series(np.array(ORDEM)[prob.argmax(1)], index=dias)
