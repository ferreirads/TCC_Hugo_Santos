"""
Geração fotovoltaica horária (Seção II-B).

Irradiação global horizontal e temperatura do ar medidas na estação A807 do INMET [20] ->
potência CA por kWp, p_pv(t) -> P_PV(t) = P_FV p_pv(t). Modelo de [21], módulos na horizontal.

    1. G = R / 3,6: irradiação acumulada na hora [kJ/m2] -> irradiância média [W/m2].
    2. Lacunas: hora de noite sem leitura -> 0; lacuna de até 3 h -> interpolação linear;
       maior -> média da mesma hora no mesmo mês, 2016-2025 (Tabela I).
    3. A hora local [h, h+1) usa a leitura com rótulo h + 4 UTC: o INMET rotula com o fim do
       intervalo de acumulação, em UTC (hora local = UTC - 3).
    4. Módulo na horizontal: G_p = G ([21] eqs. (7.32) e (7.33), p. 419, com inclinação Sigma = 0;
       dedução no passo 4 de p_pv_por_kwp).
    5. Temperatura da célula pela NOCT: T_c = T_amb + (NOCT - 20)/0,8 G_p/1000 ([21] eq. (8.24),
       p. 476).
    6. p_CC = (G_p / G_STC) [1 - |gama| (T_c - 25)]  [kW/kWp] ([26] eq. (7), p. 5 do PDF; o
       coeficiente entra em módulo, sinal pelo exemplo 8.5 de [21], p. 477).
    7. p_pv = p_CC eta_inv (1 - L_cab)(1 - L_mis)(1 - L_suj)(1 - L_esp)(1 - L_somb)
       ([21] exemplo 9.3, p. 527, e eq. (9.10), p. 525).
    8. P_FV = E_carga,anual / Y_f, o PV que geraria no ano toda a energia consumida pela carga
       ([21] exemplos 9.6 e 9.7, pp. 535-536); adota-se FATOR_PV_ADOTADO desse valor.

DE ONDE VÊM OS DADOS: caminhos.A807 = dados/brutos/INMET_A807/*.csv (20 arquivos, lidos em ler_a807).

DE-PARA (fonte -> código):
    delta  declinacao_solar       E (eq. 7.13)  equacao_do_tempo_min    sin(beta)  seno_altura_solar
    T_c    t_c                    G_p           g_p                     gamma      par.GAMA_PMAX_POR_C
    NOCT   par.NOCT_C             p_CC          potencia_cc_por_kwp     p_pv (CA)  potencia_ca_por_kwp

COMO RODAR: botão Run neste arquivo, ou a Seção 3 de passo_a_passo/passo_a_passo.py.

Páginas de [21] na numeração impressa; no PDF consultado, somar 22.
Ângulos em graus nas equações de [21]; a conversão para radianos fica dentro de sin/cos.
"""
from __future__ import annotations

if __name__ == "__main__":                 # botão Run: roda a Seção 3 do passo a passo e abre o resultado
    import sys
    from pathlib import Path as _Path
    sys.path[0] = str(_Path(__file__).resolve().parents[1])
    from passo_a_passo.relatorio import abrir
    abrir("3")
    sys.exit()

from pathlib import Path

import numpy as np
import pandas as pd

from . import parametros as par


# ---------------------------------------------------------------------------
# 1. Leitura
# ---------------------------------------------------------------------------
def ler_a807(pasta: Path) -> pd.DataFrame:
    """Série horária bruta da A807 em UTC, colunas G [W/m2] e T [C], de todos os CSV da pasta.
    Rótulos repetidos são descartados; hora sem linha vira NaN (tratada no passo 2)."""
    # PASSO 1 - lê todos os CSV da pasta, só as quatro colunas usadas, e empilha.
    arquivos = sorted(Path(pasta).glob("*.csv"))
    if not arquivos:
        raise FileNotFoundError(f"nenhum CSV da A807 em {pasta}; ver README, 'Dados de entrada'")
    partes = []
    for f in arquivos:
        partes.append(pd.read_csv(f, sep=";", decimal=",", encoding="utf-8-sig",
                                  usecols=["Data", "Hora (UTC)", "Radiacao (KJ/m²)", "Temp. Ins. (C)"],
                                  dtype={"Hora (UTC)": str}))
    df = pd.concat(partes)
    # PASSO 2 - junta data e hora (UTC) num só instante; zfill: "100" -> "0100".
    t = pd.to_datetime(df["Data"] + " " + df["Hora (UTC)"].str.zfill(4), format="%d/%m/%Y %H%M")
    # PASSO 3 - irradiação acumulada na hora [kJ/m2] / 3,6 = irradiância média da hora [W/m2].
    radiacao_kJ = pd.to_numeric(df["Radiacao (KJ/m²)"], errors="coerce").to_numpy()
    temperatura = pd.to_numeric(df["Temp. Ins. (C)"], errors="coerce").to_numpy()
    out = pd.DataFrame({"G": radiacao_kJ / par.KJ_POR_WH, "T": temperatura}, index=t)
    # PASSO 4 - tira horas repetidas e deixa a série de hora em hora (hora sem linha vira vazio).
    out = out[~out.index.duplicated()].sort_index()
    todas_as_horas = pd.date_range(out.index[0], out.index[-1], freq="h")
    return out.reindex(todas_as_horas)


