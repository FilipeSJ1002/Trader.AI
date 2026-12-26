# -*- coding: utf-8 -*-
"""
noticias/resumo.py — o que o painel mostra
==========================================

O humor do dia usa só opiniões dadas ATÉ o fim daquele dia (00:00 UTC) e é comparado com
o Bitcoin do dia SEGUINTE. A regra da conta foi fechada antes do primeiro dado.
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import date, datetime, timedelta

from noticias.banco import Banco, iso

DIAS_NA_LISTA = 7
MAXIMO_NA_LISTA = 200
SINAL = {"positivo": 1, "negativo": -1, "neutro": 0}


def original(o, por_id: dict) -> int:
    """Segue o "mesma que" até a primeira que contou o fato e que também foi julgada."""
    atual = o["id"]
    while (m := por_id[atual]["mesma_que"]) is not None and m in por_id:
        atual = m
    return atual


def humor(opinioes: list, regra: dict) -> float | None:
    """De −1 (só notícia ruim) a +1 (só boa). None quando há notícia de menos para dizer algo."""
    peso = {"alta": regra["peso_alta"], "media": regra["peso_media"]}
    v = [(peso[o["relevancia"]], SINAL[o["efeito"]]) for o in opinioes if o["relevancia"] in peso]
    if len(v) < regra["minimo_no_dia"]:
        return None
    return round(sum(p * s for p, s in v) / sum(p for p, _ in v), 4)


def _contar(opinioes: list) -> dict[str, int]:
    c = Counter(o["efeito"] for o in opinioes if o["relevancia"] in ("alta", "media"))
    return {"positivas": c["positivo"], "negativas": c["negativo"], "neutras": c["neutro"]}


def por_dia(julgadas: list, por_id: dict, regra: dict, btc: dict[str, float], hoje: date) -> list[dict]:
    dias: dict[str, list] = {}
    for o in julgadas:
        if original(o, por_id) == o["id"]:           # o mesmo fato em cinco sites conta uma vez
            dias.setdefault(o["julgada_em"][:10], []).append(o)
    saida = []
    for d in sorted(k for k in dias if k < hoje.isoformat()):
        seguinte = (date.fromisoformat(d) + timedelta(days=1)).isoformat()
        saida.append({"dia": d, "humor": humor(dias[d], regra), "btc_seguinte": btc.get(seguinte),
                      **_contar(dias[d])})
    return saida


def placar(dias: list[dict]) -> dict:
    """Quantas vezes o humor apontou o lado certo, contra apostar sempre no lado mais comum."""
    v = [(d["humor"] > 0, d["btc_seguinte"] > 0) for d in dias
         if d["humor"] and d["btc_seguinte"] is not None]
    subiu = sum(b for _, b in v)
    return {"dias": len(v), "acertos": sum(a == b for a, b in v), "sempre_igual": max(subiu, len(v) - subiu)}


def montar(b: Banco, cfg: dict, agora: datetime, ia: dict, fontes: dict[str, str]) -> dict:
    todas = b.recentes(agora - timedelta(days=4000))
    julgadas = [o for o in todas if o["relevancia"]]
    por_id = {o["id"]: o for o in julgadas}
    ontem, corte = iso(agora - timedelta(hours=24)), iso(agora - timedelta(days=DIAS_NA_LISTA))
    velha = iso(agora - timedelta(hours=cfg["ia"]["validade_h"]))

    repetidas: dict[int, list] = {}
    for o in julgadas:
        if (r := original(o, por_id)) != o["id"]:
            repetidas.setdefault(r, []).append({"fonte": o["fonte"], "link": o["link"]})

    itens = []
    for o in todas:
        esperando = not o["relevancia"]
        if o["publicada_em"] < corte or o["relevancia"] == "nenhuma":
            continue
        if esperando and (o["publicada_em"] < velha or o["vista_em"] < velha):
            continue
        if not esperando and original(o, por_id) != o["id"]:
            continue
        itens.append({
            "id": o["id"], "fonte": o["fonte"], "link": o["link"], "publicada": o["publicada_em"],
            "titulo": o["titulo_pt"] or o["titulo"], "original": o["titulo"],
            "relevancia": o["relevancia"], "efeito": o["efeito"],
            "ativos": json.loads(o["ativos"]) if o["ativos"] else [],
            "observacao": o["observacao"], "tambem": repetidas.get(o["id"], [])[:6]})

    dia = [o for o in julgadas if o["publicada_em"] >= ontem and original(o, por_id) == o["id"]]
    p, dias = b.ultimo_panorama(), por_dia(julgadas, por_id, cfg["humor"], b.btc(), agora.date())
    return {
        "gerado_em": iso(agora), "ia": ia,
        "fontes": [{"nome": f["nome"], "erro": f["nome"] in fontes,
                    "em_24h": sum(o["fonte"] == f["nome"] and o["publicada_em"] >= ontem for o in todas)}
                   for f in cfg["fonte"]],
        "panorama": {"em": p["em"], "texto": p["texto"]} if p else None,
        "hoje": {"humor": humor(dia, cfg["humor"]), "lidas": sum(o["publicada_em"] >= ontem for o in todas),
                 **_contar(dia)},
        "itens": itens[:MAXIMO_NA_LISTA], "dias": dias[-365:], "placar": placar(dias)}
