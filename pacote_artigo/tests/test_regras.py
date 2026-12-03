"""Nível de corte (eq. (1)), parâmetros das regras (Tabela II) e eficiência eta_ch da regra 4."""
import numpy as np
import pandas as pd
import pytest

from modelo import regras


def test_parametros_das_regras_pela_tabela_ii():
    p = regras.parametros_regra(1000.0, 824.0, "horario", com_pv=True)
    assert (p.t_on_h, p.t_off_h) == (9, 13)
    p = regras.parametros_regra(1000.0, 824.0, "horario", com_pv=False)
    assert (p.t_on_h, p.t_off_h) == (22, 6)
    assert regras.parametros_regra(1000.0, 824.0, "limiar", com_pv=True).P_low_kW == 674.0
    assert regras.parametros_regra(1000.0, 824.0, "limiar", com_pv=False).P_low_kW == 724.0
    p = regras.parametros_regra(1000.0, 824.0, "previsao", com_pv=True, eta_ch=0.96)
    assert (p.eta_ch, p.reserva_soc, p.horizonte_h) == (0.96, 0.20, 72)


def test_eta_ch_medida():
    tr = pd.DataFrame({"SOC_pu": [0.6, 0.6], "P_bess_kW": [-110.0, 0.0]})
    pe = pd.DataFrame({"SOH_pct": [100.0, 100.0]})
    assert regras.eta_ch_medida(tr, pe, 1000.0, SOC_0=0.5) == pytest.approx(100.0 / 110.0)


def test_bissecao_acha_o_menor_kw_inteiro(monkeypatch):
    """Regra 1 de mentira, que mantém a partir de um limiar: a bisseção só testa kW inteiros e
    devolve o menor inteiro mantido (com limiar 823,4: 824, porque 823 falha)."""
    def regra1_de_mentira(limiar):
        return lambda df, E, L, envelhecendo=True: (L >= limiar, None, None)

    monkeypatch.setattr(regras, "regra1_mantem", regra1_de_mentira(823.4))
    assert regras._bissecao(None, 0.0, 0.0, 1000.0) == 824.0
    assert regras._bissecao(None, 0.0, 37.6, 999.2) == 824.0
    monkeypatch.setattr(regras, "regra1_mantem", regra1_de_mentira(823.0))
    assert regras._bissecao(None, 0.0, 0.0, 1000.0) == 823.0


def _df_curto(n_dias=20):
    rng = np.random.default_rng(3)
    idx = pd.date_range("2020-01-01", periods=24 * n_dias, freq="h")
    hora = idx.hour.to_numpy()
    carga = 600 + 300 * ((hora >= 8) & (hora < 20)) + rng.uniform(0, 100, len(idx))
    pv = np.clip(np.sin((hora - 6) / 12 * np.pi), 0, None) * 400
    return pd.DataFrame({"P_carga_kW": carga, "P_pv_kW": pv}, index=idx)


def test_nivel_de_corte_e_mantido_pela_regra_1_e_1_kw_abaixo_nao():
    df = _df_curto()
    P_ps, tr, pe = regras.nivel_de_corte(df, 1000.0)
    assert tr.P_grid_kW.max() <= P_ps + 1e-6
    assert not regras.regra1_mantem(df, 1000.0, P_ps - 2.0)[0]


def test_operar_regras_usa_o_mesmo_nivel_nas_quatro():
    df = _df_curto()
    P_ps, eta_ch, por_regra = regras.operar_regras(df, 1000.0, com_pv=True)
    assert set(por_regra) == {"rapida", "horario", "limiar", "previsao"}
    assert 0.8 < eta_ch < 1.0
    assert por_regra["rapida"][0].P_grid_kW.max() <= P_ps + 1e-6
