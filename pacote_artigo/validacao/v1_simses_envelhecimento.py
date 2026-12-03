"""Validação 1 - envelhecimento do modelo contra as classes originais do SimSES em Python [29].

Roda, sobre as 72 trajetórias de saida/grade/, as classes do SimSES 1.3.12 que implementam o
mesmo modelo de Naumann (calendário e ciclagem da célula Sony LFP, linha "Naumann",
degradation_model_number = 1) e o detector de meios ciclos do SimSES em Python. Compara a perda
por calendário, a perda por ciclagem e o SOH final com as do modelo (modelo/envelhecimento.py).

O código do SimSES não acompanha o pacote. Baixar a versão 1.3.12 de
https://gitlab.lrz.de/open-ees-ses/simses (licença BSD 3-Clause), descompactar e indicar a pasta
que contém a subpasta "simses" pela variável de ambiente SIMSES_PY_DIR ou por --simses.

Diferença esperada: o detector de meios ciclos do modelo é o do SimSES em MATLAB [22]; o do SimSES
em Python é outro, e a ciclagem difere um pouco por isso.

Uso (na pasta do pacote, depois de python -m scripts.rodar_grade):
    python -m validacao.v1_simses_envelhecimento --simses CAMINHO
"""
from __future__ import annotations

import argparse
import os
import sys
import types
from multiprocessing import Pool
from pathlib import Path

import pandas as pd

from modelo import caminhos
from modelo import envelhecimento as en

SAIDA = caminhos.SAIDA / "validacao"
_SIMSES = None


class _SemLog:                          # o SimSES pede um logger; aqui ele não escreve nada
    def __init__(self, *a):
        pass

    def __getattr__(self, n):
        return lambda *a: None


def _importar(pasta: str):
    sys.path.insert(0, pasta)
    log = types.ModuleType("simses.commons.log")
    log.Logger = _SemLog
    sys.modules["simses.commons.log"] = log
    from simses.commons.cycle_detection.half_cycle_detector import HalfCycleDetector
    from simses.technology.lithium_ion.degradation.calendar.lfp_sony import (
        SonyLFPCalendarDegradationModel,
    )
    from simses.technology.lithium_ion.degradation.cyclic.lfp_sony import (
        SonyLFPCyclicDegradationModel,
    )
    return pasta, HalfCycleDetector, SonyLFPCalendarDegradationModel, SonyLFPCyclicDegradationModel


def _iniciar(pasta: str) -> None:
    global _SIMSES
    _SIMSES = _importar(pasta)


def um_caso(arq: str) -> dict:
    """Passa a trajetória pelas classes do SimSES, hora a hora, e devolve as perdas finais."""
    pasta, Detector, Calendario, Ciclagem = _SIMSES
    ns = types.SimpleNamespace
    dados = os.path.join(pasta, "simses", "data", "lithium_ion", "cell")
    tr = pd.read_parquet(arq)
    soc, T = tr.SOC_pu.tolist(), (tr.T_cel_C + 273.15).tolist()
    n = len(soc)
    celula = ns(get_nominal_capacity=lambda: 3.0, get_cyclic_capacity_loss_start=lambda: 0.0,
                get_calendar_capacity_loss_start=lambda: 0.0, log=None)          # célula de 3,0 Ah
    cfg_deg = ns(lfp_sony_degradation_capacity_file=os.path.join(dados, "CLFP_Sony_US26650_capacity_decrease_param.csv"),
                 lfp_sony_degradation_resistance_file=os.path.join(dados, "CLFP_Sony_US26650_resistance_increase_param.csv"))
    cfg_bat = ns(degradation_model_number=1)                                      # linha "Naumann"
    det = Detector(0.9, ns(end=n * 3600., duration=n * 3600., loop=1, timestep=3600.))
    cyc, cal = Ciclagem(celula, det, cfg_deg, cfg_bat), Calendario(celula, cfg_deg, cfg_bat)
    q_cyc = q_cal = 0.0
    estado = ns(time=0., soc=0., temperature=0., capacity=3.0 * 3.2, nominal_voltage=3.2)
    for i in range(n):
        estado.time, estado.soc, estado.temperature = i * 3600., soc[i], T[i]
        estado.capacity = (3.0 - q_cyc - q_cal) * 3.2                            # capacidade envelhecida
        t = (i + 1) * 3600.
        cal.calculate_degradation(t, estado)
        if det.cycle_detected(t, estado):
            cyc.calculate_degradation(estado)
        q_cal += cal.get_degradation()
        q_cyc += cyc.get_degradation()
    nosso = en.perdas(tr).iloc[-1]
    return dict(regra=Path(arq).parent.name, caso=Path(arq).stem,
                cal_simses=q_cal / 3 * 100, cyc_simses=q_cyc / 3 * 100, soh_simses=100 - (q_cal + q_cyc) / 3 * 100,
                cal_modelo=nosso.Q_cal_pct, cyc_modelo=nosso.Q_cyc_pct, soh_modelo=nosso.SOH_pct)


def main(argv: list[str] | None = None) -> pd.DataFrame:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--simses", default=os.environ.get("SIMSES_PY_DIR"),
                    help="pasta que contém a subpasta 'simses' (SimSES 1.3.12)")
    ap.add_argument("--processos", type=int, default=4)
    a = ap.parse_args(argv)
    if not a.simses or not Path(a.simses, "simses").is_dir():
        sys.exit("indique a pasta do SimSES 1.3.12 com --simses ou SIMSES_PY_DIR (ver o cabeçalho)")
    try:                                  # falha aqui, e não em cada processo, se faltar dependência
        _importar(a.simses)
    except ImportError as e:
        sys.exit(f"o SimSES não importou ({e}); instale validacao/requirements.txt")
    arqs = sorted(str(p) for p in caminhos.GRADE.glob("*/*.parquet"))
    if len(arqs) != 72:
        sys.exit(f"esperava 72 trajetórias em {caminhos.GRADE}, achei {len(arqs)}: rode scripts.rodar_grade")
    with Pool(a.processos, initializer=_iniciar, initargs=(a.simses,)) as p:
        r = pd.DataFrame(p.map(um_caso, arqs, chunksize=3))
    SAIDA.mkdir(parents=True, exist_ok=True)
    r.to_csv(SAIDA / "v1_simses_envelhecimento.csv", index=False, float_format="%.6f")
    dif = lambda c: (r[f"{c}_simses"] - r[f"{c}_modelo"]).abs().max()
    print(f"72 casos | maior diferença (p.p.): calendário {dif('cal'):.6f}, ciclagem {dif('cyc'):.4f}, "
          f"SOH final {dif('soh'):.4f}")
    r["cenario"] = r.caso
    melhor = lambda c: r.loc[r.groupby("cenario")[c].idxmax(), ["cenario", "regra"]].set_index("cenario").regra
    ordem = lambda c: r.sort_values(c).groupby("cenario").regra.apply(tuple)
    print(f"melhor regra (maior SOH) igual em {(melhor('soh_simses') == melhor('soh_modelo')).sum()} de "
          f"{r.cenario.nunique()} bancos e cenários; ordem das quatro igual em "
          f"{(ordem('soh_simses') == ordem('soh_modelo')).sum()} de {r.cenario.nunique()}")
    return r


if __name__ == "__main__":
    main()
