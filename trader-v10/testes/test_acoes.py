"""O robô de ações: conta certa, uma conferência por pregão e parada quando algo está estranho."""
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from acoes import __main__ as robo
from acoes import conta
from acoes.cotacao import Cotacao, interpretar

CFG = robo.ler_config()
C = CFG["custos"]


def utc(s):
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


def cot(preco, quando="2026-12-30T15:00", atraso_min=1, **k):
    em = utc(quando) - timedelta(minutes=atraso_min)
    d = date.fromisoformat(quando[:10])
    return Cotacao(preco, em, em.date(), utc(f"{d}T14:30"), utc(f"{d}T21:00"), **k)


def decisao(dia="2026-12-30", freio=None, momentum=None):
    return {dia: {"freio": freio or {"SPY": 0.6}, "momentum": momentum or {"EWY": 0.5, "XLE": 0.5}, "segurar_spy": {"SPY": 1.0}}}


def precos(quando="2026-12-30T15:00", spy=100.0, ewy=50.0, xle=20.0, **k):
    return {a: cot(p, quando, **k) for a, p in (("SPY", spy), ("EWY", ewy), ("XLE", xle))}


def novo(tmp_path):
    return robo.ler_estado(tmp_path / "nao_existe.json")


def test_taxa_igual_aos_exemplos_da_binance():
    assert conta.taxa(200, C) == 0.17                 # 0,10 fica abaixo do mínimo
    assert conta.taxa(1000, C) == 0.50
    assert conta.taxa(1001, C) == 0.51                # arredonda para cima


def test_compra_e_venda_fecham_na_mao():
    o = conta.ajustar([], {"SPY": 0.6}, {"SPY": 100.0}, 1000.0, "2026-12-30", 0.05, C)
    assert len(o) == 1 and o[0]["caixa"] == -600 and o[0]["taxa"] == 0.30
    assert o[0]["qtd"] == pytest.approx((600 - 0.30) / 100.01)
    assert conta.valor(o, 1000.0, {"SPY": 100.0}) == pytest.approx(400 + 599.70 / 1.0001)
    v = conta.ajustar(o, {}, {"SPY": 110.0}, 1000.0, "2026-12-31", 0.05, C)
    bruto = o[0]["qtd"] * 110 * 0.9999
    assert v[0]["caixa"] == pytest.approx(bruto - conta.taxa(bruto, C)) and conta.posicao(o + v) == {}


def test_dentro_da_faixa_nao_negocia_e_caixa_nunca_fica_negativo():
    o = conta.ajustar([], {"EWY": 1 / 3, "XLE": 1 / 3, "SPY": 1 / 3}, {"EWY": 7.0, "XLE": 11.0, "SPY": 13.0}, 1000.0, "2026-12-30", 0.05, C)
    assert len(o) == 3 and conta.caixa(o, 1000.0) >= -1e-9
    assert conta.ajustar(o, {"EWY": 0.30, "XLE": 0.36, "SPY": 1 / 3}, {"EWY": 7.0, "XLE": 11.0, "SPY": 13.0}, 1000.0, "2026-12-31", 0.05, C) == []
    troca = conta.ajustar(o, {"GLD": 1 / 3, "XLE": 1 / 3, "SPY": 1 / 3}, {"EWY": 7.0, "XLE": 11.0, "SPY": 13.0, "GLD": 90.0}, 1000.0, "2026-12-31", 0.05, C)
    assert [x["tipo"] for x in troca] == ["venda", "compra"] and conta.caixa(o + troca, 1000.0) >= -1e-9


def test_dividendo_so_para_quem_tinha_na_vespera_e_uma_vez():
    l = [{"pregao": "2026-12-30", "tipo": "compra", "ativo": "SPY", "qtd": 10.0, "caixa": -1000.0, "preco": 100.0, "taxa": 0.0}]
    q = {"SPY": cot(100, "2027-01-04T15:00", dividendos={date(2026, 12, 30): 9.0, date(2027, 1, 4): 2.0, date(2027, 1, 8): 5.0})}
    n = conta.eventos(l, q, date(2027, 1, 4), C)
    assert [(x["pregao"], x["caixa"]) for x in n] == [("2027-01-04", pytest.approx(14.0))]        # 10 x 2 menos 30%
    assert conta.eventos(l + n, q, date(2027, 1, 4), C) == []


def test_desdobramento_nao_muda_o_valor():
    l = [{"pregao": "2026-12-30", "tipo": "compra", "ativo": "SPY", "qtd": 10.0, "caixa": -1000.0, "preco": 100.0, "taxa": 0.0}]
    n = conta.eventos(l, {"SPY": cot(25, "2027-01-04T15:00", desdobramentos={date(2027, 1, 4): 4.0})}, date(2027, 1, 4), C)
    assert conta.valor(l + n, 1000.0, {"SPY": 25.0}) == pytest.approx(1000.0)


def test_uma_conferencia_por_pregao(tmp_path):
    e = novo(tmp_path)
    robo.passo(e, decisao(), precos(), utc("2026-12-30T15:00"), CFG)
    n = {k: len(v) for k, v in e["contas"].items()}
    assert n == {"freio": 1, "momentum": 2, "segurar_spy": 1} and len(e["leituras"]) == 1
    robo.passo(e, decisao(freio={"SPY": 0.1}), precos("2026-12-30T16:00", spy=105), utc("2026-12-30T16:00"), CFG)
    assert {k: len(v) for k, v in e["contas"].items()} == n and len(e["leituras"]) == 2
    robo.passo(e, decisao("2026-12-31", freio={"SPY": 0.1}), precos("2026-12-31T15:00", spy=105), utc("2026-12-31T15:00"), CFG)
    assert e["contas"]["freio"][-1]["tipo"] == "venda" and len(e["contas"]["segurar_spy"]) == 1


