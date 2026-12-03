"""Operação do BESS: balanço, SOC, descarga e as quatro regras de recarga (eqs. (2)-(9))."""
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from modelo import celula, operacao, regras
from modelo import parametros as par

ETA = par.ETA_PCS


def _df(carga, pv, inicio="2020-01-01 00:00"):
    idx = pd.date_range(inicio, periods=len(carga), freq="h")
    return pd.DataFrame({"P_carga_kW": np.asarray(carga, float), "P_pv_kW": np.asarray(pv, float)}, index=idx)


def _p(**kw):
    """Banco de 3.000 kWh com nível de 453,7 kW, regra 1 (valores só de teste)."""
    return replace(operacao.ParametrosOperacao(E_nom_kWh=3000.0, P_ps_kW=453.7), **kw)


def _ganho_carga(P_ch, E):
    """SOC ganho numa hora de recarga P_ch [kW] no barramento."""
    b = ETA * P_ch
    return float(celula.eta_carga(b / E)) * b / E


# ---------------- balanço, SOC e limites ----------------
def test_soc_sempre_dentro_dos_limites():
    rng = np.random.default_rng(0)
    p = _p()
    tr = operacao.simular_operacao(_df(rng.uniform(0, 1000, 500), rng.uniform(0, 1200, 500)), p)
    assert tr.SOC_pu.between(p.SOC_min - 1e-9, p.SOC_max + 1e-9).all()


def test_balanco_de_energia_numa_hora_de_descarga():
    """Eq. (3): SOC_i = SOC_{i-1} - r_disch dt / (eta_inv eta_batt E), eficiências lidas no pedido."""
    p = _p(SOC_0=0.90)
    tr = operacao.simular_operacao(_df([900.0, 900.0], [0.0, 0.0]), p)
    pedido = 900.0 - p.P_ps_kW
    assert pedido < p.P_dis_max_kW
    assert tr.P_bess_kW.iloc[0] == pytest.approx(pedido, abs=1e-6)
    P_bat = pedido / ETA
    eta_ch = float(celula.eta_descarga(P_bat / p.E_nom_kWh))
    soc_esperado = 0.90 - P_bat / (eta_ch * p.E_nom_kWh)
    assert tr.SOC_pu.iloc[0] == pytest.approx(soc_esperado, abs=1e-9)        # fim da hora
    assert tr.SOC_ini_pu.iloc[0] == pytest.approx(0.90, abs=1e-12)           # início da hora
    assert tr.SOC_ini_pu.iloc[1] == pytest.approx(soc_esperado, abs=1e-9)
    assert tr.C_rate.iloc[0] == pytest.approx(P_bat / p.E_nom_kWh, abs=1e-12)  # lado da bateria


def test_pcs_padrao_e_o_da_tabela_i():
    p = _p()
    assert p.P_dis_max_kW == 550.0
    assert p.P_ch_max_kW == pytest.approx(550.0 / 0.97, abs=1e-12)
    assert p.C_ch_max_h == pytest.approx(0.95)


def test_pcs_corta_a_descarga():
    """Excesso de 646,3 kW > 550 kW: o BESS entrega 550 kW e a rede passa do nível."""
    p = _p(SOC_0=0.90)
    tr = operacao.simular_operacao(_df([1100.0, 1100.0], [0.0, 0.0]), p)
    assert tr.P_bess_kW.iloc[0] == pytest.approx(550.0, abs=1e-9)
    assert tr.P_grid_kW.iloc[0] == pytest.approx(550.0, abs=1e-9)
    assert tr.C_rate.iloc[0] == pytest.approx(550.0 / 0.97 / 3000.0, abs=1e-12)
    livre = operacao.simular_operacao(_df([1100.0, 1100.0], [0.0, 0.0]), replace(p, P_dis_max_kW=float("inf")))
    assert livre.P_bess_kW.iloc[0] == pytest.approx(1100.0 - p.P_ps_kW, abs=1e-9)


