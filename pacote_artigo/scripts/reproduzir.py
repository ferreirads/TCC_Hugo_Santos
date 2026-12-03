"""
Roda tudo, na ordem: grade de 72 casos -> indicadores -> busca do nível de corte da Fig. 4 -> figuras -> tabelas -> comparação com
o artigo. Com --com-brutos, gera antes a série de entrada a partir dos dados brutos.

Uso: python -m scripts.reproduzir [--com-brutos] [--processos N]
"""
from __future__ import annotations

if __package__ in (None, ""):               # botão Run do VSCode: põe a raiz do pacote no caminho
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import argparse

from scripts import (bissecao, calcular_indicadores, comparar_com_artigo, conferir_brutos, gerar_figuras,
                     gerar_serie, gerar_tabelas, rodar_grade)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Reproduz os resultados do artigo.")
    ap.add_argument("--com-brutos", action="store_true",
                    help="confere os brutos e gera a série de entrada antes da grade")
    ap.add_argument("--processos", type=int, default=rodar_grade.PROCESSOS_PADRAO)
    a = ap.parse_args(argv)
    if a.com_brutos:
        conferir_brutos.main([])
        gerar_serie.main([])
    rodar_grade.main(["--processos", str(a.processos)])
    calcular_indicadores.main()
    bissecao.main()
    gerar_figuras.main()
    gerar_tabelas.main()
    comparar_com_artigo.main([])


if __name__ == "__main__":
    main()
