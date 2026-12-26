# -*- coding: utf-8 -*-
"""
v10/freio.py — para tudo se a queda passar do limite
=====================================================

Compara o patrimônio com o maior valor já visto. Passou do limite: dispara, e
fica disparado até alguém religar à mão, com um motivo por escrito.

O disparo vai para o disco ANTES de qualquer ordem. Se o processo morrer no meio
do fechamento, o próximo encontra o freio acionado e continua fechando.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import pandas as pd


class FreioIlegivel(RuntimeError):
    pass


def gravar_json(caminho: Path, dados: dict) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    novo = caminho.with_suffix(".tmp")
    with open(novo, "w", encoding="utf-8") as f:
        json.dump(dados, f, indent=1, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(novo, caminho)


class Freio:
    def __init__(self, caminho: Path, limite: float):
        if not 0 < limite < 1:
            raise ValueError("limite do freio precisa estar entre 0 e 1")
        self.caminho, self.limite = Path(caminho), limite
        self._d = {"pico": None, "disparado_em": None, "historico": []}
        if self.caminho.exists():
            try:
                d = json.loads(self.caminho.read_text(encoding="utf-8"))
                self._d = {k: d[k] for k in self._d}
            except (ValueError, KeyError, TypeError) as e:
                # Sem saber o pico, não se opera. Recomeçar do zero esqueceria a queda.
                raise FreioIlegivel(f"{self.caminho} está ilegível: {e}") from e

    @property
    def disparado(self) -> bool:
        return self._d["disparado_em"] is not None

    @property
    def pico(self) -> float | None:
        return self._d["pico"]

    def avaliar(self, patrimonio: float, transferido: float | None,
                agora: pd.Timestamp) -> float:
        """
        Atualiza o pico, dispara se for o caso e devolve a queda atual (0 a 1).

        `transferido` é o saldo de depósitos e saques desde a última avaliação.
        None quer dizer "não consegui ler": o freio continua valendo contra o pico
        conhecido, mas o pico não sobe, porque a alta pode ser um depósito.
        """
        if not math.isfinite(patrimonio):
            raise ValueError(f"patrimônio inválido: {patrimonio}")
        pico = self._d["pico"]
        if pico and transferido:
            # Depósito não é lucro e saque não é prejuízo: o pico acompanha na
            # mesma proporção, e a queda fica como estava.
            antes = patrimonio - transferido
            if antes > 0 and patrimonio > 0:
                pico *= patrimonio / antes
        if transferido is not None or not pico:
            pico = max(pico or 0.0, patrimonio)
        if pico <= 0:
            raise ValueError("conta sem saldo")
        queda = max(0.0, 1 - patrimonio / pico)
        self._d["pico"] = pico
        if queda > self.limite and not self.disparado:
            self._acionar(agora, evento="disparou", queda=round(queda, 4),
                          patrimonio=patrimonio, pico=pico)
        gravar_json(self.caminho, self._d)
        return queda

    def acionar(self, motivo: str, agora: pd.Timestamp) -> None:
        """Parada pedida por uma pessoa."""
        if not self.disparado:
            self._acionar(agora, evento="acionado à mão", motivo=motivo)
            gravar_json(self.caminho, self._d)

    def _acionar(self, agora: pd.Timestamp, **registro) -> None:
        quando = f"{agora:%Y-%m-%d %H:%M:%S}"
        self._d["disparado_em"] = quando
        self._d["historico"].append({"em": quando, **registro})

    def religar(self, motivo: str, agora: pd.Timestamp) -> None:
        if not self.disparado:
            raise ValueError("o freio não está acionado")
        if len(motivo.strip()) < 10:
            raise ValueError("escreva o motivo (pelo menos 10 letras)")
        self._d["historico"].append({"em": f"{agora:%Y-%m-%d %H:%M:%S}",
                                     "evento": "religado", "motivo": motivo.strip()})
        # O pico recomeça: senão, dispararia de novo no mesmo instante.
        self._d.update(disparado_em=None, pico=None)
        gravar_json(self.caminho, self._d)
