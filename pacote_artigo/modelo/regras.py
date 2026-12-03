"""
Nível de corte de cada banco e as quatro regras de recarga com o banco envelhecendo
(Seções III-A, III-D e III-E; eq. (1)).

Eq. (1)  P_ps = min L tal que P_grid,t(L) <= L em toda hora t dos dez anos, com a regra 1 e o
         banco envelhecendo. A condição de a potência da rede não passar do nível em nenhum
         passo é a de [12] (eq. (9), p. 8 do PDF); a regra 1 é o cenário ingênuo de [14]
         (p. 4 do PDF); tomar o menor nível que a regra 1 mantém como nível comum às quatro
         regras é escolha deste trabalho (Seção III-A).

Na prática, bisseção: com um nível candidato, simula-se a regra 1; se a rede não o ultrapassa
em nenhuma hora, testa-se um nível menor, senão um maior. Só se testam kW inteiros, e a busca
para quando o nível que mantém fica 1 kW acima de um que falha (resolução da Tabela II): o
resultado é o menor kW inteiro que a regra 1 mantém. O intervalo
inicial vai de um limite inferior que falha até o pico da carga líquida. O limite inferior parte
do nível do banco novo (mesma bisseção, sem envelhecimento) menos 40 kW e desce de 40 em 40 kW
até um nível que a regra 1 não mantém, porque cada teste com envelhecimento roda o laço do SOH.

COMO LER A BISSEÇÃO (jogo de chutes): o nível procurado está entre um valor que falha e um que a regra 1
mantém. Testa o meio. Manteve? O meio vira o novo limite de cima. Falhou? Vira o novo limite de baixo.
Repete, só com kW inteiros, até o de cima ficar 1 kW acima do de baixo: o de cima é a resposta. Os chutes de verdade saem na Seção 10 do passo a passo.

ONDE ESTÁ A FONTE NO CÓDIGO:
    condição P_grid <= L em toda hora ([12] eq. (9))      regra1_mantem, última linha
    cenário ingênuo = recarrega sempre que dá ([14])      parametros_caso (regra "rapida", o padrão)
    divide o intervalo ao meio (SimSES [29])              _bissecao

COMO RODAR: botão Run neste arquivo, ou a Seção 10 de passo_a_passo/passo_a_passo.py.
"""
from __future__ import annotations

if __name__ == "__main__":                 # botão Run: roda a Seção 10 do passo a passo e abre o resultado
    import sys
    from pathlib import Path as _Path
    sys.path[0] = str(_Path(__file__).resolve().parents[1])
    from passo_a_passo.relatorio import abrir
    abrir("10")
    sys.exit()

from dataclasses import replace

import numpy as np
import pandas as pd

from . import acoplamento, operacao
from . import parametros as par


def parametros_caso(E_nom_kWh: float, P_ps_kW: float) -> operacao.ParametrosOperacao:
    """Caso com a regra 1 (recarga rápida): banco E_nom e nível de corte P_ps."""
    return operacao.ParametrosOperacao(E_nom_kWh=float(E_nom_kWh), P_ps_kW=float(P_ps_kW))


def parametros_regra(E_nom_kWh: float, P_ps_kW: float, regra: str, com_pv: bool,
                     eta_ch: float | None = None) -> operacao.ParametrosOperacao:
    """Parâmetros da regra no caso, pela Tabela II."""
    # Parte sempre do mesmo banco e do mesmo nível; muda só o que é próprio da regra.
    p = replace(parametros_caso(E_nom_kWh, P_ps_kW), regra=regra)
    if regra == "horario":                       # regra 2: janela de horário
        t_on, t_off = par.JANELA_REGRA2_H[com_pv]
        return replace(p, t_on_h=t_on, t_off_h=t_off)
    if regra == "limiar":                        # regra 3: P_low = P_ps - distância
        return replace(p, P_low_kW=P_ps_kW - par.DISTANCIA_LIMIAR_KW[com_pv])
    if regra == "previsao":                      # regra 4: eficiência da decisão
        return replace(p, eta_ch=eta_ch)
    return p                                     # regra 1: nada a acrescentar


def regra1_mantem(df: pd.DataFrame, E_nom_kWh: float, L: float, envelhecendo: bool = True):
    """A regra 1 mantém a rede <= L em toda hora? Devolve (mantém, trajetória, perdas)."""
    p = parametros_caso(E_nom_kWh, L)
    if envelhecendo:                             # banco envelhecendo: o teste que vale
        tr, pe, _ = acoplamento.operar_envelhecendo(df, p)
    else:                                        # banco novo: conta rápida, só para chegar perto
        tr = operacao.simular_operacao(df, p, soh=np.ones(len(df)))
        pe = None
    # Eq. (1): P_grid,t(L) <= L em TODA hora. Basta olhar a maior potência da rede nos dez anos.
    maior_rede = tr.P_grid_kW.max()
    return bool(maior_rede <= L + par.TOL_REDE_KW), tr, pe