# ---------------------------------------------------------------------------
# 2. Lacunas, com a regra da noite
# ---------------------------------------------------------------------------
def declinacao_solar(dia_do_ano):
    """delta(n) [graus] = 23,45 sin[360/365 (n - 81)], [21] eq. (7.6), p. 392."""
    # n = dia do ano (1 a 366). np.radians converte graus em radianos, que é o que np.sin entende.
    return 23.45 * np.sin(np.radians((360 / 365) * (np.asarray(dia_do_ano) - 81)))


def equacao_do_tempo_min(dia_do_ano):
    """E(n) [min] = 9,87 sin 2B - 7,53 cos B - 1,5 sin B, B = 360/364 (n - 81) [graus],
    [21] eqs. (7.12)-(7.13), p. 403."""
    # Diferença, em minutos, entre o relógio e o sol, por a órbita não ser um círculo perfeito.
    b = np.radians(360 * (np.asarray(dia_do_ano) - 81) / 364)
    return 9.87 * np.sin(2 * b) - 7.53 * np.cos(b) - 1.5 * np.sin(b)


def seno_altura_solar(t_local: pd.DatetimeIndex) -> np.ndarray:
    """sin(beta) no instante local: hora solar ([21] eq. (7.14), p. 404), ângulo horário
    H = 15 graus/h (hora solar - 12) ([21] eq. (7.10), p. 396) e
    sin(beta) = cos L cos delta cos H + sin L sin delta ([21] eq. (7.8), p. 396).
    Longitudes em graus leste com sinal; H fica com o sinal oposto ao de [21], sem efeito,
    porque só entra cos H."""
    # PARA QUE SERVE: só para saber se, numa hora sem leitura, era noite (sen <= 0). Não entra na potência.
    d2r = np.pi / 180                                  # graus -> radianos
    n = t_local.dayofyear.to_numpy()                   # dia do ano
    delta = declinacao_solar(n)                        # declinação [graus]
    eot = equacao_do_tempo_min(n)                      # equação do tempo [minutos]
    # hora do relógio em horas decimais: 12 h 30 min = 12,5 h (60 = minutos em uma hora)
    hora_loc = t_local.hour.to_numpy() + t_local.minute.to_numpy() / 60
    # eq. (7.14): 4 min por grau de longitude + equação do tempo, tudo em MINUTOS; / 60 passa para horas.
    # [21] escreve (meridiano - longitude) com oeste positivo; aqui (longitude - meridiano) com oeste
    # negativo: o mesmo número.
    graus = par.LONGITUDE_A807_GRAUS - par.LONGITUDE_MERIDIANO_FUSO_GRAUS
    t_sol = hora_loc + (4 * graus + eot) / 60          # hora solar [h]
    # eq. (7.10): o sol anda 15 graus por hora; ao meio-dia solar o ângulo horário é zero.
    h = 15 * (t_sol - 12)                              # ângulo horário [graus]
    lat = par.LATITUDE_A807_GRAUS
    # eq. (7.8): seno da altura do sol acima do horizonte.
    parte_cos = np.cos(lat * d2r) * np.cos(delta * d2r) * np.cos(h * d2r)
    parte_sen = np.sin(lat * d2r) * np.sin(delta * d2r)
    return parte_cos + parte_sen


