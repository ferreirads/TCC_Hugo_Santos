"""
Carga industrial horária (Seção II-A).

    pu_d(t)   forma do dia por tipo de dia (dia útil, sábado, domingo ou feriado): grupo de
              dois turnos das curvas típicas do subgrupo A4 da ANEEL [16], achado por k-means,
              método de classificação de curvas de carga de [17];
    indice(m) variação ao longo do ano: consumo mensal da classe industrial A4 do mercado
              livre, da EPE [18], em um ciclo único de 12 meses, com máximo 1;
    S_max     = P_pico / max_t pu_util(t)
    P(t)      = S_max indice(m) pu_d(t)   (perfil típico x índice mensal, como na metodologia
              da EPE para curvas de carga horárias [19]).

DE ONDE VÊM OS DADOS (endereços em caminhos.py):
    ANEEL  caminhos.CTR  dados/brutos/CTR_ANEEL/ctr-curvas-carga-consumidor-tipo.parquet   (perfil_normalizado)
    EPE    caminhos.EPE  dados/brutos/EPE_ANUARIO/Dados brutos.xlsx                        (consumo_mensal_epe)

EM PASSOS:
    1. tipo de dia (útil, sábado, domingo/feriado)        feriados, tipo_dia
    2. curva de 15 min -> 24 médias horárias              _media_horaria
    3. agrupa as curvas A4 e fica com a de dois turnos    curvas_completas, agrupar_kmeans,
                                                          perfil_normalizado
    4. variação ao longo do ano                           consumo_mensal_epe, indice_mensal
    5. junta tudo em 87.672 horas                         serie_carga

COMO RODAR: botão Run neste arquivo, ou a Seção 2 de passo_a_passo/passo_a_passo.py.

Os dados das duas fontes ficam fora do pacote; ver README, seção "Dados de entrada".
"""
from __future__ import annotations

if __name__ == "__main__":                 # botão Run: roda a Seção 2 do passo a passo e abre o resultado
    import sys
    from pathlib import Path as _Path
    sys.path[0] = str(_Path(__file__).resolve().parents[1])
    from passo_a_passo.relatorio import abrir
    abrir("2")
    sys.exit()

import calendar
from datetime import date, datetime
from pathlib import Path

import holidays
import numpy as np
import pandas as pd
from scipy.cluster.vq import kmeans2

from . import parametros as par

DIA_UTIL = "Dia Útil"
SABADO = "Sábado"
DOMINGO_FERIADO = "Domingo/Feriado"


# ---------------------------------------------------------------------------
# Tipo de dia
# ---------------------------------------------------------------------------
def feriados(ano: int) -> set[date]:
    """Feriados para o tipo de dia: feriados nacionais de lei federal, terça-feira de carnaval,
    sexta-feira da Paixão e Corpus Christi, como em [19] (p. 11 do PDF). Datas da biblioteca
    `holidays`: categoria "public" e, de "optional", o carnaval (só a terça) e o Corpus Christi."""
    publicos = holidays.Brazil(years=ano, categories=("public",))
    opcionais = holidays.Brazil(years=ano, categories=("optional",))
    dias = set(publicos.keys())                              # feriados nacionais
    for d, nome in opcionais.items():
        if nome == "Carnaval" and d.weekday() == 1:          # 1 = terça-feira
            dias.add(d)
        if nome == "Corpus Christi":
            dias.add(d)
    return dias


def tipo_dia(d: date, feriados_do_ano: set[date]) -> str:
    """Tipo do dia: útil, sábado ou domingo/feriado (feriado conta como domingo)."""
    if d in feriados_do_ano or d.weekday() == 6:             # weekday: 0 = segunda ... 6 = domingo
        return DOMINGO_FERIADO
    if d.weekday() == 5:
        return SABADO
    return DIA_UTIL


# ---------------------------------------------------------------------------
# Forma do dia: curvas típicas da ANEEL [16]
# ---------------------------------------------------------------------------
def _media_horaria(curva_15min: np.ndarray) -> np.ndarray:
    """96 valores de 15 min -> 24 médias horárias. Escolha deste trabalho, coerente com a
    definição de demanda como potência média do intervalo no PRODIST, Módulo 1 [C1]."""
    if len(curva_15min) != 96:
        raise ValueError(f"esperados 96 valores de 15 min, recebidos {len(curva_15min)}")
    horas = curva_15min.reshape(24, 4)                       # 24 linhas (horas) de 4 valores
    return horas.mean(axis=1)                                # média de cada linha


