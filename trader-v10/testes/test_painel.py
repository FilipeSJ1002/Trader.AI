"""O resumo do site: contas certas, e nenhuma falha daqui chega ao robô."""
import json

import numpy as np
import pandas as pd
import pytest

from testes.falsa import ATIVOS, Falsa
from v10 import agendado, executor, painel
from v10.carteira import apurar
from v10.mercado import Mercado

T = pd.Timestamp


def leituras(*linhas):
    return pd.DataFrame([(T(a), b, c) for a, b, c in linhas],
                        columns=["em_utc", "patrimonio", "movido"])


def test_executado_vai_da_primeira_leitura_de_um_dia_a_do_seguinte():
    d = painel.executado_por_dia(leituras(
        ("2026-12-26 01:44", 1000, 0), ("2026-12-26 12:15", 900, 0),
        ("2026-12-27 00:15", 1100, 0), ("2026-12-28 09:15", 1210, 0)))
    assert d.retorno.round(9).tolist() == [0.1, 0.1]
    assert d.atraso_h.tolist() == [0.25, 9.25]


def test_deposito_nao_vira_lucro():
    d = painel.executado_por_dia(leituras(
        ("2026-12-26 01:00", 1000, 0), ("2026-12-26 05:15", 1500, 500),
        ("2026-12-27 00:15", 1650, 0)))
    assert d.retorno.iloc[0] == pytest.approx(0.1)


def test_buraco_de_dias_nao_e_comparado_com_um_dia():
    d = painel.executado_por_dia(leituras(
        ("2026-12-26 01:00", 1000, 0), ("2026-12-29 00:15", 1300, 0),
        ("2026-12-30 00:15", 1300, 0)))
    assert [f"{x:%d}" for x in d.index] == ["29"]


def test_dias_seguidos_dentro_do_limite():
    dias = pd.date_range("2026-12-26", periods=5)
    e = pd.DataFrame({"retorno": [0.0, 0.03, -0.03, 0.001, 0.001], "atraso_h": 0.2}, dias)
    c = painel.comparar(e, pd.Series([0.0, 0.0, 0.0, 0.001, 0.001], dias))
    assert c["seguidos"] == 3 and len(c["dias"]) == 5


@pytest.fixture
def registro(ao_vivo, tmp_path, monkeypatch):
    """Dois registros de mentira, sobre preços de verdade."""
    dias = pd.date_range("2026-12-10", "2026-12-20")
    monkeypatch.setattr(painel, "INICIO", dias[0])
    rng, arqs = np.random.default_rng(0), []
    for arq, nomes in (("a.csv", ["v9", "segurar11"]), ("b.csv", ["carteira", "segurar11"])):
        linhas = [{"dia": d, "estrategia": n, "gravado_em_utc": d, "atraso_h": 0.2,
                   **dict(zip(ATIVOS, rng.normal(0, .05, len(ATIVOS))))}
                  for d in dias for n in nomes]
        pd.DataFrame(linhas).to_csv(tmp_path / arq, index=False)
        arqs.append(tmp_path / arq)
    return arqs


def test_retornos_iguais_aos_do_registro_oficial(ao_vivo, registro, tmp_path):
    regs, baixou = painel.ler_registros(registro), []

    def baixar(ativos, agora, dias, exigir_dias):
        baixou.append(dias)
        return Mercado(ao_vivo.fechamento[:"2026-12-19"].iloc[-dias:],
                       ao_vivo.funding[:"2026-12-19"].iloc[-dias:], {})
    for _ in range(3):
        r = painel.retornos_com_cache(regs, tmp_path, T("2026-12-20 05:15"), 0.0007, baixar)
    assert len(baixou) == 1                       # as outras duas vieram do disco
    assert list(r.columns) == ["carteira", "v9", "segurar11"] and len(r) == 10
    certo = apurar(regs["carteira"][:"2026-12-19"], ao_vivo, 0.0007)
    np.testing.assert_allclose(r["carteira"], certo, atol=1e-12)