def _preencher_lacunas(s: pd.Series, janela: np.ndarray) -> pd.Series:
    """Lacuna de até 3 h: interpolação linear; maior: média da mesma hora no mesmo mês (Tabela I)."""
    # 1. média da mesma hora no mesmo mês, só com os anos da simulação
    media_mensal = s.where(janela).groupby([s.index.month, s.index.hour]).transform("mean")
    # 2. tamanho de cada lacuna, em horas vazias seguidas
    falta = s.isna()
    bloco = (falta != falta.shift()).cumsum()                # numera cada trecho cheio ou vazio
    tamanho = falta.groupby(bloco).transform("sum").where(falta, 0)
    # 3. curta: interpola; longa: média mensal
    curta = falta & (tamanho <= par.LIMITE_INTERPOLACAO_H)
    valor = np.where(curta, s.interpolate(limit_area="inside"), media_mensal)
    return s.where(~falta, valor)                            # troca só onde faltava


def preencher(bruto: pd.DataFrame) -> pd.DataFrame:
    """Preenche as lacunas na série bruta (rótulo UTC), antes do passo 3.

    O rótulo H (UTC) acumula [H-1, H); o meio dessa hora, em hora local, é H - 3 h 30 min. Se
    ali o sol está abaixo do horizonte, a irradiação em branco é noite (G = 0), não falha; sem
    essa regra a noite cairia na média mensal. Temperatura: só a regra das lacunas.
    Irradiação negativa medida -> 0."""
    out = bruto.copy()
    # PASSO 1 - noite: instante do meio da hora, em hora local; se o sol está abaixo, vazio vira 0.
    meio_local = out.index - pd.Timedelta(hours=par.FUSO_HORAS, minutes=30)
    noite = seno_altura_solar(meio_local) <= 0
    out.loc[noite & out["G"].isna(), "G"] = 0.0
    out["G"] = out["G"].clip(lower=0)                        # leitura negativa do sensor -> 0
    # PASSO 2 - anos da simulação, os que entram na média mensal.
    ano_local = (out.index - pd.Timedelta(hours=par.FUSO_HORAS)).year
    janela = (ano_local >= par.ANO_INI) & (ano_local <= par.ANO_FIM)
    # PASSO 3 - preenche a irradiância e a temperatura.
    for col in ("G", "T"):
        out[col] = _preencher_lacunas(out[col], janela)
    return out


# ---------------------------------------------------------------------------
# 3. Grade horária local
# ---------------------------------------------------------------------------
def na_hora_local(preenchida: pd.DataFrame, idx_local: pd.DatetimeIndex) -> pd.DataFrame:
    """G e T na hora local [h, h+1): a leitura com rótulo h + 4 UTC. Sem média de leituras e
    sem correção do relógio; a temperatura é a instantânea da mesma linha."""
    # UTC = local + 3 h; e o rótulo do INMET é o FIM da hora: + 1 h. Por isso h + 4.
    rotulo_utc = idx_local + pd.Timedelta(hours=par.FUSO_HORAS + 1)
    lida = preenchida[["G", "T"]].reindex(rotulo_utc)        # pega a leitura desse rótulo
    return lida.set_axis(idx_local)                          # e a põe na hora local


# ---------------------------------------------------------------------------
# 4 a 7. Potência por kWp
# ---------------------------------------------------------------------------
def temperatura_celula(t_amb: np.ndarray, g_p: np.ndarray) -> np.ndarray:
    """T_c [C], [21] eq. (8.24), p. 476. Sem efeito do vento."""
    # T_c = T_amb + (NOCT - 20)/0,8 x S, com S em kW/m2 (por isso G_p / 1000).
    aquecimento_por_S = (par.NOCT_C - 20) / 0.8              # graus acima do ar por kW/m2
    return np.asarray(t_amb) + aquecimento_por_S * np.asarray(g_p) / par.G_STC_WM2


def potencia_cc_por_kwp(g_p: np.ndarray, t_c: np.ndarray) -> np.ndarray:
    """p_CC [kW/kWp], [26] eq. (7), com o coeficiente de temperatura em módulo."""
    sol = np.asarray(g_p) / par.G_STC_WM2                    # G_p / G_STC: 1 = sol das condições-padrão
    calor = 1 - abs(par.GAMA_PMAX_POR_C) * (np.asarray(t_c) - 25)   # menor quando T_c > 25 C
    return sol * calor


