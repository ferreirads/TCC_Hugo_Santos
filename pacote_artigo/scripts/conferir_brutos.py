"""
Confere o sha256 dos dados brutos contra dados/brutos/SHA256SUMS.txt (os arquivos usados no
artigo). Um arquivo diferente (por exemplo, uma versão mais nova publicada pela fonte) muda a
série de entrada e, com ela, todos os resultados.

Uso: python -m scripts.conferir_brutos [--brutos PASTA]
"""
from __future__ import annotations

if __package__ in (None, ""):               # botão Run do VSCode: põe a raiz do pacote no caminho
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import argparse
import hashlib
import sys
from pathlib import Path

from modelo import caminhos


def sha256(arquivo: Path) -> str:
    h = hashlib.sha256()
    with open(arquivo, "rb") as f:
        while bloco := f.read(1 << 20):
            h.update(bloco)
    return h.hexdigest()


def conferir(pasta: Path) -> bool:
    tudo_igual = True
    for linha in caminhos.SHA256_BRUTOS.read_text(encoding="utf-8").splitlines():
        esperado, nome = linha.split(maxsplit=1)
        arquivo = pasta / nome
        if not arquivo.exists():
            print(f"FALTA      {nome}")
            tudo_igual = False
            continue
        igual = sha256(arquivo) == esperado
        tudo_igual &= igual
        print(f"{'OK' if igual else 'DIFERENTE':<10} {nome}")
    return tudo_igual


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Confere o sha256 dos dados brutos.")
    ap.add_argument("--brutos", type=Path, default=caminhos.BRUTOS)
    a = ap.parse_args(argv)
    if conferir(a.brutos):
        print("Todos os brutos são os usados no artigo.")
    else:
        print("Há brutos ausentes ou diferentes dos usados no artigo.")
        sys.exit(1)


if __name__ == "__main__":
    main()