def test_pcs_corta_a_recarga():
    """Sobra de PV de 2.000 kW: o barramento entrega 550/0,97 kW; as células recebem 550 kW."""
    tr = operacao.simular_operacao(_df([0.0, 0.0], [2000.0, 2000.0]), _p(SOC_0=0.10))
    assert tr.P_bess_kW.iloc[0] == pytest.approx(-550.0 / 0.97, abs=1e-9)
    assert tr.C_rate.iloc[0] == pytest.approx(550.0 / 3000.0, abs=1e-12)
    assert tr.P_grid_kW.iloc[0] == pytest.approx(-(2000.0 - 550.0 / 0.97), abs=1e-9)


def test_celula_limita_a_recarga_a_095C():
    """Banco de 400 kWh: 0,95 C = 380 kW nas células < 550 kW do PCS; passo de 0,5 h para o
    SOC máximo não limitar antes."""
    tr = operacao.simular_operacao(_df([0.0] * 2, [2000.0] * 2), _p(E_nom_kWh=400.0, SOC_0=0.10, dt_h=0.5))
    assert tr.C_rate.iloc[0] == pytest.approx(0.95, abs=1e-9)
    assert -tr.P_bess_kW.iloc[0] == pytest.approx(0.95 * 400.0 / 0.97, abs=1e-9)


def test_eficiencia_da_celula_varia_com_a_taxa_c():
    assert float(celula.eta_descarga(0.08)) > 0.98
    assert float(celula.eta_descarga(1.0)) < 0.97


def test_rede_fica_no_nivel_quando_ha_energia():
    tr = operacao.simular_operacao(_df([700.0] * 24, [0.0] * 24), _p(SOC_0=0.90))
    assert tr.P_grid_kW.iloc[0] <= 453.7 + 1e-6


def test_usa_a_janela_inteira_de_soc():
    """Sem reserva de backup, o SOC desce até o mínimo sob déficit constante."""
    p = _p()
    tr = operacao.simular_operacao(_df([900.0] * 400, [0.0] * 400), p)
    assert tr.SOC_pu.min() == pytest.approx(p.SOC_min, abs=1e-6)


def test_nunca_importa_e_exporta_na_mesma_hora():
    rng = np.random.default_rng(4)
    tr = operacao.simular_operacao(_df(rng.uniform(0, 1000, 600), rng.uniform(0, 1000, 600)), _p())
    assert not ((tr.P_grid_kW > 1e-6) & (tr.P_grid_kW < -1e-6)).any()


def test_deterministico():
    rng = np.random.default_rng(2)
    df = _df(rng.uniform(0, 1000, 300), rng.uniform(0, 1000, 300))
    pd.testing.assert_frame_equal(operacao.simular_operacao(df, _p()), operacao.simular_operacao(df, _p()))


# ---------------- capacidade envelhecendo (eq. (16)) ----------------
def test_soh_um_e_igual_a_capacidade_nominal():
    rng = np.random.default_rng(7)
    df = _df(rng.uniform(0, 1000, 300), rng.uniform(0, 1200, 300))
    pd.testing.assert_frame_equal(operacao.simular_operacao(df, _p()),
                                  operacao.simular_operacao(df, _p(), soh=np.ones(300)))


def test_soh_menor_anda_o_soc_mais_rapido():
    """Capacidade de 80 %: a mesma descarga tira 1/0,8 vezes mais SOC; a taxa C fica sobre a
    nominal, como no SimSES."""
    df = _df([900.0, 900.0], [0.0, 0.0])
    p = _p(P_ps_kW=500.0)
    a = operacao.simular_operacao(df, p)
    b = operacao.simular_operacao(df, p, soh=np.full(2, 0.8))
    assert b.P_bess_kW.iloc[0] == pytest.approx(a.P_bess_kW.iloc[0])
    assert b.C_rate.iloc[0] == pytest.approx(a.C_rate.iloc[0])
    assert (b.SOC_pu.iloc[0] - b.SOC_pu.iloc[1]) == pytest.approx((a.SOC_pu.iloc[0] - a.SOC_pu.iloc[1]) / 0.8)


