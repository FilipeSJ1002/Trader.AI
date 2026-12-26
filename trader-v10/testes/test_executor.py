"""Etapa 7: o executor, contra uma corretora que falha de propósito."""
from decimal import Decimal as D

import pandas as pd
import pytest

from testes.falsa import ATIVOS, Falsa, Morreu
from v10 import executor
from v10.executor import FALHOU, FREIO, OK, Ciclo, Recusa
from v10.mercado import DadosIncompletos, Mercado
from v10.motores.classificador import PrevisoesGuardadas
from v10.replay import ler

DIA = pd.Timestamp("2026-11-10")
PESOS = pd.Series(0.0, ATIVOS)
PESOS[["ETHUSDT", "XRPUSDT", "SOLUSDT", "DOGEUSDT"]] = [0.2, -0.15, 0.1, -0.2]


@pytest.fixture
def c(ao_vivo, regras):
    return Falsa(ao_vivo.fechamento.loc[DIA], regras)


@pytest.fixture
def ciclo(c, ao_vivo, tmp_path, monkeypatch):
    """Pesos fixos: aqui se testa a execução, não a estratégia."""
    pedido = {"w": PESOS}
    monkeypatch.setattr(executor, "pesos_do_dia", lambda *a, **k: {"carteira": pedido["w"]})
    monkeypatch.setattr(executor, "montar_motores", lambda *a, **k: [])

    def rodar(oque="executar", armar=True, w=None, horas=0, **k):
        pedido["w"] = PESOS if w is None else w
        x = Ciclo(c, armar, tmp_path / "estado", DIA + pd.Timedelta(hours=horas), lambda s: None)
        return x.executar(ao_vivo, **k) if oque == "executar" else getattr(x, oque)()
    rodar.pasta = tmp_path / "estado"
    return rodar


def perto(c, w=PESOS, folga=0.012):
    tem = pd.Series({a: float(c.pos.get(a, 0)) * c.p[a] for a in ATIVOS}) / c.patrimonio()
    return (tem - w).abs().max() < folga


def test_simulacao_nao_envia_nem_deixa_rastro(c, ciclo):
    assert ciclo(armar=False) == OK
    assert c.enviadas == [] and c.canceladas == 0
    assert list(ciclo.pasta.iterdir()) == []


def test_chega_na_carteira_e_repetir_nao_faz_nada(c, ciclo):
    assert ciclo() == OK and perto(c)
    n = len(c.enviadas)
    assert ciclo(horas=1) == OK and len(c.enviadas) == n
    assert len({i for _, i in c.enviadas}) == n and all(len(i) <= 36 for _, i in c.enviadas)


def test_virar_de_comprado_para_vendido(c, ciclo):
    ciclo()
    assert ciclo(w=-PESOS, horas=24) == OK and perto(c, -PESOS)


def test_freio_zera_e_nao_reabre(c, ciclo):
    ciclo()
    c.caixa -= 0.27 * c.patrimonio()
    assert ciclo("vigiar", horas=1) == FREIO
    assert c.posicoes() == {} and c.canceladas == 1
    n = len(c.enviadas)
    assert ciclo(horas=24) == FREIO and len(c.enviadas) == n


def test_freio_na_simulacao_so_avisa(c, ciclo):
    ciclo()
    c.caixa -= 0.27 * c.patrimonio()
    n = len(c.enviadas)
    assert ciclo("vigiar", armar=False, horas=1) == FREIO and len(c.enviadas) == n
    assert '"disparado_em": null' in (ciclo.pasta / "freio.json").read_text(encoding="utf-8")


def test_processo_morre_fechando_e_o_seguinte_termina(c, ciclo):
    ciclo()
    c.caixa -= 0.27 * c.patrimonio()
    c.falhas = {len(c.enviadas) + 2: "morre"}
    with pytest.raises(Morreu):
        ciclo("vigiar", horas=1)
    assert len(c.posicoes()) == 3
    assert ciclo("vigiar", horas=2) == FREIO and c.posicoes() == {}


def test_freio_insiste_quando_o_fechamento_falha(c, ciclo):
    ciclo()
    c.caixa -= 0.27 * c.patrimonio()
    n = len(c.enviadas)
    c.falhas = {n + 1: "recusa", n + 2: "perdida", n + 3: "parcial"}
    assert ciclo("vigiar", horas=1) == FREIO and c.posicoes() == {}