def _bissecao(df: pd.DataFrame, E_nom_kWh: float, nivel_falha: float, nivel_mantem: float,
              envelhecendo: bool = True) -> float:
    """Menor kW inteiro que a regra 1 mantém, procurado entre um nível que FALHA e um que MANTÉM.
    Só testa kW inteiros (resolução da Tabela II, 1 kW)."""
    nivel_falha = float(np.floor(nivel_falha))      # arredonda para baixo: continua falhando
    nivel_mantem = float(np.ceil(nivel_mantem))     # arredonda para cima: continua mantendo
    while nivel_mantem - nivel_falha > par.RESOLUCAO_NIVEL_KW:   # ainda há kW inteiro entre os dois
        meio = float(np.floor(0.5 * (nivel_falha + nivel_mantem)))  # chute: o kW inteiro do meio
        if regra1_mantem(df, E_nom_kWh, meio, envelhecendo)[0]:
            nivel_mantem = meio                     # manteve: a resposta é este nível ou um abaixo
        else:
            nivel_falha = meio                      # falhou: a resposta está acima
    return nivel_mantem                             # 1 kW abaixo dele, a regra 1 falha


def nivel_de_corte(df: pd.DataFrame, E_nom_kWh: float):
    """Nível de corte P_ps do banco [kW], eq. (1), e a trajetória e as perdas da regra 1 nele."""
    # PASSO 1 - nível que com certeza MANTÉM: o pico da carga líquida (a bateria nem precisa agir).
    pico = float((df.P_carga_kW - df.P_pv_kW).max())

    # PASSO 2 - chute rápido: a bisseção com o banco NOVO (sem o laço do envelhecimento).
    nivel_banco_novo = _bissecao(df, E_nom_kWh, 0.0, pico, envelhecendo=False)

    # PASSO 3 - nível que FALHA com o banco envelhecendo: começa 40 kW abaixo do chute e desce
    #   de 40 em 40 kW enquanto ainda mantém. Assim a bisseção do passo 4 começa perto da resposta
    #   e faz poucos testes com envelhecimento, que são os demorados.
    nivel_falha = nivel_banco_novo - par.PASSO_LIMITE_INFERIOR_KW
    while nivel_falha > 0 and regra1_mantem(df, E_nom_kWh, nivel_falha)[0]:
        nivel_falha -= par.PASSO_LIMITE_INFERIOR_KW
    nivel_falha = max(nivel_falha, 0.0)

    # PASSO 4 - bisseção de verdade, com o banco envelhecendo em cada chute.
    P_ps = _bissecao(df, E_nom_kWh, nivel_falha, pico)

    # PASSO 5 - confere o nível achado; se não mantiver, a execução para com erro.
    mantem, tr, pe = regra1_mantem(df, E_nom_kWh, P_ps)
    if not mantem:
        raise RuntimeError(f"o nível {P_ps} kW não se mantém (banco de {E_nom_kWh} kWh)")
    return P_ps, tr, pe


def eta_ch_medida(tr: pd.DataFrame, pe: pd.DataFrame, E_nom_kWh: float,
                 SOC_0: float = par.SOC_INICIAL) -> float:
    """Eficiência eta_ch da regra 4 (Seção III-E; Tabela II): energia armazenada na célula /
    energia de recarga retirada do barramento, somadas nas horas de recarga dos dez anos da
    regra 1 do mesmo caso. Escolha deste trabalho."""
    P_bess = tr.P_bess_kW.to_numpy()
    # PASSO 1 - energia que entrou na célula em cada hora = (SOC fim - SOC início) x E_i [kWh].
    fim = tr.SOC_pu.to_numpy()
    ini = np.concatenate([[SOC_0], fim[:-1]])             # o início de uma hora é o fim da anterior
    ganho = (fim - ini) * E_nom_kWh * acoplamento.soh_de_uso(pe)
    # PASSO 2 - só as horas de recarga (P_bess < 0).
    recarga = P_bess < 0
    entrou_na_celula = ganho[recarga].sum()               # [kWh]
    saiu_do_barramento = -P_bess[recarga].sum()           # [kWh], com dt = 1 h
    return float(entrou_na_celula / saiu_do_barramento)


def operar_regras(df: pd.DataFrame, E_nom_kWh: float, com_pv: bool):
    """As quatro regras no banco, com o mesmo nível de corte e o banco envelhecendo.

    Devolve (P_ps, eta_ch, {regra: (trajetoria, perdas)})."""
    # PASSO 1 - nível de corte do banco, com a regra 1 (que já sai pronta daqui).
    P_ps, tr1, pe1 = nivel_de_corte(df, E_nom_kWh)
    # PASSO 2 - eficiência eta_ch medida na regra 1, usada na decisão da regra 4.
    eta_ch = eta_ch_medida(tr1, pe1, E_nom_kWh)
    # PASSO 3 - as outras três regras no MESMO nível, para a comparação ser justa.
    resultados = {"rapida": (tr1, pe1)}
    for regra in ("horario", "limiar", "previsao"):
        p = parametros_regra(E_nom_kWh, P_ps, regra, com_pv, eta_ch)
        tr, pe, _ = acoplamento.operar_envelhecendo(df, p)
        resultados[regra] = (tr, pe)
    return P_ps, eta_ch, resultados
