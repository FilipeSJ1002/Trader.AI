"""Etapa 2: nenhum motor enxerga o futuro."""
import numpy as np
import pandas as pd
import pytest

from v10 import replay
from v10.config import ler_config
from v10.mercado import UM_DIA, Mercado
from v10.motores import Carry, Classificador, Tendencia

MOTORES = [Classificador, Tendencia, Carry]


@pytest.fixture(scope="module")
def completas(ao_vivo, dias):
    cfg = ler_config()
    return {M.nome: M(cfg).decisoes(ao_vivo, dias) for M in MOTORES}


@pytest.mark.parametrize("M", MOTORES)
@pytest.mark.parametrize("dia", ["2026-10-20", "2026-11-15", "2026-12-23"])
def test_apagar_o_futuro_nao_muda_a_decisao(ao_vivo, completas, M, dia):
    d = pd.Timestamp(dia)
    x = M(ler_config()).decisoes(ao_vivo.ate_vespera(d), pd.DatetimeIndex([d]))
    pd.testing.assert_series_equal(x.loc[d], completas[M.nome].loc[d], check_names=False)


@pytest.mark.parametrize("M", MOTORES)
def test_distorcer_o_futuro_nao_muda_a_decisao(ao_vivo, completas, M):
    """Mais forte que apagar: o futuro existe, mas é absurdo."""
    d = pd.Timestamp("2026-11-15")
    f, g = ao_vivo.fechamento.copy(), ao_vivo.funding.copy()
    f[f.index >= d] *= 7
    g[g.index >= d] = -g[g.index >= d] * 50
    b = {}
    for a, x in ao_vivo.barras.items():
        x = x.copy()
        x.loc[x.ts >= d, ["abertura", "maxima", "minima", "fechamento"]] *= 7
        b[a] = x
    x = M(ler_config()).decisoes(Mercado(f, g, b), pd.DatetimeIndex([d]))
    pd.testing.assert_series_equal(x.loc[d], completas[M.nome].loc[d], check_names=False)


def test_a_vespera_e_usada(ao_vivo, completas):
    """O teste acima passaria com um motor que ignora tudo. Este não."""
    d = pd.Timestamp("2026-11-15")
    f = ao_vivo.fechamento.copy()
    f.loc[d - UM_DIA] *= np.linspace(0.6, 1.6, f.shape[1])
    x = Tendencia(ler_config()).decisoes(Mercado(f, ao_vivo.funding), pd.DatetimeIndex([d]))
    assert not np.allclose(x.loc[d], completas["tendencia"].loc[d])


def test_probabilidade_igual_a_da_v9(ao_vivo):
    """500 dias de história bastam: dá o mesmo que a série inteira desde 2019."""
    e = replay.ler("esperado_probabilidade")["prob"]
    p = Classificador(ler_config()).previsor.probabilidade(
        ao_vivo, e.index, ler_config()["universo"]["classificador"])
    assert len(e) == 145
    assert (p - e).abs().max() < 1e-9


def test_limites_de_cada_motor(completas):
    c, t, k = (completas[n] for n in ("classificador", "tendencia", "carry"))
    assert set(c.sum(axis=1).round(9)) <= {0.0, 1.0}
    assert t.abs().to_numpy().max() <= 1.5 / 11 + 1e-12
    assert np.allclose(k.sum(axis=1), 0) and np.allclose(k.abs().sum(axis=1), 1)
