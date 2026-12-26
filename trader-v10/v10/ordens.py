# -*- coding: utf-8 -*-
"""
v10/ordens.py — do peso desejado à lista de ordens
===================================================

Só PLANEJA. Nada aqui fala com a corretora.

Quantidades em Decimal: em 04/09/2026 a V9 mandou 563.3000000000001 XRP e a
corretora recusou (APIError -1111). Float não representa 563,3.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal

import pandas as pd


@dataclass(frozen=True)
class Ordem:
    ativo: str
    lado: str                 # "COMPRA" ou "VENDA"
    quantidade: Decimal
    valor: float              # em dólar
    so_reduz: bool            # encerra posição: dispensa o valor mínimo


def quantidade_alvo(peso: float, capital: float, preco: float, passo: str) -> Decimal:
    """Arredonda SEMPRE em direção a zero: nunca fica maior que o pedido."""
    p = Decimal(passo).normalize()
    # O 1e-9 protege do 0,29999999999 que era para ser 0,3. O float() tira o tipo
    # do numpy, cujo repr é o texto "np.float64(0.3)".
    bruto = Decimal(repr(float(abs(peso) * capital / preco + 1e-9 * float(p))))
    q = (bruto / p).to_integral_value(rounding=ROUND_DOWN) * p
    return q if peso >= 0 else -q


def planejar(pesos: pd.Series, posicao: dict[str, Decimal], precos: pd.Series,
             capital: float, regras: dict[str, dict[str, str]]) -> list[Ordem]:
    """
    Só a diferença entre o que se tem e o que se quer.

    Diferença abaixo do valor mínimo fica para depois: a posição continua como
    está, e a ordem sai quando o desvio acumular o bastante. A exceção é
    encerrar, que a corretora aceita em qualquer tamanho.
    """
    if capital <= 0:
        raise ValueError("capital precisa ser positivo")
    ordens = []
    for a, peso in pesos.items():
        if not (pd.notna(peso) and pd.notna(precos[a]) and precos[a] > 0):
            raise ValueError(f"{a}: peso ou preço inválido")
        alvo = quantidade_alvo(float(peso), capital, float(precos[a]), regras[a]["passo"])
        tem = posicao.get(a, Decimal(0))
        falta = alvo - tem
        if falta == 0:
            continue
        valor, encerra = float(abs(falta)) * float(precos[a]), alvo == 0
        if valor < float(regras[a]["minimo"]) and not encerra:
            continue
        ordens.append(Ordem(a, "COMPRA" if falta > 0 else "VENDA", abs(falta),
                            valor, encerra))
    # Primeiro o que diminui posição: libera margem para o que aumenta.
    def aumenta(o: Ordem) -> bool:
        tem = posicao.get(o.ativo, Decimal(0))
        return abs(tem + (o.quantidade if o.lado == "COMPRA" else -o.quantidade)) > abs(tem)
    return sorted(ordens, key=lambda o: (aumenta(o), o.lado != "VENDA", o.ativo))


def aplicar(posicao: dict[str, Decimal], ordens: list[Ordem]) -> dict[str, Decimal]:
    nova = dict(posicao)
    for o in ordens:
        nova[o.ativo] = nova.get(o.ativo, Decimal(0)) + (
            o.quantidade if o.lado == "COMPRA" else -o.quantidade)
    return {a: q for a, q in nova.items() if q != 0}
