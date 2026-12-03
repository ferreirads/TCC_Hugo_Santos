# MODELO PASSO A PASSO - um arquivo só, para rodar cada etapa no VSCode e ver o resultado.
#
# Como usar: clique em "Run Cell" acima da célula [0.0]; depois, em qualquer outra, na ordem que quiser.
# Cada seção só precisa da [0.0]. O botão Run de um arquivo de modelo/ roda a seção dele e abre no navegador.
# Nada aqui copia o modelo: as células chamam as funções de modelo/ e mostram o código e os valores.

# %% [markdown]
# # Seção 0 - Preparar e ver os parâmetros
# **O que é:** carrega o pacote e mostra todos os números fixos do modelo, com a origem.
# **No artigo:** Tabelas I e II. **No código:** `modelo/parametros.py`.

# %% [0.0] Preparar (rode este primeiro)
import sys
from pathlib import Path
try:
    RAIZ = Path(__file__).resolve().parents[1]
except NameError:                                                   # VSCode sem __file__: procura a pasta
    RAIZ = next(p for p in [Path.cwd(), *Path.cwd().parents, *Path.cwd().rglob("pacote_artigo")] if (p / "modelo" / "operacao.py").exists())
sys.path.insert(0, str(RAIZ))
import json
import math
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from passo_a_passo.apoio import (captura, codigo, confere, confere_max, eq, estilo, figura, fonte, imagem, ponte,
                                 precisa, rastro, roda, tabela)
from modelo import (acoplamento, caminhos, carga, celula, envelhecimento, indicadores, operacao, pv, regras, serie,
                    termico)
from modelo import parametros as par
estilo()
NOME = {"rapida": "regra 1 (rápida)", "horario": "regra 2 (horário)", "limiar": "regra 3 (limiar)", "previsao": "regra 4 (previsão)"}


def traj(regra="rapida", fator_pv=0.25, banco=1000.0):
    """Trajetória de um dos 72 casos, já rodada (saida/grade)."""
    arq = caminhos.GRADE / regra / f"{caminhos.nome_caso(fator_pv, banco)}.parquet"
    precisa(arq)
    return pd.read_parquet(arq)


def casos72():
    """Os 72 casos: (regra, fração do PV, banco)."""
    return [(rg, f, Y) for rg in par.REGRAS for f in par.FATORES_PV for Y in par.BANCOS_KWH]


def linha_caso(regra="rapida", fator_pv=0.25, banco=1000.0):
    """Linha do caso em indicadores.csv (nível de corte, eta_ch, SOH...)."""
    precisa(caminhos.INDICADORES)
    i = pd.read_csv(caminhos.INDICADORES)
    return i[(i.regra == regra) & (i.fator_pv == fator_pv) & (i.Y_kWh == banco)].iloc[0]


def entrada(fator_pv=0.25):
    """Série de entrada do caso: carga e PV na fração do cenário."""
    d = pd.read_parquet(caminhos.ENTRADA)
    return d.assign(P_pv_kW=fator_pv * d["P_pv_kW"])


def uma_hora(regra, fator_pv, banco, instante, horas=1):
    """Pega um instante de um caso pronto e devolve o que a operação precisa para refazer só aquela hora."""
    t = traj(regra, fator_pv, banco)
    k = int(t.index[t.timestamp == pd.Timestamp(instante)][0])
    c = linha_caso(regra, fator_pv, banco)
    soh = acoplamento.soh_de_uso(envelhecimento.perdas(t))
    from dataclasses import replace
    p = regras.parametros_regra(banco, c.linha_kW, regra, fator_pv > 0, c.eta_carga_medida)
    p = replace(p, SOC_0=float(t.SOC_pu[k - 1]) if k else par.SOC_INICIAL)
    df = entrada(fator_pv).iloc[k:k + horas]
    return df, p, soh[k:k + horas], t.iloc[k]


print("pacote:", RAIZ)
print("OK pronto: rode qualquer outra célula")

# %% [0.1] Todos os parâmetros, com a origem escrita em parametros.py
import ast
txt = (RAIZ / "modelo/parametros.py").read_text(encoding="utf-8")
L, arv, pend = [], ast.parse(txt).body, []
for no in arv:
    if isinstance(no, ast.Assign):
        alvos = no.targets[0].elts if isinstance(no.targets[0], ast.Tuple) else no.targets
        pend += [(a.id, no.lineno) for a in alvos if isinstance(a, ast.Name)]
    elif isinstance(no, ast.Expr) and isinstance(no.value, ast.Constant) and pend:
        L += [(n, str(getattr(par, n)), " ".join(no.value.value.split()), f"linha {k}") for n, k in pend]
        pend = []
tabela(pd.DataFrame(L, columns=["Parâmetro", "Valor", "Origem", "parametros.py"]), titulo="Parâmetros do modelo", indice=False, maximo=200)

# %% [markdown]
# # Seção 1 - Dados brutos: de onde vem cada número da carga e do PV
# **Problema:** a carga e o sol precisam vir de medição ou de base pública.
# **Como resolve:** três bases - ANEEL (forma do dia), EPE (variação no ano) e INMET (sol e temperatura).
# **No artigo:** Seções II-A e II-B. **No código:** endereços em `modelo/caminhos.py`.

# %% [1.1] Onde estão os arquivos, e são os mesmos do artigo?
for nome, c in (("ANEEL", caminhos.CTR), ("EPE", caminhos.EPE), ("INMET", caminhos.A807)):
    print(f"{nome:6s} {c.relative_to(RAIZ)}  {'existe' if c.exists() else 'NÃO EXISTE'}")
precisa(caminhos.CTR, caminhos.EPE, caminhos.A807)
roda("scripts.conferir_brutos")                                     # compara o sha256 de cada arquivo

# %% [1.2] ANEEL: primeiras linhas do arquivo e quantas são do A4
precisa(caminhos.CTR)
ctr = pd.read_parquet(caminhos.CTR)
tabela(ctr[ctr.NomSubGrupoTarifario == par.SUBGRUPO_CTR].head(8), titulo="Curvas da ANEEL, subgrupo A4")
print(f"{len(ctr):,} linhas no total; {int((ctr.NomSubGrupoTarifario == par.SUBGRUPO_CTR).sum()):,} do {par.SUBGRUPO_CTR}. Valor usado: VlrDmd (demanda de 15 min)")
print("distribuidoras com curva A4:", carga.numero_de_distribuidoras(caminhos.CTR))

# %% [1.3] EPE: primeiras linhas que entram na conta (a planilha demora cerca de 1 min para abrir)
precisa(caminhos.EPE)
epe = pd.read_excel(caminhos.EPE)
filtro = (epe["Tipo Tensão - N2"] == par.EPE_TENSAO) & (epe["Setor Econômico - N1"] == par.EPE_SETOR) & (epe["TipoConsumidor"] == par.EPE_MERCADO)
tabela(epe[filtro].head(8), titulo=f"EPE: {par.EPE_TENSAO}, {par.EPE_SETOR}, {par.EPE_MERCADO}")
print(f"{len(epe):,} linhas na planilha; {int(filtro.sum()):,} entram (Brasil inteiro, sem filtrar UF). Valor usado: coluna Consumo")

# %% [1.4] INMET: um arquivo cru e o intervalo coberto
precisa(caminhos.A807)
arqs = sorted(caminhos.A807.glob("*.csv"))
cru = pd.read_csv(arqs[-3], sep=";", decimal=",", encoding="utf-8-sig", dtype={"Hora (UTC)": str})
tabela(cru[["Data", "Hora (UTC)", "Radiacao (KJ/m²)", "Temp. Ins. (C)"]].iloc[10:18], titulo=f"{arqs[-3].name}: as quatro colunas usadas")
print(f"{len(arqs)} arquivos, de {arqs[0].stem} a {arqs[-1].stem}")

# %% [markdown]
# # Seção 2 - Carga da indústria (`modelo/carga.py`)
# **Problema:** não há medição horária de dez anos de uma indústria.
# **Como resolve:** 1. forma do dia, das curvas A4 da ANEEL; 2. variação no ano, da EPE; 3. multiplica as duas.
# **Resultado:** 87.672 horas de carga, com pico de 1.000 kW. **No artigo:** Seção II-A, referências [16], [17], [18] e [19].

# %% [2.1] Feriados e tipo de dia
codigo(carga.feriados, carga.tipo_dia)
ano = 2023                                                          # <- troque o ano aqui
fer = carga.feriados(ano)
tabela(pd.DataFrame([(d.strftime("%d/%m/%Y"), d.strftime("%a"), carga.tipo_dia(d, fer)) for d in sorted(fer)], columns=["dia", "semana", "tratado como"]), titulo=f"Feriados de {ano}", indice=False)
# Conferência à mão, para o MESMO ano escolhido acima, sem a biblioteca de feriados do código:
from datetime import date, timedelta                               # noqa: E402
from dateutil.easter import easter                                 # noqa: E402
fixos = [(1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2), (11, 15), (12, 25)]   # 8 nacionais, cada um como (mês, dia)
if ano >= 2024:
    fixos.append((11, 20))                                         # Consciência Negra: nacional desde 2024 (Lei 14.759/2023)
pascoa = easter(ano)                                               # os móveis contam a partir da Páscoa
moveis = [pascoa - timedelta(47), pascoa - timedelta(2), pascoa + timedelta(60)]   # carnaval (terça), Paixão, Corpus Christi
a_mao = {date(ano, m, d) for m, d in fixos} | set(moveis)
confere(f"feriados de {ano}: {len(fixos)} nacionais + carnaval + Paixão + Corpus Christi", len(fer), len(a_mao))
confere(f"feriados de {ano}: as mesmas datas, dia por dia", sorted(fer) == sorted(a_mao), True)

# %% [2.2] De 96 valores de 15 min para 24 médias horárias
codigo(carga._media_horaria)
precisa(caminhos.CTR)
d4 = pd.read_parquet(caminhos.CTR)
d4 = d4[(d4.NomSubGrupoTarifario == par.SUBGRUPO_CTR) & (d4.DscTipoDia == "Dia Útil")]
chave, g = next(iter(d4.groupby(["SigCcs", "DscDemandante", "AnoPrcCal"])))
v = g.sort_values("HorInicial").VlrDmd.astype(float).to_numpy()
h = carga._media_horaria(v)
fig, ax = figura()
ax.step(np.arange(96) / 4, v, where="post", lw=.8, label="15 min (ANEEL)"); ax.step(range(24), h, where="post", lw=2, label="média horária")
ax.set_title(f"Uma curva: {chave}"); ax.set_xlabel("hora"); ax.set_ylabel("VlrDmd"); ax.legend(); plt.show()
confere("1a hora = média dos 4 primeiros valores", h[0], v[:4].sum() / 4)
confere("energia do dia se conserva", h.sum(), v.sum() * 0.25)

# %% [2.3] Agrupar as curvas A4 e ficar com a de dois turnos
fonte("15", 41, trechos=["calcula-se a demanda média em cada curva de carga e divide-se cada curva pela respectiva média."], nota="normalizar pela média antes de agrupar")
codigo(carga._curva_do_dia, carga.curvas_completas, carga.agrupar_kmeans, carga.perfil_normalizado)
precisa(caminhos.CTR)
pf, dentro = captura(carga.perfil_normalizado, caminhos.CTR)        # roda a função e guarda as variáveis internas
rot, fcs = dentro["rotulos"], dentro["fcs"]
curvas = dentro["curvas"]; j = int(np.flatnonzero(dentro["dois_turnos"])[0])   # <- troque j para ver outra curva
util_j, sab_j, dom_j = curvas[j]

# PASSO 1 - curvas do A4 com os três tipos de dia completos (24 médias horárias cada).
print(f"Passo 1: {len(curvas)} curvas com dia útil, sábado e domingo completos")

# PASSO 2 - para AGRUPAR: cada curva de dia útil dividida pela própria média (fica só a forma).
print(f"Passo 2, curva {j}: média do dia útil = {util_j.mean():.2f}; às 10 h: {util_j[10]:.2f} ÷ {util_j.mean():.2f} = {dentro['X'][j][10]:.4f}")
confere("passo 2: curva / própria média", dentro["X"][j][10], util_j[10] / util_j.mean())

# PASSO 3 - k-means: três grupos de curvas de forma parecida.
# PASSO 4 - fator de carga do centro de cada grupo (média ÷ máximo); o do meio é o de dois turnos.
for k in range(par.K_GRUPOS):
    ck = dentro["centros"][k]
    print(f"Passos 3 e 4, grupo {k}: {int((rot == k).sum())} curvas; fator de carga = {ck.mean():.3f} ÷ {ck.max():.3f} = {fcs[k]:.3f}"
          + ("   <- o do meio: dois turnos" if k == dentro["grupo_do_meio"] else ""))

# PASSO 5 - para o PERFIL: as três curvas divididas pelo pico do DIA ÚTIL; depois, média do grupo.
print(f"Passo 5, curva {j}: pico do dia útil = {util_j.max():.2f}; sábado às 10 h: {sab_j[10]:.2f} ÷ {util_j.max():.2f} = {dentro['sab_pk'][j][10]:.4f}")
n_g = int(dentro["dois_turnos"].sum())
print(f"Passo 5, média do grupo: dia útil às 10 h = soma das {n_g} curvas ÷ {n_g} = {pf[carga.DIA_UTIL][10]:.4f}")
confere("passo 5: perfil do dia útil às 10 h = média do grupo", pf[carga.DIA_UTIL][10], dentro["util_pk"][dentro["dois_turnos"], 10].mean())
fig, ax = figura(7, 3.4)
for k in range(par.K_GRUPOS):
    ax.plot(dentro["centros"][k], lw=3 if (rot[dentro["dois_turnos"]] == k).all() else 1.2, label=f"grupo {k}")
ax.set_xlabel("hora"); ax.set_ylabel("curva / própria média"); ax.set_title("Centro de cada grupo"); ax.set_ylim(0); ax.legend(); plt.show()
fig, ax = figura(7, 3.2)
for t in pf: ax.step(range(24), pf[t], where="post", label=t)
ax.set_xlabel("hora"); ax.set_ylabel("fração do pico do dia útil"); ax.set_title("Perfil adotado, por tipo de dia"); ax.set_ylim(0, 1.05); ax.legend(); plt.show()

# %% [2.4] Variação ao longo do ano (EPE; demora cerca de 1 min)
codigo(carga.consumo_mensal_epe, carga.indice_mensal)
precisa(caminhos.EPE)
cons = carga.consumo_mensal_epe(caminhos.EPE, par.ANO_INI, par.ANO_FIM)
ind_m = carga.indice_mensal(cons)
t = pd.DataFrame({a: [cons[(a, m)] / 1000 for m in range(1, 13)] for a in range(par.ANO_INI, par.ANO_FIM + 1)}, index=pd.Index(range(1, 13), name="mês"))
tabela(t, casas=0, titulo="Entrada: consumo, GWh")

# PASSO 1 - forma de cada ano: cada mês dividido pelo maior mês daquele ano (fica entre 0 e 1).
forma = t / t.max()
tabela(forma, casas=2, titulo="Passo 1: forma de cada ano (mês ÷ maior mês do ano)")
ano_ex, mes_ex = 2016, 1                                            # <- troque o ano e o mês do exemplo aqui
maior_ex = t[ano_ex].max(); mes_maior = int(t[ano_ex].idxmax())
print(f"Exemplo: mês {mes_ex}/{ano_ex} = {t.loc[mes_ex, ano_ex]:,.0f} GWh ÷ {maior_ex:,.0f} GWh (mês {mes_maior}, o maior de {ano_ex}) = {forma.loc[mes_ex, ano_ex]:.4f}")

