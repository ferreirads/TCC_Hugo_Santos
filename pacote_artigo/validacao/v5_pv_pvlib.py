"""Validação 5 - geração fotovoltaica contra o pvlib.

pvlib é a biblioteca aberta de modelagem fotovoltaica mantida pelo Sandia National Laboratories
e pela comunidade (pvlib-python.readthedocs.io). Com a mesma irradiância e a mesma temperatura do
ar da estação A807, refaz pelas funções do pvlib os passos do modelo (modelo/pv.py):

  (a) posição do sol: a altura solar do modelo ([21], fórmulas aproximadas) contra o algoritmo
      SPA do pvlib, no meio de cada hora dos dez anos. No modelo, a altura só decide se uma hora
      sem leitura era noite; por isso conta também em quantas horas a classificação dia/noite muda;
  (b) temperatura do módulo pela NOCT: pvlib.temperature.ross;
  (c) potência CC: pvlib.pvsystem.pvwatts_dc, com o mesmo coeficiente de temperatura;
  (d) potência CA por kWp: (c) vezes a eficiência do inversor e as perdas, como no modelo.

O que fica fora: não há geração medida de uma usina no local para comparar; o pvlib confere as
contas, não a escolha das perdas (Tabela I).

Uso (na pasta do pacote, com os dados brutos do INMET em dados/brutos/INMET_A807; precisa do pvlib):
    python -m validacao.v5_pv_pvlib
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pvlib

from modelo import caminhos, pv
from modelo import parametros as par

SAIDA = caminhos.SAIDA / "validacao"


def main() -> pd.DataFrame:
    idx = pd.date_range(f"{par.ANO_INI}-01-01", f"{par.ANO_FIM}-12-31 23:00", freq="h", name="timestamp")
    g = pv.na_hora_local(pv.preencher(pv.ler_a807(caminhos.A807)), idx)
    G, T = g["G"].to_numpy(float), g["T"].to_numpy(float)

    # (a) altura do sol no meio da hora local (UTC-3, sem horário de verão, como o modelo)
    meio = idx + pd.Timedelta(minutes=30)
    sen_modelo = pv.seno_altura_solar(meio)
    alt_modelo = np.degrees(np.arcsin(np.clip(sen_modelo, -1, 1)))
    utc = (meio + pd.Timedelta(hours=par.FUSO_HORAS)).tz_localize("UTC")    # local = UTC - 3 h
    spa = pvlib.solarposition.get_solarposition(utc, par.LATITUDE_A807_GRAUS, par.LONGITUDE_A807_GRAUS)
    alt_pvlib = spa["elevation"].to_numpy()                                   # geométrica, sem refração
    d_alt = alt_modelo - alt_pvlib
    muda = int(((sen_modelo > 0) != (alt_pvlib > 0)).sum())

    # (b) a (d) com as funções do pvlib
    tc_modelo = pv.temperatura_celula(T, G)
    tc_pvlib = pvlib.temperature.ross(G, T, par.NOCT_C)
    pcc_modelo = pv.potencia_cc_por_kwp(G, tc_modelo)
    pcc_pvlib = pvlib.pvsystem.pvwatts_dc(G, tc_pvlib, pdc0=1.0, gamma_pdc=-abs(par.GAMA_PMAX_POR_C))
    pca_modelo = pv.potencia_ca_por_kwp(pcc_modelo)
    pca_pvlib = np.asarray(pcc_pvlib) * par.ETA_INVERSOR_PV * par.FATOR_PERDAS_PV
    serie = pd.read_parquet(caminhos.ENTRADA)                        # série que acompanha o pacote
    kwp = json.loads(caminhos.ENTRADA_RESUMO.read_text(encoding="utf-8"))["P_FV_consumo_anual_kWp"]
    d_serie = np.abs(serie.P_pv_kW.to_numpy() - pca_pvlib * kwp)

    # (e) efeito de (a): refaz o preenchimento das lacunas com o sol do SPA no lugar do do modelo
    original = pv.seno_altura_solar

    def seno_spa(t_local):
        u = (t_local + pd.Timedelta(hours=par.FUSO_HORAS)).tz_localize("UTC")
        e = pvlib.solarposition.get_solarposition(u, par.LATITUDE_A807_GRAUS, par.LONGITUDE_A807_GRAUS)
        return np.sin(np.radians(e["elevation"].to_numpy()))
    pv.seno_altura_solar = seno_spa
    try:
        p_spa = pv.p_pv_por_kwp(caminhos.A807)
    finally:
        pv.seno_altura_solar = original
    p_mod = pv.p_pv_por_kwp(caminhos.A807)
    horas_dif = int((np.abs(p_spa - p_mod) > 1e-12).sum())
    energia = 100 * (p_spa.sum() / p_mod.sum() - 1)

    r = pd.DataFrame([
        dict(passo="(a) altura do sol, modelo - SPA (graus)", maior=np.abs(d_alt).max(), media=d_alt.mean(),
             obs=f"classificação dia/noite muda em {muda} de {len(idx)} horas"),
        dict(passo="(b) temperatura do módulo (°C)", maior=np.abs(tc_modelo - tc_pvlib).max(), media=np.nan, obs=""),
        dict(passo="(c) potência CC (kW/kWp)", maior=np.abs(pcc_modelo - pcc_pvlib).max(), media=np.nan, obs=""),
        dict(passo="(d) potência CA (kW/kWp)", maior=np.abs(pca_modelo - pca_pvlib).max(), media=np.nan, obs=""),
        dict(passo="(d) série de entrada do pacote x pvlib (kW)", maior=d_serie.max(), media=np.nan,
             obs=f"P_FV = {kwp:.1f} kWp"),
        dict(passo="(e) série com o sol do SPA no preenchimento x modelo (kW/kWp)",
             maior=float(np.abs(p_spa - p_mod).max()), media=np.nan,
             obs=f"{horas_dif} horas mudam; energia dos dez anos {energia:+.4f} %"),
    ])
    SAIDA.mkdir(parents=True, exist_ok=True)
    r.to_csv(SAIDA / "v5_pv_pvlib.csv", index=False)
    with pd.option_context("display.width", 200, "display.max_colwidth", 60):
        print(r.to_string(index=False))
    return r


if __name__ == "__main__":
    main()
