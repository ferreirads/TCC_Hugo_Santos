"""
Perda de capacidade e SOH (Seção III-G; eqs. (11) a (15)).

Modelo semiempírico de Naumann et al. para a célula Sony/Murata US26650FTC1: calendário [8]
e ciclagem [9], calculados a cada passo e somados ([9], Tab. 5, p. 7, eq. (4)).
Só a perda de capacidade entra; o aumento da resistência interna não é considerado.

Calendário, eq. (11) = [8] eq. (3):  Q_cal = k_T(T) k_SOC(SOC) sqrt(t)
    k_T, Arrhenius, [8] eq. (5), p. 163;  k_SOC cúbico em (SOC - 0,5), [8] eq. (12), p. 164.
    Com T e SOC mudando a cada hora, usa-se o tempo virtual de [8] eq. (17), p. 166: o tempo
    que a célula levaria, nas condições da hora, para acumular a perda que já tem; a perda
    avança uma hora a partir dele. O SOC é o do fim da hora, como no SimSES [22]
    (`@storage/setPowerStoragePowerFlow.m`, l. 109 e l. 118); a temperatura é a gravada na
    mesma linha da trajetória, que é a do início da hora (ver `termico.py`).

Ciclagem, eq. (13) = [9] eq. (5):  Q_cyc = k_C(C) k_DOC(DOC) sqrt(FEC)
    k_C linear na taxa C, [9] eq. (8), p. 8;  k_DOC cúbico em (DOC - 0,6), [9] eq. (10), p. 9.
    O fator de temperatura de [9] eq. (5) não entra: [9] o desconsidera entre 25 C e 40 C
    (Seção 3.2.1, p. 7). Por meio ciclo: cada meio ciclo vale DOC/2 ciclos completos
    equivalentes (FEC); a perda já acumulada vira um FEC virtual nas condições do meio ciclo
    atual, na forma de [9] eq. (7), p. 7, e a perda avança DOC/2 a partir dele. O FEC virtual
    usa só a perda por ciclagem, como [11] eq. (34) e o SimSES em Python [29] (`lfp_sony.py`,
    l. 73-77; o mesmo em [C3], `sony_lfp_cyclic.py`, `update_capacity`); [9] eq. (7) escreve a
    perda total. Seguir [11] e [29] é escolha deste trabalho.

SOH, eq. (15):  SOH = 100 % - Q_cal - Q_cyc.

DE-PARA (artigo -> código):
    Q_cal  q_cal      k_T  k_temp       k_SOC  k_soc      t virtual  t_virtual_s
    Q_cyc  q_cyc      k_C  k_crate      k_DOC  k_doc      FEC virtual  fec_virtual
    DOC    prof / coluna DOC          C    coluna C_medio                 DOC/2      d_fec
    a, b   par.A_CIC, par.B_CIC       c_cyc, d_cyc  par.C_CIC, par.D_CIC
    c_cal, d_cal  par.C_CAL, par.D_CAL

POR QUE "VIRTUAL": as eqs. (11) e (13) foram ajustadas com condições fixas (mesma T, mesmo SOC...). Na
operação tudo muda a cada hora. A cada passo pergunta-se: "nas condições de AGORA, quanto tempo (ou
quantos ciclos) levaria para chegar à perda que já tenho?" Essa é a posição na curva de agora; dali
avança-se um passo.

COMO RODAR: botão Run neste arquivo, ou a Seção 8 de passo_a_passo/passo_a_passo.py.

Meios ciclos: algoritmo de detecção do SimSES [22] (`@stressCharacterization/detectHalfCycles.m`,
l. 90-122), o mesmo usado na validação de [9] (Seção 3.3.1, p. 10).
"""
from __future__ import annotations

if __name__ == "__main__":                 # botão Run: roda a Seção 8 do passo a passo e abre o resultado
    import sys
    from pathlib import Path as _Path
    sys.path[0] = str(_Path(__file__).resolve().parents[1])
    from passo_a_passo.relatorio import abrir
    abrir("8")
    sys.exit()

