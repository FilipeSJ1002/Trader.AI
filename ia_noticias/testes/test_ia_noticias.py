# -*- coding: utf-8 -*-
import numpy as np
import pandas as pd
import pytest

from ia_noticias import dados, finbert, medida, modelos, testar

T = pd.Timestamp


def minutos(ini="2021-01-01", dias=60, semente=1):
    i = pd.date_range(ini, periods=dias * 1440, freq="min")
    return pd.Series(100 * np.exp(np.random.default_rng(semente).normal(0, 1e-3, len(i)).cumsum()), index=i)


def test_hora_do_ira_no_inverno_no_verao_e_ambigua():
    r = dados.do_ira(pd.Series(["2024-01-11 00:15:00", "2022-09-15 11:13:00", "2022-09-21 23:30:00"]))
    assert r[0] == T("2024-01-10 20:45") and r[1] == T("2022-09-15 06:43") and pd.isna(r[2])


def test_mesma_noticia_vale_a_hora_mais_tarde_e_repeticao_antiga_nao_conta():
    d = pd.DataFrame({"t": [T("2021-01-01 10:00"), T("2021-01-01 15:00"), T("2021-03-01 10:00"), T("2021-01-05")],
                      "titulo": ["Bitcoin sobe!", "bitcoin sobe", "Bitcoin sobe", ""], "url": ["", "", None, "https://a.b/c"]})
    r = dados.limpar(d)
    assert len(r) == 1 and r.t[0] == T("2021-01-01 15:00")


def test_mesmo_endereco_com_titulo_trocado_e_uma_so():
    d = pd.DataFrame({"t": [T("2021-01-01 10:00"), T("2021-01-01 11:00")], "titulo": ["um", "dois"],
                      "url": ["https://www.a.b/c/?x=1", "http://a.b/c"]})
    r = dados.limpar(d)
    assert len(r) == 1 and r.t[0] == T("2021-01-01 11:00")


def base_cv(tmp_path, linhas):
    (tmp_path / "cryptovision").mkdir()
    pd.DataFrame(linhas, columns=["URL", "Title", "Date Time"]).to_csv(tmp_path / "cryptovision/CryptoDataSet.csv", index=False)


def test_corte_das_23h_cryptopanic_e_teste_trancado(tmp_path):
    base_cv(tmp_path, [["https://a.com/1", "um", "2023-05-01 22:59:00+00:00"], ["https://a.com/2", "dois", "2023-05-01 23:00:00+00:00"],
                       ["https://cryptopanic.com/3", "tres", "2023-05-01 10:00:00+00:00"],
                       ["https://a.com/4", "quatro", "2023-12-31 23:00:00+00:00"], ["https://a.com/5", "cinco", "2024-06-01 10:00:00+00:00"]])
    r = dados.noticias("livre", pasta=tmp_path)
    assert r.n.tolist() == ["um", "dois"] and r.dia.tolist() == [T("2023-05-01"), T("2023-05-02")]
    assert len(dados.noticias("livre", abrir_teste=True, pasta=tmp_path)) == 4


def test_retorno_e_do_dia_seguinte_e_pistas_nao_veem_o_futuro():
    m = minutos(); x = dados.tabela_de_precos(m); d = T("2021-02-10")
    assert x.retorno[d] == pytest.approx(m[T("2021-02-12 00:05")] / m[T("2021-02-11 00:05")] - 1)
    assert x.ret1[d] == pytest.approx(m[T("2021-02-11")] / m[T("2021-02-10")] - 1)
    n = m.copy(); n[n.index > T("2021-02-11 00:00")] *= 3
    pistas = x.columns.drop("retorno")
    pd.testing.assert_series_equal(dados.tabela_de_precos(n).loc[d, pistas], x.loc[d, pistas])


def test_preco_da_validacao_nao_encosta_no_teste():
    ultimo = dados.dias_da_parte("validacao")[-1]
    assert ultimo + 2 * dados.DIA + pd.Timedelta(minutes=5) < dados.FIM_LIVRE
    assert dados.dias_da_parte("treino")[-1] + 2 * dados.DIA < dados.dias_da_parte("validacao")[0] + dados.DIA


def test_custo_de_entrar_virar_e_sair():
    assert medida.custos(np.array([0, 1, 1, -1, 0])) == pytest.approx(np.array([0, 1, 0, 2, 1]) * 0.0004)
    assert medida.custos(np.array([1.0])) == pytest.approx([0.0008])


def test_so_acompanhar_o_mercado_nao_vale_como_acerto():
    i = pd.date_range("2021-01-01", periods=300)
    r = pd.Series(np.random.default_rng(0).normal(0.01, 0.02, 300), index=i)
    a = medida.avaliar(pd.Series(1, index=i), r)
    assert a["liquido_total_%"] > 100 and a["t"] <= 0