# PASSO 2 - média dos dez anos, mês a mês.
media = forma.mean(axis=1)
tabela(pd.DataFrame({"média": media}).T, casas=4, titulo="Passo 2: média das formas dos 10 anos")
print(f"Exemplo: mês {mes_ex} = ({' + '.join(f'{v:.2f}' for v in forma.loc[mes_ex])}) ÷ {forma.shape[1]} = {media[mes_ex]:.4f}")

# PASSO 3 - divide pelo maior valor da média, para o mês mais forte valer 1.
mao = media / media.max()
print(f"Passo 3: maior média = {media.max():.4f} (mês {int(media.idxmax())}); mês {mes_ex} = {media[mes_ex]:.4f} ÷ {media.max():.4f} = {mao[mes_ex]:.4f}")
tabela(pd.DataFrame({"índice": ind_m}).T, casas=4, titulo="Saída: índice mensal do código (máximo 1)")
confere_max("índice do código = passos 1 a 3 feitos aqui", [ind_m[m] - mao[m] for m in range(1, 13)], 1e-12)

# %% [2.5] A série de carga: um dia, uma semana, um ano e dez anos
codigo(carga.serie_carga)
P = entrada(0.0).P_carga_kW
dia = "2023-10-04"                                                  # <- troque o dia aqui
fig, ax = figura(7, 2.6); ax.step(range(24), P[dia], where="post"); ax.set_title(f"Dia {dia}"); ax.set_xlabel("hora"); ax.set_ylabel("kW"); ax.set_ylim(0, 1050); plt.show()
sem = P[pd.Timestamp(dia):pd.Timestamp(dia) + pd.Timedelta(days=7)]
fig, ax = figura(7, 2.6); ax.step(sem.index, sem, where="post", lw=.9); ax.set_title("Sete dias"); ax.set_ylabel("kW"); fig.autofmt_xdate(); plt.show()
ano_ex = str(pd.Timestamp(dia).year); P_ano = P[ano_ex]                 # o ano do dia escolhido, hora a hora
fig, ax = figura(7, 2.6); ax.plot(P_ano, lw=.3); ax.plot(P_ano.resample("D").max(), lw=1, label="máxima do dia")
ax.set_title(f"Um ano ({ano_ex}): o pico muda com o mês (índice da [2.4])"); ax.set_ylabel("kW"); ax.set_ylim(0); ax.legend(loc="lower left"); plt.show()
mes_pico = P_ano.resample("ME").max()
print(f"maior carga de cada mês em {ano_ex} (kW): " + ", ".join(f"{m.month}: {v:.0f}" for m, v in mes_pico.items()))
fig, ax = figura(7, 2.6); ax.plot(P.resample("D").max(), lw=.6); ax.set_title("Dez anos: máxima de cada dia"); ax.set_ylabel("kW"); ax.set_ylim(0); plt.show()
confere("horas de 2016 a 2025", len(P), 87672); confere("pico (kW)", P.max(), par.P_PICO_MW * 1000)

# Uma hora por extenso: P(t) = (P_pico ÷ pico do perfil) x índice do mês x perfil do tipo de dia na hora.
hora_ex = 14                                                        # <- troque a hora aqui (o dia é o de cima)
if "pf" not in globals():
    pf = carga.perfil_normalizado(caminhos.CTR)                     # o mesmo da [2.3]
if "ind_m" not in globals():
    ind_m = carga.indice_mensal(carga.consumo_mensal_epe(caminhos.EPE, par.ANO_INI, par.ANO_FIM))   # o mesmo da [2.4]; cerca de 1 min
d_ex = pd.Timestamp(dia); tipo = carga.tipo_dia(d_ex.date(), carga.feriados(d_ex.year))
pico_pu = pf[carga.DIA_UTIL].max(); s_mw = par.P_PICO_MW / pico_pu * ind_m[d_ex.month]
print(f"Passo 1: pico do perfil do dia útil = {pico_pu:.4f}; escala = {par.P_PICO_MW} MW ÷ {pico_pu:.4f} = {par.P_PICO_MW / pico_pu:.4f} MW")
print(f"Passo 2: mês {d_ex.month}, índice {ind_m[d_ex.month]:.4f} -> {par.P_PICO_MW / pico_pu:.4f} x {ind_m[d_ex.month]:.4f} = {s_mw:.4f} MW")
print(f"Passo 3: {dia} é {tipo}; perfil às {hora_ex} h = {pf[tipo][hora_ex]:.4f}")
print(f"Passo 4: P = {s_mw:.4f} MW x {pf[tipo][hora_ex]:.4f} x 1000 = {s_mw * pf[tipo][hora_ex] * 1000:.2f} kW")
confere(f"carga de {dia} às {hora_ex} h (kW)", P[d_ex + pd.Timedelta(hours=hora_ex)], s_mw * pf[tipo][hora_ex] * 1000)
print(f"média {P.mean():.1f} kW, mínimo {P.min():.1f} kW, {P.sum() / 1000 / 10:,.0f} MWh por ano")

# %% [markdown]
# # Seção 3 - Geração fotovoltaica (`modelo/pv.py`)
# **Problema:** transformar sol e temperatura medidos em potência do PV.
# **Como resolve:** lê, preenche lacunas, põe na hora local, calcula a temperatura do módulo, a potência CC, a CA e o tamanho da planta.
# **No artigo:** Seção II-B, referências [20], [21], [25] a [28].

# %% [3.1] Ler o INMET: kJ/m2 da hora -> W/m2
codigo(pv.ler_a807)
precisa(caminhos.A807)
bruto = pv.ler_a807(caminhos.A807)
tabela(bruto.loc["2023-10-04 12:00":"2023-10-04 18:00"], casas=1, titulo="Depois de ler (rótulo em UTC): G [W/m2] e T [C]")
arq = next(f for f in sorted(caminhos.A807.glob("*.csv")) if "2023-2024" in f.name)
cru = pd.read_csv(arq, sep=";", decimal=",", encoding="utf-8-sig", dtype={"Hora (UTC)": str})
x = cru[(cru["Data"] == "04/10/2023") & (cru["Hora (UTC)"].str.zfill(4) == "1500")].iloc[0]
print(f"CSV, 4/10/2023 15 h UTC: {x['Radiacao (KJ/m²)']} kJ/m2 em 1 h -> dividido por 3,6 = W/m2, porque 1 W = 3,6 kJ/h")
confere("G = kJ/m2 / 3,6", bruto.loc["2023-10-04 15:00", "G"], float(x["Radiacao (KJ/m²)"]) / 3.6)

# %% [3.2] O sol: declinação, equação do tempo e altura (só para saber se uma hora sem leitura era noite)
fonte("19", 414, eqs=["7.6"], nota="declinação"); fonte("19", 425, eqs=["7.12", "7.13"], nota="equação do tempo"); fonte("19", 426, eqs=["7.14"], nota="hora solar"); fonte("19", 418, eqs=["7.8", "7.10"], nota="altura do sol e ângulo horário")
codigo(pv.declinacao_solar, pv.equacao_do_tempo_min, pv.seno_altura_solar)
instante = "2023-12-21 12:30"                                       # <- troque aqui
_, d = captura(pv.seno_altura_solar, pd.DatetimeIndex([instante]))
ponte([("n", f"n = {d['n'][0]}", "dia do ano"), ("delta", f"delta = {d['delta'][0]:.4f} graus", "declinação"), ("E", f"eot = {d['eot'][0]:.4f} min", "equação do tempo"),
       ("Clock Time", f"hora_loc = {d['hora_loc'][0]:.4f} h", "hora do relógio, decimal"), ("Solar Time", f"t_sol = {d['t_sol'][0]:.4f} h", "eq. (7.14); /60 passa min para h"),
       ("H", f"h = {d['h'][0]:.4f} graus", "ângulo horário, 15 graus por hora")], titulo=f"Valores em {instante}")
n = np.arange(1, 366)
fig, ax = plt.subplots(1, 2, figsize=(8, 2.6)); ax[0].plot(n, pv.declinacao_solar(n)); ax[0].set_title("declinação (graus)"); ax[1].plot(n, pv.equacao_do_tempo_min(n)); ax[1].set_title("equação do tempo (min)"); plt.tight_layout(); plt.show()
B = math.radians(360 / 364 * (355 - 81)); E = 9.87 * math.sin(2 * B) - 7.53 * math.cos(B) - 1.5 * math.sin(B)
ST = 12.5 + (4 * (45 - 49.23055554) + E) / 60; H = math.radians(15 * (12 - ST)); La, De = math.radians(-25.4486111), math.radians(23.45 * math.sin(math.radians(360 / 365 * (355 - 81))))
confere("seno da altura em 21/12/2023, 12h30, com as equações do livro", pv.seno_altura_solar(pd.DatetimeIndex(["2023-12-21 12:30"]))[0], math.cos(La) * math.cos(De) * math.cos(H) + math.sin(La) * math.sin(De))

# %% [3.3] Lacunas: noite vira 0; até 3 h interpola; acima, média da mesma hora no mês
codigo(pv._preencher_lacunas, pv.preencher)
precisa(caminhos.A807)
bruto = pv.ler_a807(caminhos.A807); cheia = pv.preencher(bruto)
falta = bruto.G.isna()
print(f"horas sem irradiação: {int(falta.sum())}; viraram 0 (noite): {int((falta & (cheia.G == 0)).sum())}; ainda vazias: {int(cheia.G.isna().sum())}")
dia = "2023-10-04"
furo = bruto.copy(); furo.loc[f"{dia} 15:00", "G"] = np.nan; c1 = pv.preencher(furo)
confere("lacuna de 1 h feita de propósito: média dos vizinhos", c1.loc[f"{dia} 15:00", "G"], (bruto.loc[f"{dia} 14:00", "G"] + bruto.loc[f"{dia} 16:00", "G"]) / 2)

# Lacuna LONGA (4 h ou mais): média da mesma hora (rótulo UTC) no mesmo mês, só nos anos 2016 a 2025.
furo4 = bruto.copy(); furo4.loc[f"{dia} 13:00":f"{dia} 16:00", "G"] = np.nan; c4 = pv.preencher(furo4)   # 4 h vazias de propósito
s = furo4.G.copy()
s[(pv.seno_altura_solar(s.index - pd.Timedelta(hours=par.FUSO_HORAS, minutes=30)) <= 0) & s.isna()] = 0.0   # passo 1: noite vira 0
s = s.clip(lower=0)
ano_loc = (s.index - pd.Timedelta(hours=par.FUSO_HORAS)).year
mesma = s[(s.index.month == 10) & (s.index.hour == 15) & (ano_loc >= par.ANO_INI) & (ano_loc <= par.ANO_FIM)].dropna()
print(f"Lacuna de 4 h: às 15 h UTC de outubro há {len(mesma)} horas medidas de {par.ANO_INI} a {par.ANO_FIM}; soma {mesma.sum():,.1f} ÷ {len(mesma)} = {mesma.mean():.2f} W/m2")
confere("lacuna de 4 h feita de propósito: média da mesma hora no mês", c4.loc[f"{dia} 15:00", "G"], mesma.mean())
fig, ax = figura(7, 2.6); ax.plot(bruto.G[dia], "o", label="medido"); ax.plot(c1.G[dia], "-", label="preenchido (com 1 furo às 15 h UTC)"); ax.legend(); ax.set_ylabel("W/m2"); fig.autofmt_xdate(); plt.show()

# %% [3.4] Hora local: a hora [h, h+1) usa o rótulo h + 4 UTC
codigo(pv.na_hora_local)
precisa(caminhos.A807)
cheia = pv.preencher(pv.ler_a807(caminhos.A807))
i = pd.DatetimeIndex(["2023-10-04 11:00"])
confere("11 h local = rótulo 15 h UTC (11 + 3 do fuso + 1 porque o rótulo é o fim)", pv.na_hora_local(cheia, i).G.iloc[0], cheia.loc["2023-10-04 15:00", "G"])

# %% [3.5] Temperatura do módulo e potência CC
fonte("19", 498, eqs=["8.24"], nota="temperatura da célula pela NOCT"); fonte("24", 5, eqs=["7"], nota="potência CC")
codigo(pv.temperatura_celula, pv.potencia_cc_por_kwp)
G, Ta = 800.0, 25.0                                                 # <- troque aqui para explorar
tc = float(pv.temperatura_celula(Ta, G)); pcc = float(pv.potencia_cc_por_kwp(G, tc))
print(f"G = {G} W/m2, ar a {Ta} C -> módulo a {tc:.2f} C; potência CC = {pcc:.4f} kW por kWp")
confere("T_c = 25 + (43 - 20)/0,8 x 0,8", pv.temperatura_celula(25, 800), 25 + (43 - 20) / 0.8 * 0.8)
confere("p_CC = 0,8 x [1 - 0,0029 x (48 - 25)]", pv.potencia_cc_por_kwp(800, 48), 0.8 * (1 - 0.0029 * 23))

# %% [3.6] Potência CA: inversor e perdas (o recorte que faltava na ficha)
fonte("19", 549, trechos=["if there is a 3% array loss due to mismatched modules, dirt loss is 4%, and the inverter has an efficiency of 90%"], nota="exemplo 9.3: as perdas se multiplicam (não há equação numerada)")
print("Inversor: folha de dados [28]; perdas: [26] Tab. 3 (p. 5) e [27] Seção 4.9 (p. 113). Valores abaixo, de parametros.py.")
codigo(pv.potencia_ca_por_kwp)
F = [("inversor (eficiência)", par.ETA_INVERSOR_PV), ("cabos: 1 - L", 1 - par.PERDA_CABOS), ("descasamento: 1 - L", 1 - par.PERDA_DESCASAMENTO), ("sujidade: 1 - L", 1 - par.PERDA_SUJIDADE), ("espectro: 1 - L", 1 - par.PERDA_ESPECTRO), ("sombreamento: 1 - L", 1 - par.PERDA_SOMBREAMENTO)]
tabela(pd.DataFrame(F, columns=["fator", "valor"]), titulo="Fatores que multiplicam a potência CC", indice=False)
confere("perdas = 0,9915 x 0,9875 x 0,95 x 0,99 x 1", par.FATOR_PERDAS_PV, 0.9915 * 0.9875 * 0.95 * 0.99)
confere("p_pv = p_CC x 0,983 x perdas, com p_CC = 0,74664", pv.potencia_ca_por_kwp(0.74664), 0.74664 * 0.983 * 0.9915 * 0.9875 * 0.95 * 0.99)

