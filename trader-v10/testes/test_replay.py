"""Etapa 1: o código da V10 refaz a pesquisa de 25/12/2026."""
import pandas as pd
import pytest

from v10 import replay
from v10.carteira import apurar, medidas

# Nos dois primeiros dias faltam decisões anteriores para a média de 3. A
# pesquisa preenchia o buraco com a decisão seguinte; a V10 fica em caixa.
AQUECIDO = pd.Timestamp("2022-04-12")


@pytest.mark.parametrize("motor", ["classificador", "tendencia", "carry", "carteira"])
def test_pesos_identicos_aos_da_pesquisa(rodado, motor):
    w = rodado[2][motor][AQUECIDO:]
    e = replay.ler(f"esperado_{motor}").fillna(0.0)[w.columns][AQUECIDO:]
    assert len(w) == 1717
    assert (w - e).abs().max().max() < 1e-12


def test_resultado_da_planilha(rodado):
    cfg, m, w = rodado
    k = medidas(apurar(w["carteira"], m, cfg["custo"]["por_perna"]))
    assert k["sharpe"] == pytest.approx(1.48, abs=0.01)
    assert k["queda"] == pytest.approx(-0.125, abs=0.001)


def test_mil_dolares_seguem_a_carteira_ideal(rodado, regras):
    """Etapa 3: valor mínimo e passo de quantidade não descaracterizam a carteira."""
    cfg, m, w = rodado
    custo = cfg["custo"]["por_perna"]
    r, _ = replay.executar(w["carteira"], m, 1000, regras, custo)
    ideal = apurar(w["carteira"], m, custo)
    assert r.corr(ideal) >= 0.98
    assert abs(r.sum() - ideal.sum()) < 0.10
