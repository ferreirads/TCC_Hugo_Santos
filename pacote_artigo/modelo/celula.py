"""
Dados medidos da célula Sony/Murata US26650FTC1 distribuídos com o SimSES [22].

1. Eficiência da célula x taxa C (Seção II-C): eta_batt das eqs. (3) a (5). Tabela de 14
   pontos do arquivo `03_TechParameters/CLFP_Sony_US26650_Experiment_Efficiency.mat` de [22],
   com o sinal de [22] (taxa C < 0 = descarga, > 0 = carga). Entre os pontos e fora deles, como
   no SimSES: cada ramo (carga, descarga) é interpolado por pchip, extrapolado nas pontas pelo
   polinômio do intervalo da ponta e limitado a 1 ([22], `@storage/setupEtaBatt.m`, l. 23-29).
   O SimSES amostra a curva numa grade e lê o ponto por arredondamento para cima; aqui a curva
   é avaliada direto na taxa C.
2. Resistência interna R_i(SOC, T) de carga e de descarga: entra só no calor da eq. (10)
   (Seção III-F). Tabelas 11 x 4 dos campos `Ri_Ch` e `Ri_Disch` do arquivo
   `03_TechParameters/CLFP_Sony_US26650_Experiment_OCV_R.mat` de [22], com a temperatura em
   kelvin. As colunas de 40 C e 60 C são iguais no arquivo (sem dado próprio acima de 40 C).
A capacidade nominal da célula, que dá a corrente I = C Q_nom, está em parametros.Q_CELULA_AH.

Os valores estão copiados aqui porque os .mat não acompanham este pacote. O teste
`tests/test_celula.py` confere a cópia contra os .mat quando a variável de ambiente
SIMSES_DIR aponta para a pasta `OpenSimSES` de [22]. Aviso de licença do SimSES:
AVISOS_DE_TERCEIROS.md.
"""
from __future__ import annotations

if __name__ == "__main__":                 # botão Run: roda a Seção 5 do passo a passo e abre o resultado
    import sys
    from pathlib import Path as _Path
    sys.path[0] = str(_Path(__file__).resolve().parents[1])
    from passo_a_passo.relatorio import abrir
    abrir("5")
    sys.exit()

from bisect import bisect_right

import numpy as np
from scipy.interpolate import PchipInterpolator

# ---------------------------------------------------------------------------
# 1. Eficiência x taxa C (o modelo do artigo): (taxa C [1/h], eta [-]); taxa C < 0 = descarga, > 0 = carga, o sinal de
#    [22]: `@storage/storage.m`, l. 37, e `03_TechParameters/createBatteryData.m`, l. 96.
# ---------------------------------------------------------------------------
EFICIENCIA_SIMSES = np.array([
    [-1.98617159, 0.91710517],
    [-1.49025425, 0.92724240],
    [-0.99435784, 0.94594123],
    [-0.74682579, 0.96128686],
    [-0.49860771, 0.96956932],
    [-0.24948611, 0.98142984],
    [-0.09973720, 0.99297103],
    [ 0.09958671, 0.99297103],
    [ 0.24928062, 0.97944300],
    [ 0.49790558, 0.97196802],
    [ 0.74545483, 0.96440451],
    [ 0.99186284, 0.96053374],
    [ 1.47952075, 0.96234243],
    [ 1.95742959, 0.95937282],
])

_descarga = EFICIENCIA_SIMSES[EFICIENCIA_SIMSES[:, 0] < 0]
_carga = EFICIENCIA_SIMSES[EFICIENCIA_SIMSES[:, 0] > 0]
C_CARGA = _carga[:, 0]
ETA_CARGA = _carga[:, 1]
C_DESCARGA = np.abs(_descarga[:, 0])[::-1]  # |taxa C| crescente
ETA_DESCARGA = _descarga[:, 1][::-1]

_PCHIP_CARGA = PchipInterpolator(C_CARGA, ETA_CARGA, extrapolate=True)
_PCHIP_DESCARGA = PchipInterpolator(C_DESCARGA, ETA_DESCARGA, extrapolate=True)


def _avaliar(f: PchipInterpolator, c_rate) -> np.ndarray:
    """pchip do ramo no |C|, limitado a 1 ([22], setupEtaBatt.m, l. 23-29)."""
    # pchip = curva suave que passa pelos pontos medidos sem inventar ondas entre eles.
    # A tabela começa em cerca de 0,1 C; abaixo, a curva é prolongada e nunca passa de 1.
    c = np.abs(np.asarray(c_rate, dtype=float))
    return np.minimum(f(c), 1.0)


def eta_carga(c_rate) -> np.ndarray:
    """Eficiência de carga da célula [-] na taxa C dada [1/h] (escalar ou vetor)."""
    return _avaliar(_PCHIP_CARGA, c_rate)