# %% [3.7] p_pv por kWp, dos passos 1 a 7, e o tamanho da planta
codigo(pv.p_pv_por_kwp, pv.media_anual, pv.tamanho_pv_kwp)
precisa(caminhos.A807)
ppv, d = captura(pv.p_pv_por_kwp, caminhos.A807)                    # d guarda G_p e T_c de todas as horas
k = list(ppv.index).index(pd.Timestamp("2023-10-04 11:00"))         # <- troque a hora aqui
ponte([("G_p", f"{d['g_p'][k]:.2f} W/m2", "irradiância no módulo (horizontal)"), ("T_c", f"{d['t_c'][k]:.2f} C", "temperatura do módulo"), ("p_pv", f"{ppv.iloc[k]:.5f} kW/kWp", "potência CA por kWp")], titulo=f"Na hora {ppv.index[k]}")
confere("p_pv da hora = (G_p/1000)[1 - 0,0029 (T_c - 25)] x 0,983 x perdas", ppv.iloc[k], d["g_p"][k] / 1000 * (1 - 0.0029 * (d["t_c"][k] - 25)) * 0.983 * par.FATOR_PERDAS_PV)
res = json.loads(caminhos.ENTRADA_RESUMO.read_text(encoding="utf-8"))
yf, cons_ano = pv.media_anual(ppv), pv.media_anual(entrada(0.0).P_carga_kW)
print(f"produtividade {yf:,.1f} kWh/kWp por ano; consumo {cons_ano:,.0f} kWh por ano; PV pelo consumo = {cons_ano / yf:,.1f} kWp")
confere("tamanho da planta (kWp) = consumo / produtividade", res["P_FV_consumo_anual_kWp"], cons_ano / yf)
pvq = entrada(0.25).P_pv_kW
fig, ax = plt.subplots(3, 1, figsize=(7, 6)); ax[0].step(range(24), pvq["2023-10-04"], where="post"); ax[0].set_title("PV adotado (um quarto): 4/10/2023, kW"); ax[1].plot(pvq["2023-10"], lw=.7); ax[1].set_title("outubro de 2023"); ax[2].bar(range(1, 13), pvq.groupby(pvq.index.month).sum() / 10 / 1000); ax[2].set_title("média por mês, MWh"); plt.tight_layout(); plt.show()

# %% [markdown]
# # Seção 4 - Série de entrada (`modelo/serie.py`)
# **O que faz:** junta carga e PV nas mesmas 87.672 horas. É o arquivo que entra na simulação.
# **No artigo:** fim da Seção II e Fig. 2.

# %% [4.1] A série pronta
codigo(serie.gerar_series)
ent = pd.read_parquet(caminhos.ENTRADA)
tabela(ent["2023-10-04 06:00":"2023-10-04 16:00"], casas=2, titulo="Trecho da série (o PV aqui é o de tamanho inteiro)")
confere("horas sem buraco", len(ent), int((ent.index[-1] - ent.index[0]).total_seconds() / 3600) + 1); confere("valores vazios", int(ent.isna().sum().sum()), 0)
for f, nome in ((0.0, "sem PV"), (0.25, "com PV")):
    x = entrada(f); liq = x.P_carga_kW - x.P_pv_kW
    print(f"{nome}: pico da carga líquida {liq.max():.1f} kW; horas exportando {int((liq < 0).sum())}")
x = entrada(0.25); dd = x.loc["2023-10-04"]
fig, ax = figura(7, 3); ax.step(range(24), dd.P_carga_kW, where="post", label="carga"); ax.step(range(24), dd.P_pv_kW, where="post", label="PV"); ax.step(range(24), dd.P_carga_kW - dd.P_pv_kW, where="post", label="carga líquida"); ax.legend(); ax.set_ylabel("kW"); ax.set_xlabel("hora de 4/10/2023"); plt.show()

# %% [4.2] Refazer a série a partir dos brutos e comparar (demorado)
precisa(caminhos.CTR, caminhos.EPE, caminhos.A807)
nova, resumo = serie.gerar_series(caminhos.CTR, caminhos.EPE, caminhos.A807)
ent = pd.read_parquet(caminhos.ENTRADA)
confere_max("carga refeita x a do pacote (kW)", nova.P_carga_kW.to_numpy() - ent.P_carga_kW.to_numpy(), 1e-9); confere_max("PV refeito x o do pacote (kW)", nova.P_pv_kW.to_numpy() - ent.P_pv_kW.to_numpy(), 1e-9)
print(resumo)

# %% [markdown]
# # Seção 5 - Dados da célula (`modelo/celula.py`)
# **O que é:** eficiência em função da taxa C (eqs. (4) e (5)) e resistência interna em função do SOC e da temperatura (calor da eq. (10)), da célula Sony/Murata US26650FTC1.
# **No artigo:** Seções III-B e III-F, referência [22]. A origem do ensaio não está provada: os dados são distribuídos com o SimSES.

# %% [5.1] Eficiência x taxa C - eqs. (4) e (5)
eq(4, 5)
codigo(celula._avaliar, celula.eta_carga, celula.eta_descarga)
c = np.linspace(0.001, 2, 400)
fig, ax = figura(7, 3); ax.plot(c, celula.eta_carga(c), label="carga"); ax.plot(c, celula.eta_descarga(c), label="descarga"); ax.plot(celula.C_CARGA, celula.ETA_CARGA, "o", ms=4); ax.plot(celula.C_DESCARGA, celula.ETA_DESCARGA, "s", ms=4)
ax.axvspan(0, float(celula.C_CARGA[0]), alpha=.15, color="gray", label="abaixo da tabela: prolongada"); ax.set_xlabel("taxa C (1/h)"); ax.set_ylabel("eficiência"); ax.set_title("Curvas medidas, distribuídas com o SimSES [22]"); ax.legend(); plt.show()
confere_max("a curva passa pelos pontos da tabela", np.r_[celula.eta_carga(celula.C_CARGA) - celula.ETA_CARGA, celula.eta_descarga(celula.C_DESCARGA) - celula.ETA_DESCARGA], 1e-12)

# %% [5.2] Resistência interna
codigo(celula._posicao, celula.r_interna)
ponto = (0.55, 25.0, True)                                          # <- SOC, temperatura (C), carregando?
rastro(celula.r_interna, ponto[0], ponto[1] + 273.15, ponto[2])
confere("SOC 0,55 e 25 C, carga: média de 44,7670414 e 47,6950182 mOhm", celula.r_interna(0.55, 298.15, True) * 1000, (44.7670414 + 47.6950182) / 2, 1e-7)
s = np.linspace(0, 1, 101)
fig, ax = plt.subplots(1, 2, figsize=(8, 3), sharey=True)
for k, (tit, car) in enumerate((("carga", True), ("descarga", False))):
    for T in (25, 30, 40): ax[k].plot(s, [1000 * celula.r_interna(x, T + 273.15, car) for x in s], label=f"{T} C")
    ax[k].set_title(f"R_i, {tit} (mOhm)"); ax[k].set_xlabel("SOC"); ax[k].legend(); ax[k].set_ylim(0, 100)
plt.tight_layout(); plt.show()

# %% [markdown]
# # Seção 6 - Operação hora a hora (`modelo/operacao.py`): eqs. (2) a (9)
# **Problema:** decidir, em cada hora, quanto a bateria descarrega ou recarrega.
# **Como resolve:** 1. descarrega o excesso sobre o nível, eq. (6); 2. a regra diz se pode recarregar; 3. recarrega na folga, eq. (7), e a rede fecha na eq. (2); 4. atualiza o SOC, eq. (3).
# **No artigo:** Seções III-B a III-E. **Fontes:** [10] para o balanço, a descarga e as regras 1 a 3; [14] e [29] para a regra 4.

# %% [6.1] As equações e a tradução para o código
eq(2, 3, 4, 5, 6, 7)
ponte([("P_net", "P_net", "carga menos PV"), ("r_disch", "r_disch", "descarga no barramento"), ("r_ch", "r_ch", "recarga no barramento"), ("P_grid", "P_grid", "potência da rede"),
       ("SOC_{i-1}; SOC_i", "soc_ini; soc_fim", "SOC no início e no fim da hora"), ("E_i; E_nom", "E_i; p.E_nom_kWh", "capacidade da hora; nominal"), ("eta_inv", "eta_inv", "eficiência do PCS"), ("eta_batt", "eta_batt", "eficiência da célula na taxa C da hora"),
       ("P_ps; P_inv", "p.P_ps_kW; p.P_dis_max_kW", "nível de corte; PCS"), ("P_inv/eta_inv", "p.P_ch_max_kW", "PCS visto da rede"), ("F", "folga", "quanto a rede pode subir"), ("C_ch,max", "p.C_ch_max_h", "limite de carga da célula")])
print("Por que o recorte de [10] é diferente da eq. (2): [10] escreve o balanço em duas equações, a (6) para a hora de descarga e a (17) para a de recarga.")
print("A eq. (2) do artigo junta as duas, porque em cada hora no máximo uma das potências é diferente de zero. No código: P_grid = P_net - r_disch + r_ch.")
fonte("9", 8, eqs=["6"], nota="balanço na descarga"); fonte("9", 8, eqs=["17"], nota="balanço na recarga")

# %% [6.2] O código inteiro da operação, com o passo e a equação em cada linha
codigo(operacao.ParametrosOperacao, operacao.eta_pcs, operacao.potencia_ca_da_carga, operacao.descarga, operacao.folga_da_regra,
       operacao.pedido_da_regra4, operacao.recarga, operacao.simular_operacao)

# %% [6.3] Uma hora de DESCARGA, linha por linha - eq. (6) e eq. (3)
eq(6, 3)
fonte("9", 8, eqs=["2", "3", "4", "5"], nota="os três limites da descarga e o mínimo"); fonte("9", 8, eqs=["7"], nota="SOC na descarga")
REGRA, PV_, BANCO, HORA = "rapida", 0.25, 1000.0, "2023-10-04 14:00"   # <- troque o caso e a hora aqui
df, p, soh, gravado = uma_hora(REGRA, PV_, BANCO, HORA)
r = rastro(operacao.simular_operacao, df, p, soh, dentro=(operacao.descarga,))
liq = float(df.P_carga_kW.iloc[0] - df.P_pv_kW.iloc[0]); exc = max(liq - p.P_ps_kW, 0)
ed = float(celula.eta_descarga(min(exc, 550) / 0.97 / BANCO)) if exc > 0 else 1.0   # eq. (5), na taxa C do pedido (eq. (4))
a, b, c = exc, 550.0, max(p.SOC_0 - 0.10, 0) * BANCO * soh[0] * 0.97 * ed
print(f"\nOs três valores da eq. (6): excesso {a:.3f} kW | PCS {b:.0f} kW | energia disponível {c:.3f} kW -> o menor é {min(a, b, c):.3f} kW")
if exc > 0:
    confere("descarga (kW) = o menor dos três", r.P_bess_kW.iloc[0], min(a, b, c)); confere("SOC no fim, eq. (3)", r.SOC_pu.iloc[0], p.SOC_0 - min(a, b, c) / (0.97 * ed) / (BANCO * soh[0])); confere("rede, eq. (2) = P_net - r_disch", r.P_grid_kW.iloc[0], liq - min(a, b, c))
confere("igual ao que está gravado no caso (SOC)", r.SOC_pu.iloc[0], gravado.SOC_pu, 1e-6)

# %% [6.4] Uma hora de RECARGA, linha por linha - eq. (7) e eq. (3)
eq(7, 3)
fonte("9", 8, eqs=["11", "12", "13", "14", "15"], nota="limites da recarga"); fonte("9", 8, eqs=["16", "18"], nota="o menor e o SOC")
REGRA, PV_, BANCO, HORA = "rapida", 0.25, 1000.0, "2023-10-04 17:00"   # <- troque o caso e a hora aqui
df, p, soh, gravado = uma_hora(REGRA, PV_, BANCO, HORA)
r = rastro(operacao.simular_operacao, df, p, soh, dentro=(operacao.folga_da_regra, operacao.recarga))
liq = float(df.P_carga_kW.iloc[0] - df.P_pv_kW.iloc[0]); Es = BANCO * soh[0]
F_ = (p.P_low_kW if REGRA == "limiar" else p.P_ps_kW) - liq; ped = min(F_, 550 / 0.97, 0.95 * BANCO / 0.97)
ec = float(celula.eta_carga(0.97 * ped / BANCO)) if ped > 0 else 1.0   # eq. (5), na taxa C do pedido (eq. (4))
q = [F_, 550 / 0.97, (0.90 - p.SOC_0) * Es / (0.97 * ec), 0.95 * BANCO / 0.97]
print("\nOs quatro valores da eq. (7): " + " | ".join(f"{n} {v:.3f} kW" for n, v in zip(("folga", "PCS", "até SOC 0,90", "célula"), q)) + f" -> o menor é {min(q):.3f} kW")
if REGRA in ("rapida", "limiar") and F_ > 0:
    confere("recarga (kW) = o menor dos quatro", -r.P_bess_kW.iloc[0], max(min(q), 0)); confere("SOC no fim, eq. (3)", r.SOC_pu.iloc[0], p.SOC_0 + 0.97 * ec * max(min(q), 0) / Es); confere("rede, eq. (2) = P_net + r_ch", r.P_grid_kW.iloc[0], liq + max(min(q), 0))
confere("igual ao que está gravado no caso (SOC)", r.SOC_pu.iloc[0], gravado.SOC_pu, 1e-6)

# %% [6.5] Quando cada regra recarrega: as quatro no mesmo dia
# As fontes abaixo dão a condição das regras 1 a 3. A regra 4 aparece no gráfico para comparar;
# a condição dela (energia dos picos à frente) vem na [6.6] e na [6.7].
fonte("9", 8, eqs=["8", "9", "10"], nota="condição de recarga das três regras")
codigo(operacao._na_janela, operacao.folga_da_regra, regras.parametros_regra)
dia = "2023-10-04"                                                  # <- troque o dia aqui
fig, ax = plt.subplots(4, 1, figsize=(7.5, 9), sharex=True)
for k, rg in enumerate(par.REGRAS):
    t = traj(rg).set_index("timestamp").loc[dia]; P_ps = linha_caso(rg).linha_kW
    ax[k].step(range(24), t.P_carga_kW - t.P_pv_kW, where="post", label="carga líquida"); ax[k].step(range(24), t.P_grid_kW, where="post", label="rede"); ax[k].axhline(P_ps, ls="--", color="k", lw=.8); ax[k].set_title(f"{NOME[rg]}: com PV, 1.000 kWh, {dia}", fontsize=9); ax[k].set_ylabel("kW")
    a2 = ax[k].twinx(); a2.plot(np.arange(24) + 1, t.SOC_pu, color="#e6732e", ls=":"); a2.set_ylim(0, 1); a2.set_ylabel("SOC"); a2.grid(False)
ax[0].legend(fontsize=7, loc="upper left"); plt.tight_layout(); plt.show()

# %% [6.6] Regra 4, passos 1 e 2: energia exigida pelos picos - eqs. (8) e (9)
eq(8, 9)
fonte("13", 2, eqs=["2"], nota="energia dos picos: soma do excesso previsto"); fonte("13", 3, eqs=["3"], nota="limite de potência")
ponte([("delta_j", "delta", "saldo de cada hora"), ("eta_ch", "eta_ch", "eficiência, só nas folgas"), ("E_pico", "E_pico[t]", "acum[t] - futuro.min()"), ("soma de i+1 até k", "acum[k] - acum[t]", "acum é a soma acumulada"), ("H", "horizonte_h", "72 h")])
codigo(operacao.energia_pico)
c = linha_caso("previsao"); t4 = traj("previsao"); liq = (t4.P_carga_kW - t4.P_pv_kW).to_numpy()
ep, d = captura(operacao.energia_pico, liq, c.linha_kW, c.eta_carga_medida, par.HORIZONTE_REGRA4_H, par.P_PCS_MAX_KW)
k = int(np.argmax(ep))                                              # a hora que mais exige; <- troque o índice aqui
saldos = d["delta"][k + 1:k + 1 + par.HORIZONTE_REGRA4_H]; soma = np.cumsum(saldos)
fig, ax = plt.subplots(2, 1, figsize=(7.5, 4.6), sharex=True); ax[0].bar(range(1, len(saldos) + 1), saldos, width=1); ax[0].set_title(f"saldo de cada hora futura, kW (hora atual: {t4.timestamp[k]})", fontsize=9); ax[1].plot(range(1, len(soma) + 1), soma); ax[1].axhline(soma.min(), ls="--", color="r"); ax[1].set_title(f"soma acumulada, kWh: o mínimo é {soma.min():.1f}, então E_pico = {-soma.min():.1f} kWh", fontsize=9); ax[1].set_xlabel("horas à frente"); plt.tight_layout(); plt.show()
confere("E_pico = - mínimo da soma acumulada (kWh)", ep[k], -soma.min(), 1e-7)