def test_resumo_completo_e_json_valido(ao_vivo, regras, registro, tmp_path, monkeypatch):
    c = Falsa(ao_vivo.fechamento.loc["2026-12-19"], regras)
    w = pd.Series(0.0, ATIVOS)
    w["ETHUSDT"] = 0.2
    monkeypatch.setattr(executor, "pesos_do_dia", lambda *a, **k: {"carteira": w})
    monkeypatch.setattr(executor, "montar_motores", lambda *a, **k: [])
    for h in range(50):
        agendado.rodar(True, lambda: c, tmp_path, T("2026-12-18 00:15") + pd.Timedelta(hours=h),
                       lambda *a: None, m=ao_vivo)
    (tmp_path / "painel.json").write_text(json.dumps(
        {"url": "https://x", "chave": "k", "registros": [str(p) for p in registro]}))
    enviados = []
    assert painel.publicar(tmp_path, T("2026-12-20 02:15"), lambda: c, lambda *a, **k: ao_vivo
                           .ate_vespera(T("2026-12-20")), lambda *a: enviados.append(a),
                           lambda q, pasta: pd.Series(50_000.0, pd.DatetimeIndex(q)))
    (url, chave, tipo, d), = enviados
    json.dumps(d, allow_nan=False)
    assert (url, tipo) == ("https://x", "vivo") and len(d["patrimonio"]) == 50
    assert d["patrimonio_btc"] == [d["patrimonio"][0][1]] * 50     # BTC parado: valor parado
    assert d["posicao"]["ETH"] == pytest.approx(0.2, abs=0.01)
    assert [x["dia"] for x in d["comparacao"]["dias"]] == ["2026-12-18", "2026-12-19"]
    assert d["registro"]["series"][0]["id"] == "carteira"
    assert d["registro"]["series"][0]["sharpe"] is None       # menos de 30 dias


def test_mesmo_dinheiro_em_btc():
    p = leituras(("2026-12-18 00:15", 1000, 0), ("2026-12-18 01:15", 1010, 0),
                 ("2026-12-18 02:15", 1510, 500), ("2026-12-18 03:15", 1500, 0))
    v = painel.mesmo_em_btc(p, pd.Series([100.0, np.nan, 50.0, 80.0]))
    assert v.iloc[[0, 2, 3]].tolist() == pytest.approx([1000, 1000, 1600])   # 10 BTC, depois 20
    assert np.isnan(v.iloc[1])
    assert painel.mesmo_em_btc(p, pd.Series([np.nan, 1.0, 1.0, 1.0])).isna().all()


def test_preco_do_btc_buscado_uma_vez_e_falha_nao_derruba(tmp_path):
    q = pd.Series(pd.to_datetime(["2026-12-18 00:15:03", "2026-12-18 01:15:03"]))
    pedidos = []

    def cai_no_segundo(t):
        pedidos.append(t)
        if len(pedidos) == 2:
            raise OSError("sem internet")
        return 100.0
    a = painel.precos_btc(q, tmp_path, cai_no_segundo)
    assert a.iloc[0] == 100 and np.isnan(a.iloc[1])
    b = painel.precos_btc(q, tmp_path, lambda t: pedidos.append(t) or 200.0)
    assert b.tolist() == [100, 200] and pedidos == [q[0], q[1], q[1]]
    painel.precos_btc(q, tmp_path, lambda t: pytest.fail("não devia buscar de novo"))


def test_site_fora_do_ar_nao_chega_ao_robo(tmp_path, monkeypatch):
    def cair(*a, **k):
        raise OSError("fora do ar")
    monkeypatch.setattr(painel, "publicar", cair)
    painel.publicar_sem_falhar(tmp_path)
    assert "fora do ar" in (tmp_path / "painel_envio.json").read_text(encoding="utf-8")


def test_sem_configuracao_nao_faz_nada(tmp_path):
    assert painel.publicar(tmp_path) is False
    painel.publicar_sem_falhar(tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_nao_envia_sem_criptografia():
    with pytest.raises(ValueError, match="https"):
        painel.enviar("http://exemplo.com", "k", "vivo", {})
