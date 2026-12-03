"""
Operação da bateria hora a hora (Seções III-B a III-E; eqs. (2) a (9)).

O QUE ACONTECE EM CADA HORA (função simular_operacao, lá embaixo):
    1. a carga passou do nível de corte?  sim -> descarrega (descarga, eq. (6))
                                          não -> a regra deixa recarregar? (recarga, eq. (7))
    2. a rede fornece o resto             (eq. (2))
    3. o SOC anda                         (eq. (3))
    4. a temperatura anda                 (termico.py, eq. (10))

SINAIS: P_bess > 0 descarrega, P_bess < 0 recarrega. P_grid > 0 compra da rede, < 0 exporta.

AS FUNÇÕES, na ordem em que rodam:
    descarga           eq. (6)          quanto descarregar
    folga_da_regra     F da eq. (7)     até onde a rede pode subir na recarga (0 = a regra não deixa)
    pedido_da_regra4   Seção III-E      quanto a regra 4 pede de recarga
    recarga            eq. (7)          quanto recarregar
    simular_operacao   eqs. (2) e (3)   o laço das horas, que chama as de cima
    energia_pico       eqs. (8) e (9)   só na regra 4; calculada uma vez, antes do laço

DE-PARA (símbolo do artigo -> variável do código):
    P_net = P_load - P_PV   P_net            P_ps        p.P_ps_kW
    r_disch, r_ch           r_disch, r_ch    P_grid      P_grid
    SOC_{i-1}, SOC_i        soc_ini, soc_fim E_i, E_nom  E_i, p.E_nom_kWh
    eta_inv, eta_batt       eta_inv, eta_batt
    P_inv                   p.P_dis_max_kW   P_inv/eta_inv  p.P_ch_max_kW
    F                       folga            C_ch,max    p.C_ch_max_h
    delta_j, E_pico         delta, E_pico    m, H        p.reserva_soc, p.horizonte_h

COMO RODAR: botão Run (triângulo) neste arquivo, ou a Seção 6 de passo_a_passo/passo_a_passo.py.

FONTES (o detalhe de cada uma está no comentário da linha):
    eqs. (2), (3), (6), (7)  [10], pp. 7-8           eqs. (4)-(5)  curvas de eficiência do SimSES [22]
    eqs. (8)-(9)  [14] e o código do SimSES [29]
    corrente, SOC do fim da hora e taxa C pela capacidade nominal: SimSES [22]
"""
from __future__ import annotations

if __name__ == "__main__":                 # botão Run: roda a Seção 6 do passo a passo e abre o resultado
    import sys
    from pathlib import Path as _Path
    sys.path[0] = str(_Path(__file__).resolve().parents[1])
    from passo_a_passo.relatorio import abrir
    abrir("6")
    sys.exit()

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import celula, termico
from . import parametros as par


@dataclass(frozen=True)
class ParametrosOperacao:
    """Parâmetros de um caso: banco, nível de corte e regra de recarga."""
    E_nom_kWh: float                   # E_nom: energia nominal do banco [kWh]
    P_ps_kW: float                     # P_ps: nível de corte de pico [kW] (Seção III-A)
    regra: str = "rapida"              # "rapida" | "horario" | "limiar" | "previsao" (regras 1 a 4)
    t_on_h: int = 9                    # regra 2: início da janela [h]
    t_off_h: int = 13                  # regra 2: fim da janela [h], incluída
    P_low_kW: float | None = None      # regra 3: limiar P_low [kW]
    eta_ch: float | None = None        # regra 4: eficiência da decisão, eta_ch [-]
    reserva_soc: float = par.RESERVA_REGRA4_SOC      # regra 4: margem m [-]
    horizonte_h: int = par.HORIZONTE_REGRA4_H        # regra 4: horizonte H [h]
    SOC_min: float = par.SOC_MIN                     # Tabela I
    SOC_max: float = par.SOC_MAX                     # Tabela I
    SOC_0: float = par.SOC_INICIAL                   # SOC no começo da simulação
    P_dis_max_kW: float = par.P_PCS_MAX_KW                     # descarga <= P_inv
    P_ch_max_kW: float = par.P_PCS_MAX_KW / par.ETA_PCS        # recarga <= P_inv/eta_inv no barramento
    C_ch_max_h: float = par.C_CARGA_MAX_H                      # taxa C máxima de carga [1/h]
    dt_h: float = par.DT_H                                     # passo de tempo [h]


