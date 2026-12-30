# -*- coding: utf-8 -*-
"""ia_noticias/medida.py — quanto rende seguir a resposta, sem contar o que o mercado deu de graça."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .dados import CFG


def t_newey_west(x: np.ndarray, defasagens: int) -> float:
    x = np.asarray(x, float); n = len(x); e = x - x.mean()
    v = e @ e / n + 2 * sum((1 - k / (defasagens + 1)) * (e[k:] @ e[:-k]) / n for k in range(1, defasagens + 1))
    return float(x.mean() / np.sqrt(v / n)) if v > 1e-18 else 0.0


def custos(pos: np.ndarray) -> np.ndarray:
    """Paga a cada mudança de posição; a saída final entra no último dia."""
    c = np.abs(np.diff(pos, prepend=0)).astype(float)
    c[-1] += abs(pos[-1])
    return c * CFG["preco"]["custo_por_lado"]


def avaliar(pos: pd.Series, r: pd.Series, semente: int = 0) -> dict:
    p, r = pos.to_numpy(float), r.reindex(pos.index).to_numpy(float)
    if np.isnan(r).any():
        raise ValueError("há dia sem preço")
    m = CFG["medida"]
    liquido = p * r - custos(p)
    excesso = liquido - p.mean() * r
    bruto = lambda q: ((q - q.mean()) * r).mean()
    g = np.random.default_rng(semente)
    acaso = np.array([bruto(g.permutation(p)) for _ in range(m["embaralhadas"])])
    subiu, caiu = p[(p != 0) & (r > 0)], p[(p != 0) & (r < 0)]
    lados = len(subiu) and len(caiu)
    return {"dias": len(p), "sobe": int((p > 0).sum()), "neutro": int((p == 0).sum()), "cai": int((p < 0).sum()),
            "liquido_total_%": 100 * liquido.sum(), "btc_total_%": 100 * r.sum(),
            "excesso_dia_%": 100 * excesso.mean(), "t": t_newey_west(excesso, m["defasagens"]),
            "acaso_ganha_%": 100 * (acaso >= bruto(p) - 1e-15).mean(),
            "acerto_balanceado_%": 50 * ((subiu > 0).mean() + (caiu < 0).mean()) if lados else float("nan")}