# %% [6.7] Regra 4, passo 3: quanto recarregar, numa hora de verdade
fonte("13", 3, trechos=["The function f(x) limits the difference to the maximum discharge and charge energy Pmax and −Pmax, respectively:"], nota="decisão do caso II em [14]; forma do código em [29]")
t4 = traj("previsao"); rec = t4.index[(t4.P_bess_kW < -20) & (t4.timestamp >= "2023-10-01")]
HORA = str(t4.timestamp[rec[0]])                                    # primeira recarga depois de 1/10/2023; <- troque
df, p, soh, gravado = uma_hora("previsao", 0.25, 1000.0, HORA, horas=par.HORIZONTE_REGRA4_H + 1)
print("hora:", HORA)
r = rastro(operacao.simular_operacao, df, p, soh, maximo=60, dentro=(operacao.folga_da_regra, operacao.pedido_da_regra4, operacao.recarga))
confere("SOC da hora igual ao gravado no caso", r.SOC_pu.iloc[0], gravado.SOC_pu, 1e-6)

# %% [6.8] Eq. (2) e limites em todas as 87.672 horas de um caso
REGRA, PV_, BANCO = "rapida", 0.25, 1000.0                          # <- troque o caso aqui
t = traj(REGRA, PV_, BANCO)
confere_max("eq. (2): rede - (carga - PV - P_bess), kW", t.P_grid_kW - (t.P_carga_kW - t.P_pv_kW - t.P_bess_kW), 1e-9)
confere("SOC nunca abaixo de 0,10 nem acima de 0,90", bool(t.SOC_pu.min() >= 0.1 - 1e-8 and t.SOC_pu.max() <= 0.9 + 1e-8), True)
confere("PCS nunca acima de 550 kW", bool(max(t.P_bess_kW.max(), -t.P_bess_kW.min() * 0.97) <= 550 + 1e-6), True)
confere("carga da célula nunca acima de 0,95 C", bool(t.loc[t.P_bess_kW < 0, "C_rate"].max() <= 0.95 + 1e-9), True)
print(f"horas descarregando {int((t.P_bess_kW > 1e-9).sum())}, recarregando {int((t.P_bess_kW < -1e-9).sum())}, paradas {int((t.P_bess_kW.abs() <= 1e-9).sum())}")

# %% [markdown]
# # Seção 7 - Temperatura da célula (`modelo/termico.py`): eq. (10)
# **Problema:** a célula quente envelhece mais rápido; é preciso saber a temperatura dela.
# **Como resolve:** o calor é I^2 R_i, com I = taxa C x 3,0 Ah e R_i no SOC e na temperatura do início da hora; a perda para o ar é (T - T_amb)/R_th. Resolve a equação de forma exata em cada hora, junto com a operação; a temperatura não muda a operação.
# **No artigo:** Seção III-F, fontes [22] e [32].

# %% [7.1] Por que o código não se parece com a eq. (10)
eq(10)
fonte("30", 43, eqs=["3.3"], nota="o mesmo balanço: m c_p = C_th e A alfa = 1/R_th")
print("A eq. (10) dá a velocidade da temperatura (dT/dt). O código usa o resultado dela depois de 1 h:")
print("  1. divide por C_th:  dT/dt = [I^2 R_i R_th - (T - T_amb)] / (R_th C_th)")
print("  2. T_eq = T_amb + I^2 R_i R_th  e  tau = R_th C_th  ->  dT/dt = (T_eq - T)/tau")
print("  3. solução: T(fim) = T_eq + (T(início) - T_eq) exp(-1 h / tau)")
ponte([("C_th", "par.C_TH_JK", f"{par.C_TH_JK} J/K = 0,085 kg x 925,52 J/(kg K)"), ("R_th", "par.R_TH_KW", f"{par.R_TH_KW} K/W"), ("tau", "tau", f"{par.R_TH_KW * par.C_TH_JK:.1f} s"), ("I", "I_A", "taxa C x 3,0 Ah"), ("R_i", "R_ohm", "resistência interna"), ("T_eq", "T_eq_K", "onde T pararia")])
codigo(termico.temperatura_no_fim_da_hora)

# %% [7.2] Uma hora, linha por linha, e a prova por Euler de 1 s (como o SimSES integra)
t = traj(); k = int(t.C_rate.idxmax())                              # hora de maior corrente
T0, I, R = t.T_cel_C[k] + 273.15, t.C_rate[k] * par.Q_CELULA_AH, celula.r_interna(t.SOC_pu[k - 1], t.T_cel_C[k] + 273.15, t.P_bess_kW[k] < 0)
rastro(termico.temperatura_no_fim_da_hora, T0, I, R)
confere("corrente gravada = taxa C x 3,0 Ah (A)", t.I_cel_A[k], I, 1e-12)
Teq = 298.15 + I ** 2 * R * par.R_TH_KW; fim = max(298.15, Teq + (T0 - Teq) * math.exp(-3600 / (par.R_TH_KW * par.C_TH_JK)))
x = T0
for _ in range(3600): x += (I ** 2 * R - (x - 298.15) / par.R_TH_KW) / par.C_TH_JK
print(f"{t.timestamp[k]}: I = {I:.4f} A, R_i = {1000 * R:.3f} mOhm, T_eq = {Teq - 273.15:.3f} C")
confere("temperatura da hora seguinte (C), gravada x conta", t.T_cel_C[k + 1], fim - 273.15, 1e-7); confere("solução exata x Euler de 1 s (C)", fim - 273.15, x - 273.15, 1e-3)

# %% [7.3] Temperatura nos dez anos, nas quatro regras
fig, ax = figura(7.5, 3)
for rg in par.REGRAS: ax.plot(traj(rg).set_index("timestamp").T_cel_C.resample("W").max(), lw=.8, label=NOME[rg])
ax.set_ylabel("C"); ax.set_title("Temperatura máxima da célula por semana (com PV, 1.000 kWh)"); ax.legend(fontsize=7); plt.show()

# %% [markdown]
# # Seção 8 - Envelhecimento (`modelo/envelhecimento.py`): eqs. (11), (13) e (15)
# **Problema:** quanto a bateria perde de capacidade, parada e ciclando.
# **Como resolve:** 1. calendário, hora a hora, eq. (11); 2. corta o SOC em meios ciclos; 3. ciclagem, eq. (13); 4. SOH = 100 - as duas, eq. (15).
# **No artigo:** Seção III-G, fontes [8], [9], [11], [22], [29] e [33].

# %% [8.1] Os quatro fatores
fonte("7", 11, eqs=["5"], nota="k_T, Arrhenius"); fonte("7", 12, eqs=["12"], nota="k_SOC"); fonte("8", 8, eqs=["8"], nota="k_C"); fonte("8", 9, eqs=["10"], nota="k_DOC")
codigo(envelhecimento.k_temp, envelhecimento.k_soc, envelhecimento.k_crate, envelhecimento.k_doc)
x = np.linspace(0, 1, 101); fig, ax = plt.subplots(1, 4, figsize=(11, 2.6))
for a, y, tt, xl in zip(ax, (envelhecimento.k_temp(25 + 35 * x), envelhecimento.k_soc(x), envelhecimento.k_crate(x), envelhecimento.k_doc(x)), ("k_T (%/s^0,5)", "k_SOC", "k_C (%)", "k_DOC"), ("25 a 60 C", "SOC", "taxa C", "DOC")):
    a.plot(25 + 35 * x if "60" in xl else x, y); a.set_title(tt); a.set_xlabel(xl)
plt.tight_layout(); plt.show()
confere("k_T(40 C), Arrhenius", envelhecimento.k_temp(40), 0.0012571 * math.exp(-17126 / 8.314 * (1 / 313.15 - 1 / 298.15))); confere("k_SOC(0,9)", envelhecimento.k_soc(0.9), 2.8575 * 0.4 ** 3 + 0.60225); confere("k_C(0,2)", envelhecimento.k_crate(0.2), 0.0630 * 0.2 + 0.0971); confere("k_DOC(0,1)", envelhecimento.k_doc(0.1), 4.0253 * (-0.5) ** 3 + 1.0923)

# %% [8.2] Calendário com tempo virtual: as três primeiras horas, linha por linha - eq. (11)
eq(11, 12)
fonte("7", 11, eqs=["3"], nota="perda por calendário"); fonte("7", 14, eqs=["17"], nota="tempo virtual")
codigo(envelhecimento.perda_calendario)
t = traj()
rastro(envelhecimento.perda_calendario, t.SOC_pu[:3], t.T_cel_C[:3])
q = envelhecimento.perda_calendario(t.SOC_pu, t.T_cel_C); k = (envelhecimento.k_temp(t.T_cel_C) * envelhecimento.k_soc(t.SOC_pu)); k = np.asarray(k)
confere_max("todas as horas: a recursão é igual à soma fechada raiz(soma de k^2 x 3600) (%)", q - np.sqrt(np.cumsum(k ** 2) * 3600), 1e-9)
confere("um ano parado a SOC 0,5 e 25 C (%)", envelhecimento.perda_calendario(np.full(8760, .5), np.full(8760, 25.))[-1], 0.0012571 * 0.60225 * math.sqrt(8760 * 3600))

# %% [8.3] Meios ciclos: onde o SOC é cortado e por quê
codigo(envelhecimento._fecha, envelhecimento.detectar_meios_ciclos)
DIAS = ("2023-10-02", "2023-10-06")                                 # <- troque o trecho aqui
t = traj(); m = envelhecimento.detectar_meios_ciclos(t.SOC_pu); s = t.SOC_pu.tolist()


def motivo(j):
    """Qual dos quatro critérios de _fecha fechou o trecho na linha j."""
    d1, d2 = s[j] - s[j - 1], s[min(j + 1, len(s) - 1)] - s[j]; L1, L2 = par.LIMIAR_SOC_PARADO, par.LIMIAR_RITMO
    sg = lambda v: (v > 0) - (v < 0)  # noqa: E731
    return "1 trocou de sentido" if sg(d1) != sg(d2) else "2 começou a andar" if abs(d1) <= L1 < abs(d2) else "3 parou" if abs(d2) < L1 < abs(d1) else "4 mudou de ritmo"


m["motivo"] = [motivo(j) for j in m.i_fim]
tabela(m.motivo.value_counts(), titulo="Por que cada meio ciclo fechou, nos dez anos")
v = m[(t.timestamp[m.i_ini].to_numpy() >= np.datetime64(DIAS[0])) & (t.timestamp[m.i_fim].to_numpy() <= np.datetime64(DIAS[1]))]
fig, ax = figura(7.5, 3.2); a, b = int(v.i_ini.min()), int(v.i_fim.max()); ax.plot(t.timestamp[a:b + 1], s[a:b + 1], color="#888")
for _, x in v.iterrows(): ax.plot(t.timestamp[[int(x.i_ini), int(x.i_fim)]], [s[int(x.i_ini)], s[int(x.i_fim)]], "o-", ms=3, color="#c0392b" if x.C_medio > 0 else "#1f4e9c")
ax.set_ylabel("SOC"); ax.set_title("Vermelho: descarga; azul: recarga; bolinha: onde corta"); fig.autofmt_xdate(); plt.show()
tabela(v.assign(inicio=t.timestamp[v.i_ini].to_numpy(), fim=t.timestamp[v.i_fim].to_numpy())[["inicio", "fim", "DOC", "SOC_medio", "C_medio", "motivo"]], casas=5, titulo="Meios ciclos do trecho", indice=False)
confere("DOC do primeiro = diferença de SOC", v.DOC.iloc[0], abs(s[int(v.i_ini.iloc[0])] - s[int(v.i_fim.iloc[0])])); confere("taxa C = DOC / duração", abs(v.C_medio.iloc[0]), v.DOC.iloc[0] / (v.i_fim.iloc[0] - v.i_ini.iloc[0]))

# %% [8.4] Ciclagem com FEC virtual: os três primeiros meios ciclos - eq. (13)
eq(13, 14)
fonte("8", 7, eqs=["5", "7"], nota="perda por ciclagem e FEC virtual (com a perda total)"); fonte("10", 12, eqs=["34"], nota="FEC virtual só com a ciclagem")
print("Onde está a eq. (34) de [11] no código: na linha fec_virtual = (q_cyc / k_meio) ** (1 / 0,5). Lá, Q_loss,cyc é q_cyc;")
print("(a2 C + b2) é k_crate; (c2 (DOC - 0,6)^3 + d2) é k_doc; e o produto dos dois é k_meio. A eq. (34) entra porque o artigo a cita como origem de usar só a ciclagem.")
codigo(envelhecimento.perda_ciclagem, envelhecimento.serie_horaria_ciclagem)
m = envelhecimento.detectar_meios_ciclos(traj().SOC_pu)
rastro(envelhecimento.perda_ciclagem, m.head(3))
q = envelhecimento.perda_ciclagem(m); k = envelhecimento.k_crate(m.C_medio) * envelhecimento.k_doc(m.DOC)
confere_max("todos os meios ciclos: recursão x soma fechada raiz(soma de k^2 DOC/2) (%)", q - np.sqrt(np.cumsum(k ** 2 * m.DOC / 2)), 1e-9)

# %% [8.5] SOH - eq. (15)
eq(15)
print("O recorte de [9] (Tabela 5) traz quatro equações num quadro só; a que vale aqui é a (4): Q_comb = Q_cal + Q_cyc.")
print("No código ela é a coluna Q_tot_pct = q_cal + q_cyc; a eq. (15) do artigo é a coluna SOH_pct = 100 - q_cal - q_cyc.")
fonte("8", 7, eqs=["4"], nota="soma das duas perdas (a caixa pega o quadro inteiro)")
codigo(envelhecimento.perdas)
pe = envelhecimento.perdas(traj()); tabela(pe.iloc[[0, 1, 2, 8759, 43835, 87671]], casas=5, titulo="Algumas horas")
confere_max("SOH = 100 - Q_cal - Q_cyc em todas as horas", pe.SOH_pct - (100 - pe.Q_cal_pct - pe.Q_cyc_pct), 1e-12)
fig, ax = figura(7.5, 3); ax.plot(pe.timestamp, pe.Q_cal_pct, label="calendário"); ax.plot(pe.timestamp, pe.Q_cyc_pct, label="ciclagem"); ax.plot(pe.timestamp, pe.Q_tot_pct, label="soma"); ax.set_ylabel("perda (%)"); ax.legend(); ax.set_title("Regra 1, com PV, 1.000 kWh: dez anos"); plt.show()

# %% [markdown]
# # Seção 9 - Bateria envelhecendo na operação (`modelo/acoplamento.py`): eq. (16)
# **Problema:** o SOH depende da operação, e a operação depende do SOH.
# **Como resolve:** opera os dez anos, calcula o SOH, opera de novo com ele, e repete até não mudar mais.
# **No artigo:** Seção III-H, fontes [22] e [32].

# %% [9.1] O laço, volta por volta (cerca de 20 s)
eq(16)
codigo(acoplamento.soh_de_uso, acoplamento.operar_envelhecendo)
REGRA, PV_, BANCO = "rapida", 0.25, 1000.0                          # <- troque o caso aqui
c = linha_caso(REGRA, PV_, BANCO); p = regras.parametros_regra(BANCO, c.linha_kW, REGRA, PV_ > 0, c.eta_carga_medida)
finais, original = [], envelhecimento.perdas


