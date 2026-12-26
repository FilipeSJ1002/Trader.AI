"""Etapa 5: o freio."""
import pandas as pd
import pytest

from v10.freio import Freio, FreioIlegivel

T = pd.Timestamp("2027-01-05 00:10")


@pytest.fixture
def f(tmp_path):
    return Freio(tmp_path / "f.json", 0.25)


def test_dispara_so_acima_do_limite(f):
    f.avaliar(1000, 0, T)
    assert f.avaliar(750, 0, T) == pytest.approx(0.25) and not f.disparado
    f.avaliar(749, 0, T)
    assert f.disparado


def test_mede_do_pico_e_nao_do_comeco(f):
    for x in (1000, 2000, 1490):
        f.avaliar(x, 0, T)
    assert f.disparado


def test_continua_disparado_depois_de_reiniciar_e_de_recuperar(f):
    f.avaliar(1000, 0, T)
    f.avaliar(700, 0, T)
    novo = Freio(f.caminho, 0.25)
    novo.avaliar(5000, 0, T)
    assert novo.disparado


def test_saque_nao_e_prejuizo(f):
    f.avaliar(1000, 0, T)
    f.avaliar(900, 0, T)
    assert f.avaliar(400, -500, T) == pytest.approx(0.10) and not f.disparado


def test_deposito_nao_esconde_queda(f):
    f.avaliar(1000, 0, T)
    f.avaliar(740 + 1000, 1000, T)
    assert f.disparado


def test_sem_ler_depositos_o_pico_nao_sobe_mas_o_freio_vale(f):
    f.avaliar(1000, 0, T)
    f.avaliar(3000, None, T)
    assert f.pico == 1000
    f.avaliar(700, None, T)
    assert f.disparado


def test_religar_exige_motivo_e_recomeca_o_pico(f):
    with pytest.raises(ValueError):
        f.religar("motivo longo o bastante", T)
    f.avaliar(1000, 0, T)
    f.avaliar(600, 0, T)
    with pytest.raises(ValueError):
        f.religar("ok", T)
    f.religar("revisado: queda foi do mercado", T)
    f.avaliar(600, 0, T)
    assert not f.disparado and f.pico == 600


@pytest.mark.parametrize("x", [float("nan"), float("inf")])
def test_patrimonio_invalido_nao_vira_decisao(f, x):
    with pytest.raises(ValueError):
        f.avaliar(x, 0, T)


def test_conta_negativa_dispara_em_vez_de_dar_erro(f):
    f.avaliar(1000, 0, T)
    f.avaliar(-50, 0, T)
    assert f.disparado


def test_conta_que_ja_comeca_sem_saldo(f):
    with pytest.raises(ValueError):
        f.avaliar(0, 0, T)


@pytest.mark.parametrize("texto", ['{"pico": 10', "{}", "[]"])
def test_arquivo_ilegivel_nao_recomeca_do_zero(tmp_path, texto):
    (tmp_path / "f.json").write_text(texto)
    with pytest.raises(FreioIlegivel):
        Freio(tmp_path / "f.json", 0.25)
