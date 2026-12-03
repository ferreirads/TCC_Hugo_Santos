"""
Tabelas I a IV do artigo e os números citados no texto da Seção IV.

    Tabela I    parâmetros do sistema: valores calculados da série de entrada e parâmetros do código
    Tabela II   parâmetros do método, lidos de `modelo/parametros.py`
    Tabela III  aquecimento da célula em regime, eq. (10), nas maiores taxas C
    Tabela IV   horas com a rede acima do nível de corte e maior excesso, regras 2 e 3
    numeros_secao4  os demais números do texto da Seção IV, com a conta que os produz

Só lê `indicadores.csv`, `estados.csv`, `taxa_c_temperatura.csv`, `aquecimento_regime.csv`, as
trajetórias da grade, a série de entrada e os parâmetros; nenhuma conta de modelo aqui.

Uso: python -m scripts.gerar_tabelas
Saída: saida/tabelas/*.csv (valores completos) e saida/tabelas/tabelas.md (arredondados como no artigo)
"""
from __future__ import annotations

if __package__ in (None, ""):               # botão Run do VSCode: põe a raiz do pacote no caminho
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import json
from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

from modelo import caminhos
from modelo import parametros as par

COM_PV, SEM_PV = par.FATORES_PV
NUM = {"rapida": 1, "horario": 2, "limiar": 3, "previsao": 4}
CENARIO = {COM_PV: "Com PV", SEM_PV: "Sem PV"}
ANOS = par.ANO_FIM - par.ANO_INI + 1


def br(x: float, casas: int = 0) -> str:
    """Número com vírgula decimal e ponto de milhar, arredondado com o meio para cima, como no
    texto do artigo (0,175 -> 0,18; o arredondamento do float binário daria 0,17)."""
    d = Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-casas), rounding=ROUND_HALF_UP)
    return f"{d:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def pct(fracao: float) -> str:
    """Fração como porcentagem, sem zeros à direita (0,0085 -> 0,85 %)."""
    return f"{100 * fracao:.10g} %".replace(".", ",")


def faixa(serie: pd.Series, casas: int) -> str:
    lo, hi = br(serie.min(), casas), br(serie.max(), casas)
    return lo if lo == hi else f"{lo} a {hi}"


