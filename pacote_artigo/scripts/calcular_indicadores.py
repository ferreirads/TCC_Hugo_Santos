"""
Indicadores da Seção IV a partir da grade (`scripts.rodar_grade`).

Saída (saida/):
    indicadores.csv            uma linha por caso e regra: nível de corte, eta_ch, SOH, Q_cal e Q_cyc
                               finais, SOC médio, FEC por ano, horas acima do nível, meios ciclos,
                               taxa C e temperatura (descrição das colunas no README)
    soh_horario_<caso>.csv     SOH de cada hora nas quatro regras, BESS de 1.000 kWh (Fig. 7)
    carga.csv                  estatísticas da carga e do PV de entrada (Seção II, Tabela I)
    estados.csv                fração das horas em descarga, recarga e parada por faixa de SOC,
                               nos 72 casos (Fig. 10)
    taxa_c_temperatura.csv     fração dos meios ciclos por faixa de taxa C e das horas por faixa de
                               aquecimento da célula, somando os 36 casos de cada cenário (Fig. 11)
    aquecimento_regime.csv     aquecimento de regime I^2 R_i R_th nas maiores taxas C (Tabela III)

Uso: python -m scripts.calcular_indicadores
Tempo: cerca de 10 s.
"""
from __future__ import annotations

if __package__ in (None, ""):               # botão Run do VSCode: põe a raiz do pacote no caminho
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd

from modelo import caminhos, celula, envelhecimento, indicadores
from modelo import parametros as par


def main() -> None:
    caminhos.SAIDA.mkdir(exist_ok=True)
    resumo = pd.read_csv(caminhos.RESUMO_GRADE)
    linhas, soh = [], {}
    for _, r in resumo.iterrows():
        tr = pd.read_parquet(caminhos.GRADE / r.regra / f"{r.caso}.parquet")
        linhas.append({**r.drop("sha256").to_dict(), **indicadores.indicadores(tr, r.linha_kW)})
        if r.Y_kWh == par.BANCO_EXEMPLO_KWH:
            pe = envelhecimento.perdas(tr)
            soh.setdefault(r.caso, pd.DataFrame({"timestamp": pe["timestamp"]}))[r.regra] = pe["SOH_pct"]
    pd.DataFrame(linhas).to_csv(caminhos.INDICADORES, index=False, float_format="%.6f")
    for caso, tab in soh.items():
        tab[["timestamp", *par.REGRAS]].to_csv(caminhos.SAIDA / f"soh_horario_{caso}.csv",
                                                index=False, float_format="%.5f")

    base = pd.read_parquet(caminhos.ENTRADA)
    anos = indicadores.ANOS
    pv = par.FATOR_PV_ADOTADO * base["P_pv_kW"]
    pd.DataFrame([{
        "horas": len(base), "carga_max_kW": base["P_carga_kW"].max(),
        "carga_min_kW": base["P_carga_kW"].min(), "carga_media_kW": base["P_carga_kW"].mean(),
        "carga_MWh_ano": base["P_carga_kW"].sum() / 1000 / anos,
        "pv025_max_kW": pv.max(),
        "pv025_MWh_ano": pv.sum() / 1000 / anos,
        "liquida025_max_kW": (base["P_carga_kW"] - pv).max(),
        "pv025_exportado_frac": (pv - base["P_carga_kW"]).clip(lower=0).sum() / pv.sum(),
    }]).to_csv(caminhos.SAIDA / "carga.csv", index=False, float_format="%.3f")
    evidencias(pd.read_csv(caminhos.INDICADORES))
    taxa_c_temperatura(pd.read_csv(caminhos.INDICADORES))
    print("OK", caminhos.INDICADORES)


# Faixas de SOC da Fig. 10 (parada com SOC alto, médio e baixo): escolha de apresentação.
FAIXAS_SOC = (0.3, 0.7)


