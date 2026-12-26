"""O registro adiante grava uma vez, em ordem, e recusa regra alterada."""
import pandas as pd
import pytest

from v10 import trava
from v10.registrar import NOMES, registrar

INICIO = pd.Timestamp("2026-12-10")


@pytest.fixture
def livre(monkeypatch):
    monkeypatch.setattr(trava, "conferir", lambda: None)


def test_dias_perdidos_dao_o_mesmo_registro(livre, ao_vivo, tmp_path):
    a, b = tmp_path / "todo_dia", tmp_path / "com_falhas"
    for d in pd.date_range(INICIO, "2026-12-15"):
        registrar(a, ao_vivo.ate_vespera(d), d + pd.Timedelta(minutes=10), INICIO)
    for d in ("2026-12-10", "2026-12-12", "2026-12-15"):
        d = pd.Timestamp(d)
        registrar(b, ao_vivo.ate_vespera(d), d + pd.Timedelta(minutes=10), INICIO)
    x, y = (pd.read_csv(p / "decisoes.csv").drop(columns=["gravado_em_utc", "atraso_h"])
            for p in (a, b))
    pd.testing.assert_frame_equal(x, y)
    assert len(x) == 6 * len(NOMES)
    assert registrar(b, ao_vivo, pd.Timestamp("2026-12-15 23:00"), INICIO) == 0
    painel = (b / "PAINEL V10.md").read_text(encoding="utf-8")
    assert "Dias gravados com mais de 24h de atraso: 3 de 6." in painel


def test_nao_comeca_antes_da_hora(livre, tmp_path):
    assert registrar(tmp_path, None, pd.Timestamp("2026-12-25 23:59")) == 0
    assert list(tmp_path.iterdir()) == []


def test_regra_alterada_e_recusada(monkeypatch, tmp_path):
    monkeypatch.setattr(trava, "ARQUIVO", tmp_path / "congelado.json")
    with pytest.raises(trava.RegraAlterada):
        trava.conferir()
    trava.congelar()
    trava.conferir()
    d = trava.digitais() | {"config/v10.toml": "outra"}
    monkeypatch.setattr(trava, "digitais", lambda: d)
    with pytest.raises(trava.RegraAlterada, match="v10.toml"):
        trava.conferir()
    with pytest.raises(trava.RegraAlterada):
        trava.congelar()