def anota(tr):                                                      # guarda o SOH final de cada volta, sem mudar a conta
    pe = original(tr); finais.append(float(pe.SOH_pct.iloc[-1])); return pe


envelhecimento.perdas = anota
try:
    tr, pe, hist = acoplamento.operar_envelhecendo(entrada(PV_), p)
finally:
    envelhecimento.perdas = original
tabela(pd.DataFrame({"volta": range(1, len(hist) + 1), "maior mudança do SOH (p.p.)": hist, "SOH final (%)": finais[:len(hist)]}), titulo="Cada volta do laço", indice=False)
fig, ax = figura(6, 2.6); ax.semilogy(range(1, len(hist) + 1), hist, "o-"); ax.axhline(par.TOL_SOH_PP, ls="--", color="r", label="tolerância"); ax.set_xlabel("volta"); ax.set_ylabel("mudança (p.p.)"); ax.legend(); plt.show()
confere("SOH final igual ao da tabela do caso (%)", pe.SOH_pct.iloc[-1], c.SOH_pct, 1e-6)
E = BANCO * acoplamento.soh_de_uso(pe); print(f"eq. (16): capacidade na primeira hora {E[0]:.1f} kWh; na última {E[-1]:.1f} kWh")

# %% [markdown]
# # Seção 10 - Nível de corte e as quatro regras (`modelo/regras.py`): eq. (1)
# **Problema:** qual a menor potência da rede que o banco garante em todas as horas dos dez anos?
# **Como resolve:** jogo de chutes (bisseção) com a regra 1, com o banco envelhecendo em cada chute.
# **No artigo:** Seção III-A, fontes [10], [12], [14], [29] e [31].

# %% [10.1] A equação, o código e os chutes de verdade (cerca de 1 min)
eq(1)
fonte("11", 8, eqs=["9"], nota="a rede não passa do nível em nenhum passo -> regra1_mantem, última linha")
codigo(regras.regra1_mantem, regras._bissecao, regras.nivel_de_corte)
PV_, BANCO = 0.25, 1000.0                                           # <- troque o banco e o cenário aqui
chutes, original = [], regras.regra1_mantem


def anota(df, E, L, envelhecendo=True):                             # guarda cada chute, sem mudar a conta
    r = original(df, E, L, envelhecendo); chutes.append((len(chutes) + 1, "envelhecendo" if envelhecendo else "novo", L, float(r[1].P_grid_kW.max()), "mantém" if r[0] else "falha")); return r


regras.regra1_mantem = anota
try:
    P_ps, tr, pe = regras.nivel_de_corte(entrada(PV_), BANCO)
finally:
    regras.regra1_mantem = original
ch = pd.DataFrame(chutes, columns=["chute", "banco", "nível L (kW)", "maior potência da rede (kW)", "resultado"]); tabela(ch, casas=3, titulo="Todos os chutes, na ordem", indice=False)
fig, ax = figura(7.5, 3)
for b, mk in (("novo", "o"), ("envelhecendo", "s")):
    for rs, cor in (("mantém", "#2e7d32"), ("falha", "#c0392b")):
        x = ch[(ch.banco == b) & (ch.resultado == rs)]; ax.plot(x.chute, x["nível L (kW)"], mk, color=cor, label=f"{b}: {rs}")
ax.axhline(P_ps, ls="--", color="k", lw=.8); ax.set_xlabel("chute"); ax.set_ylabel("nível (kW)"); ax.legend(fontsize=7); ax.set_title(f"Nível de corte = {P_ps:.0f} kW"); plt.show()
confere("nível igual ao da tabela do caso (kW)", P_ps, linha_caso("rapida", PV_, BANCO).linha_kW); confere("a rede nunca passa do nível", bool(tr.P_grid_kW.max() <= P_ps + 1e-6), True)
print("A bisseção para com o intervalo em até 1 kW e arredonda para cima: em 5 dos 18 bancos e cenários, 1 kW a menos também se mantém (conferido em 23/11/2026; decisão sua em aberto).")

# %% [10.2] A eficiência eta_ch da regra 4, medida na regra 1
codigo(regras.eta_ch_medida)
t = traj("rapida"); eta, d = captura(regras.eta_ch_medida, t, envelhecimento.perdas(t), 1000.0)
print(f"energia que entrou na célula {d['ganho'][d['recarga']].sum():,.1f} kWh / recarga tirada da rede {-t.P_bess_kW[t.P_bess_kW < 0].sum():,.1f} kWh = {eta:.5f}")
confere("igual à da tabela do caso", eta, linha_caso("previsao").eta_carga_medida, 1e-5)

# %% [10.3] As quatro regras no mesmo nível, banco de 1.000 kWh
codigo(regras.operar_regras)
for f in par.FATORES_PV:
    i = pd.DataFrame([linha_caso(rg, f) for rg in par.REGRAS])[["regra", "linha_kW", "SOH_pct", "Q_cal_pct", "Q_cyc_pct", "SOC_medio", "FEC_ano", "horas_acima"]]
    tabela(i, casas=3, titulo=f"PV {f}", indice=False)

# %% [markdown]
# # Seção 11 - Todos os resultados dos dez anos
# **O que é:** roda os 72 casos, refaz tabelas e figuras, compara com o artigo e deixa explorar qualquer caso.
# **No artigo:** Seção IV. **No código:** `scripts/` e `modelo/indicadores.py`.

# %% [11.1] Rodar TUDO: 72 casos, indicadores, figuras, tabelas e comparação com o artigo (demorado)
# PROCESSOS: quantos núcleos usar. Com pouca memória livre, diminua.
PROCESSOS = 4
saiu = roda("scripts.reproduzir", "--processos", str(PROCESSOS))
confere("a reprodução terminou sem erro e igual ao artigo (código de saída)", saiu, 0)

# %% [11.2] Comparar com os indicadores com que o artigo foi escrito
saiu = roda("scripts.comparar_com_artigo")
confere("72 casos iguais aos do artigo (código de saída)", saiu, 0)

# %% [11.3] Os 72 casos numa tabela
codigo(indicadores.indicadores)
i = pd.read_csv(caminhos.INDICADORES)
for col, tit, cs in (("linha_kW", "Nível de corte (kW)", 0), ("SOH_pct", "SOH no fim dos dez anos (%)", 2), ("Q_cal_pct", "Perda por calendário (%)", 2), ("Q_cyc_pct", "Perda por ciclagem (%)", 2), ("SOC_medio", "SOC médio", 3), ("FEC_ano", "Ciclos equivalentes por ano", 1), ("T_cel_max_C", "Temperatura máxima da célula (C)", 2), ("horas_acima", "Horas acima do nível em dez anos", 0)):
    tabela(i.pivot_table(index="Y_kWh", columns=["fator_pv", "regra"], values=col)[[(f, r) for f in par.FATORES_PV for r in par.REGRAS]], casas=cs, titulo=tit)

# %% [11.4] Conferir os indicadores de um caso, recontados à parte
REGRA, PV_, BANCO = "rapida", 0.25, 1000.0                          # <- troque o caso aqui
t, c = traj(REGRA, PV_, BANCO), linha_caso(REGRA, PV_, BANCO)
confere("SOC médio", c.SOC_medio, round(float(t.SOC_pu.mean()), 6), 1e-6); confere("horas acima do nível", c.horas_acima, int((t.P_grid_kW > c.linha_kW + 1e-6).sum())); confere("descarga por ano (MWh)", c.descarga_MWh_ano, round(float(t.P_bess_kW.clip(lower=0).sum() / 1000 / 10), 6), 1e-6); confere("temperatura máxima (C)", c.T_cel_max_C, round(float(t.T_cel_C.max()), 6), 1e-7)
confere("SOH final (%)", c.SOH_pct, round(float(envelhecimento.perdas(t).SOH_pct.iloc[-1]), 6), 1e-7)

# %% [11.5] EXPLORAR um caso: do dia aos dez anos
REGRA, PV_, BANCO, DIA = "previsao", 0.25, 1000.0, "2023-10-04"     # <- troque tudo aqui (regra: rapida, horario, limiar, previsao)
t = traj(REGRA, PV_, BANCO).set_index("timestamp"); c = linha_caso(REGRA, PV_, BANCO); pe = envelhecimento.perdas(t.reset_index()); d0 = pd.Timestamp(DIA)
print(f"{NOME[REGRA]}, PV {PV_}, {BANCO:.0f} kWh: nível {c.linha_kW:.0f} kW, SOH final {c.SOH_pct:.2f} %, {int(c.horas_acima)} h acima do nível")
for tit, x in (("dia", t.loc[DIA]), ("semana", t.loc[d0:d0 + pd.Timedelta(days=7)]), ("mês", t.loc[DIA[:7]])):
    fig, ax = plt.subplots(2, 1, figsize=(8, 4.2), sharex=True, height_ratios=(2, 1)); ax[0].step(x.index, x.P_carga_kW - x.P_pv_kW, where="post", lw=.9, label="carga líquida"); ax[0].step(x.index, x.P_grid_kW, where="post", lw=1.1, label="rede"); ax[0].axhline(c.linha_kW, ls="--", color="k", lw=.8); ax[0].set_ylabel("kW"); ax[0].legend(fontsize=7); ax[0].set_title(tit); ax[1].plot(x.index, x.SOC_pu, color="#e6732e"); ax[1].set_ylabel("SOC"); ax[1].set_ylim(0, 1); fig.autofmt_xdate(); plt.tight_layout(); plt.show()
fig, ax = plt.subplots(5, 1, figsize=(8, 10), sharex=True)
ax[0].plot(t.P_grid_kW.resample("W").max(), lw=.8); ax[0].axhline(c.linha_kW, ls="--", color="k", lw=.8); ax[0].set_title("Dez anos: rede, máxima da semana (kW)"); ax[1].plot(t.SOC_pu.resample("W").mean(), lw=.8); ax[1].set_title("SOC médio da semana"); ax[2].plot(t.T_cel_C.resample("W").max(), lw=.8); ax[2].set_title("temperatura máxima da semana (C)"); ax[3].plot(t.P_bess_kW.clip(lower=0).resample("ME").sum() / 1000, lw=.8); ax[3].set_title("energia descarregada por mês (MWh)"); ax[4].plot(pe.timestamp, pe.SOH_pct, lw=1); ax[4].set_title("SOH (%)"); plt.tight_layout(); plt.show()
ano = pd.DataFrame({"descarga (MWh)": t.P_bess_kW.clip(lower=0).resample("YE").sum() / 1000, "recarga (MWh)": -t.P_bess_kW.clip(upper=0).resample("YE").sum() / 1000, "SOC médio": t.SOC_pu.resample("YE").mean(), "pico da rede (kW)": t.P_grid_kW.resample("YE").max(), "horas acima": (t.P_grid_kW > c.linha_kW + 1e-6).resample("YE").sum(), "SOH no fim (%)": pe.set_index("timestamp").SOH_pct.resample("YE").last()}); ano.index = ano.index.year
tabela(ano, casas=3, titulo="Ano a ano")

# %% [11.6] SOH nos dez anos: as quatro regras, os nove bancos e os dois cenários
fig, ax = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
for a, f in zip(ax, par.FATORES_PV):
    for rg in par.REGRAS: pe = envelhecimento.perdas(traj(rg, f)); a.plot(pe.timestamp[::24], pe.SOH_pct[::24], label=NOME[rg])
    a.set_title(f"SOH (%), 1.000 kWh, PV {f}"); a.legend(fontsize=7)
plt.tight_layout(); plt.show()
i = pd.read_csv(caminhos.INDICADORES); fig, ax = plt.subplots(1, 2, figsize=(10, 3.6), sharey=True)
for a, f in zip(ax, par.FATORES_PV):
    for rg in par.REGRAS: x = i[(i.fator_pv == f) & (i.regra == rg)]; a.plot(x.Y_kWh, x.SOH_pct, "o-", ms=3, label=NOME[rg])
    a.set_title(f"SOH final (%) x banco, PV {f}"); a.set_xlabel("kWh"); a.legend(fontsize=7)
plt.tight_layout(); plt.show()


# %% [11.figuras] Preparar as figuras do artigo (rode antes das figuras abaixo)
import importlib


def desenha(nome, n, *a):
    """Gera a figura pela função de scripts/gerar_figuras.py, mostra o PNG e compara com a do artigo."""
    plt.rcdefaults()
    from scripts import gerar_figuras as gf
    importlib.reload(gf)                                            # volta ao estilo de desenho do artigo
    print(f"função: scripts/gerar_figuras.py, {nome}()")
    getattr(gf, nome)(*a)
    estilo()
    png = next(caminhos.FIGURAS.glob(f"fig{n:02d}_*.png"))   # número da figura no artigo
    imagem(png, 760)
    art = RAIZ.parent / "MeuTCC/Texto/artigo/figuras" / f"{FIG_NO_PROJETO.get(n, png.stem)}.png"   # só quando o projeto está no disco
    if art.exists():
        from PIL import Image, ImageChops
        x, y = Image.open(png).convert("RGB"), Image.open(art).convert("RGB")
        confere("figura idêntica à do artigo, pixel a pixel", x.size == y.size and ImageChops.difference(x, y).getbbox() is None, True)


FIG_NO_PROJETO = {1: "fig1_sistema", 2: "fig2_carga", 3: "fig3_algoritmo", 4: "fig_bissecao", 5: "fig4_nivel_corte", 6: "fig5_dia_exemplo",
                  7: "fig6_soh_tempo", 8: "fig7_soh_capacidade", 9: "fig8_banco", 10: "fig9_estados", 11: "fig11_taxa_c_temperatura"}
ind72 = pd.read_csv(caminhos.INDICADORES)
print("OK figuras prontas para gerar")

# %% [11.fig1] Fig. 1 - diagrama unifilar
desenha("fig1_sistema", 1)

# %% [11.fig2] Fig. 2 - carga
desenha("fig2_carga", 2)

# %% [11.fig3] Fig. 3 - fluxograma do método
desenha("fig3_algoritmo", 3)

# %% [11.fig4] Fig. 4 - busca do nível de corte (rode antes `python -m scripts.bissecao`)
desenha("fig_bissecao", 4)

# %% [11.fig5] Fig. 5 - nível de corte
desenha("fig4_nivel", 5, ind72)

# %% [11.fig6] Fig. 6 - dia de exemplo
desenha("fig5_dia", 6, ind72)

# %% [11.fig7] Fig. 7 - SOH no tempo
desenha("fig6_soh_tempo", 7)

# %% [11.fig8] Fig. 8 - SOH x capacidade
desenha("fig7_soh_capacidade", 8, ind72)

# %% [11.fig9] Fig. 9 - calendário, ciclagem, ciclos e SOC médio
desenha("fig8_banco", 9, ind72)

# %% [11.fig10] Fig. 10 - estados
desenha("fig9_estados", 10)

# %% [11.fig11] Fig. 11 - taxa C e aquecimento da célula
desenha("fig11_taxa_c_temperatura", 11)

# %% [11.tabelas] Tabelas I a IV do artigo e os números citados no texto da Seção IV
saiu = roda("scripts.gerar_tabelas")
for f in sorted(caminhos.TABELAS.glob("*.csv")): tabela(pd.read_csv(f, dtype=str).fillna(""), titulo=f.stem, indice=False, maximo=120)
confere("gerou sem erro", saiu, 0)

# %% [11.grade] Os scripts que rodam os 72 casos e contam os indicadores
from scripts import calcular_indicadores, rodar_grade
codigo(rodar_grade.rodar_caso, calcular_indicadores.main, calcular_indicadores.evidencias, calcular_indicadores.taxa_c_temperatura)

