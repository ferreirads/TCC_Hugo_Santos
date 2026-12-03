"""
Compara o indicadores.csv regerado com o que deu os números do artigo
(referencia/indicadores_artigo.csv), caso a caso e coluna a coluna.

Os casos são casados por (regra, fator_pv, Y_kWh). A coluna `caso` não entra: no arquivo de
referência o cenário com PV se chama "pv0.2" (fator 0,25 escrito com uma casa) e aqui, "pv0.25".

Uso: python -m scripts.comparar_com_artigo [--tol T]
Sai com código 1 se alguma diferença passar de T (padrão 0: valores idênticos no CSV).
"""
from __future__ import annotations

if __package__ in (None, ""):               # botão Run do VSCode: põe a raiz do pacote no caminho
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import argparse
import sys

import pandas as pd

from modelo import caminhos

CHAVE = ["regra", "fator_pv", "Y_kWh"]


def comparar(novo: pd.DataFrame, ref: pd.DataFrame) -> pd.DataFrame:
    """Máxima diferença absoluta e número de casos diferentes, por coluna."""
    if set(novo.columns) != set(ref.columns):
        raise ValueError(f"colunas diferentes: {set(novo.columns) ^ set(ref.columns)}")
    m = novo.merge(ref, on=CHAVE, how="outer", suffixes=("", "_ref"), indicator=True)
    sem_par = m[m["_merge"] != "both"]
    if len(sem_par):
        raise ValueError(f"casos sem par:\n{sem_par[CHAVE + ['_merge']]}")
    linhas = []
    for col in novo.columns:
        if col in CHAVE or col == "caso":
            continue
        dif = (m[col] - m[f"{col}_ref"]).abs()
        linhas.append({"coluna": col, "max_dif_abs": float(dif.max()), "casos_diferentes": int((dif > 0).sum())})
    return pd.DataFrame(linhas)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Compara indicadores.csv com o do artigo.")
    ap.add_argument("--tol", type=float, default=0.0)
    a = ap.parse_args(argv)
    novo = pd.read_csv(caminhos.INDICADORES)
    ref = pd.read_csv(caminhos.REFERENCIA_ARTIGO)
    res = comparar(novo, ref)
    print(f"{len(novo)} casos regerados x {len(ref)} casos do artigo")
    print(res.to_string(index=False))
    if (res.max_dif_abs > a.tol).any():
        print(f"DIFERENTE: há colunas com diferença acima de {a.tol}")
        sys.exit(1)
    print("IGUAL: todas as colunas numéricas batem" + (" (diferença zero)" if a.tol == 0 else f" (tol {a.tol})"))


if __name__ == "__main__":
    main()
