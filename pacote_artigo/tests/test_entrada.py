"""Série de entrada (Seção II): tipo de dia, índice mensal, geometria solar, lacunas e PV."""
import numpy as np
import pandas as pd
import pytest

from modelo import caminhos, carga, pv
from modelo import parametros as par


# ---------------- carga ----------------
@pytest.mark.parametrize("ano", range(par.ANO_INI, par.ANO_FIM + 1))
def test_todo_dia_tem_um_tipo(ano):
    f = carga.feriados(ano)
    dias = pd.date_range(f"{ano}-01-01", f"{ano}-12-31", freq="D").date
    tipos = {carga.tipo_dia(d, f) for d in dias}
    assert tipos <= {carga.DIA_UTIL, carga.SABADO, carga.DOMINGO_FERIADO}


def test_carnaval_so_a_terca():
    f = carga.feriados(2024)
    assert pd.Timestamp("2024-02-13").date() in f        # terça de carnaval
    assert pd.Timestamp("2024-02-12").date() not in f    # segunda de carnaval


def test_indice_mensal_tem_maximo_1_e_ignora_o_nivel_de_cada_ano():
    forma = {m: 1.0 + 0.1 * m for m in range(1, 13)}
    consumo = {(ano, m): nivel * forma[m] for ano, nivel in ((2020, 1.0), (2021, 5.0)) for m in range(1, 13)}
    ind = carga.indice_mensal(consumo)
    assert max(ind.values()) == pytest.approx(1.0)
    assert ind[12] == pytest.approx(1.0) and ind[1] == pytest.approx(forma[1] / forma[12])


def test_pico_da_serie_e_o_de_projeto_no_mes_de_indice_1():
    pu = {carga.DIA_UTIL: np.linspace(0.5, 1.0, 24), carga.SABADO: np.full(24, 0.4),
          carga.DOMINGO_FERIADO: np.full(24, 0.3)}
    s = carga.serie_carga(pu, {m: 1.0 for m in range(1, 13)}, 2021, 2021)
    assert len(s) == 8760
    assert s.max() == pytest.approx(1000.0 * par.P_PICO_MW)


# ---------------- PV ----------------
def test_declinacao_nula_no_dia_81():
    assert pv.declinacao_solar(81) == pytest.approx(0.0, abs=1e-12)


def test_equacao_do_tempo_no_dia_81():
    assert pv.equacao_do_tempo_min(81) == pytest.approx(-7.53, abs=1e-12)


def test_noite_e_dia_o_ano_inteiro():
    dias = pd.date_range("2025-01-01", "2025-12-31", freq="D")
    assert (pv.seno_altura_solar(dias + pd.Timedelta(minutes=30)) < 0).all()
    assert (pv.seno_altura_solar(dias + pd.Timedelta(hours=12, minutes=30)) > 0).all()


def _bruto():
    idx = pd.date_range("2020-01-01", "2020-01-31 23:00", freq="h")
    dia, hora = idx.day.to_numpy(), idx.hour.to_numpy()
    return pd.DataFrame({"G": 10.0 * hora + 1000.0 * (dia % 2), "T": 0.1 * hora + 5.0 * (dia % 3)}, index=idx)


def test_noite_em_branco_vira_zero():
    b = _bruto()
    b.loc[pd.Timestamp("2020-01-10 06:00"), "G"] = np.nan      # 02 h a 03 h local
    assert pv.preencher(b).loc[pd.Timestamp("2020-01-10 06:00"), "G"] == 0.0


def test_lacuna_curta_interpola():
    b = _bruto()
    antes, depois = b.loc["2020-01-10 14:00", "G"], b.loc["2020-01-10 17:00", "G"]
    b.loc[[pd.Timestamp("2020-01-10 15:00"), pd.Timestamp("2020-01-10 16:00")], "G"] = np.nan
    out = pv.preencher(b)
    assert out.loc["2020-01-10 15:00", "G"] == pytest.approx(antes + (depois - antes) / 3)


def test_lacuna_longa_usa_a_media_da_hora_no_mes():
    b = _bruto()
    horas = pd.date_range("2020-01-11 13:00", "2020-01-11 17:00", freq="h")
    b.loc[horas, "G"] = np.nan
    out = pv.preencher(b)
    for t in horas:
        assert out.loc[t, "G"] == pytest.approx(b["G"][b.index.hour == t.hour].dropna().mean())


def test_hora_local_le_o_rotulo_h_mais_4_utc():
    utc = pd.date_range("2020-01-01", periods=48, freq="h")
    pre = pd.DataFrame({"G": np.arange(48.0), "T": 100 + np.arange(48.0)}, index=utc)
    local = pd.date_range("2020-01-01 00:00", periods=10, freq="h")
    np.testing.assert_array_equal(pv.na_hora_local(pre, local)["G"].to_numpy(), np.arange(4.0, 14.0))


def test_noct_e_stc():
    assert pv.temperatura_celula(20.0, 800.0) == pytest.approx(par.NOCT_C)
    assert pv.potencia_cc_por_kwp(1000.0, 25.0) == pytest.approx(1.0)
    assert pv.potencia_cc_por_kwp(1000.0, 35.0) == pytest.approx(1 - 0.0029 * 10)


def test_fator_de_perdas():
    assert par.FATOR_PERDAS_PV == pytest.approx(0.9208, abs=1e-4)


def test_tamanho_do_pv_fecha_o_consumo_anual():
    idx = pd.date_range("2020-01-01", "2021-12-31 23:00", freq="h")
    p_pv, P_carga = pd.Series(0.2, index=idx), pd.Series(800.0, index=idx)
    p_fv = pv.tamanho_pv_kwp(pv.media_anual(P_carga), pv.media_anual(p_pv))
    assert (p_fv * p_pv).sum() == pytest.approx(P_carga.sum())


# ---------------- série que acompanha o pacote ----------------
@pytest.mark.skipif(not caminhos.ENTRADA.exists(), reason="série de entrada ausente")
def test_serie_de_entrada_tem_os_valores_da_tabela_i():
    b = pd.read_parquet(caminhos.ENTRADA)
    assert len(b) == 87672 and not b.isna().any().any()
    assert b.P_carga_kW.max() == pytest.approx(1000.0)
    assert b.P_carga_kW.sum() / 10 / 1000 == pytest.approx(4905.1, abs=0.05)
    assert (b.P_carga_kW - par.FATOR_PV_ADOTADO * b.P_pv_kW).max() == pytest.approx(992.8, abs=0.05)
