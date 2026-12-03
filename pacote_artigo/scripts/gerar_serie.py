"""
Gera a série horária de entrada (carga e PV, 2016-2025) a partir dos dados brutos.

Saída: dados/entrada/carga_pv_2016_2025.parquet e dados/entrada/carga_pv_2016_2025.json
(tamanho do PV pelo consumo anual, produtividade, consumo e número de distribuidoras; Tabela I).
A série gerada a partir dos brutos de SHA256SUMS.txt é a que acompanha o pacote.

Uso: python -m scripts.gerar_serie [--ctr ARQ] [--epe ARQ] [--a807 PASTA] [--saida ARQ]
Tempo: cerca de 1 min (a leitura da planilha da EPE leva a maior parte).
"""
from __future__ import annotations

if __package__ in (None, ""):               # botão Run do VSCode: põe a raiz do pacote no caminho
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import argparse
import json
from pathlib import Path

from modelo import caminhos, serie


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Gera a série de carga e PV a partir dos brutos.")
    ap.add_argument("--ctr", type=Path, default=caminhos.CTR, help="parquet das curvas típicas da ANEEL")
    ap.add_argument("--epe", type=Path, default=caminhos.EPE, help="'Dados brutos.xlsx' da EPE")
    ap.add_argument("--a807", type=Path, default=caminhos.A807, help="pasta com os CSV da A807")
    ap.add_argument("--saida", type=Path, default=caminhos.ENTRADA)
    a = ap.parse_args(argv)

    df, resumo = serie.gerar_series(a.ctr, a.epe, a.a807)
    a.saida.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(a.saida)
    a.saida.with_suffix(".json").write_text(json.dumps(resumo, indent=2, ensure_ascii=False) + "\n",
                                            encoding="utf-8")
    print(f"OK {a.saida} ({len(df)} horas); PV pelo consumo anual = "
          f"{resumo['P_FV_consumo_anual_kWp']:.1f} kWp")


if __name__ == "__main__":
    main()
