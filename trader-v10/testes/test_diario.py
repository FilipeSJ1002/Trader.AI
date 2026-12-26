"""Etapa 4: reiniciar o processo no meio do bloco não muda a decisão."""
import pandas as pd
import pytest

from v10.carteira import montar_motores, pesos_do_dia, pesos_historicos
from v10.config import ler_config
from v10.diario import Diario, DiarioCorrompido
from v10.mercado import DadosIncompletos, Mercado

DIAS = pd.date_range("2026-11-10", "2026-11-19")


@pytest.fixture(scope="module")
def cfg():
    return ler_config()


@pytest.fixture(scope="module")
def motores(cfg):
    return montar_motores(cfg)


@pytest.fixture(scope="module")
def direto(cfg, motores, ao_vivo):
    return pesos_historicos(cfg, ao_vivo, DIAS, motores)


def comparar(w, direto, d):
    for k in ("classificador", "tendencia", "carry", "carteira"):
        pd.testing.assert_series_equal(w[k], direto[k].loc[d], check_names=False)


def test_um_processo_novo_por_dia(cfg, motores, ao_vivo, direto, tmp_path):
    for d in DIAS:
        # Diario novo a cada volta = processo novo, como no timer.
        w = pesos_do_dia(cfg, ao_vivo.ate_vespera(d), d, motores, Diario(tmp_path / "d.json"))
        comparar(w, direto, d)


def test_diario_perdido_e_refeito_igual(cfg, motores, ao_vivo, direto, tmp_path):
    d = DIAS[-1]
    comparar(pesos_do_dia(cfg, ao_vivo, d, motores, Diario(tmp_path / "x.json")), direto, d)


def test_decisao_gravada_nao_e_recalculada(cfg, motores, ao_vivo, tmp_path):
    d = DIAS[0]
    antes = pesos_do_dia(cfg, ao_vivo, d, motores, Diario(tmp_path / "d.json"))
    revisado = Mercado(ao_vivo.fechamento * 3, -ao_vivo.funding,
                       {a: b.iloc[::-1] for a, b in ao_vivo.barras.items()})
    depois = pesos_do_dia(cfg, revisado, d, motores, Diario(tmp_path / "d.json"))
    for k in antes:
        pd.testing.assert_series_equal(antes[k], depois[k])
    with pytest.raises(ValueError):
        Diario(tmp_path / "d.json").gravar("carry", d, antes["carry"])


def test_arquivo_ilegivel_para_tudo(tmp_path):
    (tmp_path / "d.json").write_text('{"carry": {"2026-', encoding="utf-8")
    with pytest.raises(DiarioCorrompido):
        Diario(tmp_path / "d.json")


@pytest.mark.parametrize("tabela", ["fechamento", "funding"])
def test_dado_faltando_para_sem_gravar(cfg, motores, ao_vivo, tmp_path, tabela):
    """Antes, funding ausente mandava o carry para caixa sem avisar."""
    partes = {"fechamento": ao_vivo.fechamento.copy(), "funding": ao_vivo.funding.copy()}
    partes[tabela].loc["2026-11-08", "SOLUSDT"] = float("nan")
    with pytest.raises(DadosIncompletos, match="08/11/2026"):
        pesos_do_dia(cfg, Mercado(**partes, barras=ao_vivo.barras), DIAS[0], motores,
                     Diario(tmp_path / "d.json"))
    assert not (tmp_path / "d.json").exists()
