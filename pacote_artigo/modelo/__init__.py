"""
Modelo do artigo: operação e envelhecimento de um BESS de células LFP em corte de pico.

Módulos, na ordem do método (Seção III do artigo):
    parametros      Tabelas I e II, com a origem de cada valor
    carga, pv,      série horária de entrada (Seção II)
    serie
    celula          eficiência e resistência interna medidas da célula [22]
    operacao        balanço, SOC, descarga e regras de recarga, eqs. (2)-(9)
    termico         temperatura da célula, eq. (10)
    envelhecimento  calendário, ciclagem e SOH, eqs. (11)-(15)
    acoplamento     bateria envelhecendo na operação, eq. (16)
    regras          nível de corte, eq. (1), e as quatro regras em cada banco
    indicadores     indicadores da Seção IV
    caminhos        pastas de dados e de saída, relativas à raiz do pacote
"""
import sys

PYTHON_MINIMO = (3, 12)
"""Versão mínima: a que o numpy 2.5.1 e o scipy 1.18.0 de requirements.txt exigem."""

if sys.version_info < PYTHON_MINIMO:
    raise RuntimeError(f"este pacote precisa de Python {PYTHON_MINIMO[0]}.{PYTHON_MINIMO[1]} ou mais novo; "
                       f"este é o {sys.version.split()[0]}")
