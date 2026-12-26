# -*- coding: utf-8 -*-
"""Caminhos e leitura da especificação congelada."""
from __future__ import annotations

import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
V9 = RAIZ / "v9_congelada"
REFERENCIA = RAIZ / "referencia"


def ler_config() -> dict:
    with open(RAIZ / "config" / "v10.toml", "rb") as f:
        return tomllib.load(f)
