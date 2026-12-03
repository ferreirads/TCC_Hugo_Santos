"""
Temperatura da célula hora a hora (Seção III-F; eq. (10)).

Modelo de um nó do SimSES [22] (`06_CoreFunctions/ecModel/battModel_thermalCell.m`):
    C_th dT/dt = I^2 R_i(SOC, T) - (T - T_amb) / R_th,   com T >= T_amb.

Com a corrente, a resistência e T_amb constantes dentro da hora, a eq. (10) é linear e tem
solução exata:
    T_eq = T_amb + I^2 R_i R_th
    T(t + dt) = T_eq + (T(t) - T_eq) exp(-dt / tau),   tau = R_th C_th.
O SimSES integra por Euler com passo de segundos; com dt = 3.600 s > 2 tau, a integração
explícita deixaria de ser estável, por isso a solução exata.

DE-PARA (artigo -> código):
    I  I_A (I[j])   R_i  R_ohm (R)   R_th  par.R_TH_KW   C_th  par.C_TH_JK   tau  tau_s
    T_amb  T_amb_K    T(t)  T_ini_K    T(t + dt)  T_fim_K    T_eq  T_eq_K

POR QUE O CÓDIGO NÃO SE PARECE COM A EQ. (10): a eq. (10) diz a VELOCIDADE com que T muda (dT/dt). O
código usa o RESULTADO dela depois de 1 h, que se obtém resolvendo a equação no papel:
    1. divide a eq. (10) por C_th:   dT/dt = [I^2 R_i R_th - (T - T_amb)] / (R_th C_th)
    2. chama T_eq = T_amb + I^2 R_i R_th (a temperatura em que T pararia de mudar) e tau = R_th C_th:
                                    dT/dt = (T_eq - T) / tau
    3. a solução dessa equação, começando em T(t), é a linha T(t + dt) acima.
A fonte [32], eq. (3.3), escreve o mesmo balanço com m c_p = C_th e A alfa = 1/R_th.

COMO RODAR: botão Run neste arquivo, ou a Seção 7 de passo_a_passo/passo_a_passo.py.

I é a corrente por célula, a taxa C da hora vezes a capacidade da célula (I = C Q_nom), e
I^2 R_i é o calor gerado na resistência interna ([32], eq. (3.2)).
A temperatura é calculada junto com a operação, hora a hora, em `operacao.simular_operacao`: R_i é lido
no SOC e na temperatura do INÍCIO da hora, e a temperatura gravada na linha t é a do início da
hora t; a célula começa na temperatura ambiente. A temperatura não volta para a operação: ela
entra só no envelhecimento (Seção III-G).
"""
from __future__ import annotations

if __name__ == "__main__":                 # botão Run: roda a Seção 7 do passo a passo e abre o resultado
    import sys
    from pathlib import Path as _Path
    sys.path[0] = str(_Path(__file__).resolve().parents[1])
    from passo_a_passo.relatorio import abrir
    abrir("7")
    sys.exit()

import numpy as np

from . import parametros as par

KELVIN = 273.15


def temperatura_no_fim_da_hora(T_ini_K: float, I_A: float, R_ohm: float) -> float:
    """Temperatura da célula [K] uma hora depois de T_ini_K, com corrente e resistência constantes.

    Solução exata da eq. (10): T_fim = T_eq + (T_ini - T_eq) exp(-dt/tau)."""
    T_amb_K = par.T_AMB_C + KELVIN                        # ambiente, em kelvin
    tau_s = par.R_TH_KW * par.C_TH_JK                     # constante de tempo térmica [s]
    # 1. temperatura em que a célula pararia se a corrente durasse para sempre: T_amb + I^2 R_i R_th
    T_eq_K = T_amb_K + I_A ** 2 * R_ohm * par.R_TH_KW
    # 2. parte da diferença até T_eq que ainda sobra depois de 1 h
    sobra = np.exp(-par.DT_S / tau_s)
    # 3. temperatura no fim da hora
    T_fim_K = T_eq_K + (T_ini_K - T_eq_K) * sobra
    # 4. a célula não esfria abaixo do ambiente (como no SimSES [22])
    return max(T_amb_K, T_fim_K)
