"""Pastas do pacote, relativas à raiz (a pasta que contém `modelo/`)."""
from __future__ import annotations

if __name__ == "__main__":                 # botão Run: roda a Seção 1 do passo a passo e abre o resultado
    import sys
    from pathlib import Path as _Path
    sys.path[0] = str(_Path(__file__).resolve().parents[1])
    from passo_a_passo.relatorio import abrir
    abrir("1")
    sys.exit()

from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

BRUTOS = RAIZ / "dados" / "brutos"
CTR = BRUTOS / "CTR_ANEEL" / "ctr-curvas-carga-consumidor-tipo.parquet"
EPE = BRUTOS / "EPE_ANUARIO" / "Dados brutos.xlsx"
A807 = BRUTOS / "INMET_A807"
SHA256_BRUTOS = BRUTOS / "SHA256SUMS.txt"

ENTRADA = RAIZ / "dados" / "entrada" / "carga_pv_2016_2025.parquet"
ENTRADA_RESUMO = ENTRADA.with_suffix(".json")

SAIDA = RAIZ / "saida"
GRADE = SAIDA / "grade"
RESUMO_GRADE = GRADE / "resumo_grade.csv"
INDICADORES = SAIDA / "indicadores.csv"
FIGURAS = SAIDA / "figuras"
TABELAS = SAIDA / "tabelas"

REFERENCIA_ARTIGO = RAIZ / "referencia" / "indicadores_artigo.csv"


def nome_caso(fator_pv: float, E_nom_kWh: float) -> str:
    """Nome do caso nos arquivos: pv0.25_Y1000 (com PV, 1.000 kWh) ou pv0.00_Y1000 (sem PV)."""
    return f"pv{fator_pv:.2f}_Y{int(round(E_nom_kWh)):04d}"