# %% [markdown]
# # Seção 12 - Testes automáticos
# **O que é:** os testes do pacote (`tests/`), que comparam o código com contas feitas à parte, com o SimSES e com o artigo.

# %% [12.1] Rodar os testes
saiu = roda("pytest", "tests", "-q", "-p", "no:cacheprovider")
confere("todos os testes passaram (código de saída)", saiu, 0)

# %% [markdown]
# # Seção 13 - Testes de validade
# **Problema:** como saber se o código está certo, sem confiar em quem escreveu?
# **Como resolve:** cada teste tem a resposta conhecida antes de rodar (conta no papel, lei física, ou um segundo cálculo feito de outro jeito).
# **Resultado:** `OK` = bateu; `DIFERENTE` = não bateu; `ACHADO` = decisão sua em aberto. O teste 13.19 erra de propósito, para provar que os testes pegam erro.

# %% [markdown]
# ## Teste 13.1 - A potência fecha em todas as horas dos 72 casos - eq. (2)
# - **O que prova:** não aparece nem some potência no barramento.
# - **À mão:** escolha uma hora; rede = carga - PV - bateria (bateria positiva descarrega).
# - **Esperado:** diferença zero, a menos de arredondamento, em 72 x 87.672 horas.

# %% [13.1] Balanço de potência, eq. (2), nos 72 casos
pior = 0.0
for rg, f, Y in casos72():
    t = traj(rg, f, Y); pior = max(pior, float((t.P_grid_kW - (t.P_carga_kW - t.P_pv_kW - t.P_bess_kW)).abs().max()))
confere_max("maior erro de potência nos 72 casos (kW)", pior, 1e-9)
t = traj(); k = int(t.P_bess_kW.idxmax())                           # <- troque a linha: qualquer número de 0 a 87671
print(f"exemplo, {t.timestamp[k]}: carga {t.P_carga_kW[k]:.3f} - PV {t.P_pv_kW[k]:.3f} - bateria {t.P_bess_kW[k]:.3f} = {t.P_carga_kW[k] - t.P_pv_kW[k] - t.P_bess_kW[k]:.3f} kW; rede gravada {t.P_grid_kW[k]:.3f} kW")

# %% [markdown]
# ## Teste 13.2 - A bateria nunca devolve mais do que recebeu
# - **O que prova:** a eficiência de cada hora é fisicamente possível (nenhuma hora "cria" energia).
# - **À mão:** recarga: energia que entrou na célula = (SOC fim - SOC início) x E_i; divida pela que saiu do barramento. Descarga: o contrário.
# - **Esperado:** de 0,97 x a menor eficiência da tabela até 0,97 (PCS), nunca acima.

# %% [13.2] Eficiência de cada hora, nos 72 casos
lo = 0.97 * float(celula.EFICIENCIA_SIMSES[:, 1].min()); menor = {"recarga": 9.0, "descarga": 9.0}; maior = {"recarga": 0.0, "descarga": 0.0}
for rg, f, Y in casos72():
    t = traj(rg, f, Y); E_i = Y * acoplamento.soh_de_uso(envelhecimento.perdas(t))
    dE = np.diff(np.r_[par.SOC_INICIAL, t.SOC_pu]) * E_i; P = t.P_bess_kW.to_numpy()
    for nome, m, ef in (("recarga", P < -0.1, dE / np.where(P < 0, -P, 1)), ("descarga", P > 0.1, P / np.where(dE < 0, -dE, 1))):
        menor[nome], maior[nome] = min(menor[nome], ef[m].min()), max(maior[nome], ef[m].max())
for nome in menor:
    print(f"{nome}: de {menor[nome]:.5f} a {maior[nome]:.5f}")
    confere(f"{nome}: nunca acima de 0,97 (PCS)", bool(maior[nome] <= 0.97 + 1e-6), True); confere(f"{nome}: nunca abaixo de 0,97 x menor da tabela = {lo:.4f}", bool(menor[nome] >= lo - 1e-6), True)

# %% [markdown]
# ## Teste 13.3 - Nenhum limite é passado nos 72 casos
# - **O que prova:** SOC, PCS e corrente de carga respeitam a Tabela I; nunca descarrega sem necessidade.
# - **À mão:** filtre a coluna no arquivo do caso e olhe o máximo e o mínimo.
# - **Esperado:** SOC de 0,10 a 0,90; descarga até 550 kW; recarga até 550/0,97 = 567,0 kW; carga até 0,95 C.

# %% [13.3] Limites físicos
x = dict(soc_min=9.0, soc_max=0.0, dis=0.0, ch=0.0, cel=0.0, dis_sem=0, ch_acima=0)
for rg, f, Y in casos72():
    t, L = traj(rg, f, Y), linha_caso(rg, f, Y).linha_kW; liq = t.P_carga_kW - t.P_pv_kW
    x = dict(soc_min=min(x["soc_min"], t.SOC_pu.min()), soc_max=max(x["soc_max"], t.SOC_pu.max()), dis=max(x["dis"], t.P_bess_kW.max()), ch=max(x["ch"], -t.P_bess_kW.min()),
             cel=max(x["cel"], t.C_rate[t.P_bess_kW < 0].max()), dis_sem=x["dis_sem"] + int(((t.P_bess_kW > 1e-9) & (liq <= L)).sum()), ch_acima=x["ch_acima"] + int(((t.P_bess_kW < -1e-9) & (t.P_grid_kW > L + 1e-6)).sum()))
print({k: round(float(v), 6) for k, v in x.items()})
confere("SOC mínimo >= 0,10", bool(x["soc_min"] >= 0.10 - 1e-8), True); confere("SOC máximo <= 0,90", bool(x["soc_max"] <= 0.90 + 1e-8), True)
confere("descarga <= 550 kW", bool(x["dis"] <= 550 + 1e-9), True); confere("recarga <= 550/0,97 kW", bool(x["ch"] <= 550 / 0.97 + 1e-9), True); confere("carga da célula <= 0,95 C", bool(x["cel"] <= 0.95 + 1e-9), True)
confere("horas descarregando com a carga abaixo do nível", x["dis_sem"], 0); confere("horas em que a recarga fez a rede passar do nível", x["ch_acima"], 0)

# %% [markdown]
# ## Teste 13.4 - Eqs. (3), (6) e (7) refeitas por outro caminho, em todas as horas dos 72 casos
# - **O que prova:** a operação é a das equações do artigo. A conta abaixo não usa `operacao.py`: é feita com vetores, com os números do artigo escritos à mão.
# - **À mão:** as células [6.3] e [6.4] fazem isso para uma hora, linha por linha.
# - **Esperado:** diferença abaixo da tolerância do laço do SOH (o SOH da conta é o da última volta).

# %% [13.4] Segunda implementação da operação
def refaz(rg, f, E):
    t, c = traj(rg, f, E), linha_caso(rg, f, E); P = float(c.linha_kW); h = t.timestamp.dt.hour.to_numpy(); liq = (t.P_carga_kW - t.P_pv_kW).to_numpy()
    Ei = E * np.r_[1.0, envelhecimento.perdas(t).SOH_pct.to_numpy()[:-1] / 100]; s0 = np.r_[0.9, t.SOC_pu.to_numpy()[:-1]]
    ped = np.clip(np.minimum(liq - P, 550.0), 0, None); nd = np.where(ped > 0, celula.eta_descarga(np.maximum(ped, 1e-9) / 0.97 / E), 1.0)   # eqs. (4)-(5)
    dis = np.minimum(ped, np.clip(s0 - 0.1, 0, None) * Ei * 0.97 * nd)                                # eq. (6)
    teto = P - {0.25: 150.0, 0.0: 100.0}[f] if rg == "limiar" else P; F = np.clip(teto - liq, 0, None)
    if rg == "horario": F = np.where((h >= 9) & (h <= 13) if f > 0 else (h >= 22) | (h <= 6), F, 0.0)
    q = np.full(len(liq), np.inf)
    if rg == "previsao":
        eta = float(c.eta_carga_medida); d = np.clip(P - liq, -550, 550); d = np.where(d > 0, eta * d, d); A = np.r_[0.0, np.cumsum(d)]
        janela = np.lib.stride_tricks.sliding_window_view(np.r_[A[2:], np.full(73, np.inf)], 72)[:len(liq)]
        ep = -(janela.min(axis=1) - A[1:]); acima = (s0 - 0.2) * Ei                                    # eqs. (8) e (9)
        q = np.where(acima < ep, (ep - acima) / eta, np.where(s0 < 0.2, (0.2 - s0) * Ei, 0.0))
    r = np.minimum.reduce([F, q, np.full(len(liq), 550 / 0.97), np.full(len(liq), 0.95 * E / 0.97)]); nc = np.where(r > 0, celula.eta_carga(0.97 * np.maximum(r, 1e-9) / E), 1.0)   # eqs. (4)-(5)
    ch = np.where((r > 0) & (s0 < 0.9), np.minimum(r, (0.9 - s0) * Ei / (0.97 * nc)), 0.0)            # eq. (7)
    soc = s0 + (0.97 * nc * ch - dis / (0.97 * nd)) / Ei                                              # eq. (3)
    return np.abs(t.P_bess_kW.to_numpy() - (dis - ch)).max(), np.abs(t.SOC_pu.to_numpy() - soc).max()


for rg in par.REGRAS:
    r = np.array([refaz(rg, f, Y) for g, f, Y in casos72() if g == rg])
    confere_max(f"{NOME[rg]}: potência da bateria, 18 casos (kW)", r[:, 0], 1e-2); confere_max(f"{NOME[rg]}: SOC, 18 casos", r[:, 1], 1e-5)

# %% [markdown]
# ## Teste 13.5 - Casos extremos com resposta conhecida
# - **O que prova:** nas pontas, o modelo dá o que o bom senso e a conta no papel mandam.
# - **À mão:** a conta de cada caso está na própria linha.
# - **Esperado:** todos iguais.

# %% [13.5] Extremos
def serie(carga_, pv_=0.0, n=200):
    i = pd.date_range("2023-01-02", periods=n, freq="h"); return pd.DataFrame({"P_carga_kW": np.full(n, float(carga_)), "P_pv_kW": np.full(n, float(pv_))}, index=i)


P0 = lambda **k: operacao.ParametrosOperacao(E_nom_kWh=k.pop("E", 1000.0), P_ps_kW=k.pop("L", 500.0), **k)  # noqa: E731
r = operacao.simular_operacao(serie(600), P0(L=700)); confere("carga 600 abaixo do nível 700: a bateria cheia fica parada", float(r.P_bess_kW.abs().max()), 0.0)
r = operacao.simular_operacao(serie(600), P0()); eta = float(celula.eta_descarga(100 / 0.97 / 1000))
confere("carga 600, nível 500: entrega 100 kW enquanto tem energia", r.P_bess_kW.iloc[0], 100.0); confere("energia total entregue = 0,8 x 1.000 x 0,97 x eta (kWh)", r.P_bess_kW.sum(), 800 * 0.97 * eta); confere("depois de vazia, a rede volta a 600 kW", r.P_grid_kW.iloc[-1], 600.0); confere("SOC final = 0,10", r.SOC_pu.iloc[-1], 0.10)
r = operacao.simular_operacao(serie(1200), P0(E=1e9)); confere("banco gigante, excesso de 700 kW: o PCS entrega só 550", r.P_bess_kW.iloc[0], 550.0); confere("e a rede fica em 1.200 - 550", r.P_grid_kW.iloc[0], 650.0)
r = operacao.simular_operacao(serie(0, 3000), P0(E=1e9, SOC_0=0.1)); confere("sobra de PV de 3.000 kW, banco gigante: recarrega 550/0,97", -r.P_bess_kW.iloc[0], 550 / 0.97); confere("o resto é exportado", r.P_grid_kW.iloc[0], -3000 + 550 / 0.97)
r = operacao.simular_operacao(serie(300), P0(SOC_0=0.1)); confere("carga 300, nível 500, vazia: recarrega na folga, 200 kW", -r.P_bess_kW.iloc[0], 200.0); confere("e para em SOC 0,90", r.SOC_pu.iloc[-1], 0.90)
r = operacao.simular_operacao(serie(300), P0(E=100.0, SOC_0=0.1)); confere("banco de 100 kWh: a recarga cabe em 1 h e para no SOC 0,90", r.SOC_pu.iloc[0], 0.90)
tr, pe, _ = acoplamento.operar_envelhecendo(serie(100, n=8760), P0(L=700)); confere("um ano parada e cheia: perda = k_T(25) k_SOC(0,9) raiz(8.760 x 3.600)", pe.Q_cal_pct.iloc[-1], 0.0012571 * (2.8575 * 0.4 ** 3 + 0.60225) * math.sqrt(8760 * 3600)); confere("e nenhuma perda por ciclagem", pe.Q_cyc_pct.iloc[-1], 0.0)

# %% [markdown]
# ## Teste 13.6 - Dobrar tudo não muda o SOC
# - **O que prova:** nenhuma potência ou energia está escondida como número fixo no código.
# - **À mão:** com carga, PV, banco, PCS e nível em dobro, a taxa C é a mesma; logo, o SOC e o SOH têm de ser os mesmos.
# - **Esperado:** diferença zero no SOC; potências exatamente em dobro.

# %% [13.6] Invariância de escala
from dataclasses import replace
df = entrada(0.25)
for rg in par.REGRAS:
    c = linha_caso(rg); p = regras.parametros_regra(1000.0, c.linha_kW, rg, True, c.eta_carga_medida)
    p2 = replace(p, E_nom_kWh=2000.0, P_ps_kW=2 * p.P_ps_kW, P_low_kW=None if p.P_low_kW is None else 2 * p.P_low_kW, P_dis_max_kW=2 * p.P_dis_max_kW, P_ch_max_kW=2 * p.P_ch_max_kW)
    a, b = operacao.simular_operacao(df, p), operacao.simular_operacao(df * 2, p2)
    confere_max(f"{NOME[rg]}: SOC com tudo em dobro", a.SOC_pu - b.SOC_pu, 1e-9); confere_max(f"{NOME[rg]}: potência / 2 (kW)", a.P_bess_kW - b.P_bess_kW / 2, 1e-5)

# %% [markdown]
# ## Teste 13.7 - Regra 4 por força bruta e contra o código do SimSES
# - **O que prova:** as eqs. (8) e (9), que no código usam um atalho (soma acumulada), dão o mesmo que somar as 72 horas uma a uma, e o mesmo que o SimSES.
# - **À mão:** célula [6.6], para uma hora.
# - **Esperado:** diferença zero.

# %% [13.7] E_pico: força bruta e SimSES
c = linha_caso("previsao"); e_ = entrada(0.25); liq = (e_.P_carga_kW - e_.P_pv_kW).to_numpy(); L, eta = float(c.linha_kW), float(c.eta_carga_medida)
ep = operacao.energia_pico(liq, L, eta, 72, 550.0); d = [(eta if L - v > 0 else 1.0) * max(-550.0, min(550.0, L - v)) for v in liq]
hs = np.random.default_rng(7).integers(0, len(liq) - 100, 5000); bruta = []
for h in hs:
    soma, menor_ = 0.0, float("inf")
    for j in range(h + 1, h + 73):                                  # soma hora a hora, guardando a menor soma
        soma += d[j]; menor_ = min(menor_, soma)
    bruta.append(-menor_)
confere_max("5.000 horas sorteadas, somadas uma a uma (kWh)", ep[hs] - np.array(bruta), 1e-7)
from tests.test_simses_literal import _maior_diferenca
confere_max("contra a classe PeakEnergyForecaster do SimSES, dois anos (kWh)", _maior_diferenca(liq, L, eta, 550.0, n=17520), 1e-7)

