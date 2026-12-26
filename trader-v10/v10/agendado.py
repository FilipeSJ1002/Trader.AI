# -*- coding: utf-8 -*-
"""
v10/agendado.py — a V10 rodando sozinha no PC
==============================================

O agendador do Windows chama isto de hora em hora. Se o ciclo do dia ainda não
foi feito, faz; se já foi, confere só o freio. Assim, um PC que ficou desligado
às 21h opera na primeira hora em que voltar, e uma queda de internet se resolve
na tentativa seguinte.

Roda sem janela, então o que der errado precisa aparecer de outro jeito: vai
para estado/execucao.log e vira um aviso na tela.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pandas as pd

from v10.corretora import CorretoraIndisponivel, Testnet
from v10.diario import DiarioCorrompido
from v10.executor import ESTADO, FALHOU, FREIO, OK, RECUSOU, Ciclo, Ocupado, Recusa
from v10.freio import FreioIlegivel, gravar_json
from v10.mercado import DadosIncompletos, agora_utc
from v10.trava import RegraAlterada

FALHAS_ATE_AVISAR = 3          # uma falha isolada costuma ser só a internet
TITULO = {FALHOU: "V10 não está conseguindo operar", RECUSOU: "V10 se recusou a operar",
          FREIO: "V10: freio acionado"}

_AVISO = r"""
$n = 'Windows.UI.Notifications'
[void][Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$x = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent('ToastText02')
$t = $x.GetElementsByTagName('text')
[void]$t.Item(0).AppendChild($x.CreateTextNode($env:V10_TITULO))
[void]$t.Item(1).AppendChild($x.CreateTextNode($env:V10_TEXTO))
$id = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($id).Show(
    [Windows.UI.Notifications.ToastNotification]::new($x))
"""


def avisar(titulo: str, texto: str) -> bool:
    """Aviso do Windows. Nunca levanta: um aviso que falha não pode parar o robô."""
    try:
        r = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _AVISO],
            env={**os.environ, "V10_TITULO": titulo, "V10_TEXTO": texto[:200]},
            capture_output=True, timeout=30,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.returncode == 0 and not r.stderr.strip()
    except (OSError, subprocess.SubprocessError):
        return False


def dias_sem_operar(pasta: Path, agora: pd.Timestamp) -> int:
    """Dias inteiros sem nenhum ciclo entre o último feito e hoje."""
    arq = pasta / "execucoes.csv"
    if not arq.exists():
        return 0
    ultimo = pd.Timestamp(pd.read_csv(arq, usecols=["dia"]).dia.iloc[-1])
    return max(0, (agora.floor("D") - ultimo).days - 1)


def rodar(armar: bool, abrir=Testnet, pasta: Path = ESTADO,
          agora: pd.Timestamp | None = None, aviso=avisar, **mercado) -> int:
    pasta, agora = Path(pasta), agora if agora is not None else agora_utc()
    parado, motivo, ciclo = dias_sem_operar(pasta, agora), "", None
    try:
        ciclo = Ciclo(abrir(), armar, pasta, agora)
        codigo = ciclo.automatico(**mercado)
        if codigo == FALHOU:
            motivo = "alguma ordem não foi concluída"
        elif codigo == FREIO:
            motivo = "posições fechadas; só volta com o comando religar"
    except Ocupado:
        return OK                        # alguém está rodando à mão agora
    except (Recusa, DadosIncompletos, DiarioCorrompido, FreioIlegivel, RegraAlterada) as e:
        codigo, motivo = RECUSOU, str(e)
    except Exception as e:               # sem janela, erro não tratado sumiria
        codigo, motivo = FALHOU, str(e) if isinstance(e, CorretoraIndisponivel) else repr(e)
    if armar:
        if ciclo is None:                # nem chegou a abrir: o ciclo não registrou
            _registrar(pasta, agora, f"interrompido: {motivo}")
        _talvez_avisar(pasta, agora, codigo, motivo, parado, aviso)
    return codigo


def _registrar(pasta: Path, agora: pd.Timestamp, texto: str) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    with open(pasta / "execucao.log", "a", encoding="utf-8") as f:
        f.write(f"[{agora:%Y-%m-%d %H:%M}] {texto}\n")


def _talvez_avisar(pasta, agora, codigo, motivo, parado, aviso) -> None:
    """Um aviso por problema por dia: alarme que toca toda hora deixa de ser lido."""
    arq = pasta / "avisos.json"
    try:
        d = json.loads(arq.read_text(encoding="utf-8"))
        seguidas, dados = int(d["falhas_seguidas"]), dict(d["avisado"])
    except (OSError, ValueError, KeyError, TypeError):
        seguidas, dados = 0, {}          # perder isto só repete um aviso
    hoje = f"{agora:%Y-%m-%d}"
    seguidas = seguidas + 1 if codigo == FALHOU else 0
    if codigo != OK and (codigo != FALHOU or seguidas >= FALHAS_ATE_AVISAR) \
            and dados.get(str(codigo)) != hoje:
        aviso(TITULO[codigo], motivo)
        dados[str(codigo)] = hoje
    if codigo == OK and parado and dados.get("parado") != hoje:
        aviso("V10 voltou a operar", f"Ficou {parado} dia(s) sem rodar. "
              "Nesse tempo o freio não protegeu a conta.")
        dados["parado"] = hoje
    gravar_json(arq, {"falhas_seguidas": seguidas, "avisado": dados})
