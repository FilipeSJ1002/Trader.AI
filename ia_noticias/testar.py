# -*- coding: utf-8 -*-
"""
ia_noticias/testar.py — abre o período de teste, uma única vez
==============================================================

O ensaio passa pelo mesmo caminho com treino → validação, sem tocar no teste, e tem que
repetir os números já conhecidos. A abertura de verdade se recusa a rodar pela segunda vez.
"""
from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

from . import dados, finbert, medida, modelos

REFERENCIAS = ("resposta fixa", "comprar e segurar", "so preco")


def preparar(ensaio: bool):
    """Preços, respostas, dias em que se aprende e dias da prova. O limite do neutro é sempre o do treino."""
    x = dados.precos(abrir_teste=not ensaio)
    treino, validacao = dados.dias_da_parte("treino"), dados.dias_da_parte("validacao")
    aprende, prova = (treino, validacao) if ensaio else (treino.append(validacao), dados.dias_da_parte("teste"))
    y = dados.classes(x.retorno, dados.limite_neutro(x.retorno.loc[treino]))
    return x, y, treino, aprende, prova


def _saida(p, y, prova) -> dict:
    return {"perda": modelos.perda(p, y.loc[prova]), "pos": modelos.posicao(p, prova)}


def referencias(ensaio: bool) -> dict:
    x, y, treino, aprende, prova = preparar(ensaio)
    preco = modelos.por_numeros(x.drop(columns="retorno"), y.loc[aprende], prova, dados.CFG["preco"]["C"])
    return {"resposta fixa": _saida(modelos.fixa(y.loc[treino], prova), y, prova),
            "comprar e segurar": {"perda": None, "pos": pd.Series(1, index=prova)},
            "so preco": _saida(preco, y, prova)}


def versao(nome: str, ensaio: bool) -> dict:
    x, y, _, aprende, prova = preparar(ensaio)
    n = dados.noticias(nome, abrir_teste=not ensaio)
    texto, _ = modelos.Texto(n, aprende).prever(y.loc[aprende], prova, dados.CFG["teste"]["C_texto"][nome])
    nota = finbert.media_do_dia(n, pd.read_parquet(finbert.NOTAS))
    fb = modelos.por_numeros(nota, y.loc[aprende], prova, dados.CFG["finbert"]["C"])
    return {f"texto {nome}": _saida(texto, y, prova), f"finbert {nome}": _saida(fb, y, prova)}


def aprovacao(a: dict, anos: dict[int, dict], refs: dict[str, dict]) -> dict:
    """As quatro exigências do protocolo. Precisa passar em todas."""
    c = {"t": a["t"] >= dados.CFG["medida"]["t_minimo"],
         "ganha das referencias": all(a["liquido_total_%"] > r["liquido_total_%"] for r in refs.values()),
         "positivo em cada ano": all(v["excesso_dia_%"] > 0 for v in anos.values()),
         "some ao embaralhar": a["acaso_ganha_%"] <= dados.CFG["teste"]["acaso_maximo_%"]}
    return {**{k: bool(v) for k, v in c.items()}, "PASSOU": all(c.values())}


def rodar(ensaio: bool) -> dict:
    with ProcessPoolExecutor(3) as ex:
        partes = [ex.submit(referencias, ensaio)] + [ex.submit(versao, v, ensaio) for v in ("livre", "estudo")]
        tudo = {k: v for p in partes for k, v in p.result().items()}
    r = dados.precos(abrir_teste=not ensaio).retorno
    s = {}
    for nome, o in tudo.items():
        pos = o["pos"]
        s[nome] = {"perda": o["perda"], **medida.avaliar(pos, r),
                   "anos": {int(a): medida.avaliar(g, r) for a, g in pos.groupby(pos.index.year)}}
    refs = {k: s[k] for k in REFERENCIAS}
    for nome in s.keys() - set(REFERENCIAS):
        s[nome]["aprovacao"] = aprovacao(s[nome], s[nome]["anos"], refs)
    s["posicoes"] = {k: "".join({-1: "-", 0: "0", 1: "+"}[v] for v in o["pos"]) for k, o in tudo.items()}
    return s


def abrir(saida: Path) -> dict:
    marca = finbert.PASTA.parent / "TESTE_ABERTO.txt"
    if marca.exists() or saida.exists():
        raise SystemExit(f"o teste já foi aberto: {marca}")
    n = [dados.noticias(v, abrir_teste=True).titulo for v in ("livre", "estudo")]
    if not pd.concat(n).isin(pd.read_parquet(finbert.NOTAS).titulo).all():
        raise SystemExit("faltam notas do FinBERT; o teste não foi aberto")
    marca.write_text(f"{pd.Timestamp.now(tz='UTC').isoformat()} {saida}\n", encoding="utf-8")
    s = rodar(ensaio=False)
    saida.write_text(json.dumps(s, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return s