def eta_descarga(c_rate) -> np.ndarray:
    """Eficiência de descarga da célula [-] na taxa C dada [1/h] (escalar ou vetor)."""
    return _avaliar(_PCHIP_DESCARGA, c_rate)


# ---------------------------------------------------------------------------
# 2. Resistência interna [Ohm]: 11 SOC x 4 temperaturas.
# ---------------------------------------------------------------------------
SOC_GRADE = np.array([-0.01, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 1.01])
T_GRADE_K = np.array([283.15, 298.15, 313.15, 333.15])          # 10, 25, 40 e 60 C

RI_CARGA = np.array([
    [0.0535531483, 0.0375836744, 0.0304768527, 0.0304768527],
    [0.0535531483, 0.0375836744, 0.0304768527, 0.0304768527],
    [0.0592173071, 0.0413992758, 0.0330855186, 0.0330855186],
    [0.0584505265, 0.0413992758, 0.0331491446, 0.0331491446],
    [0.0592809132, 0.0417790836, 0.0326401367, 0.0326401367],
    [0.0626482792, 0.0447670414, 0.0352466905, 0.0352466905],
    [0.0675456574, 0.0476950182, 0.0376665904, 0.0376665904],
    [0.0707893754, 0.0497906156, 0.0389391104, 0.0389391104],
    [0.0691993175, 0.0468047112, 0.0355669325, 0.0355669325],
    [0.0806525729, 0.0534216206, 0.0399547322, 0.0399547322],
    [0.0806525729, 0.0534216206, 0.0399547322, 0.0399547322],
])
RI_DESCARGA = np.array([
    [0.194952789,  0.0616855569, 0.0440901742, 0.0440901742],
    [0.194952789,  0.0616855569, 0.0440901742, 0.0440901742],
    [0.0807749387, 0.0503749925, 0.0384301024, 0.0384301024],
    [0.0750552334, 0.0488455509, 0.037541588,  0.037541588],
    [0.0748097881, 0.051762822,  0.0400185937, 0.0400185937],
    [0.0693901245, 0.0478279352, 0.0383756756, 0.0383756756],
    [0.0651209537, 0.0442662805, 0.0351215505, 0.0351215505],
    [0.0615034375, 0.0417858424, 0.0328946406, 0.0328946406],
    [0.0648224269, 0.0465559157, 0.0377234346, 0.0377234346],
    [0.0614324622, 0.042546505,  0.0339783186, 0.0339783186],
    [0.0614324622, 0.042546505,  0.0339783186, 0.0339783186],
])

# Listas: a consulta roda uma vez por hora, em escalar.
_SOC_L, _T_L = SOC_GRADE.tolist(), T_GRADE_K.tolist()
_TABELA = {True: RI_CARGA.tolist(), False: RI_DESCARGA.tolist()}


def _posicao(x: float, eixo: list[float]) -> tuple[int, float]:
    """Onde x caiu na tabela: (intervalo, fração do caminho dentro dele, de 0 a 1)."""
    if x <= eixo[0]:                                 # antes da tabela: fica na borda
        return 0, 0.0
    if x >= eixo[-1]:                                # depois da tabela: fica na borda
        return len(eixo) - 2, 1.0
    k = bisect_right(eixo, x) - 1                    # último ponto da tabela que não passa de x
    fracao = (x - eixo[k]) / (eixo[k + 1] - eixo[k])
    return k, fracao


def r_interna(soc: float, T_cel_K: float, carregando: bool) -> float:
    """R_i [Ohm] por interpolação bilinear no ponto (SOC, temperatura em KELVIN).
    `carregando` escolhe a tabela de carga ou de descarga."""
    # POR QUE BILINEAR: é a interpolação do SimSES em Python [29] (RegularGridInterpolator); o SimSES
    # em MATLAB [22] usa griddata (teste de 23/11/2026: sem efeito nos 72 casos).
    # PASSO 1 - escolhe a tabela.
    tab = _TABELA[bool(carregando)]
    # PASSO 2 - acha o retângulo da tabela onde o ponto caiu.
    i, a = _posicao(soc, _SOC_L)                     # linha e fração no SOC
    j, b = _posicao(T_cel_K, _T_L)                   # coluna e fração na temperatura
    # PASSO 3 - média dos 4 cantos do retângulo, cada um com o peso da proximidade.
    canto_00 = tab[i][j] * (1 - a) * (1 - b)
    canto_01 = tab[i][j + 1] * (1 - a) * b
    canto_10 = tab[i + 1][j] * a * (1 - b)
    canto_11 = tab[i + 1][j + 1] * a * b
    return canto_00 + canto_01 + canto_10 + canto_11

