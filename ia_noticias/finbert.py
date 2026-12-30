# -*- coding: utf-8 -*-
"""
ia_noticias/finbert.py — nota de sentimento de cada título, com o FinBERT pronto
================================================================================

Roda no ambiente `ia_noticias/venv`, separado do da V10, e sem internet. Usa o arquivo de
pesos de dezembro de 2020, anterior à validação e ao teste. Licença do modelo: não comercial.
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

from . import dados

PASTA = dados.RAIZ / "datasets_brutos/noticias/finbert"
NOTAS = PASTA / "notas.parquet"
PESOS_2020 = "e15a7b5738df"                                  # início da assinatura, igual desde 24/12/2020


def sentimento(prob: np.ndarray, nomes: dict[int, str]) -> np.ndarray:
    """Positivo menos negativo, de -1 a +1."""
    onde = {n.lower(): i for i, n in nomes.items()}
    return prob[:, onde["positive"]] - prob[:, onde["negative"]]


def _carregar():
    import hashlib
    os.environ["HF_HUB_OFFLINE"] = "1"
    import torch
    from transformers import BertConfig, BertForSequenceClassification, BertTokenizerFast
    with open(PASTA / "pytorch_model.bin", "rb") as f:
        if not hashlib.file_digest(f, "sha256").hexdigest().startswith(PESOS_2020):
            raise ValueError("o arquivo do FinBERT não é o de 2020")
    modelo = BertForSequenceClassification(BertConfig.from_pretrained(PASTA))
    falta, sobra = modelo.load_state_dict(torch.load(PASTA / "pytorch_model.bin", map_location="cpu", weights_only=True), strict=False)
    if falta or set(sobra) - {"bert.embeddings.position_ids"}:
        raise ValueError(f"pesos não encaixam: faltam {falta}, sobram {sobra}")
    onde = "cuda" if torch.cuda.is_available() else "cpu"
    return BertTokenizerFast.from_pretrained(PASTA), modelo.eval().to(onde), onde


def pontuar(titulos: list[str], lote: int = 128) -> np.ndarray:
    import torch
    palavras, modelo, onde = _carregar()
    ordem = np.argsort([len(t) for t in titulos])            # tamanhos parecidos juntos: menos espera
    nota = np.empty(len(titulos))
    with torch.inference_mode():
        for i in range(0, len(ordem), lote):
            k = ordem[i:i + lote]
            e = palavras([titulos[j] for j in k], padding=True, truncation=True,
                         max_length=dados.CFG["finbert"]["maximo_pedacos"], return_tensors="pt").to(onde)
            nota[k] = sentimento(modelo(**e).logits.softmax(1).cpu().numpy(), modelo.config.id2label)
            if i // lote % 200 == 0:
                print(f"{i}/{len(ordem)}", flush=True)
    if not np.isfinite(nota).all():
        raise ValueError("nota inválida")
    return nota


def atualizar(abrir_teste: bool = False) -> int:
    """Dá nota ao que falta das duas versões. Não lê preço nenhum."""
    t = pd.concat([dados.noticias(v, abrir_teste).titulo for v in ("livre", "estudo")]).drop_duplicates()
    feitas = pd.read_parquet(NOTAS) if NOTAS.exists() else pd.DataFrame({"titulo": [], "nota": []})
    novos = t[~t.isin(feitas.titulo)].tolist()
    if novos:
        pd.concat([feitas, pd.DataFrame({"titulo": novos, "nota": pontuar(novos)})]).to_parquet(NOTAS, index=False)
    return len(novos)


def media_do_dia(noticias: pd.DataFrame, notas: pd.DataFrame) -> pd.DataFrame:
    n = noticias.titulo.map(notas.set_index("titulo").nota)
    if n.isna().any():
        raise ValueError(f"{int(n.isna().sum())} títulos sem nota: rode `python -m ia_noticias finbert`")
    return n.groupby(noticias.dia).mean().to_frame("sentimento")
