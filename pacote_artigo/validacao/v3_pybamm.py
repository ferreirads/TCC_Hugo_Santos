"""Validação 3 - calendário, temperatura e circuito da célula contra o PyBaMM.

PyBaMM é um programa aberto de simulação de baterias (pybamm.org). Aqui ele resolve, com o seu
próprio integrador, as mesmas equações do modelo, com os mesmos dados da célula:

  (a) calendário, eq. (11): a forma diferencial d(Q_cal^2)/dt = k_T(T)^2 k_SOC(SOC)^2, que é a
      lei da raiz do tempo aplicada hora a hora, nos dez anos de quatro casos (uma regra cada);
  (b) temperatura, eq. (10): o modelo térmico concentrado do circuito de Thevenin do PyBaMM (sem
      ramos RC), com a corrente de cada hora da trajetória, em 2023, em seis casos;
  (c) SOC e tensão: o mesmo circuito, com a corrente da hora, partindo do SOC e da temperatura
      do início da hora. O PyBaMM conta o SOC em carga (Ah) e as perdas pelo circuito; o modelo
      conta o SOC em energia, com a eficiência da tabela medida (Seção III-B).

O circuito do PyBaMM precisa de uma tensão de circuito aberto, que o modelo do artigo não usa:
vai a curva medida da mesma célula distribuída com o SimSES [22] (campo `SOC_Uocv` de
`03_TechParameters/CLFP_Sony_US26650_Experiment_OCV_R.mat`), em dados/ocv_sony_us26650.csv.
Ela não entra no calor (variação entrópica nula), só na tensão e no SOC de (c).

O que fica fora: o envelhecimento do PyBaMM não é o de Naumann, e não há parâmetros da célula
Sony para um modelo eletroquímico; aqui o PyBaMM só resolve as equações do circuito e do calor.

Uso (na pasta do pacote, depois de python -m scripts.rodar_grade; precisa do pybamm):
    python -m validacao.v3_pybamm
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pybamm
from pathlib import Path

from modelo import caminhos, celula
from modelo import envelhecimento as en
from modelo import parametros as par

SAIDA = caminhos.SAIDA / "validacao"
OCV = np.loadtxt(Path(__file__).resolve().parent / "dados" / "ocv_sony_us26650.csv", delimiter=",", skiprows=1)
pybamm.set_logging_level("ERROR")

CASOS_CAL = [(r, 0.25, 1000.0) for r in par.REGRAS]
CASOS_CEL = [("horario", 0.25, 500.0), ("horario", 0.0, 500.0), ("rapida", 0.25, 1000.0),
             ("rapida", 0.0, 1000.0), ("previsao", 0.25, 1000.0), ("rapida", 0.25, 4500.0)]
ANO = 2023


def trajetoria(regra, pv, Y):
    tr = pd.read_parquet(caminhos.GRADE / regra / f"{caminhos.nome_caso(pv, Y)}.parquet")
    tr["SOC_ini"] = tr.SOC_pu.shift(1, fill_value=par.SOC_INICIAL)
    tr["soh_ini"] = (en.perdas(tr).SOH_pct / 100).shift(1, fill_value=1.0)
    return tr


# ---------------------------------------------------------------------------- (a) calendário
def calendario(regra, pv, Y) -> dict:
    tr = trajetoria(regra, pv, Y)
    k2 = (en.k_temp(tr.T_cel_C.to_numpy()) * en.k_soc(tr.SOC_pu.to_numpy())) ** 2   # %^2 por s
    n = len(k2)
    t = np.arange(n + 1) * 3600.0
    # k^2 constante dentro de cada hora (degrau): nós no início e 1 ms antes do fim de cada hora
    x, y = np.empty(2 * n), np.empty(2 * n)
    x[0::2], x[1::2] = t[:-1], t[1:] - 1e-3
    y[0::2], y[1::2] = k2, k2
    m = pybamm.BaseModel()
    q2 = pybamm.Variable("Q_cal^2")
    m.rhs = {q2: pybamm.Interpolant(x, y, pybamm.t, interpolator="linear")}
    m.initial_conditions = {q2: pybamm.Scalar(0.0)}
    m.variables = {"Q_cal^2": q2}
    # O integrador para em toda virada de hora (t_eval). Sem isso, um passo adaptativo longo pula as
    # variações de hora em hora: na 1ª rodada (30/11, ScipySolver só com o início e o fim) a regra 2
    # saiu 0,45 p.p. acima, erro do integrador e não do modelo.
    sol = pybamm.IDAKLUSolver(rtol=1e-10, atol=1e-12).solve(m, t_eval=t)
    q_pybamm = float(np.sqrt(sol["Q_cal^2"].entries[-1]))
    q_modelo = float(en.perdas(tr).Q_cal_pct.iloc[-1])
    return dict(caso=f"{regra} pv{pv} Y{Y:.0f}", Q_cal_modelo_pct=q_modelo, Q_cal_pybamm_pct=q_pybamm,
                diferenca_pp=q_pybamm - q_modelo)


# ---------------------------------------------------- (b) e (c) circuito e temperatura da célula
def _simulador():
    m = pybamm.equivalent_circuit.Thevenin(options={"number of rc elements": 0, "operating mode": "current"})
    m.events = []
    p = m.default_parameter_values
    soc_tab = np.linspace(0, 1, 1001)
    ocv_tab = np.interp(soc_tab, OCV[:, 0], OCV[:, 1])
    T_tab = np.array(celula._T_L) - 273.15                      # eixos da tabela de R_i do modelo
    S_tab = np.array(celula._SOC_L)

    def r0(T, I, soc):                                          # R_i bilinear, carga ou descarga
        f = lambda carregando: pybamm.Interpolant(
            (T_tab, S_tab), np.array(celula._TABELA[carregando]).T, [T, soc], interpolator="linear")
        return f(False) * (I > 0) + f(True) * (I <= 0)           # PyBaMM: I > 0 = descarga
    p.update({"Cell capacity [A.h]": "[input]", "Nominal cell capacity [A.h]": 3.0,
              "Ambient temperature [K]": par.T_AMB_C + 273.15, "Initial temperature [K]": "[input]",
              "Initial SoC": "[input]", "Current function [A]": "[input]",
              "Cell thermal mass [J/K]": par.C_TH_JK,
              "Cell-jig heat transfer coefficient [W/K]": 1.0 / par.R_TH_KW,
              "Jig thermal mass [J/K]": 1e12, "Jig-air heat transfer coefficient [W/K]": 1e12,
              "Entropic change [V/K]": 0.0,
              "Open-circuit voltage [V]": lambda s: pybamm.Interpolant(soc_tab, ocv_tab, s, interpolator="linear"),
              "R0 [Ohm]": r0}, check_already_exists=False)
    jig = [v for v in m.initial_conditions if v.name.startswith("Jig")][0]
    m.initial_conditions[jig] = pybamm.Scalar(par.T_AMB_C)      # gabarito no ambiente: T_amb fixa
    sim = pybamm.Simulation(m, parameter_values=p, solver=pybamm.IDAKLUSolver(rtol=1e-8, atol=1e-9))

    def uma_hora(I_descarga, soc0, T0_C, soh):
        return sim.solve([0, 3600], inputs={"Cell capacity [A.h]": 3.0 * soh, "Current function [A]": I_descarga,
                                            "Initial SoC": soc0, "Initial temperature [K]": T0_C + 273.15},
                         t_interp=np.linspace(0, 3600, 13))
    return uma_hora


def celula_caso(uma_hora, regra, pv, Y) -> dict:
    tr = trajetoria(regra, pv, Y)
    tr = tr[pd.DatetimeIndex(tr.timestamp).year == ANO]
    i0 = tr.index[0]
    sinal = np.where(tr.P_bess_kW > 0, 1.0, -1.0)               # + descarga, como no PyBaMM
    dT, dS, Vmin, Vmax = [], [], 9.0, 0.0
    for k in tr.index[:-1]:
        I = sinal[k - i0] * tr.I_cel_A[k]
        if abs(I) < 1e-9:
            continue
        a = uma_hora(I, tr.SOC_ini[k], tr.T_cel_C[k], tr.soh_ini[k])
        dT.append(a["Cell temperature [degC]"].entries[-1] - tr.T_cel_C[k + 1])   # fim da hora
        dS.append((a["SoC"].entries[-1] - tr.SOC_ini[k]) - (tr.SOC_pu[k] - tr.SOC_ini[k]))
        V = a["Voltage [V]"].entries
        Vmin, Vmax = min(Vmin, V.min()), max(Vmax, V.max())
    dT, dS = np.abs(dT), 100 * np.abs(dS)
    return dict(caso=f"{regra} pv{pv} Y{Y:.0f} ({ANO})", horas_com_corrente=len(dT),
                dT_max_C=dT.max(), dT_medio_C=dT.mean(), dSOC_mediana_pp=np.median(dS),
                dSOC_p95_pp=np.percentile(dS, 95), dSOC_max_pp=dS.max(), V_min=Vmin, V_max=Vmax)


def main() -> None:
    SAIDA.mkdir(parents=True, exist_ok=True)
    from multiprocessing import Pool  # o calendário de dez anos leva minutos por caso
    with Pool(len(CASOS_CAL)) as pool:
        a = pd.DataFrame(pool.starmap(calendario, CASOS_CAL))
    a.to_csv(SAIDA / "v3a_pybamm_calendario.csv", index=False, float_format="%.8f")
    print("(a) calendário, dez anos\n" + a.to_string(index=False))
    uma_hora = _simulador()
    b = pd.DataFrame([celula_caso(uma_hora, *c) for c in CASOS_CEL])
    b.to_csv(SAIDA / "v3bc_pybamm_celula.csv", index=False, float_format="%.6f")
    with pd.option_context("display.width", 200):
        print("(b) e (c) temperatura e SOC por hora\n" + b.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