import math

import numpy as np
import pandas as pd

from . import parametros as par

KELVIN = 273.15


def _recusar_fora_da_faixa(valores: dict, faixa: dict, modelo: str) -> None:
    """Para com erro se algum valor está fora da faixa em que a fórmula foi ajustada com ensaio."""
    # POR QUÊ: fora da faixa a fórmula seria extrapolada em silêncio.
    for nome, (menor, maior) in faixa.items():
        x = np.asarray(valores[nome], dtype=float)
        fora = int(((x < menor) | (x > maior)).sum())        # quantos valores estão fora
        if fora:
            raise ValueError(f"{modelo}: {fora} valores de {nome} fora da faixa [{menor}, {maior}]")


# ---------------------------------------------------------------------------
# Calendário
# ---------------------------------------------------------------------------
def k_temp(T_C):
    """Fator de temperatura k_T [%/s^0,5], [8] eq. (5). T_C em C."""
    # Lei de Arrhenius: em T_ref (25 C) vale k_ref; mais quente, maior; mais frio, menor.
    T_K = np.asarray(T_C, dtype=float) + KELVIN              # a fórmula usa kelvin
    expoente = -par.E_A_J_MOL / par.R_GAS * (1.0 / T_K - 1.0 / par.T_REF_K)
    return par.K_REF_CAL * np.exp(expoente)


def k_soc(soc):
    """Fator de SOC [-], [8] eq. (12). soc em p.u."""
    # Polinômio cúbico em torno de SOC = 0,5: bateria mais cheia envelhece mais rápido parada.
    return par.C_CAL * (np.asarray(soc, dtype=float) - 0.5) ** 3 + par.D_CAL


def perda_calendario(soc_fim, T_C, dt_s: float = par.DT_S) -> np.ndarray:
    """Perda por calendário acumulada no fim de cada hora [%] (perda zero no início), eq. (11).
    soc_fim: SOC do fim de cada hora [p.u.]; T_C: temperatura da célula na hora [C]."""
    # PASSO 1 - confere se T e SOC estão na faixa dos ensaios de [8].
    soc = np.asarray(soc_fim, dtype=float)
    T = np.asarray(T_C, dtype=float)
    _recusar_fora_da_faixa({"T_cel_C": T, "SOC_pu": soc}, par.FAIXA_CALENDARIO, "calendário [8]")
    # PASSO 2 - fator de cada hora, k_T(T) k_SOC(SOC): o que multiplica a raiz do tempo na eq. (11).
    k = (k_temp(T) * k_soc(soc)).tolist()
    # PASSO 3 - hora a hora. q_cal é a perda acumulada até ali [%].
    q_cal = 0.0
    perda = np.empty(len(k))
    for i, k_hora in enumerate(k):
        # 3.1 tempo virtual: quanto tempo, nas condições DESTA hora, levaria para chegar a q_cal?
        #     Inverte a eq. (11): q = k raiz(t)  ->  t = (q/k)^2          ([8] eq. (17))
        t_virtual_s = (q_cal / k_hora) ** 2
        # 3.2 avança 1 h na mesma curva: q = k raiz(t_virtual + 3.600 s)  ([8] eq. (3))
        q_cal = k_hora * math.sqrt(t_virtual_s + dt_s)
        perda[i] = q_cal
    return perda


# ---------------------------------------------------------------------------
# Meios ciclos
# ---------------------------------------------------------------------------
COLUNAS_MEIOS = ["i_ini", "i_fim", "DOC", "SOC_medio", "C_medio"]


def _sinal(x: float) -> int:
    """+1 se x é positivo, -1 se é negativo, 0 se é zero."""
    return (x > 0) - (x < 0)


