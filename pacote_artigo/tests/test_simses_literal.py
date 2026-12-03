"""`operacao.energia_pico` (regra 4, eqs. (8)-(9)) contra uma cópia da classe
`PeakEnergyForecaster` do SimSES [29], arquivo
`simses/logic/energy_management/strategy/basic/peak_shaving_perfect_foresight.py`, l. 82-154.

A classe abaixo é código do SimSES, adaptado só na entrada (o perfil virou uma lista em kW, com
passo de 3.600 s). Copyright (c) 2023, Chair of Electrical Energy Storage Technology, Technical
University of Munich; licença BSD 3-Clause, reproduzida em AVISOS_DE_TERCEIROS.md.
Convenção de tempo do SimSES: a primeira chamada de next() é no fim do primeiro passo.
"""
import numpy as np
import pandas as pd
import pytest

from modelo import caminhos, operacao
from modelo import parametros as par


class PeakEnergyForecaster:   # cópia do SimSES [29], l. 82-154
    def __init__(self, prof, forecasting_steps, ps_limit, p_max, efficiency, start, dt):
        self.prof, self.e, self.dt, self.H, self.P, self.L = prof, efficiency, dt, forecasting_steps, p_max, ps_limit
        pv = [self._load(start + i * dt) for i in range(1, forecasting_steps + 1)]
        self.s, self.tend = [0], []
        self.sign = np.sign(ps_limit - pv[0])
        for i in range(len(pv)):
            d = self.limit(ps_limit - pv[i], p_max)
            if d > 0:
                d *= self.e
            if np.sign(d) <= self.sign:
                self.s[-1] += d * dt
            else:
                self.s.append(self.s[-1]); self.tend.append(start + (i + 1) * dt); self.s[-1] += d * dt
            self.sign = np.sign(d)

    def _load(self, t):
        i = int(round(t / self.dt))
        return self.prof[i] if i < len(self.prof) else self.prof[-1]

    @staticmethod
    def limit(d, m):
        return -m if d < -m else (m if d > m else d)

    def next(self, time, current_load):
        if self.tend and self.tend[0] <= time:
            self.tend.pop(0); self.s.pop(0)
        dn = self.limit(self.L - current_load, self.P)
        if dn > 0:
            dn *= self.e
        self.s = [x - dn * self.dt for x in self.s]
        df = self.limit(self.L - self._load(time + self.H * self.dt), self.P)
        if df > 0:
            df *= self.e
        if np.sign(df) <= self.sign:
            self.s[-1] += df * self.dt
        else:
            self.s.append(self.s[-1]); self.tend.append(time + self.H * self.dt); self.s[-1] += df * self.dt
        self.sign = np.sign(df)
        return min(self.s)


def _maior_diferenca(liq, P_ps, eta_ch, P, H=par.HORIZONTE_REGRA4_H, n=None):
    n = n or len(liq)
    f = PeakEnergyForecaster(list(liq), H, P_ps, P, eta_ch, 0.0, 3600.0)
    simses = np.array([-f.next(k * 3600.0, liq[k]) / 3600.0 for k in range(1, n)])   # kWh
    nosso = operacao.energia_pico(liq, P_ps, eta_ch, H, p_max=P)[1:n]
    # Só a parte positiva (energia que falta) decide a recarga; no fim da série o SimSES repete
    # a última hora, enquanto aqui o horizonte termina.
    return np.abs(np.maximum(simses, 0) - np.maximum(nosso, 0)).max()


@pytest.mark.parametrize("P", [np.inf, par.P_PCS_MAX_KW])
def test_energia_pico_igual_ao_simses_em_serie_sintetica(P):
    liq = np.random.default_rng(7).uniform(300, 1400, 600)
    assert _maior_diferenca(liq, 824.0, 0.96, P) < 1e-8


@pytest.mark.skipif(not caminhos.ENTRADA.exists(), reason="série de entrada ausente")
@pytest.mark.parametrize("P", [np.inf, par.P_PCS_MAX_KW])
def test_energia_pico_igual_ao_simses_na_serie_do_artigo(P):
    """Cenário com PV, nível de 824 kW e eta_ch de 0,9602 (banco de 1.000 kWh), dois anos de horas."""
    b = pd.read_parquet(caminhos.ENTRADA)
    liq = (b.P_carga_kW - par.FATOR_PV_ADOTADO * b.P_pv_kW).to_numpy()
    assert _maior_diferenca(liq, 824.0, 0.9602, P, n=17520) < 1e-8