def evidencias(ind: pd.DataFrame) -> None:
    """Horas por estado da bateria nos 72 casos (Fig. 10): contagens sobre as trajetórias, sem
    conta de modelo."""
    baixo, alto = FAIXAS_SOC
    tol = par.TOL_DESCARGA_KW
    linhas = []
    for _, r in pd.read_csv(caminhos.RESUMO_GRADE).iterrows():
        tr = pd.read_parquet(caminhos.GRADE / r.regra / f"{r.caso}.parquet")
        p, soc = tr["P_bess_kW"], tr["SOC_pu"]
        # Hora parada = SOC andou menos que o limiar de parada do detector de meios ciclos
        # (LIMIAR_SOC_PARADO, [22]). Sem isso, os restos de recarga da regra 4 abaixo da
        # margem (pedido sem dividir pela eficiência, como no SimSES [29]) contavam como recarga.
        andou = np.abs(np.diff(np.r_[par.SOC_INICIAL, soc.to_numpy()])) > par.LIMIAR_SOC_PARADO
        descarga, recarga = (p > tol) & andou, (p < -tol) & andou
        parada = ~(descarga | recarga)
        linhas.append({
            "caso": r.caso, "regra": r.regra, "fator_pv": float(r.fator_pv), "Y_kWh": float(r.Y_kWh),
            "frac_descarga": float(descarga.mean()),
            "frac_recarga": float(recarga.mean()),
            "frac_parada_soc_alto": float((parada & (soc >= alto)).mean()),
            "frac_parada_soc_meio": float((parada & (soc >= baixo) & (soc < alto)).mean()),
            "frac_parada_soc_baixo": float((parada & (soc < baixo)).mean()),
            "SOC_medio": float(soc.mean()),
        })
    pd.DataFrame(linhas).to_csv(caminhos.SAIDA / "estados.csv", index=False, float_format="%.6f")


# Faixas da Fig. 11: escolha de apresentação.
FAIXAS_C = (0.05, 0.1, 0.2, 0.5)             # taxa C média do meio ciclo [1/h]
FAIXAS_DT = (0.01, 0.1, 0.5, 1.0)            # aquecimento da célula acima do ambiente [K]


def _faixas(x: np.ndarray, cortes: tuple) -> list[float]:
    n, _ = np.histogram(x, bins=np.r_[-np.inf, cortes, np.inf])
    return list(n / max(len(x), 1))


def taxa_c_temperatura(ind: pd.DataFrame) -> None:
    """Fig. 11 e Tabela III. Contagens sobre as trajetórias e o aquecimento de regime da eq. (10),
    dT = I^2 R_i R_th, com I = C Q_nom e o maior R_i das tabelas de carga e de descarga entre os
    SOCs 0,10 e 0,90 a 25 C (cota superior: escolha deste trabalho)."""
    meios, dT, c_hora = {0.0: [], 0.25: []}, {0.0: [], 0.25: []}, {0.0: 0.0, 0.25: 0.0}
    for _, r in pd.read_csv(caminhos.RESUMO_GRADE).iterrows():
        f = 0.25 if r.fator_pv > 0 else 0.0
        tr = pd.read_parquet(caminhos.GRADE / r.regra / f"{r.caso}.parquet")
        meios[f].append(envelhecimento.detectar_meios_ciclos(tr["SOC_pu"].to_numpy())["C_medio"].abs().to_numpy())
        dT[f].append(tr["T_cel_C"].to_numpy() - par.T_AMB_C)
        c_hora[f] = max(c_hora[f], float(tr["C_rate"].abs().max()))
    linhas = []
    for f in (0.25, 0.0):
        c, d = np.concatenate(meios[f]), np.concatenate(dT[f])
        linhas.append({"fator_pv": f, "n_meios": len(c), "n_horas": len(d),
                       **{f"meios_C_{k}": v for k, v in enumerate(_faixas(c, FAIXAS_C))},
                       **{f"horas_dT_{k}": v for k, v in enumerate(_faixas(d, FAIXAS_DT))},
                       "C_hora_max": c_hora[f], "dT_max_K": float(d.max()), "dT_medio_K": float(d.mean())})
    pd.DataFrame(linhas).to_csv(caminhos.SAIDA / "taxa_c_temperatura.csv", index=False, float_format="%.6f")
    T_K = par.T_AMB_C + 273.15
    R = max(celula.r_interna(s, T_K, car) for s in np.linspace(0.10, 0.90, 81) for car in (True, False))
    casos = [("maior taxa C média de um meio ciclo, com PV", float(ind[ind.fator_pv > 0].C_meio_medio.max())),
             ("maior taxa C média de um meio ciclo, sem PV", float(ind[ind.fator_pv == 0].C_meio_medio.max())),
             ("maior taxa C de uma hora, com PV", c_hora[0.25]),
             ("maior taxa C de uma hora, sem PV", c_hora[0.0])]
    pd.DataFrame([{"caso": nome, "C_h": c, "I_A": c * par.Q_CELULA_AH, "R_mohm": 1000 * R,
                   "calor_mW": 1000 * (c * par.Q_CELULA_AH) ** 2 * R,
                   "dT_regime_K": (c * par.Q_CELULA_AH) ** 2 * R * par.R_TH_KW} for nome, c in casos]
                 ).to_csv(caminhos.SAIDA / "aquecimento_regime.csv", index=False, float_format="%.6f")


if __name__ == "__main__":
    main()