# %% [markdown]
# ## Teste 13.8 - Temperatura contra um integrador numérico independente
# - **O que prova:** a solução exata da eq. (10) usada no código é a da equação.
# - **À mão:** célula [7.2], com passos de 1 s.
# - **Esperado:** menos de 0,00001 °C em 300 horas sorteadas.

# %% [13.8] Eq. (8) x scipy.integrate.solve_ivp
from scipy.integrate import solve_ivp
g = np.random.default_rng(3); erro = []
for _ in range(300):
    T0, I, R = 298.15 + g.uniform(0, 15), g.uniform(0, 6), g.uniform(0.03, 0.08)
    s = solve_ivp(lambda _, T: (I ** 2 * R - (T - 298.15) / (1 / (15 * 0.006371149901480101))) / (0.085 * 925.52), (0, 3600), [T0], method="LSODA", rtol=1e-11, atol=1e-11)
    erro.append(termico.temperatura_no_fim_da_hora(T0, I, R) - s.y[0, -1])
confere_max("temperatura no fim da hora (°C); R_th do código tem quatro casas", erro, 1e-3)
confere("sem corrente, quente: esfria pela exponencial (°C)", termico.temperatura_no_fim_da_hora(308.15, 0.0, 0.05) - 273.15, 25 + 10 * math.exp(-3600 / (par.R_TH_KW * par.C_TH_JK))); confere("regime permanente com 3 A e 50 mOhm = 25 + 9 x 0,05 x 10,4638", termico.temperatura_no_fim_da_hora(298.15 + 9 * 0.05 * 10.4638, 3.0, 0.05) - 273.15, 25 + 9 * 0.05 * 10.4638)

# %% [markdown]
# ## Teste 13.9 - Calendário: quatro propriedades da eq. (11)
# - **O que prova:** o tempo virtual não conta perda duas vezes nem esquece perda.
# - **À mão:** em condição fixa, Q = k raiz(t). Dobrar o tempo multiplica a perda por raiz de 2.
# - **Esperado:** todas iguais. A 25 °C e SOC 100 %, 885 dias, [8] dá 10,99 % na curva de referência (k_SOC = 1).

# %% [13.9] Calendário
pc = envelhecimento.perda_calendario; g = np.random.default_rng(1); S_, T_ = g.uniform(0.1, 0.9, 5000), g.uniform(25, 35, 5000)
confere("condição fixa, dez anos: k raiz(t)", pc(np.full(87672, .5), np.full(87672, 25.))[-1], 0.0012571 * 0.60225 * math.sqrt(87672 * 3600)); confere("o dobro do tempo = raiz(2) vezes a perda", pc(np.full(2000, .5), np.full(2000, 25.))[-1] / pc(np.full(1000, .5), np.full(1000, 25.))[-1], math.sqrt(2))
confere("a ordem das horas não muda o total", pc(S_, T_)[-1], pc(S_[::-1], T_[::-1])[-1]); confere("partir cada hora em quatro não muda o total", pc(np.repeat(S_, 4), np.repeat(T_, 4), dt_s=900.0)[-1], pc(S_, T_)[-1])
confere("referência de [8]: k_ref x raiz(885 dias) = 10,99 %", round(float(envelhecimento.k_temp(25)) * math.sqrt(885 * 86400), 2), 10.99); confere("mais quente perde mais", bool(pc([.5], [40.])[0] > pc([.5], [25.])[0]), True); confere("mais cheia perde mais", bool(pc([.9], [25.])[0] > pc([.2], [25.])[0]), True)

# %% [markdown]
# ## Teste 13.10 - Meios ciclos: exemplo no papel e tradução literal do SimSES
# - **O que prova:** o corte do SOC em meios ciclos é o de `detectHalfCycles.m` ([22], l. 85-125).
# - **À mão:** SOC 0,9 → 0,5 em duas horas iguais; parada 3 h; 0,5 → 0,9 em quatro horas: dois meios ciclos de 0,4, a 0,20 C e 0,10 C.
# - **Esperado:** o exemplo bate e os 72 casos têm os mesmos meios ciclos que a tradução linha a linha do MATLAB.

# %% [13.10] Meios ciclos
ex = [.9, .7, .5, .5, .5, .5, .6, .7, .8, .9, .9, .9]; m = envelhecimento.detectar_meios_ciclos(ex)
tabela(m, casas=3, titulo="Exemplo no papel", indice=False); confere("dois meios ciclos", len(m), 2); confere_max("profundidades 0,4 e 0,4", m.DOC - [0.4, 0.4], 1e-12); confere_max("taxas C +0,20 (descarga) e -0,10 (recarga)", m.C_medio - [0.2, -0.1], 1e-12)


def matlab(soc, dt=3600.0):
    """detectHalfCycles.m traduzido linha a linha, sem usar o pacote."""
    S1, S2, out, ini = 10 * 2.2769e-08 * dt, 0.01 * dt / 60, [], 0; sg = lambda v: (v > 0) - (v < 0)  # noqa: E731
    for t_ in range(2, len(soc)):
        a, b = soc[t_ - 1] - soc[t_ - 2], soc[t_] - soc[t_ - 1]
        if sg(a) != sg(b): fim = True
        elif -abs(a) >= -S1 and abs(b) > S1: fim = True
        elif abs(a) > S1 and abs(b) < S1: fim = True
        elif abs(abs(b) - abs(a)) > S2: fim = True
        else: fim = t_ == len(soc) - 1
        if fim:
            dep = soc[ini] - soc[t_ - 1]
            if abs(dep) > 1e-12: out.append((abs(dep), dep / ((t_ - 1 - ini) * dt / 3600)))
            ini = t_ - 1
    return np.array(out)


dif = []; iguais = 0
for rg, f, Y in casos72():
    s = traj(rg, f, Y).SOC_pu.tolist(); m, l_ = envelhecimento.detectar_meios_ciclos(s), matlab(s); iguais += len(m) == len(l_)
    if len(m) == len(l_): dif.append(np.abs(m[["DOC", "C_medio"]].to_numpy() - l_).max())
confere("casos com o mesmo número de meios ciclos", iguais, 72); confere_max("DOC e taxa C, 72 casos", dif, 1e-12)

# %% [markdown]
# ## Teste 13.11 - Ciclagem: propriedades da eq. (13)
# - **O que prova:** o FEC virtual não conta perda duas vezes.
# - **À mão:** 1.000 ciclos completos a 0,5 C: k_C k_DOC raiz(1.000), com k_C = 0,0630 x 0,5 + 0,0971 e k_DOC = 4,0253 x 0,4³ + 1,0923.
# - **Esperado:** todas iguais; [29] (`lfp_sony.py`, l. 73-77) dá o mesmo.

# %% [13.11] Ciclagem
mm = lambda n, d, c_: pd.DataFrame({"DOC": np.full(n, float(d)), "C_medio": np.full(n, float(c_))})  # noqa: E731
pcy = envelhecimento.perda_ciclagem; kk = (0.0630 * 0.5 + 0.0971) * (4.0253 * 0.4 ** 3 + 1.0923)
confere("1.000 ciclos completos = 2.000 meios ciclos de DOC 1", pcy(mm(2000, 1, .5))[-1], kk * math.sqrt(1000)); confere("quatro vezes mais ciclos = o dobro da perda", pcy(mm(800, .5, .5))[-1] / pcy(mm(200, .5, .5))[-1], 2.0)
confere("mais fundo perde mais, com o mesmo FEC", bool(pcy(mm(100, .8, .5))[-1] > pcy(mm(800, .1, .5))[-1]), True); confere("mais rápido perde mais", bool(pcy(mm(100, .5, 1.))[-1] > pcy(mm(100, .5, .3))[-1]), True)
g = np.random.default_rng(5); M_ = pd.DataFrame({"DOC": g.uniform(.01, .8, 3000), "C_medio": g.uniform(.02, 1, 3000)}); acum = 0.0
for dd, cc in zip(M_.DOC, M_.C_medio):                              # lfp_sony.py, l. 65-77, com delta_fec = DOC/2
    ka, kb = 0.0630 * cc + 0.0971, 4.0253 * (dd - 0.6) ** 3 + 1.0923; v = (acum * 100 / (ka * kb)) ** 2; acum += ka * kb * (v + dd / 2) ** 0.5 / 100 - acum
confere("3.000 meios ciclos sorteados: fórmula do SimSES [29] (%)", pcy(M_)[-1], acum * 100)

# %% [markdown]
# ## Teste 13.12 - SOH nos 72 casos - eq. (15)
# - **O que prova:** a perda só cresce, as duas parcelas somam o total e o resultado é o da tabela do artigo.
# - **À mão:** SOH + Q_cal + Q_cyc = 100.
# - **Esperado:** nenhum aumento de SOH em 72 x 87.672 horas.

# %% [13.12] SOH
sobe, soma, tab = 0, 0.0, 0.0
for rg, f, Y in casos72():
    pe = envelhecimento.perdas(traj(rg, f, Y)); sobe += int((np.diff(pe.SOH_pct) > 1e-12).sum()); soma = max(soma, float((pe.SOH_pct + pe.Q_cal_pct + pe.Q_cyc_pct - 100).abs().max())); tab = max(tab, abs(float(pe.SOH_pct.iloc[-1]) - float(linha_caso(rg, f, Y).SOH_pct)))
confere("horas em que o SOH subiu", sobe, 0); confere_max("SOH + Q_cal + Q_cyc - 100", soma, 1e-11); confere_max("SOH final x tabela de indicadores (%)", tab, 1e-6)

# %% [markdown]
# ## Teste 13.13 - O laço do SOH dá o mesmo que andar hora a hora de verdade - eq. (16)
# - **O que prova:** a frase da Seção III-H, "o resultado é o mesmo do cálculo hora a hora". Aqui tudo anda junto, hora por hora: operação, temperatura, calendário, meios ciclos, ciclagem e SOH.
# - **À mão:** não dá; é um segundo programa, escrito de outro jeito, só com as funções de uma hora.
# - **Esperado:** SOH igual dentro da tolerância do laço (0,0001 ponto percentual). Dois anos, regra 1.

# %% [13.13] Hora a hora, sem laço (cerca de 5 s)
N_ANOS, PV_, BANCO = 2, 0.25, 1000.0                                # <- troque aqui (até 10 anos)
df = entrada(PV_).iloc[:8784 + 8760 * (N_ANOS - 1)]; c = linha_caso("rapida", PV_, BANCO); p = regras.parametros_caso(BANCO, c.linha_kW)
tr, pe, _ = acoplamento.operar_envelhecendo(df, p)
liq = (df.P_carga_kW - df.P_pv_kW).to_numpy(); soc, T, qcal, qcyc, ini, S = p.SOC_0, 298.15, 0.0, 0.0, 0, []
for i, P_net in enumerate(liq):
    Ei = BANCO * (100 - qcal - qcyc) / 100                          # eq. (16), com o SOH do fim da hora anterior
    dis, ni, nb = operacao.descarga(P_net, soc, Ei, p); ch = 0.0
    if P_net <= p.P_ps_kW: ch, ni, nb = operacao.recarga(operacao.folga_da_regra(P_net, 0, p), np.inf, soc, Ei, p)
    b_ = ni * ch if ch > 0 else dis / ni; R = celula.r_interna(soc, T, ch > 0)   # R_i no SOC e na T do início da hora
    soc = soc + nb * b_ / Ei if ch > 0 else soc - b_ / nb / Ei; soc = float(max(0.1 - 1e-9, min(0.9 + 1e-9, soc))); S.append(soc)
    k_ = float(envelhecimento.k_temp(T - 273.15) * envelhecimento.k_soc(soc)); qcal = k_ * math.sqrt((qcal / k_) ** 2 + 3600)
    T = termico.temperatura_no_fim_da_hora(T, b_ / BANCO * par.Q_CELULA_AH, R)   # I = taxa C x Q_nom
    if i >= 2 and (envelhecimento._fecha(S[i - 1] - S[i - 2], S[i] - S[i - 1], par.LIMIAR_SOC_PARADO, par.LIMIAR_RITMO) or i == len(liq) - 1):
        prof = S[ini] - S[i - 1]
        if abs(prof) > 1e-12:
            kc = float(envelhecimento.k_crate(prof / (i - 1 - ini)) * envelhecimento.k_doc(abs(prof))); v = (qcyc / kc) ** 2; qcyc += kc * (math.sqrt(v + abs(prof) / 2) - math.sqrt(v))
        ini = i - 1
print(f"SOH no fim: laço {pe.SOH_pct.iloc[-1]:.7f} %; hora a hora {100 - qcal - qcyc:.7f} %")
confere_max("SOH (ponto percentual)", pe.SOH_pct.iloc[-1] - (100 - qcal - qcyc), 1e-4); confere_max("SOC em todas as horas", tr.SOC_pu.to_numpy() - np.array(S), 1e-6)

# %% [markdown]
# ## Teste 13.14 - O laço não depende do chute inicial
# - **O que prova:** o resultado é da física, não do ponto de partida.
# - **À mão:** comece com SOH = 80 % em vez de 100 %.
# - **Esperado:** o mesmo SOH, dentro da tolerância.

# %% [13.14] Outro ponto de partida
df = entrada(0.25).iloc[:8784 * 2]; p = regras.parametros_caso(1000.0, linha_caso().linha_kW); _, pe, _ = acoplamento.operar_envelhecendo(df, p); soh = np.full(len(df), 0.80)
for volta in range(8): pe2 = envelhecimento.perdas(acoplamento.montar_trajetoria(df, p, soh=soh)); soh = acoplamento.soh_de_uso(pe2)
confere_max("SOH partindo de 80 % x partindo de 100 % (ponto percentual)", pe.SOH_pct - pe2.SOH_pct, 1e-4)

# %% [markdown]
# ## Teste 13.15 - O nível de corte é mesmo uma fronteira - eq. (1)
# - **O que prova:** abaixo do nível a regra 1 falha e acima mantém, sem exceção (a suposição da bisseção, Seção III-A).
# - **À mão:** teste um nível no lugar do adotado.
# - **Esperado:** falha de 1 kW para baixo; mantém do nível para cima. A bisseção só testa kW inteiros, então o nível é o menor kW que a regra 1 mantém.

# %% [13.15] Nível de corte (cerca de 30 s)
PV_, BANCO = 0.25, 1000.0                                           # <- troque o banco e o cenário
L = float(linha_caso("rapida", PV_, BANCO).linha_kW); df = entrada(PV_); R = []
for dL in (-40, -20, -10, -5, -2, -1, 0, 1, 2, 5, 10, 20, 40): R.append((L + dL, dL, regras.regra1_mantem(df, BANCO, L + dL)[0]))
tabela(pd.DataFrame(R, columns=["nível (kW)", "distância", "regra 1 mantém?"]), indice=False)
confere("falha em todos os níveis 1 kW ou mais abaixo", any(m for _, d_, m in R if d_ <= -1), False); confere("mantém no nível e em todos acima", all(m for _, d_, m in R if d_ >= 0), True)
i1 = pd.read_csv(caminhos.INDICADORES).query("regra == 'rapida'")
for f in par.FATORES_PV: confere(f"PV {f}: banco maior nunca tem nível mais alto", bool((np.diff(i1[i1.fator_pv == f].sort_values("Y_kWh").linha_kW) <= 0).all()), True)