def test_soh_invalido_e_recusado():
    df = _df([100.0, 100.0], [0.0, 0.0])
    with pytest.raises(ValueError):
        operacao.simular_operacao(df, _p(), soh=np.array([1.0, 0.0]))
    with pytest.raises(ValueError):
        operacao.simular_operacao(df, _p(), soh=np.ones(3))


# ---------------- regra 4: energia do pico (eqs. (8)-(9)) ----------------
def test_energia_pico_igual_a_definicao():
    rng = np.random.default_rng(42)
    liq = rng.uniform(200, 900, 300)
    P_ps, eta_ch, H = 550.0, 0.95, 72
    got = operacao.energia_pico(liq, P_ps, eta_ch, H)
    d = P_ps - liq
    d = np.where(d > 0, d * eta_ch, d)
    for t in range(len(liq) - 1):
        assert got[t] == pytest.approx(-np.cumsum(d[t + 1:t + 1 + H]).min(), abs=1e-9)


def test_energia_pico_limita_o_saldo_pela_potencia():
    got = operacao.energia_pico(np.array([0.0, 0.0, 2000.0, 0.0]), 500.0, 1.0, 72, p_max=550.0)
    assert got[1] == pytest.approx(550.0)


# ---------------- regras 1 a 4 ----------------
def _q(**kw):
    return replace(operacao.ParametrosOperacao(E_nom_kWh=1000.0, P_ps_kW=500.0, SOC_0=0.50), **kw)


def test_regra1_com_sobra_de_pv_recarrega_ate_o_nivel():
    tr = operacao.simular_operacao(_df([300.0], [400.0]), _q(SOC_0=0.10))
    # folga = 500 - (300 - 400) = 600 > 550/0,97: o PCS limita
    assert -tr.P_bess_kW.iloc[0] == pytest.approx(550.0 / ETA)
    assert tr.P_grid_kW.iloc[0] == pytest.approx(-100.0 + 550.0 / ETA)
    assert tr.SOC_pu.iloc[0] == pytest.approx(0.10 + _ganho_carga(550.0 / ETA, 1000.0))


def test_regra1_folga_da_rede():
    tr = operacao.simular_operacao(_df([420.0], [0.0]), _q())
    assert -tr.P_bess_kW.iloc[0] == pytest.approx(80.0)
    assert tr.P_grid_kW.iloc[0] == pytest.approx(500.0)


def test_regra2_so_na_janela_com_t_off_incluida():
    tr = operacao.simular_operacao(_df([420.0] * 24, [0.0] * 24), _q(regra="horario", t_on_h=9, t_off_h=13, SOC_0=0.10))
    recarrega = (tr.P_bess_kW < 0).to_numpy()
    assert recarrega[9:14].all() and not recarrega[:9].any() and not recarrega[14:].any()


def test_regra2_janela_que_cruza_a_meia_noite():
    tr = operacao.simular_operacao(_df([420.0] * 24, [0.0] * 24), _q(regra="horario", t_on_h=22, t_off_h=6, SOC_0=0.10))
    recarrega = (tr.P_bess_kW < 0).to_numpy()
    assert recarrega[:7].all() and recarrega[22:].all() and not recarrega[7:22].any()


def test_regra3_so_abaixo_do_limiar_e_ate_ele():
    tr = operacao.simular_operacao(_df([420.0, 380.0], [0.0, 0.0]), _q(regra="limiar", P_low_kW=400.0))
    assert tr.P_bess_kW.iloc[0] == pytest.approx(0.0)
    assert -tr.P_bess_kW.iloc[1] == pytest.approx(20.0)
    assert tr.P_grid_kW.iloc[1] == pytest.approx(400.0)


def test_regra3_sem_limiar_e_recusada():
    with pytest.raises(ValueError):
        operacao.simular_operacao(_df([1.0], [0.0]), _q(regra="limiar"))