# ---------------------------------------------------------------------------
# PCS (conversor entre o barramento e a bateria)
# ---------------------------------------------------------------------------
def eta_pcs(P_ca_kW: float) -> float:
    """Eficiência do PCS: constante na carga e na descarga (Tabela I). Sem troca de
    potência na hora não há perda: devolve 1."""
    # POR QUÊ: é o eta_inv das eqs. (3), (6) e (7). O PCS converte CA (rede) <-> CC (bateria) e
    # perde parte da potência. Valor: ETA_PCS em parametros.py (Tabela I, "eficiência adotada").
    if P_ca_kW != 0:
        return par.ETA_PCS
    return 1.0


def potencia_ca_da_carga(P_bat_kW: float) -> float:
    """Potência no barramento [kW] que põe exatamente P_bat_kW nas células na recarga."""
    # POR QUÊ: é o 4o termo da eq. (7), C_ch,max E_nom / eta_inv. O limite da célula vale DEPOIS do
    # PCS; para escrever o limite do lado da rede, divide-se por eta_inv.
    if P_bat_kW > 0:
        return P_bat_kW / par.ETA_PCS
    return 0.0


# ---------------------------------------------------------------------------
# Descarga - Eq. (6), a mesma nas quatro regras
# ---------------------------------------------------------------------------
def descarga(P_net: float, soc_ini: float, E_i: float,
             p: ParametrosOperacao) -> tuple[float, float, float]:
    """Potência de descarga da hora. Devolve (r_disch [kW no barramento], eta_inv, eta_batt).

    Eq. (6): r_disch = min{P_net - P_ps ; P_inv ; eta_inv eta_batt (SOC_{i-1} - SOC_min) E_i / dt}."""
    # PASSO 1 - a bateria só descarrega se as duas condições de [10] eq. (1) valem juntas.
    if P_net <= p.P_ps_kW:             # a carga líquida não passa do nível: nada a cortar
        return 0.0, 1.0, 1.0
    if soc_ini <= p.SOC_min:           # bateria no SOC mínimo: nada a entregar
        return 0.0, 1.0, 1.0

    # PASSO 2 - os dois primeiros limites da Eq. (6); o menor deles é o pedido da hora.
    limite_excesso = P_net - p.P_ps_kW                # 1o: só o que passa do nível ([10] eq. (2))
    limite_pcs = p.P_dis_max_kW                       # 2o: potência máxima do PCS ([10] eq. (3))
    pedido = min(limite_excesso, limite_pcs)
    eta_inv = eta_pcs(pedido)                         # eficiência do PCS (constante, Tabela I)

    # PASSO 3 - eta_batt: eficiência de descarga da célula na taxa C do pedido, do lado da
    #   bateria (curva medida da célula, [22]; Seção II-C). Como no SimSES, lida no pedido.
    eta_batt = float(celula.eta_descarga(pedido / eta_inv / p.E_nom_kWh))

    # PASSO 4 - 3o termo da Eq. (6): o que a energia acima do SOC mínimo entrega em uma hora.
    acima_do_minimo = (soc_ini - p.SOC_min) * E_i                     # [kWh]
    limite_energia = acima_do_minimo * eta_inv * eta_batt / p.dt_h    # [kW]

    # PASSO 5 - Eq. (6) completa: vale o menor dos três ([10] eq. (5)).
    r_disch = min(pedido, limite_energia)
    return r_disch, eta_inv, eta_batt


# ---------------------------------------------------------------------------
# Recarga - Eq. (7) e as quatro regras
# ---------------------------------------------------------------------------
def _na_janela(h: int, t_on: int, t_off: int) -> bool:
    """Regra 2: a hora h está na janela t_on..t_off (com t_off incluída)?"""
    if t_on < t_off:                   # janela dentro do mesmo dia (com PV)
        return t_on <= h <= t_off
    return h >= t_on or h <= t_off     # janela que cruza a meia-noite (sem PV)