def conjunto(ligado: bool, dias=500, semente=3):
    g = np.random.default_rng(semente); i = pd.date_range("2021-01-01", periods=dias)
    r = pd.Series(g.normal(0, 0.03, dias), index=i); y = dados.classes(r, 0.012)
    dica = {1: "adoption", 0: "report", -1: "hack"}
    vocab = [f"palavra{chr(97 + a)}{chr(97 + b)}" for a in range(8) for b in range(8)]
    n = [(d, " ".join(g.choice(vocab, 5)) + (" " + dica[y[d]] if ligado and g.random() < .3 else "")) for d in i for _ in range(12)]
    return pd.DataFrame(n, columns=["dia", "n"]), y, r


@pytest.mark.parametrize("ligado", [True, False])
def test_acha_sinal_plantado_e_nao_inventa_quando_nao_ha(ligado):
    n, y, r = conjunto(ligado); treino, prova = y.index[:350], y.index[352:]
    p, _ = modelos.Texto(n, treino).prever(y[treino], prova, 10.0)
    a = medida.avaliar(modelos.posicao(p, prova), r)
    assert (a["t"] > 4 and a["acaso_ganha_%"] < 1) if ligado else a["t"] < 2.5


def test_palavras_saem_so_do_treino_e_dia_sem_noticia_e_neutro():
    n, y, _ = conjunto(True, 100); treino = y.index[:70]
    n = pd.concat([n[n.dia < y.index[95]], pd.DataFrame({"dia": [y.index[90]] * 20, "n": ["inedita"] * 20})])
    t = modelos.Texto(n, treino); p, _ = t.prever(y[treino], y.index[90:], 1.0)
    assert "inedita" not in t.v.vocabulary_
    assert modelos.posicao(p, y.index[90:]).iloc[-1] == 0


def test_sentimento_segue_os_nomes_das_classes_e_nao_a_ordem():
    p = np.array([[.7, .1, .2]])
    assert finbert.sentimento(p, {0: "positive", 1: "negative", 2: "neutral"})[0] == pytest.approx(.6)
    assert finbert.sentimento(p, {0: "neutral", 1: "Positive", 2: "Negative"})[0] == pytest.approx(-.1)


def test_media_do_dia_nao_depende_da_quantidade_e_falta_de_nota_e_erro():
    d1, d2 = T("2021-01-01"), T("2021-01-02")
    n = pd.DataFrame({"titulo": ["a", "b", "a"], "dia": [d1, d1, d2]}); g = pd.DataFrame({"titulo": ["a", "b"], "nota": [1.0, -0.5]})
    r = finbert.media_do_dia(n, g).sentimento
    assert r[d1] == pytest.approx(.25) and r[d2] == 1.0
    with pytest.raises(ValueError, match="sem nota"):
        finbert.media_do_dia(n, g[:1])


def test_por_numeros_acha_sinal_e_deixa_neutro_o_dia_sem_noticia():
    i = pd.date_range("2021-01-01", periods=400); g = np.random.default_rng(5)
    r = pd.Series(g.normal(0, .03, 400), index=i); y = dados.classes(r, .012)
    x = pd.DataFrame({"sentimento": r * 10 + g.normal(0, .2, 400)}, index=i).drop(i[390])
    pos = modelos.posicao(modelos.por_numeros(x, y[i[:300]], i[302:], 1.0), i[302:])
    assert medida.avaliar(pos, r)["t"] > 4 and pos[i[390]] == 0


def test_aprovacao_exige_tudo():
    bom = {"t": 3.0, "liquido_total_%": 50, "acaso_ganha_%": 0.5}; anos = {2024: {"excesso_dia_%": .1}, 2025: {"excesso_dia_%": .1}}
    refs = {"a": {"liquido_total_%": 40}, "b": {"liquido_total_%": -5}}
    assert testar.aprovacao(bom, anos, refs)["PASSOU"]
    for a, n, r in (({**bom, "t": 2.49}, anos, refs), ({**bom, "acaso_ganha_%": 2}, anos, refs),
                    (bom, {**anos, 2025: {"excesso_dia_%": -.01}}, refs), (bom, anos, {**refs, "c": {"liquido_total_%": 60}})):
        assert not testar.aprovacao(a, n, r)["PASSOU"]


def test_teste_nao_abre_duas_vezes(tmp_path, monkeypatch):
    monkeypatch.setattr(finbert, "PASTA", tmp_path / "finbert")
    (tmp_path / "TESTE_ABERTO.txt").write_text("x")
    monkeypatch.setattr(testar, "rodar", lambda **k: pytest.fail("abriu de novo"))
    with pytest.raises(SystemExit, match="já foi aberto"):
        testar.abrir(tmp_path / "saida.json")


def test_partes_do_teste_nao_se_misturam(monkeypatch):
    i = pd.date_range("2019-10-01", "2025-07-30"); g = np.random.default_rng(2)
    x = pd.DataFrame({"retorno": g.normal(0, .02, len(i))}, index=i); x.loc["2023-07-01":] *= 50
    monkeypatch.setattr(dados, "precos", lambda abrir_teste: x)
    _, y, treino, aprende, prova = testar.preparar(ensaio=False)
    assert aprende.max() + 2 * dados.DIA < prova.min() and prova.max() == T("2025-07-29") and len(prova) == 576
    assert (y.loc[treino] == 0).mean() == pytest.approx(1 / 3, abs=.01)          # limite só do treino
