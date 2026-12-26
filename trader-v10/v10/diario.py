# -*- coding: utf-8 -*-
"""
v10/diario.py — a memória da V10 em disco
==========================================

A V9 guardava o bloco de 3 dias na memória do processo. Como o timer abre um
processo novo por dia, o bloco nunca existiu e ela decidia diariamente. Aqui
as decisões do dia vão para o disco assim que os três motores terminam: ou o
dia inteiro, ou nada.

A gravação é atômica: escreve num arquivo ao lado e troca. Uma queda de energia
deixa o arquivo antigo ou o novo, nunca meio arquivo.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd

GUARDAR_DIAS = 60


class DiarioCorrompido(RuntimeError):
    pass


class Diario:
    def __init__(self, caminho: Path):
        self.caminho = Path(caminho)
        self._d: dict[str, dict[str, dict[str, float]]] = {}
        if self.caminho.exists():
            try:
                self._d = json.loads(self.caminho.read_text(encoding="utf-8"))
                assert isinstance(self._d, dict)
            except (ValueError, AssertionError) as e:
                raise DiarioCorrompido(
                    f"{self.caminho} está ilegível. Renomeie-o e rode de novo: as "
                    f"decisões que faltam são refeitas com os dados da época.") from e

    @staticmethod
    def _chave(dia: pd.Timestamp) -> str:
        return f"{dia:%Y-%m-%d}"

    def tem(self, motor: str, dia: pd.Timestamp) -> bool:
        return self._chave(dia) in self._d.get(motor, {})

    def ler(self, motor: str, dia: pd.Timestamp) -> pd.Series:
        return pd.Series(self._d[motor][self._chave(dia)], dtype=float)

    def gravar(self, motor: str, dia: pd.Timestamp, pesos: pd.Series) -> None:
        if self.tem(motor, dia):
            raise ValueError(f"{motor} já decidiu em {dia:%Y-%m-%d}")
        dias = self._d.setdefault(motor, {})
        dias[self._chave(dia)] = {a: float(v) for a, v in pesos.items()}
        for velho in sorted(dias)[:-GUARDAR_DIAS]:
            del dias[velho]

    def salvar(self) -> None:
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        novo = self.caminho.with_suffix(".tmp")
        with open(novo, "w", encoding="utf-8") as f:
            json.dump(self._d, f, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(novo, self.caminho)