def markdown(df: pd.DataFrame) -> str:
    linhas = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    linhas += ["| " + " | ".join(str(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(linhas)


def tabela1() -> pd.DataFrame:
    """Tabela I do artigo: parâmetros do sistema."""
    r = json.loads(caminhos.ENTRADA_RESUMO.read_text(encoding="utf-8"))
    b = pd.read_parquet(caminhos.ENTRADA)
    kwp = r["P_FV_consumo_anual_kWp"]
    bancos = par.BANCOS_KWH
    return pd.DataFrame([
        ("Período e passo", f"{par.ANO_INI}–{par.ANO_FIM}; {br(par.DT_H)} h", "[18], [20]"),
        ("Pico da carga", f"{br(b['P_carga_kW'].max())} kW", "este trabalho"),
        ("Produtividade do PV", f"{br(r['produtividade_kWh_kWp_ano'])} kWh/kWp por ano", "calculada com [20], [21]"),
        ("PV adotado", f"{br(par.FATOR_PV_ADOTADO * kwp, 1)} kWp (um quarto de {br(kwp, 1)} kWp)",
         "[21]; um quarto: este trabalho, a partir de [10]"),
        ("Módulo: NOCT; coef. de potência", f"{br(par.NOCT_C)} °C; {br(100 * par.GAMA_PMAX_POR_C, 2)} %/°C", "[25]"),
        ("Perdas: cabos; descasamento; sujidade; espectro",
         "; ".join(pct(x) for x in (par.PERDA_CABOS, par.PERDA_DESCASAMENTO, par.PERDA_SUJIDADE,
                                    par.PERDA_ESPECTRO)),
         "pontos médios das faixas de [26]; sujidade: [27]"),
        ("Eficiência do inversor do PV", br(par.ETA_INVERSOR_PV, 3), "[28]"),
        ("Célula: capacidade; corrente máx. de carga", f"{br(par.Q_CELULA_AH, 1)} Ah; "
         f"{br(par.I_CARGA_MAX_A, 2)} A ({br(par.C_CARGA_MAX_H, 2)} C)", "[9]"),
        ("Janela de SOC", f"{br(par.SOC_MIN, 2)} a {br(par.SOC_MAX, 2)}", "[23]"),
        ("PCS: potência máxima", f"{br(par.P_PCS_MAX_KW)} kVA, tomada como {br(par.P_PCS_MAX_KW)} kW",
         "[24]; fator de potência unitário: este trabalho"),
        ("PCS: eficiência (carga e descarga)", br(par.ETA_PCS, 2), "este trabalho"),
        ("Temperatura ambiente", f"{br(par.T_AMB_C)} °C", "[8]"),
        ("Capacidades do BESS", f"{br(bancos[0])} a {br(bancos[-1])} kWh, passo de {br(bancos[1] - bancos[0])} kWh",
         "este trabalho"),
    ], columns=["Parâmetro", "Valor", "Fonte"])


def tabela2() -> pd.DataFrame:
    """Tabela II do artigo: parâmetros do método."""
    jc, js = par.JANELA_REGRA2_H[True], par.JANELA_REGRA2_H[False]
    return pd.DataFrame([
        ("Passo de tempo Δt", f"{br(par.DT_H)} h", "resolução dos dados (Seção II)"),
        ("Resolução da bisseção de P_ps", f"{br(par.RESOLUCAO_NIVEL_KW)} kW", "escolha deste trabalho"),
        ("Busca de P_ps: início", f"BESS novo; depois, {br(par.PASSO_LIMITE_INFERIOR_KW)} kW abaixo, com o BESS envelhecendo",
         "escolha deste trabalho"),
        ("SOC inicial", f"{br(par.SOC_INICIAL, 2)} (bateria cheia)", "escolha deste trabalho"),
        ("Regra 2: janela com PV", f"{jc[0]} h às {jc[1]} h", "[10]"),
        ("Regra 2: janela sem PV", f"{js[0]} h às {js[1]} h", "escolha deste trabalho; em [10], 5,5 h às 17,5 h"),
        ("Regra 3: P_ps − P_low com PV", f"{br(par.DISTANCIA_LIMIAR_KW[True])} kW", "metade dos 300 kW de [10]"),
        ("Regra 3: P_ps − P_low sem PV", f"{br(par.DISTANCIA_LIMIAR_KW[False])} kW", "metade dos 200 kW de [10]"),
        ("Regra 4: horizonte H", f"{par.HORIZONTE_REGRA4_H} h", "[29]"),
        ("Regra 4: margem m", f"SOC de {br(par.RESERVA_REGRA4_SOC, 2)}", "0,10 acima do SOC mínimo, como em [29]"),
        ("Regra 4: eficiência η_ch", "medida na regra 1 de cada caso", "escolha deste trabalho"),
        ("Térmico: C_th; R_th", f"{br(par.C_TH_JK, 2)} J/K; {br(par.R_TH_KW, 2)} K/W", "dados da célula do SimSES [22]"),
        ("Calendário: k_ref", f"{br(par.K_REF_CAL, 7)} %·s^-0,5", "[8]"),
        ("Calendário: E_a; T_ref; R", f"{br(par.E_A_J_MOL)} J/mol; {br(par.T_REF_K, 2)} K; "
                                      f"{br(par.R_GAS, 3)} J/(mol·K)", "[8]"),
        ("Calendário: c_cal; d_cal", f"{br(par.C_CAL, 4)}; {br(par.D_CAL, 5)}", "[8]"),
        ("Ciclagem: a; b", f"{br(par.A_CIC, 4)} %·h; {br(par.B_CIC, 4)} %", "[9]"),
        ("Ciclagem: c_cyc; d_cyc", f"{br(par.C_CIC, 4)}; {br(par.D_CIC, 4)}", "[9]"),
        ("Fim de vida (EOL)", f"SOH de {br(par.SOH_FIM_DE_VIDA_PCT)} %", "[10], [14]"),
    ], columns=["Parâmetro", "Valor", "Fonte"])


def _exemplo(ind: pd.DataFrame) -> pd.DataFrame:
    d = ind[ind.Y_kWh == par.BANCO_EXEMPLO_KWH].copy()
    d["n"] = d.regra.map(NUM)
    return d.sort_values(["fator_pv", "n"], ascending=[False, True])


def tabela3() -> pd.DataFrame:
    """Tabela III do artigo: aquecimento da célula em regime, dT = I^2 R_i R_th (eq. (10)), com o maior
    R_i entre os SOCs 0,10 e 0,90 a 25 C (calculado em scripts.calcular_indicadores)."""
    a = pd.read_csv(caminhos.SAIDA / "aquecimento_regime.csv")
    rot = ["Maior média de meio ciclo, com PV", "Maior média de meio ciclo, sem PV",
           "Maior de uma hora, com PV", "Maior de uma hora, sem PV"]
    return pd.DataFrame({"Taxa C": rot, "C (1/h)": [br(x, 3) for x in a.C_h], "I (A)": [br(x, 2) for x in a.I_A],
                         "I² R_i (mW)": [br(x, 1) for x in a.calor_mW], "ΔT (K)": [br(x, 2) for x in a.dT_regime_K]})


def tabela4(ind: pd.DataFrame) -> pd.DataFrame:
    """Tabela IV do artigo: horas com a rede acima do nível de corte em dez anos e, entre
    parênteses, o maior excesso sobre o nível [kW]; "—" = nenhuma hora acima."""
    if (ind[ind.regra.isin(["rapida", "previsao"])].horas_acima != 0).any():
        raise ValueError("as regras 1 e 4 deveriam manter o nível em todas as horas")
    cols = {}
    for f in (COM_PV, SEM_PV):
        for regra in ("horario", "limiar"):
            d = ind[(ind.fator_pv == f) & (ind.regra == regra)].set_index("Y_kWh")
            cols[f"Regra {NUM[regra]}, {'com' if f == COM_PV else 'sem'} PV"] = [
                "—" if h == 0 else f"{br(h)} ({br(e)})" for h, e in zip(d.horas_acima, d.excesso_max_kW)]
            idx = d.index
    t = pd.DataFrame(cols, index=[br(y) for y in idx])
    t.index.name = "BESS (kWh)"
    return t.reset_index()


def numeros_secao4(ind: pd.DataFrame) -> pd.DataFrame:
    """Os números do texto da Seção IV, cada um com a conta sobre as saídas (indicadores.csv,
    estados.csv, taxa_c_temperatura.csv, aquecimento_regime.csv e trajetórias da grade)."""
    out = []

    def add(secao, descricao, valor):
        out.append((secao, descricao, valor))

    Y = par.BANCO_EXEMPLO_KWH
    b = par.BANCOS_KWH
    r123 = ["rapida", "horario", "limiar"]
    nivel = ind[ind.regra == "rapida"].pivot(index="Y_kWh", columns="fator_pv", values="linha_kW")
    soh = ind.pivot_table(index=["fator_pv", "Y_kWh"], columns="regra", values="SOH_pct")
    cal = 100 * ind.Q_cal_pct / (ind.Q_cal_pct + ind.Q_cyc_pct)

    # IV-A - nível de corte (Fig. 5)
    for f in (COM_PV, SEM_PV):
        add("IV-A", f"nível de corte, {CENARIO[f]}, {br(b[0])} kWh e {br(b[-1])} kWh",
            f"{br(nivel.loc[b[0], f])} kW e {br(nivel.loc[b[-1], f])} kW")

    # IV-B - dia de exemplo (Fig. 6)
    for f in (COM_PV, SEM_PV):
        tr = pd.read_parquet(caminhos.GRADE / "rapida" / f"{caminhos.nome_caso(f, Y)}.parquet").set_index("timestamp")
        d = tr.loc[par.DIA_EXEMPLO]
        add("IV-B", f"{par.DIA_EXEMPLO}, {br(Y)} kWh, {CENARIO[f]}: nível; maior carga líquida do dia",
            f"{br(nivel.loc[Y, f])} kW; {br((d.P_carga_kW - d.P_pv_kW).max())} kW")

    # IV-C - SOH após dez anos (Figs. 7 e 8)
    for f in (COM_PV, SEM_PV):
        e = soh.loc[(f, Y)]
        add("IV-C", f"SOH, {br(Y)} kWh, {CENARIO[f]}: regras 1 a 3; regra 4; regra 4 - regra 1",
            f"{faixa(e[r123], 1)} %; {br(e.previsao, 1)} %; {br(e.previsao - e.rapida, 1)} pontos")
        add("IV-C", f"SOH, todas as capacidades, {CENARIO[f]}: regras 1 a 3; regra 4",
            f"{faixa(soh.loc[f][r123].stack(), 1)} %; {faixa(soh.loc[f].previsao, 1)} %")
        add("IV-C", f"ganho da regra 4 sobre a regra 1, {CENARIO[f]}",
            f"{faixa(soh.loc[f].previsao - soh.loc[f].rapida, 1)} pontos")
    add("IV-C", "maior diferença entre as regras 1 a 3 numa mesma capacidade",
        f"{br((soh[r123].max(axis=1) - soh[r123].min(axis=1)).max(), 1)} ponto")

    # IV-D - origem da perda (Figs. 9 e 10)
    for f in (COM_PV, SEM_PV):
        s = ind.fator_pv == f
        r4 = s & (ind.regra == "previsao")
        r1 = s & (ind.regra == "rapida")
        add("IV-D", f"parcela do calendário na perda, {CENARIO[f]}", f"{faixa(cal[s], 0)} %")
        add("IV-D", f"Q_cyc da regra 4, {CENARIO[f]}", f"{faixa(ind[r4].Q_cyc_pct, 1)} %")
        add("IV-D", f"SOC médio, {CENARIO[f]}: regras 1 a 3; regra 4",
            f"{faixa(ind[s & ind.regra.isin(r123)].SOC_medio, 2)}; {faixa(ind[r4].SOC_medio, 2)}")
        add("IV-D", f"Q_cal, {CENARIO[f]}: regra 1; regra 4",
            f"{faixa(ind[r1].Q_cal_pct, 1)} %; {faixa(ind[r4].Q_cal_pct, 1)} %")
        q = ind[s].pivot(index="Y_kWh", columns="regra", values="Q_cyc_pct")
        add("IV-D", f"Q_cyc da regra 1 menos o da regra 4, {CENARIO[f]}", f"{faixa(q.rapida - q.previsao, 2)} ponto")
    e = pd.read_csv(caminhos.SAIDA / "estados.csv")
    for f in (COM_PV, SEM_PV):
        ef = e[e.fator_pv == f]
        add("IV-D", f"horas descarregando, {CENARIO[f]}", f"{faixa(100 * ef.frac_descarga, 0)} %")
        add("IV-D", f"regras 1 a 3: parada com SOC >= 0,7, {CENARIO[f]}",
            f"{faixa(100 * ef[ef.regra.isin(r123)].frac_parada_soc_alto, 0)} %")
        add("IV-D", f"regra 4: parada com SOC < 0,3, {CENARIO[f]}",
            f"{faixa(100 * ef[ef.regra == 'previsao'].frac_parada_soc_baixo, 0)} %")

    # IV-E - taxa C e temperatura
    for f in (COM_PV, SEM_PV):
        add("IV-E", f"taxa C média dos meios ciclos, {CENARIO[f]}",
            f"{faixa(ind[ind.fator_pv == f].C_meio_medio, 3)} 1/h")
    add("IV-E", "meios ciclos abaixo de 0,2 C", f"{faixa(100 * ind.frac_meios_abaixo_0p2C, 0)} %")
    add("IV-E", "T máxima da célula; T média", f"{faixa(ind.T_cel_max_C, 1)} °C; {faixa(ind.T_cel_medio_C, 1)} °C")
    tc = pd.read_csv(caminhos.SAIDA / "taxa_c_temperatura.csv").set_index("fator_pv")
    for f in (COM_PV, SEM_PV):
        r = tc.loc[f]
        add("IV-E", f"meios ciclos abaixo de 0,1 C (Fig. 11a), {CENARIO[f]}", f"{br(100 * (r.meios_C_0 + r.meios_C_1), 1)} %")
        add("IV-E", f"horas com T - T_amb < 0,01 K (Fig. 11b), {CENARIO[f]}", f"{br(100 * r.horas_dT_0, 1)} %")
    aq = pd.read_csv(caminhos.SAIDA / "aquecimento_regime.csv")
    add("IV-E", "Tabela III: R_i usado; aquecimento na maior taxa C média de meio ciclo, com e sem PV",
        f"{br(aq.R_mohm[0], 1)} mOhm; {br(aq.dT_regime_K[0], 2)} K e {br(aq.dT_regime_K[1], 2)} K")

    # IV-F - capacidade do BESS
    for f in (COM_PV, SEM_PV):
        add("IV-F", f"queda do nível, {CENARIO[f]}: {br(b[0])}->{br(b[1])} kWh; {br(b[-2])}->{br(b[-1])} kWh",
            f"{br(nivel.loc[b[0], f] - nivel.loc[b[1], f])} kW; {br(nivel.loc[b[-2], f] - nivel.loc[b[-1], f])} kW")
        add("IV-F", f"ciclos equivalentes por ano, {CENARIO[f]}", faixa(ind[ind.fator_pv == f].FEC_ano, 0))

    # IV-G - geração fotovoltaica
    add("IV-G", "nível sem PV menos nível com PV", f"{faixa(nivel[SEM_PV] - nivel[COM_PV], 0)} kW")
    for regra in ("rapida", "previsao"):
        add("IV-G", f"SOH com PV menos sem PV, regra {NUM[regra]}",
            f"{faixa(soh.loc[COM_PV][regra] - soh.loc[SEM_PV][regra], 1)} pontos")

    # IV-H - manutenção do nível (Tabela IV)
    add("IV-H", "horas acima do nível, regras 1 e 4", br(ind[ind.regra.isin(["rapida", "previsao"])].horas_acima.max()))
    add("IV-H", "maior excesso sobre o nível", f"{br(ind.excesso_max_kW.max())} kW")
    meses = []
    for _, r in ind[(ind.horas_acima > 0)].iterrows():
        tr = pd.read_parquet(caminhos.GRADE / r.regra / f"{r.caso}.parquet").set_index("timestamp")
        acima = tr.P_grid_kW > r.linha_kW + par.TOL_REDE_KW
        meses.append(int(acima.resample("MS").max().sum()))
    add("IV-H", "meses com ao menos uma hora acima do nível (de 120)", f"{min(meses)} a {max(meses)}")

    ordem = {k: i for i, k in enumerate(["IV-A", "IV-B", "IV-C", "IV-D", "IV-E", "IV-F", "IV-G", "IV-H"])}
    out.sort(key=lambda x: ordem[x[0]])
    return pd.DataFrame(out, columns=["Seção", "Número", "Valor"])


def _arredondar(t: pd.DataFrame, casas: dict) -> pd.DataFrame:
    t = t.copy()
    for col, c in casas.items():
        t[col] = t[col].map(lambda v, c=c: br(v, c))
    return t


def main() -> None:
    ind = pd.read_csv(caminhos.INDICADORES)
    caminhos.TABELAS.mkdir(parents=True, exist_ok=True)
    for antiga in caminhos.TABELAS.glob("tabela*.csv"):      # numeração antiga não fica na pasta
        antiga.unlink()
    tabelas = {"tabela1": tabela1(), "tabela2": tabela2(), "tabela3": tabela3(), "tabela4": tabela4(ind),
               "numeros_secao4": numeros_secao4(ind)}
    for nome, t in tabelas.items():
        t.to_csv(caminhos.TABELAS / f"{nome}.csv", index=False, float_format="%.6f")
    partes = [("TABELA I — PARÂMETROS DO SISTEMA", tabelas["tabela1"]),
              ("TABELA II — PARÂMETROS DO MÉTODO", tabelas["tabela2"]),
              ("TABELA III — AQUECIMENTO DA CÉLULA EM REGIME, POR (10)", tabelas["tabela3"]),
              ("TABELA IV — HORAS ACIMA DO NÍVEL DE CORTE EM DEZ ANOS (entre parênteses, o maior "
               "excesso sobre o nível, em kW)", tabelas["tabela4"]),
              ("NÚMEROS DO TEXTO DA SEÇÃO IV", tabelas["numeros_secao4"])]
    texto = "\n\n".join(f"**{titulo}**\n\n{markdown(t)}" for titulo, t in partes)
    (caminhos.TABELAS / "tabelas.md").write_text("# Tabelas do artigo, regeradas\n\n" + texto + "\n",
                                                 encoding="utf-8")
    print("OK", caminhos.TABELAS)


if __name__ == "__main__":
    main()
