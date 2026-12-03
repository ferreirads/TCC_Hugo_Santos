"""Validação 6 - perda de energia da célula contra a medição na mesma célula.

Schimpe et al. (2018) mediram, na mesma célula Sony 26650 LFP, a perda de energia de um ciclo
completo (carga e descarga a corrente constante, depois tensão constante até C/50; DOD de 100 %;
30 °C), de 0,1 C a 2 C: Fig. 6, p. 8, série "Losses Experiment Electrical", em
dados/ida_e_volta_schimpe.csv. O texto (p. 6) dá 2,4 % a 0,1 C e 14,5 % a 2 C.

O modelo (Seção III-B, eqs. (4) e (5); modelo/celula.py) não tem circuito: a eficiência da
célula é lida, na taxa C da hora, nas curvas medidas de carga e de descarga distribuídas com o
SimSES [22]. Num ciclo completo à mesma taxa C, a energia devolvida sobre a energia recebida é
o produto das duas eficiências, como no SOC da eq. (3):
    perda = 1 - eta_carga(C) eta_descarga(C).

Uso (na pasta do pacote):  python -m validacao.v6_celula_schimpe
"""
from __future__ import annotations

if __package__ in (None, ""):               # botão Run do VSCode: põe a raiz do pacote no caminho
    import sys
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))

from pathlib import Path

import pandas as pd

from modelo import caminhos, celula

DADOS = Path(__file__).resolve().parent / "dados"
SAIDA = caminhos.SAIDA / "validacao"


def perda_ida_e_volta(C: float) -> float:
    """Perda [%] de um ciclo completo à taxa C, pelas curvas de eficiência do modelo."""
    return 100 * (1 - float(celula.eta_carga(C)) * float(celula.eta_descarga(C)))


def main() -> pd.DataFrame:
    med = pd.read_csv(DADOS / "ida_e_volta_schimpe.csv")
    d = pd.DataFrame({"C": med.C_nominal, "medido_pct": med.perda_ida_e_volta_pct})
    d["modelo_pct"] = [perda_ida_e_volta(c) for c in d.C]
    d["diferenca_pp"] = d.modelo_pct - d.medido_pct
    d["fracao_explicada_pct"] = 100 * d.modelo_pct / d.medido_pct
    SAIDA.mkdir(parents=True, exist_ok=True)
    d.to_csv(SAIDA / "v6_celula_schimpe.csv", index=False, float_format="%.4f")
    with pd.option_context("display.width", 200):
        print(d.round(2).to_string(index=False))
    return d


if __name__ == "__main__":
    main()
