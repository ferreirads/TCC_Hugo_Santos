"""Eficiência da célula x taxa C [22], e as tabelas copiadas contra os .mat do SimSES.

Os testes contra os .mat rodam só quando a pasta `OpenSimSES` de [22]
(https://mediatum.ub.tum.de/1401541) está em `dados/simses/OpenSimSES` ou quando a variável de
ambiente SIMSES_DIR aponta para ela; sem isso, são pulados.
"""
import os
from pathlib import Path

import numpy as np
import pytest

from modelo import caminhos, celula
from modelo import parametros as par

SIMSES = Path(os.environ.get("SIMSES_DIR", caminhos.RAIZ / "dados" / "simses" / "OpenSimSES"))
precisa_simses = pytest.mark.skipif(not SIMSES.is_dir(), reason="pasta OpenSimSES do SimSES ausente")


def test_passa_pelos_pontos_medidos():
    for c, e in zip(celula.C_CARGA, celula.ETA_CARGA):
        assert float(celula.eta_carga(c)) == pytest.approx(e, abs=1e-12)
    for c, e in zip(celula.C_DESCARGA, celula.ETA_DESCARGA):
        assert float(celula.eta_descarga(c)) == pytest.approx(e, abs=1e-12)


def test_limitada_a_1_perto_de_C_zero():
    assert float(celula.eta_carga(0.0)) == 1.0
    assert float(celula.eta_descarga(0.0)) == 1.0


def test_sinal_da_taxa_c_nao_importa():
    assert float(celula.eta_carga(-0.5)) == float(celula.eta_carga(0.5))


def test_sinal_da_tabela_e_o_do_simses():
    """[22]: potência positiva carrega (storage.m, l. 37); etaBatt em (discharge, charge)
    (createBatteryData.m, l. 96): taxa C < 0 é descarga. Pontos perto de 1 C."""
    assert float(celula.eta_descarga(0.99435784)) == pytest.approx(0.94594123)
    assert float(celula.eta_carga(0.99186284)) == pytest.approx(0.96053374)


# Valores do MATLAB R2025b, interp1(ramo, C, 'pchip') sobre o .mat de [22], rodado pelo autor
# em 2026-11-16 (C [1/h], eta de descarga = ramo negativo, eta de carga = ramo positivo), antes do limite em 1.
MATLAB_PCHIP = [
    (0.0000, 1.0018347057, 1.0034526019),
    (0.0200, 1.0000793423, 1.0015886696),
    (0.0500, 0.9974056934, 0.9984970845),
    (0.2286, 0.9827483702, 0.9805909921),
    (0.5000, 0.9695148698, 0.9719043587),
    (1.0000, 0.9456699059, 0.9605352316),
    (1.5000, 0.9269847142, 0.9623358822),
]


@pytest.mark.parametrize("c, e_descarga, e_carga", MATLAB_PCHIP)
def test_pchip_bate_o_matlab(c, e_descarga, e_carga):
    """Mesma curva do SimSES em MATLAB (setupEtaBatt.m, l. 23-29). Tolerância 1e-7: a tabela
    daqui tem 8 casas; o .mat, precisão dupla."""
    assert float(celula.eta_carga(c)) == pytest.approx(min(e_carga, 1.0), abs=1e-7)
    assert float(celula.eta_descarga(c)) == pytest.approx(min(e_descarga, 1.0), abs=1e-7)


@precisa_simses
def test_tabela_de_eficiencia_bate_o_mat():
    import scipy.io as sio
    eff = sio.loadmat(SIMSES / "03_TechParameters" / "CLFP_Sony_US26650_Experiment_Efficiency.mat")["efficiency"]
    np.testing.assert_allclose(celula.EFICIENCIA_SIMSES, eff, atol=1e-8)


@precisa_simses
def test_tabelas_de_resistencia_e_termicas_batem_o_mat():
    import scipy.io as sio
    c = sio.loadmat(SIMSES / "03_TechParameters" / "CLFP_Sony_US26650_Experiment_OCV_R.mat",
                    struct_as_record=False, squeeze_me=True)["Cell"]
    np.testing.assert_allclose(celula.RI_CARGA, np.asarray(c.Ri_Ch), atol=1e-8)
    np.testing.assert_allclose(celula.RI_DESCARGA, np.asarray(c.Ri_Disch), atol=1e-8)
    np.testing.assert_allclose(celula.SOC_GRADE, np.asarray(c.Ri_Ch_SOCvalues), atol=1e-9)
    np.testing.assert_allclose(celula.T_GRADE_K, np.asarray(c.Ri_Ch_Tvalues), atol=1e-9)
    assert par.C_TH_JK == pytest.approx(float(c.m) * float(c.cp), abs=1e-3)
    assert par.R_TH_KW == pytest.approx(1.0 / (float(c.alpha) * float(c.A)), abs=1e-3)
    assert par.Q_CELULA_AH == pytest.approx(float(c.Q_Nom) / 3600.0, abs=1e-6)
