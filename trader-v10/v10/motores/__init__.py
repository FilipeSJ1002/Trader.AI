# -*- coding: utf-8 -*-
"""
Os três motores da V10. Todos obedecem ao mesmo contrato:

    nome         str
    memoria      quantos dias de decisão entram na média
    decisoes(mercado, dias) -> DataFrame dia x moeda

`decisoes(...).loc[D]` é a carteira que o motor escolhe às 00:00 de D, com
dados até D-1. O peso que vale em D é a média das últimas `memoria` decisões.

Por que média, e não "decidir a cada N dias"
--------------------------------------------
Decidir a cada 3 dias obriga a escolher em QUAL dos 3 dias começar, e esse
detalhe sozinho mudou o resultado da V9 de +140% para +387%. Dividir o capital
entre as 3 grades possíveis elimina a sorte. E a média das 3 grades é, dia a
dia, igual à média das 3 últimas decisões — sem calendário para guardar.
"""
from v10.motores.carry import Carry
from v10.motores.classificador import Classificador
from v10.motores.tendencia import Tendencia

__all__ = ["Carry", "Classificador", "Tendencia"]