def _fator_de_carga(curva: np.ndarray) -> float:
    # Média / máximo: perto de 1 = carga plana; baixo = carga com pico agudo. Só ordena os 3 grupos.
    return float(curva.mean() / curva.max())


def _curva_do_dia(g: pd.DataFrame, tipo: str) -> np.ndarray | None:
    """As 24 médias horárias do tipo de dia, ou None se a curva não tem os 96 valores."""
    v = g[g["DscTipoDia"] == tipo].sort_values("HorInicial")["VlrDmd"]
    v = v.astype(float).values                               # demanda de 15 em 15 min
    if len(v) != 96 or not np.isfinite(v).all():
        return None
    return _media_horaria(v)


def curvas_completas(arquivo_ctr: Path) -> list[tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """Curvas (dia útil, sábado, domingo) do subgrupo A4, uma por distribuidora, demandante e ciclo
    tarifário. Só entra a que tem os três tipos de dia completos."""
    df = pd.read_parquet(arquivo_ctr)
    a4 = df[df["NomSubGrupoTarifario"] == par.SUBGRUPO_CTR]
    curvas = []
    for _, g in a4.groupby(["SigCcs", "DscDemandante", "AnoPrcCal"]):
        util = _curva_do_dia(g, "Dia Útil")
        sab = _curva_do_dia(g, "Sábado")
        dom = _curva_do_dia(g, "Domingo")
        if util is None or sab is None or dom is None:       # falta algum tipo de dia
            continue
        if util.mean() <= 0 or util.max() <= 0:              # sem consumo: não dá para normalizar
            continue
        curvas.append((util, sab, dom))
    return curvas


def agrupar_kmeans(X: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """k-means das curvas X (uma por linha): devolve (centro de cada grupo, grupo de cada curva).

    Roda N_INICIALIZACOES_KMEANS vezes, com sorteios diferentes, e fica com a de menor soma dos
    quadrados das distâncias ao centro."""
    melhor_soma, melhor_centros, melhor_rotulos = None, None, None
    for i in range(par.N_INICIALIZACOES_KMEANS):
        centros, rotulos = kmeans2(X, par.K_GRUPOS, minit="++", seed=par.SEMENTE_KMEANS + i)
        if len(np.unique(rotulos)) < par.K_GRUPOS:           # sobrou grupo vazio: descarta
            continue
        soma = float(((X - centros[rotulos]) ** 2).sum())    # distância de cada curva ao seu centro
        if melhor_soma is None or soma < melhor_soma:
            melhor_soma, melhor_centros, melhor_rotulos = soma, centros, rotulos
    if melhor_soma is None:
        raise ValueError("o k-means não achou K_GRUPOS grupos não vazios")
    return melhor_centros, melhor_rotulos


def perfil_normalizado(arquivo_ctr: Path) -> dict[str, np.ndarray]:
    """pu_d(t): forma da carga do grupo de dois turnos, 24 valores por tipo de dia.

    O grupo de dois turnos é o de fator de carga intermediário (o plano tem o maior; o de pico
    agudo, o menor). O perfil é a média das curvas desse grupo."""
    # PASSO 1 - curvas do subgrupo A4 com os três tipos de dia.
    curvas = curvas_completas(arquivo_ctr)
    # PASSO 2 - para AGRUPAR: cada curva de dia útil dividida pela própria média, como em [17]
    #   (compara só a forma da curva).
    X = np.array([util / util.mean() for util, _, _ in curvas])
    # PASSO 3 - k-means: três grupos de curvas parecidas.
    centros, rotulos = agrupar_kmeans(X)
    # PASSO 4 - ordena os grupos pelo fator de carga; o do meio é o de dois turnos.
    fcs = [_fator_de_carga(c) for c in centros]
    grupo_do_meio = int(np.argsort(fcs)[len(fcs) // 2])
    dois_turnos = rotulos == grupo_do_meio                   # quais curvas são desse grupo
    # PASSO 5 - para o PERFIL: as três curvas divididas pelo pico do DIA ÚTIL (mantém sábado e domingo
    #   na proporção certa); depois, a média das curvas do grupo.
    util_pk = np.array([util / util.max() for util, _, _ in curvas])
    sab_pk = np.array([sab / util.max() for util, sab, _ in curvas])
    dom_pk = np.array([dom / util.max() for util, _, dom in curvas])
    return {
        DIA_UTIL: util_pk[dois_turnos].mean(axis=0),
        SABADO: sab_pk[dois_turnos].mean(axis=0),
        DOMINGO_FERIADO: dom_pk[dois_turnos].mean(axis=0),
    }


def numero_de_distribuidoras(arquivo_ctr: Path) -> int:
    """Distribuidoras com curvas do subgrupo A4 no arquivo da ANEEL (Tabela I)."""
    df = pd.read_parquet(arquivo_ctr, columns=["NomSubGrupoTarifario", "SigCcs"])
    return int(df.loc[df["NomSubGrupoTarifario"] == par.SUBGRUPO_CTR, "SigCcs"].nunique())


# ---------------------------------------------------------------------------
# Variação ao longo do ano: consumo mensal da EPE [18]
# ---------------------------------------------------------------------------
def consumo_mensal_epe(arquivo_epe: Path, ano_ini: int, ano_fim: int) -> dict[tuple[int, int], float]:
    """Consumo [MWh] de cada mês de ano_ini a ano_fim, classe industrial A4 do mercado livre."""
    # PASSO 1 - lê a planilha e fica só com tensão A4, setor industrial e mercado livre (Brasil inteiro).
    df = pd.read_excel(arquivo_epe)
    df = df[(df["Tipo Tensão - N2"] == par.EPE_TENSAO)
            & (df["Setor Econômico - N1"] == par.EPE_SETOR)
            & (df["TipoConsumidor"] == par.EPE_MERCADO)]
    # PASSO 2 - soma o consumo de cada mês.
    consumo, ausentes = {}, []
    for ano in range(ano_ini, ano_fim + 1):
        for mes in range(1, 13):
            data = ano * 10000 + mes * 100 + 1               # a planilha escreve AAAAMMDD, com dia 01
            linhas = df[df["Data"] == data]
            if linhas.empty:
                ausentes.append((ano, mes))
            consumo[(ano, mes)] = float(linhas["Consumo"].sum())
    if ausentes:
        raise ValueError(f"meses ausentes no arquivo da EPE: {ausentes}")
    return consumo


def indice_mensal(consumo: dict[tuple[int, int], float]) -> dict[int, float]:
    """indice(m): média, entre os anos, da forma de cada ano (consumo do mês / maior mês do
    ano), dividida pelo maior valor. Normalizar cada ano antes da média evita que os anos com
    mais consumidores livres pesem mais só pelo total. Ciclo único de 12 meses, máximo 1."""
    meses = range(1, 13)
    anos = sorted({ano for ano, _ in consumo})
    # PASSO 1 - em cada ano, divide os 12 meses pelo maior mês daquele ano (fica só a forma).
    forma = {}
    for ano in anos:
        maior = max(consumo[(ano, mes)] for mes in meses)
        if maior <= 0:
            raise ValueError(f"maior consumo mensal de {ano} não é positivo")
        for mes in meses:
            forma[(ano, mes)] = consumo[(ano, mes)] / maior
    # PASSO 2 - média, entre os anos, de cada mês.
    media = {}
    for mes in meses:
        media[mes] = sum(forma[(ano, mes)] for ano in anos) / len(anos)
    # PASSO 3 - divide pelo maior, para o máximo ser 1.
    maximo = max(media.values())
    return {mes: v / maximo for mes, v in media.items()}


# ---------------------------------------------------------------------------
# Série horária
# ---------------------------------------------------------------------------
def serie_carga(pu_d: dict[str, np.ndarray], indice: dict[int, float],
                ano_ini: int = par.ANO_INI, ano_fim: int = par.ANO_FIM) -> pd.Series:
    """P_carga_kW horário de ano_ini a ano_fim: S_max indice(m) pu_d(t), em kW."""
    pico_pu = pu_d[DIA_UTIL].max()
    if pico_pu <= 0:
        raise ValueError("o pico do perfil de dia útil não é positivo")
    instantes, valores = [], []
    for ano in range(ano_ini, ano_fim + 1):
        feriados_do_ano = feriados(ano)
        for mes in range(1, 13):
            # S_max x índice do mês [MW]: o pico vale P_pico no mês de índice 1.
            s_mw = par.P_PICO_MW / pico_pu * indice[mes]
            dias_no_mes = calendar.monthrange(ano, mes)[1]
            for dia in range(1, dias_no_mes + 1):
                d = date(ano, mes, dia)
                perfil = pu_d[tipo_dia(d, feriados_do_ano)]  # 24 valores do tipo deste dia
                # P(t) = S_max índice(m) pu_d(t); x 1000 passa de MW para kW.
                valores.extend((s_mw * perfil * 1000.0).tolist())
                instantes.extend(datetime(ano, mes, dia, h) for h in range(24))
    serie = pd.Series(valores, index=pd.DatetimeIndex(instantes, name="timestamp"), name="P_carga_kW")
    if serie.isna().any():
        raise ValueError("NaN na série de carga")
    return serie
