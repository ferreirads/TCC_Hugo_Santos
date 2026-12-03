"""Validação 4 - as regras de recarga contra a sua definição, em todas as horas dos 72 casos.

Regra 1 (recarga rápida): o pedido de potência de cada hora é comparado com o da classe
`SimplePeakShaving` do SimSES em Python [29] (peak_shaving_simple.py), copiada abaixo. A classe
recebe a carga líquida, o nível de corte e o SOC do início da hora e devolve o que pede ao
sistema: negativo = descarregar o excesso; positivo = recarregar a folga até o nível. Os limites
do PCS, do SOC e da célula vêm depois, no sistema, como nas eqs. (4) e (5).

Regras 2 e 3: não há código publicado pelos autores de [10]. São conferidas pelas condições que
[10] escreve para elas, verificadas sobre a trajetória gravada (e não pelo código do modelo):
  - regra 2: só recarrega dentro da janela de horário;
  - regra 3: só recarrega com a carga líquida abaixo do limiar, e a rede não passa do limiar.
A regra 4 já é comparada com a classe original do SimSES em tests/test_simses_literal.py.

Em todas as regras: a recarga nunca leva a rede acima do nível de corte.

Uso (na pasta do pacote, depois de python -m scripts.rodar_grade):
    python -m validacao.v4_regras
"""
from __future__ import annotations

import pandas as pd

from modelo import caminhos
from modelo import parametros as par

SAIDA = caminhos.SAIDA / "validacao"
TOL_KW = 1e-6


class SimplePeakShaving:
    """Cópia de `next` de simses/logic/energy_management/strategy/basic/peak_shaving_simple.py,
    SimSES 1.3.12 [29]. Copyright (c) 2023, Chair of Electrical Energy Storage Technology,
    Technical University of Munich; licença BSD 3-Clause (AVISOS_DE_TERCEIROS.md). Adaptado só na
    entrada: a carga vem como argumento, e o limite é o anual (max_power_monthly_mode = False)."""

    def __init__(self, max_power: float):
        self.__max_power = max_power
        self.__soc_threshold = 0.9999
        self.__power_threshold = 0.0

    def next(self, load: float, soc: float, power_offset: float = 0) -> float:
        net_power = self.__max_power - (load + power_offset)
        if net_power < 0.0 or soc < self.__soc_threshold and net_power > self.__power_threshold:
            return net_power
        else:
            return 0.0


def conferir(regra: str, tr: pd.DataFrame, P_ps: float, com_pv: bool) -> dict:
    liq = (tr.P_carga_kW - tr.P_pv_kW).to_numpy()
    soc0 = tr.SOC_pu.shift(1, fill_value=par.SOC_INICIAL).to_numpy()   # SOC do início da hora
    carga = tr.P_bess_kW.to_numpy() < -TOL_KW          # P_bess < 0: a bateria recarrega
    desc = tr.P_bess_kW.to_numpy() > TOL_KW
    rede = tr.P_grid_kW.to_numpy()
    r = dict(regra=regra, horas_recarga=int(carga.sum()), horas_descarga=int(desc.sum()))
    # Em todas: a recarga não leva a rede acima do nível de corte.
    r["recarga_acima_do_nivel"] = int((carga & (rede > P_ps + TOL_KW)).sum())
    if regra == "rapida":
        ps = SimplePeakShaving(P_ps)
        pedido = [ps.next(x, s) for x, s in zip(liq, soc0)]
        # o SimSES pede descarga (< 0) exatamente nas horas em que o modelo descarrega ou não tem
        # energia para isso; e pede recarga (> 0) em toda hora em que o modelo recarrega
        r["recarga_sem_pedido_simses"] = int(sum(c and p <= 0 for c, p in zip(carga, pedido)))
        r["descarga_sem_pedido_simses"] = int(sum(d and p >= 0 for d, p in zip(desc, pedido)))
        # quando recarrega, o modelo nunca pede mais que o SimSES (os limites só reduzem)
        r["recarga_maior_que_pedido"] = int(sum(c and (-b > p + TOL_KW) for c, b, p in
                                               zip(carga, tr.P_bess_kW, pedido)))
        # o que o SimSES pede e o modelo não recarrega: só pode ser por SOC no máximo ou limite
        sobra = [(p > TOL_KW) and not c and s < par.SOC_MAX - 1e-9 for c, p, s in zip(carga, pedido, soc0)]
        r["pedido_simses_nao_atendido_com_soc_abaixo_do_max"] = int(sum(sobra))
    if regra == "horario":
        t_on, t_off = par.JANELA_REGRA2_H[com_pv]
        h = tr.timestamp.dt.hour.to_numpy() if "timestamp" in tr else tr.index.hour.to_numpy()
        dentro = (h >= t_on) & (h <= t_off) if t_on < t_off else (h >= t_on) | (h <= t_off)
        r["recarga_fora_da_janela"] = int((carga & ~dentro).sum())
    if regra == "limiar":
        P_low = P_ps - par.DISTANCIA_LIMIAR_KW[com_pv]
        r["recarga_com_carga_acima_do_limiar"] = int((carga & (liq >= P_low + TOL_KW)).sum())
        r["recarga_com_rede_acima_do_limiar"] = int((carga & (rede > P_low + TOL_KW)).sum())
    return r


def main() -> pd.DataFrame:
    ind = pd.read_csv(caminhos.INDICADORES)
    L = []
    for _, c in ind.iterrows():
        arq = caminhos.GRADE / c.regra / f"{c.caso}.parquet"
        tr = pd.read_parquet(arq)
        r = conferir(c.regra, tr, float(c.linha_kW), c.fator_pv > 0)
        r.update(caso=c.caso)
        L.append(r)
    d = pd.DataFrame(L)
    SAIDA.mkdir(parents=True, exist_ok=True)
    d.to_csv(SAIDA / "v4_regras.csv", index=False)
    contagens = [k for k in d.columns if k not in ("regra", "caso", "horas_recarga", "horas_descarga")]
    print(d.groupby("regra")[["horas_recarga"] + contagens].sum().T.to_string())
    print("violações em todos os casos:", int(d[contagens].fillna(0).to_numpy().sum()))
    return d


if __name__ == "__main__":
    main()
