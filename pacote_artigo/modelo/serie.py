"""
Série horária de entrada da simulação, 2016-2025: carga (Seção II-A) e PV (Seção II-B).

O PV da série é o dimensionado pelo consumo anual (P_FV = E_carga,anual / Y_f); o cenário com
PV usa FATOR_PV_ADOTADO dessa série e o cenário sem PV, zero (ver `scripts/rodar_grade.py`).

COMO RODAR: botão Run neste arquivo, ou a Seção 4 de passo_a_passo/passo_a_passo.py.
"""
from __future__ import annotations

if __name__ == "__main__":                 # botão Run: roda a Seção 4 do passo a passo e abre o resultado
    import sys
    from pathlib import Path as _Path
    sys.path[0] = str(_Path(__file__).resolve().parents[1])
    from passo_a_passo.relatorio import abrir
    abrir("4")
    sys.exit()

from pathlib import Path

import pandas as pd

from . import carga, pv
from . import parametros as par


def gerar_series(arquivo_ctr: Path, arquivo_epe: Path, pasta_a807: Path,
                 ano_ini: int = par.ANO_INI, ano_fim: int = par.ANO_FIM) -> tuple[pd.DataFrame, dict]:
    """Devolve (DataFrame com P_carga_kW e P_pv_kW, índice horário 'timestamp'; resumo)."""
    # PASSO 1: carga de 2016 a 2025 (ANEEL + EPE).
    pu_d = carga.perfil_normalizado(arquivo_ctr)
    indice = carga.indice_mensal(carga.consumo_mensal_epe(arquivo_epe, ano_ini, ano_fim))
    P_carga = carga.serie_carga(pu_d, indice, ano_ini, ano_fim)

    # PASSO 2: PV por kWp (INMET), tamanho da planta = consumo anual / produtividade, e PV em kW.
    p_pv = pv.p_pv_por_kwp(pasta_a807, ano_ini, ano_fim)
    e_carga = pv.media_anual(P_carga)
    y_f = pv.media_anual(p_pv)
    p_fv = pv.tamanho_pv_kwp(e_carga, y_f)
    P_pv = (p_fv * p_pv).rename("P_pv_kW")

    # PASSO 3: confere se carga e PV têm as mesmas horas e nenhum vazio, e junta.
    if not P_carga.index.equals(P_pv.index):
        raise ValueError("as séries de carga e de PV não cobrem as mesmas horas")
    df = pd.DataFrame({"P_carga_kW": P_carga, "P_pv_kW": P_pv})
    if df.isna().any().any():
        raise ValueError("NaN na série de entrada")
    resumo = {
        "P_FV_consumo_anual_kWp": p_fv,
        "produtividade_kWh_kWp_ano": y_f,
        "consumo_anual_kWh": e_carga,
        "distribuidoras_A4": carga.numero_de_distribuidoras(arquivo_ctr),
    }
    return df, resumo
