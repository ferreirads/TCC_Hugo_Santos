"""
Roda os 72 casos: 9 bancos x 2 cenários (com e sem PV) x 4 regras de recarga (Tabela I).

Para cada banco e cenário: nível de corte pela regra 1 com o banco envelhecendo (eq. (1)),
eficiência eta_ch medida na regra 1 e as quatro regras nesse nível (`modelo.regras`).

Saída (saida/grade/):
    <regra>/pv<fator>_Y<banco>.parquet   trajetória horária dos dez anos
    resumo_grade.csv                     uma linha por caso e regra (nível, eta_ch, SOH final...)

Uso: python -m scripts.rodar_grade [--processos N]
São 18 tarefas independentes (uma por banco e cenário), repartidas entre N processos. Cada
processo ocupa algumas centenas de MB de memória; com pouca memória livre, reduzir N.
"""
from __future__ import annotations

if __package__ in (None, ""):               # botão Run do VSCode: põe a raiz do pacote no caminho
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import argparse
import hashlib
import os

# Um thread de BLAS por processo: a simulação não usa álgebra linear, e cada thread extra só
# ocupa memória. Precisa vir antes de importar o numpy.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

from multiprocessing import Pool  # noqa: E402

import pandas as pd  # noqa: E402

from modelo import caminhos, regras  # noqa: E402
from modelo import parametros as par  # noqa: E402

PROCESSOS_PADRAO = 4


def rodar_caso(tarefa: tuple[float, float]) -> list[dict]:
    fator_pv, E_nom = tarefa
    base = pd.read_parquet(caminhos.ENTRADA)
    df = base.assign(P_pv_kW=fator_pv * base["P_pv_kW"])
    P_ps, eta_ch, por_regra = regras.operar_regras(df, E_nom, fator_pv > 0)
    linhas = []
    for regra, (tr, pe) in por_regra.items():
        arq = caminhos.GRADE / regra / f"{caminhos.nome_caso(fator_pv, E_nom)}.parquet"
        tr.to_parquet(arq, index=False)
        linhas.append({"regra": regra, "caso": arq.stem, "fator_pv": fator_pv, "Y_kWh": E_nom,
                       "linha_kW": P_ps, "eta_carga_medida": eta_ch,
                       "sha256": hashlib.sha256(arq.read_bytes()).hexdigest(),
                       "n_linhas": len(tr), "C_rate_max": float(tr["C_rate"].max()),
                       "pico_rede_kW": float(tr["P_grid_kW"].max()),
                       "SOH_pct": float(pe.SOH_pct.iloc[-1]), "Q_cal_pct": float(pe.Q_cal_pct.iloc[-1]),
                       "Q_cyc_pct": float(pe.Q_cyc_pct.iloc[-1])})
    print(f"PV {fator_pv} | banco {E_nom:.0f} kWh | nível de corte {P_ps:.0f} kW", flush=True)
    return linhas


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Roda os 72 casos do artigo.")
    ap.add_argument("--processos", type=int, default=PROCESSOS_PADRAO)
    a = ap.parse_args(argv)
    if not caminhos.ENTRADA.exists():
        raise FileNotFoundError(f"{caminhos.ENTRADA} não existe; rode antes: python -m scripts.gerar_serie")
    for regra in par.REGRAS:
        (caminhos.GRADE / regra).mkdir(parents=True, exist_ok=True)
    tarefas = [(f, Y) for f in par.FATORES_PV for Y in par.BANCOS_KWH]
    with Pool(min(a.processos, len(tarefas))) as pool:
        res = pd.DataFrame([x for lista in pool.map(rodar_caso, tarefas) for x in lista])
    res = res.sort_values(["regra", "fator_pv", "Y_kWh"], ascending=[True, False, True])
    res.to_csv(caminhos.RESUMO_GRADE, index=False, float_format="%.6f")
    print(f"OK {len(tarefas)} bancos e cenários x {len(par.REGRAS)} regras -> {caminhos.GRADE}")


if __name__ == "__main__":
    main()