def folga_da_regra(P_net: float, hora: int, p: ParametrosOperacao) -> float:
    """F da eq. (7) [kW]: quanto a rede ainda pode subir na hora. 0 = a regra não deixa recarregar.

    Seções III-D e III-E; condições de [10] eqs. (8), (9) e (10); folgas de [10] eqs. (11) e (15)."""
    if p.regra == "horario" and not _na_janela(hora, p.t_on_h, p.t_off_h):
        return 0.0                     # regra 2 fora da janela: não recarrega
    if p.regra == "limiar":
        folga = p.P_low_kW - P_net     # regra 3: só até o limiar P_low
    else:
        folga = p.P_ps_kW - P_net      # regras 1, 2 e 4: até o nível de corte P_ps
    return max(folga, 0.0)             # folga negativa = carga acima do limite: não recarrega


def pedido_da_regra4(soc_ini: float, E_i: float, E_pico: float, p: ParametrosOperacao) -> float:
    """Passo 3 da regra 4 (Seção III-E): potência de recarga pedida na hora [kW no barramento].

    Decisão do SimSES [29] (`peak_shaving_perfect_foresight.py`, l. 53-67), caso II de [14]."""
    acima_da_margem = (soc_ini - p.reserva_soc) * E_i          # (SOC_{i-1} - m) E_i [kWh]
    if acima_da_margem < E_pico:                               # 1o caso: falta energia para o pico
        falta = E_pico - acima_da_margem                       #   recarrega o que falta...
        return falta / p.eta_ch / p.dt_h                       #   ...dividido por eta_ch
    if soc_ini < p.reserva_soc:                                # 2o caso: SOC abaixo da margem m
        falta = (p.reserva_soc - soc_ini) * E_i                #   recarrega até ela
        return falta / p.dt_h
    return 0.0                                                 # 3o caso: não recarrega


def recarga(folga: float, pedido_regra4: float, soc_ini: float, E_i: float,
            p: ParametrosOperacao) -> tuple[float, float, float]:
    """Potência de recarga da hora. Devolve (r_ch [kW no barramento], eta_inv, eta_batt).

    Eq. (7): r_ch = min{F ; P_inv/eta_inv ; (SOC_max - SOC_{i-1}) E_i / (eta_inv eta_batt dt) ;
    C_ch,max E_nom / eta_inv}. Na regra 4 entra também o pedido do passo 3; nas outras regras ele
    é infinito, ou seja, não limita."""
    # PASSO 1 - quando não há recarga.
    if folga <= 0 or pedido_regra4 <= 0:              # a regra não deixa, ou a regra 4 não pede
        return 0.0, 1.0, 1.0
    if soc_ini >= p.SOC_max:                          # bateria cheia
        return 0.0, 1.0, 1.0

    # PASSO 2 - os limites que não dependem do SOC.
    limite_pcs = p.P_ch_max_kW                                         # 2o termo: P_inv / eta_inv
    limite_celula = potencia_ca_da_carga(p.C_ch_max_h * p.E_nom_kWh)   # 4o termo: C_ch,max E_nom / eta_inv
    pedido = min(folga, pedido_regra4, limite_pcs, limite_celula)      # o que se quer recarregar
    eta_inv = eta_pcs(pedido)                                          # do PCS

    # PASSO 3 - eta_batt: eficiência de carga da célula na taxa C do pedido, do lado da bateria
    #   (curva medida da célula, [22]; Seção II-C). Como no SimSES, lida no pedido.
    eta_batt = float(celula.eta_carga(eta_inv * pedido / p.E_nom_kWh))

    # PASSO 4 - 3o termo da Eq. (7): o que leva o SOC ao máximo em uma hora ([10] eq. (13)).
    limite_soc = (p.SOC_max - soc_ini) * E_i / (eta_inv * eta_batt * p.dt_h)   # [kW]

    # PASSO 5 - Eq. (7) completa: vale o menor ([10] eqs. (14) e (16)).
    r_ch = min(pedido, limite_soc)
    return r_ch, eta_inv, eta_batt