def potencia_ca_por_kwp(p_cc: np.ndarray) -> np.ndarray:
    """p_pv [kW/kWp]: inversor e perdas como fatores multiplicativos ([21] exemplo 9.3)."""
    # Lado CA = lado CC x eficiência do inversor x (1 - perda) de cada perda. Os fatores estão em
    # parametros.py: ETA_INVERSOR_PV [28] e FATOR_PERDAS_PV = produto dos (1 - L) de [26] e [27].
    # [21] não dá uma equação numerada para isto: o exemplo 9.3 (p. 527) mostra que as perdas se MULTIPLICAM.
    depois_do_inversor = np.asarray(p_cc) * par.ETA_INVERSOR_PV
    return depois_do_inversor * par.FATOR_PERDAS_PV


def p_pv_por_kwp(pasta_a807: Path, ano_ini: int = par.ANO_INI, ano_fim: int = par.ANO_FIM) -> pd.Series:
    """p_pv(t) [kW/kWp] na grade horária local de ano_ini a ano_fim (passos 1 a 7).

    [21] e [26] não dão uma equação única para p_pv; é a sequência, hora a hora:
        G_p  = G                                                     (passo 4)
        T_c  = T_amb + (NOCT - 20)/0,8 G_p/1000                      (passo 5, temperatura_celula)
        p_CC = G_p/1000 [1 - |gama| (T_c - 25)]                      (passo 6, potencia_cc_por_kwp)
        p_pv = p_CC eta_inv (1 - L_cab)(1 - L_mis)(1 - L_suj)(1 - L_esp)(1 - L_somb)
                                                                     (passo 7, potencia_ca_por_kwp)"""
    # PASSOS 1 a 3: lê, preenche as lacunas e põe na hora local. (É só a sequência das funções acima.)
    idx = pd.date_range(f"{ano_ini}-01-01", f"{ano_fim}-12-31 23:00", freq="h", name="timestamp")
    g = na_hora_local(preencher(ler_a807(pasta_a807)), idx)
    if g.isna().any().any():
        raise ValueError(f"{int(g.isna().sum().sum())} valores NaN depois do preenchimento: os CSV "
                         "não cobrem o período pedido")
    # PASSO 4: G_p = G. Em [21], a irradiância no módulo é direta + difusa + refletida (eq. 7.32) e a
    # inclinação Sigma aparece na eq. (7.33). Com Sigma = 0: sen(Sigma) = 0 e cos(Sigma) = 1; com I_B = A e^(-km), fica
    #   direta = I_B sen(beta);  difusa = C I_B (1 + 1)/2 = C I_B;  refletida = (...)(1 - 1)/2 = 0.
    # Direta + difusa no plano horizontal é a irradiância global horizontal, que o INMET mede (G).
    # A (7.33) é de céu limpo: dela só se usa a geometria; o valor de G é o medido.
    g_p = g["G"].to_numpy(dtype=float)
    # PASSO 5: temperatura do módulo; confere se está na faixa da folha de dados.
    t_c = temperatura_celula(g["T"].to_numpy(), g_p)
    fora = int(((t_c < par.T_CELULA_PV_MIN_C) | (t_c > par.T_CELULA_PV_MAX_C)).sum())
    if fora:
        raise ValueError(f"{fora} horas com temperatura de célula fora da faixa do módulo [25]")
    # PASSOS 6 e 7: CC e depois CA. p_pv é a potência CA por kWp instalado.
    return pd.Series(potencia_ca_por_kwp(potencia_cc_por_kwp(g_p, t_c)), index=idx,
                     name="p_pv_kW_por_kWp")


# ---------------------------------------------------------------------------
# 8. Tamanho do PV
# ---------------------------------------------------------------------------
def media_anual(serie_horaria: pd.Series) -> float:
    """Soma da série horária (dt = 1 h) dividida pelo número de anos: kWh/ano para uma série em
    kW, kWh/kWp por ano para p_pv."""
    anos = serie_horaria.index.year.nunique()                # quantos anos diferentes há na série
    return float(serie_horaria.sum()) / anos


def tamanho_pv_kwp(e_carga_kwh_ano: float, y_f_kwh_por_kwp_ano: float) -> float:
    """P_FV [kWp] = E_carga,anual / Y_f ([21] exemplos 9.6 e 9.7)."""
    if y_f_kwh_por_kwp_ano <= 0:
        raise ValueError(f"produtividade não positiva: {y_f_kwh_por_kwp_ano}")
    return e_carga_kwh_ano / y_f_kwh_por_kwp_ano
