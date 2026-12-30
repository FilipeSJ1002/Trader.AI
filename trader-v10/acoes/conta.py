# -*- coding: utf-8 -*-
"""
acoes/conta.py — a conta fictícia
==================================

Tudo sai de uma lista de lançamentos (compra, venda, dividendo, desdobramento).
Caixa e posição são sempre a soma dela, então o saldo pode ser refeito à mão.
"""
from __future__ import annotations

import math
from datetime import date


def caixa(lanc: list[dict], capital: float) -> float:
    return capital + sum(x["caixa"] for x in lanc)


def posicao(lanc: list[dict], antes_de: str | None = None) -> dict[str, float]:
    p: dict[str, float] = {}
    for x in lanc:
        if antes_de is None or x["pregao"] < antes_de:
            p[x["ativo"]] = p.get(x["ativo"], 0.0) + x["qtd"]
    return {a: q for a, q in p.items() if q > 1e-9}


def valor(lanc: list[dict], capital: float, preco: dict[str, float]) -> float:
    return caixa(lanc, capital) + sum(q * preco[a] for a, q in posicao(lanc).items())


def taxa(bruto: float, c: dict) -> float:
    """O maior entre o percentual, arredondado para cima no centavo, e o mínimo."""
    return max(math.ceil(round(bruto * c["taxa"] * 100, 6)) / 100, c["taxa_minima"])


def eventos(lanc: list[dict], cot: dict, ate: date, c: dict) -> list[dict]:
    """Dividendos e desdobramentos que faltam lançar. Vale quem tinha a ação na véspera."""
    feitos = {(x["tipo"], x["ativo"], x["pregao"]) for x in lanc}
    lista = [("desdobramento", a, d, v) for a, q in cot.items() for d, v in q.desdobramentos.items()]
    lista += [("dividendo", a, d, v) for a, q in cot.items() for d, v in q.dividendos.items()]
    novos: list[dict] = []
    for tipo, a, d, v in sorted(lista, key=lambda e: (e[2], e[0])):
        dia = d.isoformat()
        q = posicao(lanc + novos, antes_de=dia).get(a, 0.0)
        if d > ate or not q or (tipo, a, dia) in feitos:
            continue
        novos.append({"pregao": dia, "tipo": tipo, "ativo": a,
                      "qtd": q * (v - 1) if tipo == "desdobramento" else 0.0,
                      "caixa": q * v * (1 - c["imposto_dividendo"]) if tipo == "dividendo" else 0.0,
                      "preco": v, "taxa": 0.0})
    return novos


def ajustar(lanc: list[dict], meta: dict[str, float], preco: dict[str, float], capital: float,
            pregao: str, faixa: float, c: dict) -> list[dict]:
    """Ordens a mercado que levam a conta à meta. Vende antes, para ter caixa."""
    tem, total, livre = posicao(lanc), valor(lanc, capital, preco), caixa(lanc, capital)
    falta = {a: meta.get(a, 0.0) - tem.get(a, 0.0) * preco[a] / total for a in {*tem, *meta}}
    mexe = {a: d for a, d in falta.items()
            if abs(d) > faixa or (meta.get(a, 0.0) == 0 and tem.get(a, 0.0) > 0)}
    ordens = []
    for a, d in sorted(mexe.items(), key=lambda e: (e[1], e[0])):
        if d < 0:
            p = preco[a] * (1 - c["meio_spread"])
            q = tem[a] if meta.get(a, 0.0) == 0 else min(tem[a], -d * total / preco[a])
            bruto = q * p
            if bruto < c["ordem_minima"]:
                continue
            t = taxa(bruto, c)
            livre += bruto - t
            ordens.append({"tipo": "venda", "ativo": a, "qtd": -q, "caixa": bruto - t, "preco": p, "taxa": t})
        else:
            p, bruto = preco[a] * (1 + c["meio_spread"]), min(d * total, livre)
            if bruto < c["ordem_minima"]:
                continue
            t = taxa(bruto, c)
            livre -= bruto
            ordens.append({"tipo": "compra", "ativo": a, "qtd": (bruto - t) / p, "caixa": -bruto, "preco": p, "taxa": t})
    return [{"pregao": pregao, **o} for o in ordens]
