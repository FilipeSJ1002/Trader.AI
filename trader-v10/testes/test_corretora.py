"""A porta da testnet: endereço, resposta perdida e recusa."""
import json
from decimal import Decimal as D
from types import SimpleNamespace as N

import pytest
import requests
from binance.exceptions import BinanceAPIException

from v10 import corretora
from v10.corretora import CorretoraIndisponivel, OrdemRecusada, Testnet
from v10.ordens import Ordem

O = Ordem("ETHUSDT", "VENDA", D("0.020"), 60.0, True)


def erro(codigo, http=400, texto=None):
    t = texto or json.dumps({"code": codigo, "msg": "x"})
    return BinanceAPIException(N(text=t, request=None), http, t)


@pytest.fixture
def t(monkeypatch):
    monkeypatch.setattr(corretora.time, "sleep", lambda s: None)
    x = object.__new__(Testnet)
    x.envios, x.resposta, x.consulta = [], None, {"status": "FILLED", "executedQty": "0.020",
                                                  "avgPrice": "3000"}

    def criar(**p):
        x.envios.append(p)
        if x.resposta:
            raise x.resposta

    def ver(**p):
        assert p["origClientOrderId"] == x.envios[0]["newClientOrderId"]
        if isinstance(x.consulta, Exception):
            raise x.consulta
        return x.consulta
    x._api = N(futures_create_order=criar, futures_get_order=ver)
    return x


def test_envia_uma_vez_e_confirma(t):
    e = t.enviar(O, "id-1")
    assert (e.quantidade, e.preco_medio) == (D("0.020"), 3000.0)
    (p,) = t.envios
    assert (p["side"], p["quantity"], p["reduceOnly"]) == ("SELL", "0.020", "true")


@pytest.mark.parametrize("resposta", [
    requests.ReadTimeout(), requests.ConnectionError(), erro(-1007, 408), erro(-1000, 503),
    erro(0, 502, "<html>Bad Gateway</html>"), erro(-4116)])
def test_resposta_perdida_pergunta_em_vez_de_reenviar(t, resposta):
    t.resposta = resposta
    assert t.enviar(O, "id-1").quantidade == D("0.020")
    assert len(t.envios) == 1


def test_resposta_perdida_e_ordem_nao_aparece(t):
    t.resposta, t.consulta = requests.ReadTimeout(), erro(-2013)
    with pytest.raises(CorretoraIndisponivel, match="não confirmada"):
        t.enviar(O, "id-1")
    assert len(t.envios) == 1


@pytest.mark.parametrize("codigo", [-1111, -2019, -4164, -2015])
def test_recusa_clara(t, codigo):
    t.resposta = erro(codigo)
    with pytest.raises(OrdemRecusada, match=str(codigo)):
        t.enviar(O, "id-1")


def test_nao_aceita_endereco_que_nao_seja_o_da_testnet(monkeypatch):
    import binance.client
    monkeypatch.setenv("BINANCE_FUTURES_API_KEY", "x")
    monkeypatch.setenv("BINANCE_FUTURES_SECRET_KEY", "x")
    monkeypatch.setattr(binance.client.Client, "FUTURES_TESTNET_URL", "https://fapi.binance.com/fapi")
    with pytest.raises(CorretoraIndisponivel, match="testnet"):
        Testnet()


def test_preparar_junta_as_moedas_que_ainda_tem_posicao():
    x = object.__new__(Testnet)

    def margem(symbol, **p):
        raise erro({"BTCUSDT": -4048, "ETHUSDT": -4048, "SOLUSDT": -4046}[symbol])

    def alavancagem(symbol, leverage):
        if symbol == "SOLUSDT":
            raise requests.ReadTimeout()
        assert leverage == 1
    x._api = N(futures_change_margin_type=margem, futures_change_leverage=alavancagem)
    a, b = x.preparar(["BTCUSDT", "ETHUSDT", "SOLUSDT"])
    assert "SOLUSDT" in a and b.endswith("BTCUSDT, ETHUSDT")


@pytest.mark.parametrize("erro_do_pc", [-1.5, 0.0, 1.5])
@pytest.mark.parametrize("ida, volta, quedas", [(0.2, 0.2, 0), (6.0, 0.2, 0), (0.2, 1.5, 0), (0.2, 0.2, 2)])
def test_hora_nunca_sai_adiantada(monkeypatch, erro_do_pc, ida, volta, quedas):
    """29/12/2026: conexão lenta entrou na conta e a corretora recusou por -1021."""
    certo = [1_800_000_000.0]
    monkeypatch.setattr(corretora.time, "time", lambda: certo[0] + erro_do_pc)
    monkeypatch.setattr(corretora.time, "sleep", lambda s: certo.__setitem__(0, certo[0] + s))
    faltam = [quedas]

    class Api:
        def __init__(self, *a, **k): self.timestamp_offset = 0
        def _create_futures_api_uri(self, _): return corretora.ENDERECO
        def futures_get_position_mode(self): return {"dualSidePosition": False}

        def futures_time(self):
            certo[0] += ida
            if faltam[0]:
                faltam[0] -= 1
                raise requests.ConnectionError()
            carimbo = int(certo[0] * 1000)
            certo[0] += volta
            return {"serverTime": carimbo}
    monkeypatch.setattr("binance.client.Client", Api)
    monkeypatch.setenv("BINANCE_FUTURES_API_KEY", "x")
    monkeypatch.setenv("BINANCE_FUTURES_SECRET_KEY", "x")
    t = Testnet()
    adianto = corretora.time.time() * 1000 + t._api.timestamp_offset - certo[0] * 1000
    assert -5000 < adianto <= 1                       # em ms, contra a hora certa
