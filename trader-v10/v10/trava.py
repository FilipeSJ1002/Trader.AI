# -*- coding: utf-8 -*-
"""
v10/trava.py — a estratégia não muda no meio do teste
======================================================

Trava o que DEFINE a estratégia: números, motores, junção dos pesos e modelo.
Não trava o que só a transporta (rede, disco, ordens): isso pode ser consertado
sem invalidar o registro, e os testes de replay acusam se alterar um peso.
"""
from __future__ import annotations

import hashlib
import json

import sklearn

from v10.config import RAIZ, V9

ARQUIVO = RAIZ / "congelado.json"


class RegraAlterada(RuntimeError):
    pass


def digitais() -> dict[str, str]:
    alvos = [RAIZ / "config" / "v10.toml", RAIZ / "v10" / "carteira.py",
             *(RAIZ / "v10" / "motores").glob("*.py"),
             *(p for p in V9.rglob("*") if p.suffix in (".py", ".toml", ".joblib"))]
    saida = {}
    for p in alvos:
        b = p.read_bytes()
        if p.suffix != ".joblib":            # o git troca CRLF/LF entre sistemas
            b = b.replace(b"\r\n", b"\n")
        saida[p.relative_to(RAIZ).as_posix()] = hashlib.sha256(b).hexdigest()
    return dict(sorted(saida.items())) | {"scikit-learn": sklearn.__version__}


def congelar() -> None:
    if ARQUIVO.exists():
        raise RegraAlterada("já está congelado; regra nova pede registro novo")
    ARQUIVO.write_text(json.dumps(digitais(), indent=1), encoding="utf-8")


def conferir() -> None:
    if not ARQUIVO.exists():
        raise RegraAlterada("congelado.json não existe")
    antes, agora = json.loads(ARQUIVO.read_text(encoding="utf-8")), digitais()
    mudou = sorted(k for k in antes.keys() | agora.keys() if antes.get(k) != agora.get(k))
    if mudou:
        raise RegraAlterada(f"mudou depois de congelado: {', '.join(mudou)}")
