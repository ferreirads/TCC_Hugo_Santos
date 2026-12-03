"""Temperatura da célula (eq. (10)) e resistência interna da célula [22]."""
import numpy as np
import pandas as pd
import pytest

from modelo import celula, operacao, termico
from modelo import parametros as par


def _op(carga, pv):
    idx = pd.date_range("2020-01-01", periods=len(carga), freq="h")
    df = pd.DataFrame({"P_carga_kW": carga, "P_pv_kW": pv}, index=idx)
    return operacao.simular_operacao(df, operacao.ParametrosOperacao(E_nom_kWh=3000.0, P_ps_kW=453.7))


def test_r_interna_reproduz_os_pontos_da_tabela():
    for i, soc in enumerate(celula.SOC_GRADE):
        for j, T in enumerate(celula.T_GRADE_K):
            assert celula.r_interna(soc, T, carregando=True) == pytest.approx(celula.RI_CARGA[i, j], abs=1e-9)
            assert celula.r_interna(soc, T, carregando=False) == pytest.approx(celula.RI_DESCARGA[i, j], abs=1e-9)


def test_carga_e_descarga_sao_tabelas_diferentes():
    assert celula.r_interna(0.10, 298.15, False) > celula.r_interna(0.10, 298.15, True)
    assert celula.r_interna(0.10, 298.15, False) == pytest.approx(0.061686, abs=1e-6)


def test_consulta_em_kelvin():
    """Consultar em 25 (graus C) por engano satura na borda fria da grade (10 C)."""
    assert celula.r_interna(0.5, 25.0, False) == pytest.approx(celula.RI_DESCARGA[5, 0], abs=1e-9)
    assert celula.r_interna(0.5, 298.15, False) != pytest.approx(celula.r_interna(0.5, 25.0, False), abs=1e-6)


def test_r_interna_satura_acima_de_40C():
    r60 = celula.r_interna(0.5, 333.15, True)
    assert celula.r_interna(0.5, 313.15, True) == pytest.approx(r60, abs=1e-9)
    assert celula.r_interna(0.5, 350.0, True) == pytest.approx(r60, abs=1e-9)


def test_sem_corrente_fica_no_ambiente():
    out = _op([0.0] * 48, [0.0] * 48)
    assert np.allclose(out["T_cel_C"], par.T_AMB_C, atol=1e-9)
    assert np.allclose(out["I_cel_A"], 0.0, atol=1e-12)


def test_nao_esfria_abaixo_do_ambiente():
    rng = np.random.default_rng(0)
    out = _op(rng.uniform(0, 1200, 400), rng.uniform(0, 1200, 400))
    assert (out["T_cel_C"] >= par.T_AMB_C - 1e-9).all()


def test_corrente_e_a_do_circuito():
    """Seção III-B: a corrente troca a potência da célula com a tensão U + R_i I.
    Fica perto de taxa C x capacidade x 3,2 V / U, uns 3 % abaixo da forma antiga."""
    rng = np.random.default_rng(1)
    op = _op(rng.uniform(0, 1500, 200), rng.uniform(0, 1500, 200))
    tem = op.I_cel_A > 0
    razao = op.I_cel_A[tem] / (op.C_rate[tem] * par.Q_CELULA_AH)
    assert razao.between(0.94, 1.03).all()


def test_regime_permanente_bate_a_formula():
    """Calor constante: T converge para T_amb + I^2 R R_th (dT/dt = 0 na eq. (10))."""
    I, R = 2.0, 0.05
    T = par.T_AMB_C + termico.KELVIN
    for _ in range(20):
        T = termico.temperatura_no_fim_da_hora(T, I, R)
    assert T == pytest.approx(par.T_AMB_C + termico.KELVIN + I ** 2 * R * par.R_TH_KW, abs=1e-9)