@pytest.mark.parametrize("agora, q", [
    ("2026-12-30T14:00", precos("2026-12-30T14:00")),                     # antes de abrir
    ("2026-12-30T21:30", precos("2026-12-30T21:30")),                     # depois de fechar
    ("2026-12-30T16:00", precos("2026-12-30T16:00", atraso_min=60)),      # feriado ou preço parado
])
def test_fora_do_pregao_nao_negocia(tmp_path, agora, q):
    e = novo(tmp_path)
    robo.passo(e, decisao(), q, utc(agora), CFG)
    assert not any(e["contas"].values()) and e["leituras"] == []


def test_fechamento_e_anotado_uma_vez(tmp_path):
    e = novo(tmp_path)
    robo.passo(e, decisao(), precos(), utc("2026-12-30T15:00"), CFG)
    fim = {a: Cotacao(p, utc("2026-12-30T21:00"), date(2026, 12, 30), utc("2026-12-30T14:30"), utc("2026-12-30T21:00"))
           for a, p in (("SPY", 101.0), ("EWY", 50.0), ("XLE", 20.0))}
    for h in ("21:35", "22:35"):
        robo.passo(e, decisao(), fim, utc(f"2026-12-30T{h}"), CFG)
    assert [x[0] for x in e["leituras"]] == ["2026-12-30T14:59:00Z", "2026-12-30T21:00:00Z"]


def test_decisao_velha_ou_futura_nao_vale(tmp_path):
    for dia in ("2026-12-25", "2026-12-31"):
        e = novo(tmp_path)
        _, problema = robo.passo(e, decisao(dia), precos(), utc("2026-12-30T15:00"), CFG)
        assert "sem decisão" in problema and not any(e["contas"].values())


def test_salto_de_preco_espera_um_pregao(tmp_path):
    e = novo(tmp_path)
    robo.passo(e, decisao(), precos(), utc("2026-12-30T15:00"), CFG)
    for h in ("15:00", "16:00"):
        with pytest.raises(robo.Parada, match="desdobramento"):
            robo.passo(e, decisao(), precos(f"2026-12-31T{h}", spy=50), utc(f"2026-12-31T{h}"), CFG)
    assert len(e["leituras"]) == 1
    robo.passo(e, decisao("2027-01-04"), precos("2027-01-04T15:00", spy=50), utc("2027-01-04T15:00"), CFG)
    assert len(e["leituras"]) == 2


def test_rodada_inteira_grava_envia_e_nao_repete(tmp_path):
    cab = "dia,estrategia,gravado_em_utc,atraso_h,SPY,EWY,XLE\n"
    (tmp_path / "d.csv").write_text(cab + "".join(f"2026-12-30,{k},x,0.2,{w}\n" for k, w in (
        ("freio", "0.6,0.0,0.0"), ("momentum", "0.0,0.5,0.5"), ("segurar_spy", "1.0,0.0,0.0"), ("segurar_cesta", "0.3,0.3,0.3"))))
    (tmp_path / "acoes_config.json").write_text(json.dumps({"decisoes": str(tmp_path / "d.csv")}))
    (tmp_path / "painel.json").write_text(json.dumps({"url": "https://x", "chave": "k"}))
    idas = []
    pega = lambda ativos: {a: q for a, q in precos().items() if a in ativos}
    for _ in range(2):
        assert robo.rodar(tmp_path, utc("2026-12-30T15:00"), pega, lambda *a: idas.append(a)) == 0
    (_, _, tipo, d), = idas
    json.dumps(d, allow_nan=False)
    assert tipo == "acoes" and [c["id"] for c in d["contas"]] == list(robo.CONTAS)
    assert d["contas"][0]["posicao"]["SPY"] == pytest.approx(0.6, abs=0.001) and len(d["lancamentos"]) == 4


def test_estado_estragado_nao_e_recriado(tmp_path):
    (tmp_path / "acoes.json").write_text("{lixo")
    assert robo.rodar(tmp_path, utc("2026-12-30T15:00"), lambda a: pytest.fail("não devia buscar")) == 1
    assert (tmp_path / "acoes.json").read_text() == "{lixo"


def test_le_a_resposta_do_yahoo():
    r = {"meta": {"regularMarketPrice": 736.27, "regularMarketTime": 1798578000, "gmtoffset": -18000,
                  "currentTradingPeriod": {"regular": {"start": 1798554600, "end": 1798578000}}},
         "events": {"dividends": {"1": {"amount": 2.337, "date": 1797604200}}}}
    q = interpretar(r)
    assert q.pregao == date(2026, 12, 29) and q.em == q.fecha == utc("2026-12-29T21:00")
    assert q.dividendos == {date(2026, 12, 18): 2.337} and not q.aberta(q.fecha, 20)


def test_nao_existe_caminho_para_enviar_ordem():
    texto = "".join(p.read_text(encoding="utf-8") for p in (robo.RAIZ / "acoes").glob("*.py")).lower()
    for proibido in ("binance", "api_key", "secret", "hmac", 'method="post"', "v10.corretora"):
        assert proibido not in texto
