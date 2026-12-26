import json

import pandas as pd
import pytest

from v10 import replay
from v10.config import REFERENCIA
from v10.mercado import Mercado


@pytest.fixture(scope="session")
def rodado():
    return replay.rodar()


@pytest.fixture(scope="session")
def regras():
    return json.loads((REFERENCIA / "regras_binance.json").read_text())


@pytest.fixture(scope="session")
def ao_vivo():
    """Mercado como o download o entrega: diário mais barras de 4h."""
    b = replay.ler("barras_4h").reset_index()
    barras = {a: x.drop(columns="ativo").reset_index(drop=True)
              for a, x in b.groupby("ativo")}
    de = b.ts.min().floor("D")
    return Mercado(replay.ler("fechamento")[de:], replay.ler("funding")[de:], barras)


@pytest.fixture(scope="session")
def dias():
    return pd.date_range("2026-10-20", "2026-12-23")
