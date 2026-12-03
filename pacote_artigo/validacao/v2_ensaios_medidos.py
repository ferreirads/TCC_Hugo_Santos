"""Validação 2 - envelhecimento do modelo contra os ensaios medidos da própria célula.

Compara as eqs. (9) e (10) com os pontos medidos por Naumann et al.:
  - calendário a 25, 40 e 60 °C, SOC 100 %, até 885 dias ([8], Fig. 6b, p. 164);
  - ciclagem pura a 1, 0,5 e 0,2 C, DOC 80 %, 40 °C ([9], Fig. 6b, p. 8);
  - dois perfis dinâmicos de 885 dias, a cerca de 40 °C ([9], Fig. 8, p. 10).
Os pontos foram lidos dos vetores das figuras dos PDFs e estão em dados/ensaios_naumann.csv.
Os perfis de SOC dos ensaios dinâmicos foram reconstruídos da Fig. 2 de [9] (p. 5), por duas vias
(a curva de SOC e a curva de taxa C integrada), em dados/perfil_*.csv; são aproximados.

Erro = modelo - medido, em pontos percentuais (p.p.) de capacidade.

Uso (na pasta do pacote):  python -m validacao.v2_ensaios_medidos
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from modelo import envelhecimento as en

DADOS = Path(__file__).resolve().parent / "dados"
SAIDA = Path(__file__).resolve().parents[1] / "saida" / "validacao"

# Detector de meios ciclos com passo de 1 min: os mesmos limiares de [22] que o modelo usa
# (modelo/parametros.py), escritos em função do passo e avaliados aqui com 60 s.
DT_MIN_S = 60.0
LIMIAR_SOC_1MIN = 10 * 2.2769e-08 * DT_MIN_S
LIMIAR_RITMO_1MIN = 0.01 * DT_MIN_S / 60


def resumo(nome: str, erro: np.ndarray, medido_fim: float, modelo_fim: float) -> dict:
    return dict(ensaio=nome, n_pontos=len(erro), medido_fim_pct=medido_fim, modelo_fim_pct=modelo_fim,
                erro_medio_pp=erro.mean(), erro_max_abs_pp=np.abs(erro).max(),
                rmse_pp=math.sqrt((erro ** 2).mean()))


def calendario(d: pd.DataFrame) -> list[dict]:
    """Eq. (9) com T e SOC fixos: Q_cal = k_T(T) k_SOC(SOC) sqrt(t)."""
    L = []
    for T, g in d[d.ensaio == "calendario"].groupby("T_C"):
        g = g.sort_values("x")
        modelo = float(en.k_temp(T) * en.k_soc(1.0)) * np.sqrt(g.x.to_numpy() * 86400)
        L.append(resumo(f"calendário {T:.0f} °C, SOC 100 %", modelo - g.perda_pct.to_numpy(),
                        g.perda_pct.iloc[-1], modelo[-1]))
    return L


def ciclagem(d: pd.DataFrame) -> list[dict]:
    """Eq. (10) com C e DOC fixos: Q_cyc = k_C(C) k_DOC(DOC) sqrt(FEC).
    A Fig. 6b de [9] mostra o ajuste com k_DOC = 1; o modelo usa k_DOC(0,8). As duas formas."""
    L = []
    for C, g in d[d.ensaio == "ciclagem"].groupby("C_rate"):
        g = g.sort_values("x")
        for rotulo, kd in (("k_DOC = 1, como na figura", 1.0), ("k_DOC(0,8), como no modelo", float(en.k_doc(0.8)))):
            modelo = float(en.k_crate(C)) * kd * np.sqrt(g.x.to_numpy())
            L.append(resumo(f"ciclagem {C:g} C, DOC 80 %, {rotulo}", modelo - g.perda_pct.to_numpy(),
                            g.perda_pct.iloc[-1], modelo[-1]))
    return L


def dinamicos(d: pd.DataFrame) -> list[dict]:
    """Perfil de um dia repetido até 885 dias. Ciclagem pela eq. (10) com os meios ciclos do perfil
    (FEC virtual só com a ciclagem, como no modelo); calendário pela eq. (9) com o SOC do perfil."""
    info = pd.read_csv(DADOS / "perfis_dinamicos.csv").set_index("perfil")
    L = []
    for nome, p in info.iterrows():
        med = d[d.ensaio == nome].sort_values("x")
        perfil = pd.read_csv(DADOS / f"perfil_{nome}.csv")
        for via in ("SOC_pela_curva_de_SOC", "SOC_pela_curva_de_C"):
            soc = perfil[via].to_numpy()
            tres = np.r_[soc, soc, soc]                       # meios ciclos do perfil do meio
            m = en.detectar_meios_ciclos(tres, dt_s=DT_MIN_S, l_soc=LIMIAR_SOC_1MIN, l_ritmo=LIMIAR_RITMO_1MIN)
            m = m[(m.i_ini >= soc.size) & (m.i_ini < 2 * soc.size)]
            k = en.k_crate(m.C_medio.abs().to_numpy()) * en.k_doc(m.DOC.to_numpy())
            k2_por_repeticao = float((k ** 2 * m.DOC.to_numpy() / 2).sum())
            rep_por_dia = p.repeticoes / 885
            kc2 = float(((en.k_temp(p.T_C) * en.k_soc(soc[:-1])) ** 2).mean())
            cyc = lambda dias: math.sqrt(k2_por_repeticao * rep_por_dia * dias)
            cal = lambda dias: math.sqrt(kc2 * 86400 * dias)
            modelo = np.array([cyc(x) + cal(x) for x in med.x])
            r = resumo(f"perfil {nome}, {via.replace('SOC_pela_', 'via ').replace('_', ' ')}",
                       modelo - med.perda_pct.to_numpy(), med.perda_pct.iloc[-1], modelo[-1])
            r.update(ciclagem_modelo_fim_pct=cyc(med.x.iloc[-1]), calendario_modelo_fim_pct=cal(med.x.iloc[-1]),
                     ciclagem_autores_pct=p.perda_ciclagem_autores_pct,
                     calendario_autores_pct=p.perda_calendario_autores_pct)
            L.append(r)
    return L


def main() -> pd.DataFrame:
    d = pd.read_csv(DADOS / "ensaios_naumann.csv")
    r = pd.DataFrame(calendario(d) + ciclagem(d) + dinamicos(d))
    SAIDA.mkdir(parents=True, exist_ok=True)
    r.to_csv(SAIDA / "v2_ensaios_medidos.csv", index=False, float_format="%.4f")
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(r[["ensaio", "n_pontos", "medido_fim_pct", "modelo_fim_pct", "erro_medio_pp",
                 "erro_max_abs_pp", "rmse_pp"]].round(2).to_string(index=False))
    return r


if __name__ == "__main__":
    main()