# %% [markdown]
# ## Teste 13.16 - O PV obedece ao sol
# - **O que prova:** o fuso e o rótulo da hora estão certos. Uma hora de erro apareceria aqui.
# - **À mão:** o meio do dia solar em Curitiba é 12 h + 4 min x (49,23 - 45) - equação do tempo, pela eq. (7.14) de [21]. O "centro de massa" da geração tem de cair perto dele.
# - **Esperado:** de 2023 a 2025, a menos de 0,35 h. De 2016 a agosto de 2022, `ACHADO`: o relógio da estação A807 adianta o sol, ano após ano (a série é usada como publicada, sem correção).

# %% [13.16] PV
ent = pd.read_parquet(caminhos.ENTRADA); res = json.loads(caminhos.ENTRADA_RESUMO.read_text(encoding="utf-8")); pu = ent.P_pv_kW / res["P_FV_consumo_anual_kWp"]
meio = pu.index.hour + 0.5; solar = 12 - (4 * (par.LONGITUDE_A807_GRAUS + 45) + pv.equacao_do_tempo_min(pu.index.dayofyear.to_numpy())) / 60
cm = (pu * (meio - solar)).groupby(pu.index.year).sum() / pu.groupby(pu.index.year).sum(); tabela(pd.DataFrame({"horas depois do meio-dia solar": cm}).T, casas=2, titulo="Centro de massa da geração, por ano (negativo = adiantado)")
fig, ax = figura(7.5, 2.8); mes = (pu * (meio - solar)).resample("MS").sum() / pu.resample("MS").sum(); ax.plot(mes, "o-", ms=2, lw=.8); ax.axhline(0, color="k", lw=.8); ax.set_ylabel("horas"); ax.set_title("Centro de massa da geração em relação ao meio-dia solar, mês a mês"); plt.show()
confere("2023 a 2025: a menos de 0,35 h do meio-dia solar", bool(cm.loc[2023:].abs().max() < 0.35), True)
noite = pv.seno_altura_solar(pu.index + pd.Timedelta(minutes=30)) < math.sin(math.radians(-6))
fr = pu[noite].groupby(pu.index[noite].year).sum() / pu.groupby(pu.index.year).sum()
confere("2023 a 2025: geração com o sol mais de 6 graus abaixo do horizonte, menos de 0,02 % do ano", bool(fr.loc[2023:].max() < 2e-4), True)
print(f"ACHADO relógio da A807: de 2016 a 2021 o PV fica adiantado de {-cm[2016]:.2f} h a {-cm[2021]:.2f} h; o acerto foi em agosto de 2022. Geração com o sol abaixo de -6 graus: {100 * fr.max():.2f} % no pior ano. A série é usada como publicada, sem correção.")
confere("potência nunca negativa", bool(pu.min() >= 0), True); confere("tamanho x produtividade = consumo (kWh por ano)", res["P_FV_consumo_anual_kWp"] * pu.sum() / 10, ent.P_carga_kW.sum() / 10)

# %% [markdown]
# ## Teste 13.17 - A carga
# - **O que prova:** pico, mês de maior consumo e tipo de dia.
# - **À mão:** no mês de índice 1, o pico do dia útil é 1.000 kW; feriado tem a curva de domingo.
# - **Esperado:** iguais.

# %% [13.17] Carga
P = ent_c = pd.read_parquet(caminhos.ENTRADA).P_carga_kW
confere("pico (kW)", P.max(), 1000.0); dias_fer = carga.feriados(2023); natal = P["2023-12-25"].to_numpy(); dom = P["2023-12-24"].to_numpy(); util = P["2023-12-26"].to_numpy()
confere_max("Natal de 2023 (segunda) = domingo anterior (kW)", natal - dom, 1e-9); confere("dia útil do mesmo mês é maior", bool(util.sum() > dom.sum()), True)
pm = P.groupby([P.index.year, P.index.month]).max().groupby(level=1).max(); confere("o maior pico mensal, igual nos dez anos, é o do mês de índice 1", bool(abs(pm.max() - 1000) < 1e-9 and (P.groupby([P.index.year, P.index.month]).max().unstack(0).std(axis=1).max() < 1e-9)), True)

# %% [markdown]
# ## Teste 13.18 - Entrada absurda é recusada
# - **O que prova:** o código para com erro em vez de dar número errado em silêncio.
# - **À mão:** rode a chamada; tem de aparecer erro.
# - **Esperado:** as sete recusadas.

# %% [13.18] Recusas
d2 = serie_2 = pd.DataFrame({"P_carga_kW": [1.0, 1.0], "P_pv_kW": [0.0, 0.0]}, index=pd.date_range("2023", periods=2, freq="h")); q0 = operacao.ParametrosOperacao(E_nom_kWh=100.0, P_ps_kW=1.0)
from dataclasses import replace
for nome, chama in (("regra que não existe", lambda: operacao.simular_operacao(d2, replace(q0, regra="ia"))), ("regra 3 sem limiar", lambda: operacao.simular_operacao(d2, replace(q0, regra="limiar"))), ("regra 4 sem eficiência", lambda: operacao.simular_operacao(d2, replace(q0, regra="previsao"))),
                    ("SOH maior que 1", lambda: operacao.simular_operacao(d2, q0, soh=np.array([1.2, 1.0]))), ("temperatura de 70 °C no calendário", lambda: envelhecimento.perda_calendario([0.5], [70.0])), ("SOC de 1,2 no calendário", lambda: envelhecimento.perda_calendario([1.2], [25.0])), ("curva com 95 valores em vez de 96", lambda: carga._media_horaria(np.ones(95)))):
    try: chama(); print(f"DIFERENTE {nome}: não foi recusada")
    except ValueError as e: print(f"OK recusou {nome}: {e}")

# %% [markdown]
# ## Teste 13.19 - Testes que TÊM de acusar erro
# - **O que prova:** os testes não são enfeite. Doze erros são postos de propósito, um por vez (só na memória; nenhum arquivo muda), e o teste correspondente tem de acusar.
# - **À mão:** mude a linha no arquivo, rode, veja o `DIFERENTE` e desfaça.
# - **Esperado:** os doze acusados.

# %% [13.19] Erros de propósito
from unittest.mock import patch
import copy
em, op_, ce, te_, ac = envelhecimento, operacao, celula, termico, acoplamento
LQ = np.random.default_rng(2).uniform(300, 1100, 400); dfm = pd.DataFrame({"P_carga_kW": LQ, "P_pv_kW": np.zeros(400)}, index=pd.date_range("2023", periods=400, freq="h")); Q0 = operacao.ParametrosOperacao(E_nom_kWh=1000.0, P_ps_kW=800.0)
perto = lambda a, b, tol=1e-9: abs(float(a) - float(b)) <= tol * max(1.0, abs(float(b)))  # noqa: E731
SG = np.array([.9, .7, .5, .5, .5, .5, .6, .7, .8, .9, .9, .9]); orig_energia, orig_soh, orig_fecha, orig_hora = op_.energia_pico, ac.soh_de_uso, em._fecha, pv.na_hora_local
ver_dis = lambda: perto(op_.descarga(900.0, 0.9, 1000.0, Q0)[0], 100.0) and perto(op_.simular_operacao(dfm.iloc[:1] * 0 + [900.0, 0.0], Q0).SOC_pu.iloc[0], 0.9 - 100 / (0.97 * float(ce.PchipInterpolator(ce.C_DESCARGA, ce.ETA_DESCARGA)(100 / 0.97 / 1000))) / 1000)  # noqa: E731
ver_lim = lambda: op_.simular_operacao(dfm, replace(op_.ParametrosOperacao(E_nom_kWh=1000.0, P_ps_kW=800.0))).SOC_pu.max() <= 0.9 + 1e-8  # noqa: E731
ver_pico = lambda: perto(op_.energia_pico(np.array([0., 900., 900., 0.]), 800.0, 0.95, 72)[0], 200.0)  # noqa: E731
ver_kt = lambda: perto(em.k_temp(40), 0.0012571 * math.exp(-17126 / 8.314 * (1 / 313.15 - 1 / 298.15)))  # noqa: E731
ver_ks = lambda: perto(em.k_soc(0.9), 2.8575 * 0.4 ** 3 + 0.60225)  # noqa: E731
ver_T = lambda: perto(te_.temperatura_no_fim_da_hora(308.15, 0.0, 0.05), 298.15 + 10 * math.exp(-3600 / (78.6692 * 10.4638)), 1e-9)  # noqa: E731
ver_cal = lambda: perto(em.perda_calendario(np.full(100, .5), np.full(100, 25.))[-1], 0.0012571 * 0.60225 * math.sqrt(100 * 3600))  # noqa: E731
ver_cic = lambda: perto(em.perda_ciclagem(mm2(2000, 1.0, 0.5))[-1], (0.0630 * 0.5 + 0.0971) * (4.0253 * 0.4 ** 3 + 1.0923) * math.sqrt(1000))  # noqa: E731
mm2 = lambda n, d, c_: pd.DataFrame({"DOC": np.full(n, float(d)), "C_medio": np.full(n, float(c_))})  # noqa: E731
ver_mei = lambda: np.allclose(em.detectar_meios_ciclos(SG).C_medio, [0.2, -0.1])  # noqa: E731
ver_soh = lambda: list(ac.soh_de_uso(pd.DataFrame({"SOH_pct": [99.0, 98.0, 97.0]}))) == [1.0, 0.99, 0.98]  # noqa: E731
ver_hora = lambda: pv.na_hora_local(pd.DataFrame({"G": [1., 2., 3., 4., 5., 6.], "T": [0.] * 6}, index=pd.date_range("2023-01-01 10:00", periods=6, freq="h")), pd.DatetimeIndex(["2023-01-01 10:00"])).G.iloc[0] == 5.0  # noqa: E731
ver_pcs = lambda: perto(op_.recarga(2000.0, np.inf, 0.1, 1e9, replace(Q0, E_nom_kWh=1e9))[0], 550 / 0.97)  # noqa: E731
sem_virtual = lambda s_, T_, dt_s=3600.0: np.cumsum(em.k_temp(T_) * em.k_soc(s_) * math.sqrt(dt_s))  # noqa: E731
ERROS = [("eficiência da descarga multiplicando o SOC em vez de dividir", patch.object(ce, "eta_descarga", lambda c_: 1 / ce._avaliar(ce._PCHIP_DESCARGA, c_)), ver_dis),
         ("saldo da regra 4 com o sinal trocado", patch.object(op_, "energia_pico", lambda l_, P_, e_, H_, m_=np.inf: orig_energia(2 * P_ - np.asarray(l_), P_, e_, H_, m_)), ver_pico),
         ("energia de ativação com sinal trocado", patch.object(par, "E_A_J_MOL", -17126.0), ver_kt), ("temperatura de referência 20 °C em vez de 25 °C", patch.object(par, "T_REF_K", 293.15), ver_kt),
         ("coeficiente c do SOC com um algarismo trocado", patch.object(par, "C_CAL", 2.8757), ver_ks), ("resistência térmica em dobro", patch.object(par, "R_TH_KW", 20.9276), ver_T),
         ("calendário sem tempo virtual", patch.object(em, "perda_calendario", sem_virtual), ver_cal), ("ciclagem com expoente 0,6", patch.object(par, "Z_CIC", 0.6), ver_cic),
         ("detector sem o critério de parada", patch.object(em, "_fecha", lambda a_, b_, s_, r_: orig_fecha(a_, b_, s_, r_) and abs(a_) <= s_), ver_mei),
         ("SOH da própria hora em vez da anterior", patch.object(ac, "soh_de_uso", lambda p_: p_["SOH_pct"].to_numpy() / 100), ver_soh),
         ("PV uma hora adiantado", patch.object(par, "FUSO_HORAS", 2), ver_hora), ("PCS sem dividir pela eficiência na recarga", patch.object(op_, "eta_pcs", lambda P_: 1.0), lambda: perto(op_.recarga(100.0, np.inf, 0.1, 1000.0, Q0)[1], 0.97))]
for nome, v in (("descarga", ver_dis), ("limites", ver_lim), ("regra 4", ver_pico), ("k_T", ver_kt), ("k_SOC", ver_ks), ("térmico", ver_T), ("calendário", ver_cal), ("ciclagem", ver_cic), ("meios ciclos", ver_mei), ("SOH", ver_soh), ("hora do PV", ver_hora), ("PCS", ver_pcs)):
    confere(f"sem erro de propósito, o teste de {nome} passa", bool(v()), True)
for nome, erro_, v in ERROS:
    with erro_: pegou = not v()
    print(("OK o teste acusou: " if pegou else "DIFERENTE o erro passou sem ser visto: ") + nome)

# %% [markdown]
# ## Teste 13.20 - Rodar duas vezes dá exatamente o mesmo
# - **O que prova:** não há sorteio escondido no modelo.
# - **À mão:** rode o mesmo caso duas vezes.
# - **Esperado:** igual bit a bit, inclusive ao arquivo gravado do caso.

# %% [13.20] Repetição
c = linha_caso("previsao"); p = regras.parametros_regra(1000.0, c.linha_kW, "previsao", True, regras.eta_ch_medida(traj("rapida"), envelhecimento.perdas(traj("rapida")), 1000.0)); df = entrada(0.25)
a, b = acoplamento.operar_envelhecendo(df, p)[0], acoplamento.operar_envelhecendo(df, p)[0]
confere("duas rodadas iguais bit a bit", bool(a.equals(b)), True); confere_max("rodada x arquivo gravado do caso: SOC", a.SOC_pu - traj("previsao").SOC_pu, 1e-12)

# %% [markdown]
# ## Teste 13.21 - De que lado da tabela de eficiência está a carga?
# - **O que prova:** a leitura da tabela medida da célula ([22]). O SimSES diz que potência positiva é carga e comenta a tabela como "powerRatio (discharge, charge)"; o pacote lê taxa C negativa como **descarga** (corrigido em 25/11/2026; antes lia ao contrário).
# - **À mão:** abra `@storage/storage.m`, l. 37; `03_TechParameters/createBatteryData.m`, l. 96; `@storage/setupEtaBatt.m`, l. 23-31.
# - **Esperado:** `OK`: o lado negativo da tabela é o da descarga; a tabela abaixo mostra o tamanho da diferença.

# %% [13.21] Lado da carga e da descarga na tabela de eficiência
x = np.array([0.1, 0.2, 0.25, 0.3, 0.5, 0.7, 0.95])
tabela(pd.DataFrame({"taxa C": x, "lado negativo (descarga)": celula.eta_descarga(x), "lado positivo (carga)": celula.eta_carga(x), "diferença (p.p.)": 100 * (celula.eta_descarga(x) - celula.eta_carga(x))}), casas=4, titulo="O pacote usa o lado negativo na descarga e o positivo na carga", indice=False)
sm = RAIZ.parent / "MeuTCC/Datasets/DATASET_SimSES/OpenSimSES"
for arq, n_ in (("@storage/storage.m", (37,)), ("03_TechParameters/createBatteryData.m", (95, 96)), ("@storage/setupEtaBatt.m", (23, 27, 31))):
    if (sm / arq).exists():
        L_ = (sm / arq).read_text(encoding="latin-1").splitlines()
        for k in n_: print(f"{arq}, l. {k}: {' '.join(L_[k - 1].split())}")
T_ = celula.EFICIENCIA_SIMSES
confere_max("descarga = lado negativo, como no SimSES", celula.eta_descarga(-T_[T_[:, 0] < 0, 0]) - T_[T_[:, 0] < 0, 1], 1e-12); confere_max("carga = lado positivo, como no SimSES", celula.eta_carga(T_[T_[:, 0] > 0, 0]) - T_[T_[:, 0] > 0, 1], 1e-12)
