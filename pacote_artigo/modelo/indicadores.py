"""
Indicadores de cada caso, lidos da trajetória (Seção IV). Não há conta de modelo aqui: só
médias, somas, máximos e contagens sobre a trajetória e os meios ciclos.

COMO RODAR: botão Run neste arquivo, ou a Seção 11 de passo_a_passo/passo_a_passo.py.
"""
from __future__ import annotations

if __name__ == "__main__":                 # botão Run: roda a Seção 11 do passo a passo e abre o resultado
    import sys
    from pathlib import Path as _Path
    sys.path[0] = str(_Path(__file__).resolve().parents[1])
    from passo_a_passo.relatorio import abrir
    abrir("11")
    sys.exit()

import pandas as pd

from . import envelhecimento
from . import parametros as par

ANOS = par.ANO_FIM - par.ANO_INI + 1


def indicadores(tr: pd.DataFrame, P_ps_kW: float) -> dict:
    """Indicadores de uma trajetória com nível de corte P_ps_kW (colunas de indicadores.csv)."""
    # PASSO 1 - meios ciclos do SOC (os mesmos do envelhecimento).
    meios = envelhecimento.detectar_meios_ciclos(tr["SOC_pu"].to_numpy())
    doc = meios["DOC"]
    taxa_c = meios["C_medio"].abs()
    # PASSO 2 - quanto a rede passou do nível em cada hora [kW] (negativo = ficou abaixo).
    excesso = tr["P_grid_kW"] - P_ps_kW
    # PASSO 3 - horas com corrente e dias com pelo menos uma hora de descarga.
    com_corrente = tr["C_rate"].abs() > 0
    P_bess = tr.set_index("timestamp")["P_bess_kW"]
    descarrega = (P_bess > par.TOL_DESCARGA_KW).astype(int)
    descarga_no_dia = descarrega.resample("D").max()         # 1 = o dia teve descarga
    descarga_kWh = tr["P_bess_kW"].clip(lower=0).sum()       # só a parte positiva, com dt = 1 h
    return {
        "n_meios": int(len(meios)),
        "frac_meios_abaixo_0p2C": float((taxa_c < par.FAIXA_CICLAGEM["C_rate"][0]).mean()),
        "DOC_medio": float(doc.mean()),                      # média simples entre meios ciclos
        "DOC_max": float(doc.max()),
        "C_meio_medio": float(taxa_c.mean()),                # taxa C de cada meio ciclo, média simples
        "C_meio_max": float(taxa_c.max()),
        "T_cel_medio_C": float(tr["T_cel_C"].mean()),
        "T_cel_max_C": float(tr["T_cel_C"].max()),
        "dias_com_descarga": int(descarga_no_dia.sum()),
        "descarga_MWh_ano": float(descarga_kWh / 1000 / ANOS),
        "SOC_medio": float(tr["SOC_pu"].mean()),
        "FEC_ano": float(doc.sum() / 2 / ANOS),              # cada meio ciclo vale DOC/2 FEC
        "horas_acima": int((excesso > par.TOL_REDE_KW).sum()),
        "excesso_max_kW": float(max(excesso.max(), 0.0)),
        "C_medio_com_corrente": float(tr.loc[com_corrente, "C_rate"].abs().mean()),
    }