# ---------------------------------------------------------------------------
# Regra 4: energia exigida pelos picos - Eqs. (8) e (9)
# ---------------------------------------------------------------------------
def energia_pico(liq: np.ndarray, P_ps: float, eta_ch: float, horizonte_h: int,
                 p_max: float = np.inf) -> np.ndarray:
    """Energia exigida pelos picos à frente, E_pico(t) [kWh, dt = 1 h], eqs. (8) e (9).

    liq: carga líquida P_net de todas as horas [kW]. Valor negativo de E_pico: sobra de energia.
    O teste `tests/test_simses_literal.py` confere esta função contra a classe
    `PeakEnergyForecaster` do SimSES [29]."""
    # PASSO 1 - Eq. (8): saldo de cada hora, delta_j = P_ps - P_net,j.
    #   Positivo = folga (dá para recarregar); negativo = excesso (a bateria precisa cobrir).
    delta = P_ps - np.asarray(liq, float)
    #   Limita à potência do PCS, para mais e para menos, como f(x) de [14], eq. (3).
    delta = np.clip(delta, -p_max, p_max)
    #   1a linha da eq. (8): só a FOLGA é multiplicada por eta_ch (parte da energia se perde).
    #   2a linha da eq. (8): o EXCESSO fica como está.
    delta = np.where(delta > 0, delta * eta_ch, delta)

    # PASSO 2 - saldo acumulado desde a primeira hora: acum[k] = delta_0 + delta_1 + ... + delta_k.
    #   Serve de atalho: a soma dos saldos da hora t+1 até a hora k é acum[k] - acum[t].
    acum = np.cumsum(delta)

    # PASSO 3 - Eq. (9), hora por hora: E_pico(t) = - (menor soma dos saldos de t+1 até k), t < k <= t+H.
    E_pico = np.empty(len(delta))
    for t in range(len(delta)):
        futuro = acum[t + 1 : t + 1 + horizonte_h]       # acum das H horas seguintes (t+1 ... t+H)
        if len(futuro) == 0:                             # última hora: não há futuro para olhar
            E_pico[t] = -np.inf
        else:
            #   menor soma de t+1 até k = (menor acum[k]) - acum[t]; o sinal de menos da eq. (9)
            #   inverte a ordem. Com dt = 1 h, kW x 1 h = kWh.
            E_pico[t] = acum[t] - futuro.min()
    return E_pico


# ---------------------------------------------------------------------------
# As 87.672 horas - Eqs. (2) e (3)
# ---------------------------------------------------------------------------
def _limitar(x: float, lo: float, hi: float) -> float:
    """x, sem passar de lo para baixo nem de hi para cima."""
    return max(lo, min(hi, x))


