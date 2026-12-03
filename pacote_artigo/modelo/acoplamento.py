"""
Bateria envelhecendo na operação (Seção III-H; eq. (16)).

A capacidade disponível em cada hora é a nominal reduzida pelo SOH da hora anterior, como no
SimSES [22] (`@storage/setPowerStoragePowerFlow.m`, l. 62 e l. 118):
    E_i = E_nom SOH_{i-1} / 100 %.                                         (12)

O SOH depende da operação e a operação depende do SOH. O acoplamento é resolvido por ponto
fixo: opera-se os dez anos com o SOH da volta anterior (na primeira volta, SOH = 100 %),
recalcula-se o SOH e repete-se até que o SOH de nenhuma hora mude mais que a tolerância da
Tabela II.

EM PASSOS (operar_envelhecendo):
    1. chuta SOH = 100 % em todas as horas;
    2. opera os dez anos com esse SOH (eqs. (2)-(10)) e calcula as perdas (eqs. (11)-(15));
    3. compara o SOH novo com o chutado, hora a hora;
    4. se a maior mudança for menor que a tolerância, para; senão volta ao passo 2 com o SOH novo.

COMO RODAR: botão Run neste arquivo, ou a Seção 9 de passo_a_passo/passo_a_passo.py.

Como o SOH da hora i depende só das horas anteriores, o ponto fixo é o mesmo
resultado do cálculo hora a hora.
"""
from __future__ import annotations

if __name__ == "__main__":                 # botão Run: roda a Seção 9 do passo a passo e abre o resultado
    import sys
    from pathlib import Path as _Path
    sys.path[0] = str(_Path(__file__).resolve().parents[1])
    from passo_a_passo.relatorio import abrir
    abrir("9")
    sys.exit()

import numpy as np
import pandas as pd

from . import envelhecimento, operacao
from . import parametros as par

COLUNAS_TRAJETORIA = ["timestamp", "P_carga_kW", "P_pv_kW", "P_bess_kW", "P_grid_kW",
                      "SOC_pu", "C_rate", "I_cel_A", "T_cel_C"]


def montar_trajetoria(df: pd.DataFrame, p: operacao.ParametrosOperacao,
                      soh: np.ndarray | None = None) -> pd.DataFrame:
    """Operação (eqs. (2)-(9)) com a temperatura (eq. (10)) junto; timestamp como coluna."""
    tr = operacao.simular_operacao(df, p, soh=soh)           # potências, SOC, corrente e temperatura
    tr.index.name = "timestamp"
    return tr.reset_index()[COLUNAS_TRAJETORIA]


def soh_de_uso(perdas: pd.DataFrame) -> np.ndarray:
    """SOH usado em cada hora [p.u.]: o do fim da hora anterior; 1 na primeira hora."""
    # Eq. (16): E_i usa SOH_{i-1}. Desloca a série uma hora para a frente e põe 1 no começo.
    soh_fim = perdas["SOH_pct"].to_numpy() / 100             # SOH do fim de cada hora, de % para p.u.
    return np.concatenate([[1.0], soh_fim[:-1]])


def operar_envelhecendo(df: pd.DataFrame, p: operacao.ParametrosOperacao):
    """Trajetória e perdas com a capacidade envelhecendo.

    Devolve (trajetoria, perdas, historico); historico = max|dSOH| [ponto percentual] de cada volta.
    """
    soh = np.ones(len(df))                               # passo 1: bateria nova em todas as horas
    historico = []                                       # quanto o SOH mudou em cada volta
    convergiu = False
    while not convergiu:
        if len(historico) == par.MAX_VOLTAS_SOH:         # segurança: não roda para sempre
            raise RuntimeError(f"o laço do SOH não convergiu em {par.MAX_VOLTAS_SOH} voltas: "
                               f"{historico[-3:]}")
        # passo 2: opera, calcula a temperatura e as perdas com o SOH atual
        pe = envelhecimento.perdas(montar_trajetoria(df, p, soh=soh))
        novo = soh_de_uso(pe)                            # SOH que essas perdas dão
        # passo 3: maior mudança entre o SOH novo e o usado [ponto percentual]
        mudanca = float(np.abs(novo - soh).max()) * 100
        historico.append(mudanca)
        soh = novo
        convergiu = mudanca < par.TOL_SOH_PP             # passo 4: mudou menos que a tolerância?

    # Última rodada com o SOH convergido: é essa trajetória que vale.
    tr = montar_trajetoria(df, p, soh=soh)
    return tr, envelhecimento.perdas(tr), historico
