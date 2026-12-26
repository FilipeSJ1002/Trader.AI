"""Etapa 3: do peso à ordem."""
from decimal import Decimal as D

import pandas as pd
import pytest

from v10.ordens import aplicar, planejar, quantidade_alvo

REGRAS = {"XRPUSDT": {"minimo": "5", "passo": "0.1"}, "BTCUSDT": {"minimo": "50", "passo": "0.001"}}
PRECOS = pd.Series({"XRPUSDT": 2.0, "BTCUSDT": 50_000.0})


def plano(pesos, posicao=None, capital=1000):
    return planejar(pd.Series(pesos), posicao or {}, PRECOS, capital, REGRAS)


def test_quantidade_sem_sujeira_de_float():
    q = quantidade_alvo(0.5633, 2000, 2.0, "0.1")
    assert str(q) == "563.3"


def test_aceita_numero_do_numpy():
    f = PRECOS.to_numpy().dtype.type
    assert quantidade_alvo(f(0.5633), f(2000), f(2.0), "0.1") == D("563.3")


def test_arredonda_em_direcao_a_zero():
    assert quantidade_alvo(0.1, 1000, 30_000, "0.001") == D("0.003")
    assert quantidade_alvo(-0.1, 1000, 30_000, "0.001") == D("-0.003")


def test_so_a_diferenca():
    (o,) = plano({"XRPUSDT": 0.2}, {"XRPUSDT": D("60")})
    assert (o.lado, o.quantidade, o.so_reduz) == ("COMPRA", D("40"), False)


def test_abaixo_do_minimo_espera():
    assert plano({"XRPUSDT": 0.2}, {"XRPUSDT": D("98")}) == []
    assert plano({"BTCUSDT": 0.04}) == []


def test_encerrar_dispensa_o_minimo():
    (o,) = plano({"XRPUSDT": 0.0}, {"XRPUSDT": D("1.5")})
    assert (o.lado, o.quantidade, o.so_reduz) == ("VENDA", D("1.5"), True)


def test_virar_de_comprado_para_vendido():
    o = plano({"XRPUSDT": -0.1}, {"XRPUSDT": D("50")})
    assert (o[0].lado, o[0].quantidade, o[0].so_reduz) == ("VENDA", D("100"), False)
    assert aplicar({"XRPUSDT": D("50")}, o) == {"XRPUSDT": D("-50")}


def test_repetir_nao_gera_ordem_nova():
    pesos = {"XRPUSDT": 0.37, "BTCUSDT": -0.4}
    pos = aplicar({}, plano(pesos))
    assert plano(pesos, pos) == []


def test_vende_antes_de_comprar():
    assert [o.lado for o in plano({"BTCUSDT": 0.4, "XRPUSDT": -0.4})] == ["VENDA", "COMPRA"]


@pytest.mark.parametrize("peso", [float("nan")])
def test_peso_invalido_nao_vira_ordem(peso):
    with pytest.raises(ValueError):
        plano({"XRPUSDT": peso})