def _fecha(d1: float, d2: float, l_soc: float, l_ritmo: float) -> bool:
    """O meio ciclo fecha entre as variações d1 e d2 do SOC? ([22], detectHalfCycles.m, l. 90-101)

    d1 = variação do SOC na hora que acabou; d2 = variação na hora seguinte."""
    estava_parada = abs(d1) <= l_soc           # quase não mudou na hora que acabou
    estava_andando = abs(d1) > l_soc
    vai_andar = abs(d2) > l_soc
    vai_parar = abs(d2) < l_soc
    if _sinal(d1) != _sinal(d2):               # 1. trocou de sentido (carga <-> descarga)
        return True
    if estava_parada and vai_andar:            # 2. estava parada e começa a andar
        return True
    if estava_andando and vai_parar:           # 3. estava andando e para
        return True
    return abs(abs(d1) - abs(d2)) > l_ritmo    # 4. mudou muito de ritmo


def detectar_meios_ciclos(soc, dt_s: float = par.DT_S, l_soc: float = par.LIMIAR_SOC_PARADO,
                          l_ritmo: float = par.LIMIAR_RITMO,
                          l_doc: float = par.PROFUNDIDADE_MINIMA) -> pd.DataFrame:
    """Meios ciclos de uma série de SOC [p.u.].

    Devolve uma linha por meio ciclo: i_ini e i_fim (linhas da série), DOC [p.u.], SOC_medio
    [p.u.] e C_medio [1/h] = DOC / duração, com sinal (positivo na descarga). O último trecho
    da série não é contado, como no SimSES."""
    # O QUE FAZ: percorre o SOC hora a hora e corta a série em trechos (meios ciclos). Em cada hora,
    # compara a variação que acabou de acontecer (d1) com a próxima (d2); se algum critério de _fecha
    # valer, o trecho termina ali e outro começa.
    s = [float(x) for x in soc]
    ultimo = len(s) - 1
    ini = 0                                                      # linha onde o trecho atual começou
    linhas = []
    for j in range(2, len(s)):
        d1 = s[j - 1] - s[j - 2]                                 # variação que acabou de acontecer
        d2 = s[j] - s[j - 1]                                     # próxima variação
        if not (_fecha(d1, d2, l_soc, l_ritmo) or j == ultimo):
            continue                                             # o trecho continua
        fim = j - 1                                              # o trecho fecha na linha anterior
        prof = s[ini] - s[fim]                                   # > 0: descarga; < 0: recarga
        if abs(prof) > l_doc:                                    # ignora ruído numérico
            trecho = s[ini:fim + 1]
            soc_medio = sum(trecho) / len(trecho)
            duracao_h = (fim - ini) * dt_s / 3600
            taxa_c = prof / duracao_h                            # taxa C = DOC / duração
            linhas.append((ini, fim, abs(prof), soc_medio, taxa_c))
        ini = fim                                                # o próximo começa onde este acabou
    return pd.DataFrame(linhas, columns=COLUNAS_MEIOS)


# ---------------------------------------------------------------------------
# Ciclagem
# ---------------------------------------------------------------------------
def k_crate(c):
    """Fator de taxa C [%], [9] eq. (8); abaixo de 0,2 C a reta é estendida. c em 1/h, sem sinal."""
    # k_C = a C + b: quanto mais rápido o meio ciclo, maior a perda.
    return par.A_CIC * np.abs(np.asarray(c, dtype=float)) + par.B_CIC


def k_doc(doc):
    """Fator de profundidade [-], [9] eq. (10). doc em p.u."""
    # k_DOC = c_cyc (DOC - 0,6)^3 + d_cyc: quanto mais fundo o meio ciclo, maior a perda.
    return par.C_CIC * (np.asarray(doc, dtype=float) - 0.6) ** 3 + par.D_CIC


