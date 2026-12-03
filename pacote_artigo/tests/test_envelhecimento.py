"""Perda por calendário (eq. (11)), meios ciclos, perda por ciclagem (eq. (13)) e SOH (eq. (15))."""
import math

import numpy as np
import pandas as pd
import pytest

from modelo import envelhecimento as env
from modelo import parametros as par

HORAS_10_ANOS = 87672


# ---------------- calendário ----------------
def test_k_temp_a_25C_e_o_k_ref():
    assert env.k_temp(25.0) == pytest.approx(par.K_REF_CAL, rel=1e-12)


def test_k_temp_cresce_com_a_temperatura():
    assert env.k_temp(27.5) > env.k_temp(25.0)


def test_k_soc():
    """c (SOC - 0,5)^3 + d: 2,8575 x 0,4^3 + 0,60225 = 0,78513."""
    assert env.k_soc(0.90) == pytest.approx(0.78513, abs=5e-6)


def test_condicao_fixa_reproduz_a_forma_fechada():
    """Passo a passo com T e SOC fixos = k sqrt(t): o tempo virtual não conta duas vezes."""
    q = env.perda_calendario(np.full(HORAS_10_ANOS, 0.90), np.full(HORAS_10_ANOS, 25.0))
    assert q[-1] == pytest.approx(env.k_temp(25.0) * env.k_soc(0.90) * math.sqrt(HORAS_10_ANOS * par.DT_S),
                                  rel=1e-12)


def test_perda_nao_depende_do_passo():
    fina = env.perda_calendario(np.full(240, 0.90), np.full(240, 25.0), dt_s=900.0)
    grossa = env.perda_calendario(np.full(60, 0.90), np.full(60, 25.0))
    assert fina[-1] == pytest.approx(grossa[-1], rel=1e-12)


def test_cada_hora_usa_o_soc_da_propria_linha():
    a = env.perda_calendario([0.90, 0.20], [25.0, 25.0])
    b = env.perda_calendario([0.90, 0.90], [25.0, 25.0])
    assert a[0] == pytest.approx(b[0], rel=1e-15) and a[1] < b[1]


def test_perda_nunca_diminui():
    soc = np.tile([0.9, 0.5, 0.2, 0.6], 50)
    T = np.tile([25.0, 26.0, 27.0, 25.5], 50)
    assert (np.diff(env.perda_calendario(soc, T)) > 0).all()


@pytest.mark.parametrize("soc, T", [([0.9, 0.9], [24.0, 25.0]), ([0.9, 0.9], [25.0, 61.0]),
                                    ([0.9, 1.1], [25.0, 25.0])])
def test_fora_da_faixa_do_ajuste_e_recusado(soc, T):
    with pytest.raises(ValueError):
        env.perda_calendario(soc, T)


# ---------------- meios ciclos ----------------
def test_limiares_com_passo_de_1_h():
    assert par.LIMIAR_SOC_PARADO == pytest.approx(0.00082, abs=5e-6)
    assert par.LIMIAR_RITMO == pytest.approx(0.6)


def test_inversao_fecha_o_meio_ciclo():
    m = env.detectar_meios_ciclos([0.9, 0.8, 0.7, 0.8, 0.9, 0.9, 0.9])
    assert m[["i_ini", "i_fim"]].values.tolist() == [[0, 2], [2, 4]]
    assert m.C_medio.tolist() == pytest.approx([0.1, -0.1])


def test_soc_parado_nao_e_meio_ciclo():
    assert env.detectar_meios_ciclos(np.full(50, 0.9)).empty


def test_parada_por_variacao_abaixo_do_limiar_fecha():
    assert env.detectar_meios_ciclos([0.9, 0.8, 0.7, 0.6995, 0.699, 0.698, 0.698]).i_fim.iloc[0] == 2


def test_mudanca_de_ritmo_fecha():
    assert env.detectar_meios_ciclos([0.1, 0.15, 0.2, 0.9, 0.9, 0.9]).i_fim.iloc[0] == 2


def test_ultimo_trecho_nao_e_contado():
    m = env.detectar_meios_ciclos([0.9, 0.8, 0.7, 0.6])
    assert m[["i_ini", "i_fim"]].values.tolist() == [[0, 2]]


def test_ruido_numerico_nao_vira_meio_ciclo():
    soc = [0.9, 0.9, 0.9 - 1e-16, 0.9, 0.9, 0.8, 0.7, 0.7]
    assert env.detectar_meios_ciclos(soc, l_doc=0.0).DOC.min() < 1e-12
    assert env.detectar_meios_ciclos(soc).DOC.min() > 1e-12


def test_soma_das_profundidades_fecha_com_a_variacao_do_soc():
    rng = np.random.default_rng(42)
    soc = np.clip(0.5 + np.cumsum(rng.normal(0, 0.02, 500)), 0.1, 0.9)
    m = env.detectar_meios_ciclos(soc, l_doc=0.0)
    assert m.DOC.sum() == pytest.approx(np.abs(np.diff(soc)).sum() - abs(soc[-1] - soc[-2]), rel=1e-12)


# ---------------- ciclagem ----------------
def _meios(doc, c, n):
    return pd.DataFrame({"i_fim": np.arange(1, n + 1), "DOC": doc, "C_medio": c})


def test_fator_de_taxa_c():
    """a C + b; o sinal da corrente não muda o fator; abaixo de 0,2 C a reta segue até C = 0."""
    assert env.k_crate(0.03087) == pytest.approx(0.0630 * 0.03087 + 0.0971, rel=1e-12)
    assert env.k_crate(-0.03087) == env.k_crate(0.03087)
    assert env.k_crate(0.0) == pytest.approx(par.B_CIC)


def test_fator_de_profundidade():
    assert env.k_doc(0.0926144) == pytest.approx(0.56651, abs=5e-6)


def test_meios_ciclos_iguais_reproduzem_a_forma_fechada():
    n, doc, c = 4000, 0.8, 0.5
    q = env.perda_ciclagem(_meios(doc, c, n))
    assert q[-1] == pytest.approx(env.k_crate(c) * env.k_doc(doc) * np.sqrt(n * doc / 2), rel=1e-12)


def test_degrau_entra_na_hora_seguinte_ao_fechamento():
    assert env.serie_horaria_ciclagem([0.1, 0.3], [2, 4], 6).tolist() == pytest.approx([0, 0, 0, 0.1, 0.1, 0.3])


def test_degrau_na_ultima_hora_fica_nela():
    assert env.serie_horaria_ciclagem([0.1, 0.3], [2, 5], 6).tolist() == pytest.approx([0, 0, 0, 0.1, 0.1, 0.3])


# ---------------- SOH ----------------
def test_soh_e_100_menos_as_duas_perdas():
    n = 500
    rng = np.random.default_rng(5)
    tr = pd.DataFrame({"timestamp": pd.date_range("2020-01-01", periods=n, freq="h"),
                       "SOC_pu": np.clip(0.5 + np.cumsum(rng.normal(0, 0.03, n)), 0.1, 0.9),
                       "T_cel_C": 25.0})
    pe = env.perdas(tr)
    np.testing.assert_allclose(pe.SOH_pct, 100 - pe.Q_cal_pct - pe.Q_cyc_pct, rtol=0, atol=1e-12)
    assert pe.SOH_pct.is_monotonic_decreasing
