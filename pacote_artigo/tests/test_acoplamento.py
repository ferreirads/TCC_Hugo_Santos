"""Bateria envelhecendo na operação (eq. (16)) e trajetória completa."""
import numpy as np
import pandas as pd

from modelo import acoplamento, regras


def _df(n_dias=60):
    rng = np.random.default_rng(3)
    idx = pd.date_range("2020-01-01", periods=24 * n_dias, freq="h")
    hora = idx.hour.to_numpy()
    carga = 600 + 300 * ((hora >= 8) & (hora < 20)) + rng.uniform(0, 100, len(idx))
    pv = np.clip(np.sin((hora - 6) / 12 * np.pi), 0, None) * 800
    return pd.DataFrame({"P_carga_kW": carga, "P_pv_kW": pv}, index=idx)


def test_soh_de_uso_e_o_da_hora_anterior():
    pe = pd.DataFrame({"SOH_pct": [99.0, 98.0, 97.0]})
    assert acoplamento.soh_de_uso(pe).tolist() == [1.0, 0.99, 0.98]


def test_trajetoria_tem_as_colunas_e_nao_tem_nan():
    tr = acoplamento.montar_trajetoria(_df(10), regras.parametros_caso(1000.0, 700.0))
    assert list(tr.columns) == acoplamento.COLUNAS_TRAJETORIA
    assert not tr.isna().any().any()


def test_ponto_fixo_converge_e_e_consistente():
    """No ponto fixo, o SOH usado na operação é o que sai das perdas dessa operação."""
    tr, pe, hist = acoplamento.operar_envelhecendo(_df(), regras.parametros_caso(1000.0, 700.0))
    assert hist[-1] < 1e-4
    assert len(tr) == len(pe)
    assert pe.SOH_pct.is_monotonic_decreasing
