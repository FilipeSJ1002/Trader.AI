# -*- coding: utf-8 -*-
"""
python -m v10 replay                      refaz o teste histórico (sem internet)
python -m v10 previa [--capital 1000]     mostra a carteira de agora; não grava nada
python -m v10 registrar --saida PASTA     grava o dia no registro adiante
python -m v10 congelar                    trava as regras (uma vez só)

Na conta de TESTNET. Sem --armar, só mostra o que faria:

python -m v10 operar  [--armar] [--assumir-conta]   ciclo do dia
python -m v10 vigiar  [--armar]                     só o freio, entre um ciclo e outro
python -m v10 zerar   [--armar]                     fecha tudo e para
python -m v10 religar --motivo "..."                solta o freio
python -m v10 ciclo   [--armar]                     para o agendador, de hora em hora
python -m v10 painel                                envia os números ao site agora
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")


def previa(capital: float) -> None:
    from v10.carteira import montar_motores, pesos_do_dia
    from v10.config import ler_config
    from v10.diario import Diario
    from v10.mercado import agora_utc, baixar, baixar_regras
    from v10.ordens import planejar
    from v10.registrar import resumo

    cfg, agora = ler_config(), agora_utc()
    ativos = cfg["universo"]["todos"]
    m, regras = baixar(ativos, agora), baixar_regras(ativos)
    with tempfile.TemporaryDirectory() as t:       # prévia não deixa rastro
        w = pesos_do_dia(cfg, m, agora.floor("D"), montar_motores(cfg),
                         Diario(Path(t) / "d.json"))
    print(f"Carteira de {agora:%d/%m/%Y} (UTC)\n")
    for k, x in w.items():
        print(f"  {k:14} {resumo(x)}")
    print(f"\nOrdens para montar do zero com US$ {capital:,.0f} (NÃO enviadas):")
    preco = m.fechamento.iloc[-1]
    ordens = planejar(w["carteira"], {}, preco, capital, regras)
    for o in ordens:
        print(f"  {o.lado:6} {o.quantidade:>10f} {o.ativo:9} US$ {o.valor:8.2f}")
    fora = [a for a in ativos if abs(w['carteira'][a]) > 1e-9
            and a not in {o.ativo for o in ordens}]
    if fora:
        print("  abaixo do mínimo da corretora: " + ", ".join(fora))


def operar(a) -> int:
    from v10.corretora import CorretoraIndisponivel, Testnet
    from v10.diario import DiarioCorrompido
    from v10.executor import FALHOU, OK, RECUSOU, Ciclo, Recusa
    from v10.freio import FreioIlegivel
    from v10.mercado import DadosIncompletos
    from v10.trava import RegraAlterada
    try:
        if a.cmd == "religar":
            Ciclo(None).religar(a.motivo)
            print("freio solto; o próximo ciclo volta a operar")
            return OK
        ciclo = Ciclo(Testnet(), armar=a.armar)
        if a.cmd == "operar":
            return ciclo.executar(assumir=a.assumir_conta)
        return ciclo.vigiar() if a.cmd == "vigiar" else ciclo.zerar()
    except CorretoraIndisponivel as e:
        print(f"V10 PAROU: {e}. Confira a conta antes de repetir.", file=sys.stderr)
        return FALHOU
    except (Recusa, DadosIncompletos, DiarioCorrompido, FreioIlegivel, RegraAlterada,
            ValueError) as e:
        print(f"V10 NÃO OPEROU: {e}.", file=sys.stderr)
        return RECUSOU


def main() -> int:
    p = argparse.ArgumentParser(prog="v10", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    s.add_parser("replay")
    s.add_parser("congelar")
    s.add_parser("painel")
    s.add_parser("previa").add_argument("--capital", type=float, default=1000)
    s.add_parser("registrar").add_argument("--saida", type=Path, required=True)
    for nome in ("operar", "vigiar", "zerar", "ciclo"):
        x = s.add_parser(nome)
        x.add_argument("--armar", action="store_true", help="envia ordens (testnet)")
        if nome == "operar":
            x.add_argument("--assumir-conta", action="store_true",
                           help="aceita como suas as posições que já estão na conta")
    s.add_parser("religar").add_argument("--motivo", required=True)
    a = p.parse_args()

    if a.cmd == "painel":
        from v10.painel import publicar
        print("enviado" if publicar() else "painel não configurado neste computador")
        return 0
    if a.cmd == "ciclo":
        from v10.agendado import rodar
        codigo = rodar(a.armar)
        if a.armar:
            from v10.painel import publicar_sem_falhar
            publicar_sem_falhar()
        return codigo
    if a.cmd in ("operar", "vigiar", "zerar", "religar"):
        return operar(a)

    from v10.diario import DiarioCorrompido
    from v10.mercado import DadosIncompletos
    from v10.trava import RegraAlterada
    try:
        if a.cmd == "replay":
            from v10.replay import relatorio
            relatorio()
        elif a.cmd == "previa":
            previa(a.capital)
        elif a.cmd == "registrar":
            from v10.registrar import registrar
            registrar(a.saida)
        else:
            from v10.trava import congelar
            congelar()
            print("congelado")
    except (DadosIncompletos, DiarioCorrompido, RegraAlterada) as e:
        print(f"V10 ABORTADA: {e}. Este dia não foi gravado.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