def perda_ciclagem(meios: pd.DataFrame) -> np.ndarray:
    """Perda por ciclagem acumulada no fim de cada meio ciclo [%], eq. (10)."""
    # PASSO 1 - fator de cada meio ciclo, k_C(C) k_DOC(DOC): o que multiplica a raiz do FEC na eq. (13).
    doc = meios["DOC"].to_numpy()
    c = meios["C_medio"].abs().to_numpy()
    k = (k_crate(c) * k_doc(doc)).tolist()
    # PASSO 2 - cada meio ciclo vale DOC/2 ciclos completos equivalentes ([33] eq. (10)).
    d_fec = (doc / 2).tolist()
    # PASSO 3 - meio ciclo a meio ciclo. q_cyc é a perda por ciclagem acumulada até ali [%].
    q_cyc = 0.0
    perda = np.empty(len(k))
    for i, k_meio in enumerate(k):
        # 3.1 FEC virtual: quantos ciclos, nas condições DESTE meio ciclo, levariam a q_cyc?
        #     Inverte a eq. (13): q = k FEC^0,5  ->  FEC = (q/k)^(1/0,5)
        #     É a eq. (34) de [11] e a forma da eq. (7) de [9], com uma diferença: aqui, como em [11]
        #     e em [29], q é SÓ a perda por ciclagem; em [9] eq. (7) é a perda total.
        fec_virtual = (q_cyc / k_meio) ** (1 / par.Z_CIC)
        # 3.2 o que este meio ciclo acrescenta, andando DOC/2 na mesma curva ([9] eq. (5); [11] eq. (35))
        antes = math.sqrt(fec_virtual)
        depois = math.sqrt(fec_virtual + d_fec[i])
        q_cyc += k_meio * (depois - antes)
        perda[i] = q_cyc
    return perda


def serie_horaria_ciclagem(q_cyc, i_fim, n: int) -> np.ndarray:
    """Perda por ciclagem em cada hora [%]. O degrau de um meio ciclo entra na hora SEGUINTE à
    linha em que ele fecha (i_fim + 1; na última hora, nela mesma): o fechamento na linha i_fim
    só é conhecido depois da hora i_fim + 1, porque o detector olha o passo seguinte. Como no
    SimSES [22]: a perda entra no passo em que o meio ciclo é detectado e vale do passo
    seguinte em diante (`setPowerStoragePowerFlow.m`, l. 109 e l. 118)."""
    degraus = np.zeros(n)                                    # perda acrescentada em cada hora
    anterior = 0.0
    for q, fim in zip(np.asarray(q_cyc, dtype=float), np.asarray(i_fim)):
        hora = min(fim + 1, n - 1)                           # hora em que o meio ciclo é detectado
        degraus[hora] += q - anterior                        # o que este meio ciclo acrescentou
        anterior = q
    return np.cumsum(degraus)                                # soma acumulada até cada hora


# ---------------------------------------------------------------------------
# SOH
# ---------------------------------------------------------------------------
def perdas(traj: pd.DataFrame) -> pd.DataFrame:
    """Perdas e SOH hora a hora [%] de uma trajetória (colunas timestamp, SOC_pu, T_cel_C)."""
    soc = traj["SOC_pu"].to_numpy()                          # SOC do fim de cada hora
    T = traj["T_cel_C"].to_numpy()                           # temperatura do início de cada hora
    # PASSO 1 - Eq. (11): perda por calendário.
    q_cal = perda_calendario(soc, T)
    # PASSO 2 - corta o SOC em meios ciclos.
    meios = detectar_meios_ciclos(soc)
    # PASSO 3 - Eq. (13): perda por ciclagem, levada do meio ciclo para a hora.
    q_cyc = serie_horaria_ciclagem(perda_ciclagem(meios), meios["i_fim"], len(traj))
    # PASSO 4 - soma das duas ([9] eq. (4)) e Eq. (15): SOH = 100 - Q_cal - Q_cyc.
    return pd.DataFrame({"timestamp": traj["timestamp"].to_numpy(),
                         "Q_cal_pct": q_cal,
                         "Q_cyc_pct": q_cyc,
                         "Q_tot_pct": q_cal + q_cyc,
                         "SOH_pct": 100 - q_cal - q_cyc})
