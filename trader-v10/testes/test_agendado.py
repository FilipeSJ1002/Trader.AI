"""A V10 sozinha no PC: retoma, insiste e avisa sem encher a paciência."""
import pandas as pd
import pytest

from testes.falsa import ATIVOS, Falsa
from v10 import agendado, executor
from v10.corretora import CorretoraIndisponivel
from v10.executor import FALHOU, FREIO, OK, RECUSOU

DIA = pd.Timestamp("2026-11-10 00:15")
PESOS = pd.Series(0.0, ATIVOS)
PESOS[["ETHUSDT", "XRPUSDT"]] = [0.2, -0.15]


@pytest.fixture
def c(ao_vivo, regras):
    return Falsa(ao_vivo.fechamento.loc["2026-11-10"], regras)


@pytest.fixture
def hora(c, ao_vivo, tmp_path, monkeypatch):
    monkeypatch.setattr(executor, "pesos_do_dia", lambda *a, **k: {"carteira": PESOS})
    monkeypatch.setattr(executor, "montar_motores", lambda *a, **k: [])

    def rodar(horas, abrir=lambda: c, armar=True):
        return agendado.rodar(armar, abrir, tmp_path, DIA + pd.Timedelta(hours=horas),
                              lambda t, x: rodar.avisos.append((t, x)), m=ao_vivo)
    rodar.avisos, rodar.pasta = [], tmp_path
    return rodar


def sem_internet():
    raise CorretoraIndisponivel("sem internet")


def test_opera_uma_vez_por_dia_e_no_resto_so_vigia(c, hora):
    assert hora(0) == OK
    n = len(c.enviadas)
    c.andar(c.p * 1.10)                       # o preço andou, mas o dia já foi feito
    assert [hora(h) for h in (1, 2, 3)] == [OK] * 3 and len(c.enviadas) == n
    assert hora(24) == OK and len(c.enviadas) > n
    assert hora.avisos == []


def test_pc_ligado_mais_tarde_opera_na_primeira_hora(c, hora):
    assert hora(13) == OK and c.enviadas


def test_ciclo_que_falhou_e_refeito_na_hora_seguinte(c, hora):
    c.falhas = {1: "recusa", 3: "recusa"}     # recusa também na segunda passada
    assert hora(0) == FALHOU
    assert hora(1) == OK and set(c.posicoes()) == {"ETHUSDT", "XRPUSDT"}


def test_freio_dispara_entre_um_ciclo_e_outro(c, hora):
    hora(0)
    c.caixa -= 0.27 * c.patrimonio()
    assert [hora(h) for h in (1, 2, 3)] == [FREIO] * 3
    assert c.posicoes() == {} and len(hora.avisos) == 1


def test_falha_isolada_de_internet_nao_avisa(c, hora):
    assert hora(0, sem_internet) == FALHOU and hora(1) == OK
    assert hora.avisos == []
    assert "sem internet" in (hora.pasta / "execucao.log").read_text(encoding="utf-8")


def test_falha_que_persiste_avisa_uma_vez(hora):
    for h in range(6):
        hora(h, sem_internet)
    assert len(hora.avisos) == 1 and "sem internet" in hora.avisos[0][1]


def test_recusa_avisa_na_hora_e_so_uma_vez_por_dia(c, hora):
    c.pendentes = 1
    assert [hora(h) for h in (0, 1, 24)] == [RECUSOU] * 3
    assert len(hora.avisos) == 2


def test_erro_inesperado_nao_some(c, hora):
    def estourar():
        raise KeyError("campo novo")
    assert hora(0, estourar) == FALHOU
    assert "campo novo" in (hora.pasta / "execucao.log").read_text(encoding="utf-8")


def test_avisa_quando_volta_depois_de_dias_desligado(hora):
    hora(0)
    assert hora(24) == OK and hora.avisos == []
    assert hora(24 * 5) == OK and hora(24 * 5 + 1) == OK
    assert len(hora.avisos) == 1 and "3 dia(s)" in hora.avisos[0][1]


def test_rodando_a_mao_ao_mesmo_tempo_nao_vira_alarme(hora):
    with executor.tranca(hora.pasta):
        assert hora(0) == OK
    assert hora.avisos == []


def test_simulacao_nao_deixa_rastro(c, hora):
    assert hora(0, armar=False) == OK
    assert c.enviadas == [] and list(hora.pasta.iterdir()) == []