def test_regra4_sem_pico_a_frente_e_acima_da_reserva_nao_recarrega():
    tr = operacao.simular_operacao(_df([300.0] * 10, [0.0] * 10), _q(regra="previsao", eta_ch=0.95))
    assert (tr.P_bess_kW == 0).all()


def test_regra4_abaixo_da_reserva_recarrega_ate_ela():
    tr = operacao.simular_operacao(_df([300.0] * 3, [0.0] * 3), _q(regra="previsao", eta_ch=0.95, SOC_0=0.10))
    assert -tr.P_bess_kW.iloc[0] == pytest.approx(100.0)          # (0,20 - 0,10) x 1.000 kWh
    assert tr.SOC_pu.iloc[0] == pytest.approx(0.10 + _ganho_carga(100.0, 1000.0))


def test_regra4_recarrega_a_energia_do_pico():
    tr = operacao.simular_operacao(_df([100.0, 700.0], [0.0, 0.0]), _q(regra="previsao", eta_ch=0.95, SOC_0=0.20))
    assert -tr.P_bess_kW.iloc[0] == pytest.approx(200.0 / 0.95)


def test_regra4_sem_eficiencia_e_recusada():
    with pytest.raises(ValueError):
        operacao.simular_operacao(_df([1.0], [0.0]), _q(regra="previsao"))


def test_regra_desconhecida_e_recusada():
    with pytest.raises(ValueError):
        operacao.simular_operacao(_df([1.0], [0.0]), _q(regra="ia"))


def test_descarga_e_a_mesma_nas_quatro_regras():
    df = _df([300.0, 800.0, 900.0, 650.0] * 6, [0.0] * 24)
    descargas = []
    for regra in par.REGRAS:
        p = regras.parametros_regra(1000.0, 500.0, regra, com_pv=False, eta_ch=0.95)
        tr = operacao.simular_operacao(df, replace(p, SOC_0=0.90))
        descargas.append(tr.P_bess_kW.clip(lower=0).to_numpy()[:2])   # 1o pico, antes de qualquer recarga
    for d in descargas[1:]:
        np.testing.assert_allclose(d, descargas[0])


# ---------------- limites de SOC e temperatura ----------------
def test_limite_de_soc_e_alcancado():
    """Descarga e recarga cortadas no limite: o SOC chega ao mínimo e ao máximo (eqs. (6) e (7))."""
    p = _p(P_ps_kW=0.0)
    tr = operacao.simular_operacao(_df([550.0] * 40, [0.0] * 40), p)
    assert tr.SOC_pu.min() == pytest.approx(p.SOC_min, abs=1e-12)
    tr = operacao.simular_operacao(_df([0.0] * 40, [2000.0] * 40), _p(SOC_0=0.10))
    assert tr.SOC_pu.max() == pytest.approx(p.SOC_max, abs=1e-12)


def test_temperatura_sobe_com_a_perda_e_volta_ao_ambiente():
    """Eq. (10): a célula esquenta enquanto descarrega e volta ao ambiente parada."""
    tr = operacao.simular_operacao(_df([1100.0] * 3 + [0.0] * 30, [0.0] * 33), _p(SOC_0=0.90, P_ps_kW=0.0))
    assert tr.T_cel_C.iloc[0] == pytest.approx(par.T_AMB_C)
    assert tr.T_cel_C.iloc[1] > par.T_AMB_C + 0.1
    assert tr.T_cel_C.iloc[-1] == pytest.approx(par.T_AMB_C, abs=1e-6)


def test_corrente_e_a_taxa_c_vezes_a_capacidade_nominal():
    """I = C Q_nom, a corrente que entra no calor da eq. (10)."""
    tr = operacao.simular_operacao(_df([900.0, 300.0], [0.0, 0.0]), _p(SOC_0=0.90))
    np.testing.assert_allclose(tr.I_cel_A, tr.C_rate * par.Q_CELULA_AH, atol=1e-12)