def simular_operacao(df: pd.DataFrame, p: ParametrosOperacao,
                     soh: np.ndarray | None = None) -> pd.DataFrame:
    """Opera o BESS hora a hora sobre `df` (colunas P_carga_kW e P_pv_kW; índice horário).

    soh: SOH de capacidade usado em cada hora [p.u.], o do fim da hora anterior (eq. (16));
    None = 1 em todas as horas (capacidade nominal).

    Devolve um DataFrame com P_carga_kW, P_pv_kW, P_bess_kW, P_grid_kW, SOC_pu (fim da hora),
    SOC_ini_pu (início da hora), C_rate (lado da bateria, sobre a capacidade nominal),
    I_cel_A (corrente por célula [A], módulo) e T_cel_C (temperatura da célula no início da hora [C]).
    """
    # ---- CONFERE O PEDIDO: regra desconhecida, ou sem o parâmetro dela, para com erro.
    if p.regra not in par.REGRAS:
        raise ValueError(f"regra {p.regra!r} fora de {par.REGRAS}")
    if p.regra == "limiar" and p.P_low_kW is None:
        raise ValueError("a regra 'limiar' precisa de P_low_kW")
    if p.regra == "previsao" and p.eta_ch is None:
        raise ValueError("a regra 'previsao' precisa de eta_ch")

    # ---- LÊ AS SÉRIES: carga, PV (Seção II) e SOH de cada hora (Seção III-H).
    P_load = df["P_carga_kW"].to_numpy(dtype=float)
    P_pv = df["P_pv_kW"].to_numpy(dtype=float)
    hora = df.index.hour.to_numpy()                    # hora do dia, 0 a 23 (só a regra 2 usa)
    n = len(df)                                        # 87.672 horas nos dez anos
    soh = np.ones(n) if soh is None else np.asarray(soh, dtype=float)
    if len(soh) != n or not np.all((soh > 0) & (soh <= 1)):
        raise ValueError("soh precisa ter len(df) valores em (0, 1]")

    # ---- SÓ NA REGRA 4: energia que os picos à frente exigem, em todas as horas (eqs. (8) e (9)).
    E_pico = None
    if p.regra == "previsao":
        E_pico = energia_pico(P_load - P_pv, p.P_ps_kW, p.eta_ch, p.horizonte_h, p.P_dis_max_kW)

    # ---- VETORES DE SAÍDA: um valor por hora.
    soc = np.empty(n)
    soc_inicio = np.empty(n)
    P_bess = np.empty(n)
    P_rede = np.empty(n)
    taxa_c = np.empty(n)
    corrente = np.empty(n)
    temperatura = np.empty(n)

    # ---- LAÇO: uma volta por hora.
    soc_ini = _limitar(p.SOC_0, p.SOC_min, p.SOC_max)  # SOC no começo da simulação
    T_K = par.T_AMB_C + termico.KELVIN                 # a célula começa na temperatura ambiente
    for t in range(n):
        E_i = p.E_nom_kWh * soh[t]                     # Eq. (16): capacidade disponível na hora [kWh]
        P_net = P_load[t] - P_pv[t]                    # carga líquida [kW]; negativa = sobra de PV

        # PASSO 1 - Eq. (6): quanto descarregar (zero se a carga não passa do nível).
        r_disch, eta_inv, eta_batt = descarga(P_net, soc_ini, E_i, p)

        # PASSO 2 - Eq. (7): se a carga não passa do nível, quanto recarregar.
        r_ch = 0.0
        if P_net <= p.P_ps_kW:
            folga = folga_da_regra(P_net, hora[t], p)
            pedido = np.inf                            # regras 1 a 3: só os limites da Eq. (7)
            if p.regra == "previsao":
                pedido = pedido_da_regra4(soc_ini, E_i, E_pico[t], p)
            r_ch, eta_inv, eta_batt = recarga(folga, pedido, soc_ini, E_i, p)

        # PASSO 3 - Eq. (2): potência da rede (positiva = compra; negativa = exporta).
        P_grid = P_net - r_disch + r_ch

        # PASSO 4 - Eq. (3): SOC do fim da hora. Em cada hora, só um dos dois casos acontece.
        if r_ch > 0:                                   # recarga: chega menos energia à célula
            P_bat = eta_inv * r_ch                     #   potência depois do PCS [kW]
            soc_fim = soc_ini + eta_batt * P_bat * p.dt_h / E_i
        else:                                          # descarga: a célula fornece mais do que entrega
            P_bat = r_disch / eta_inv                  #   potência antes do PCS [kW]; 0 se a bateria parou
            soc_fim = soc_ini - P_bat / eta_batt * p.dt_h / E_i
        #   Guarda de arredondamento: um erro numérico não tira o SOC da janela.
        soc_fim = _limitar(soc_fim, p.SOC_min - par.TOL_SOC, p.SOC_max + par.TOL_SOC)

        # PASSO 5 - guarda os resultados da hora.
        soc_inicio[t] = soc_ini                        # SOC do início (entra na temperatura)
        soc[t] = soc_fim                               # SOC do fim (entra no envelhecimento; o SimSES grava assim, [22] l. 108-109)
        P_bess[t] = r_disch - r_ch                     # > 0 descarrega; < 0 recarrega
        P_rede[t] = P_grid
        taxa_c[t] = P_bat / p.E_nom_kWh                # taxa C [1/h], sobre a capacidade nominal, como o SimSES ([22] setPowerStoragePowerFlow.m l. 44-45)
        # PASSO 6 - temperatura da célula (Seção III-F): corrente pela taxa C, I = C Q_nom;
        #   R_i no SOC e na temperatura do INÍCIO da hora; grava a do início e avança uma hora.
        I = taxa_c[t] * par.Q_CELULA_AH               # corrente por célula [A], módulo
        R = celula.r_interna(soc_ini, T_K, carregando=r_ch > 0)
        corrente[t] = I
        temperatura[t] = T_K - termico.KELVIN          # temperatura do INÍCIO da hora [C]
        T_K = termico.temperatura_no_fim_da_hora(T_K, I, R)
        soc_ini = soc_fim                              # o fim desta hora é o início da próxima

    return pd.DataFrame({
        "P_carga_kW": P_load,
        "P_pv_kW": P_pv,
        "P_bess_kW": P_bess,
        "P_grid_kW": P_rede,
        "SOC_pu": soc,
        "SOC_ini_pu": soc_inicio,
        "C_rate": taxa_c,
        "I_cel_A": corrente,
        "T_cel_C": temperatura,
    }, index=df.index)