def test_freio_fecha_mesmo_com_posicao_de_outro(c, ciclo):
    ciclo()
    c.caixa -= 0.27 * c.patrimonio() + 0.01 * c.p["BTCUSDT"]
    c.pos["BTCUSDT"] = D("0.01")
    assert ciclo(horas=24) == FREIO and c.posicoes() == {}


def test_saque_nao_dispara_o_freio(c, ciclo):
    ciclo()
    c.movido = -0.5 * c.patrimonio()
    c.caixa += c.movido
    assert ciclo("vigiar", horas=1) == OK and c.posicoes()


def test_processo_morre_no_meio_e_o_seguinte_reconhece_e_termina(c, ciclo):
    c.falhas = {3: "morre"}
    with pytest.raises(Morreu):
        ciclo()
    assert ciclo(horas=1) == OK and perto(c)


def test_ordem_sem_confirmacao_nao_e_reenviada(c, ciclo):
    c.falhas = {1: "perdida"}
    assert ciclo() == FALHOU and len(c.enviadas) == 1
    assert ciclo(horas=1) == OK and perto(c)
    assert len(c.enviadas) == 4            # as três que faltavam, sem repetir a primeira


def test_recusada_e_parcial_sao_completadas_no_mesmo_ciclo(c, ciclo):
    c.falhas = {1: "recusa", 2: "parcial"}
    assert ciclo() == OK and perto(c)


def test_recusa_posicao_que_nao_abriu(c, ciclo):
    c.pos["ETHUSDT"] = D("1")
    with pytest.raises(Recusa, match="ETHUSDT"):
        ciclo()
    assert c.enviadas == []
    assert ciclo(assumir=True) == OK and perto(c)
    c.pos["ETHUSDT"] += 1                  # alguém mexeu depois
    with pytest.raises(Recusa):
        ciclo(horas=24)


def test_recusa_moeda_de_fora_mesmo_assumindo(c, ciclo):
    c.p["PEPEUSDT"], c.pos["PEPEUSDT"] = 1.0, D("10")
    with pytest.raises(Recusa, match="PEPEUSDT"):
        ciclo(assumir=True)


def test_recusa_ordem_pendente_de_outro_robo(c, ciclo):
    c.pendentes = 1
    with pytest.raises(Recusa, match="pendente"):
        ciclo()


def test_recusa_exposicao_absurda(c, ciclo):
    with pytest.raises(Recusa, match="exposição"):
        ciclo(w=PESOS * 10)
    assert c.enviadas == []


def test_dois_ao_mesmo_tempo(c, ciclo):
    with executor.tranca(ciclo.pasta), pytest.raises(Recusa, match="outro ciclo"):
        ciclo()


def test_zerar_fecha_e_continua_parado_ate_religar(c, ciclo, tmp_path):
    ciclo()
    assert ciclo("zerar", horas=1) == OK and c.posicoes() == {}
    assert ciclo(horas=24) == FREIO and c.posicoes() == {}
    Ciclo(c, True, ciclo.pasta, DIA, lambda s: None).religar("teste terminado, volta a operar")
    assert ciclo(horas=48) == OK and perto(c)


def test_dado_faltando_nao_mexe_na_conta(c, ao_vivo, tmp_path):
    f = ao_vivo.funding.copy()
    f.loc["2026-11-08", "SOLUSDT"] = float("nan")
    with pytest.raises(DadosIncompletos):
        Ciclo(c, True, tmp_path, DIA, lambda s: None).executar(
            Mercado(ao_vivo.fechamento, f, ao_vivo.barras))
    assert c.enviadas == []


def test_sessenta_dias_com_a_estrategia_de_verdade(ao_vivo, regras, tmp_path):
    """US$ 5.000, um processo novo por dia, com ordem mínima e passo reais."""
    previsor = PrevisoesGuardadas(ler("previsoes")["alta"])     # iguais às do modelo
    dias = pd.date_range("2026-10-25", periods=60)
    c = Falsa(ao_vivo.fechamento.loc[dias[0] - pd.Timedelta(days=1)], regras)
    for d in dias:
        c.andar(ao_vivo.fechamento.loc[d - pd.Timedelta(days=1)])
        agora = d + pd.Timedelta(minutes=10)
        assert Ciclo(c, True, tmp_path, agora, lambda s: None).executar(
            ao_vivo.ate_vespera(d), previsor) == OK
    x = pd.read_csv(tmp_path / "execucoes.csv")
    assert len(x) == 60 and x.falhas.sum() == 0
    assert x.desvio.max() < 0.05
