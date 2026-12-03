"""Os parâmetros do código são os das Tabelas I e II do artigo."""
import pytest

from modelo import parametros as par


def test_tabela_i():
    assert (par.ANO_INI, par.ANO_FIM, par.DT_H) == (2016, 2025, 1.0)
    assert par.P_PICO_MW * 1000 == 1000.0
    assert par.LIMITE_INTERPOLACAO_H == 3
    assert (par.NOCT_C, par.GAMA_PMAX_POR_C) == (43.0, -0.0029)
    assert (par.PERDA_CABOS, par.PERDA_DESCASAMENTO, par.PERDA_SUJIDADE, par.PERDA_ESPECTRO) == \
        (0.0085, 0.0125, 0.05, 0.01)
    assert par.ETA_INVERSOR_PV == 0.983
    assert par.FATOR_PV_ADOTADO == 0.25
    assert (par.Q_CELULA_AH, par.I_CARGA_MAX_A) == (3.0, 2.85)
    assert par.C_CARGA_MAX_H == pytest.approx(0.95)
    assert (par.SOC_MIN, par.SOC_MAX) == (0.10, 0.90)
    assert (par.P_PCS_MAX_KW, par.ETA_PCS, par.T_AMB_C) == (550.0, 0.97, 25.0)
    assert par.BANCOS_KWH == (500.0, 1000.0, 1500.0, 2000.0, 2500.0, 3000.0, 3500.0, 4000.0, 4500.0)
    assert par.FATORES_PV == (0.25, 0.0)
    assert len(par.BANCOS_KWH) * len(par.FATORES_PV) * len(par.REGRAS) == 72


def test_valores_so_da_fig_1():
    assert par.TENSAO_BARRAMENTO_V == 380.0
    assert par.FAIXA_A4_KV == (2.3, 25.0)


def test_tabela_ii():
    assert par.RESOLUCAO_NIVEL_KW == 1.0
    assert par.JANELA_REGRA2_H == {True: (9, 13), False: (22, 6)}
    assert par.DISTANCIA_LIMIAR_KW == {True: 150.0, False: 100.0}
    assert (par.HORIZONTE_REGRA4_H, par.RESERVA_REGRA4_SOC) == (72, 0.20)
    assert round(par.C_TH_JK, 2) == 78.67 and round(par.R_TH_KW, 2) == 10.46
    assert round(par.R_TH_KW * par.C_TH_JK) == 823
    assert (par.K_REF_CAL, par.E_A_J_MOL, par.T_REF_K, par.R_GAS) == (0.0012571, 17126.0, 298.15, 8.314)
    assert (par.C_CAL, par.D_CAL) == (2.8575, 0.60225)
    assert (par.A_CIC, par.B_CIC, par.C_CIC, par.D_CIC) == (0.0630, 0.0971, 4.0253, 1.0923)
    assert par.SOH_FIM_DE_VIDA_PCT == 80.0
    assert par.TOL_SOH_PP == 1e-4
