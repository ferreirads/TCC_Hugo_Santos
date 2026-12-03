"""
Fig. 4 do artigo: cada nível testado na busca do nível de corte do BESS de 1.000 kWh com PV.

Roda a mesma busca de `modelo.regras.nivel_de_corte` (Seção III-A) e só ANOTA cada teste, na
ordem: primeiro a bisseção com o BESS novo (aproximação), depois a descida de 40 em 40 kW com o
BESS envelhecendo até um nível que falha e, por fim, a bisseção com o BESS envelhecendo.
Nenhuma conta nova: a função de teste é a do modelo, embrulhada para registrar o resultado.

Uso: python -m scripts.bissecao        (cerca de 1 min)
Saída: saida/bissecao_pv0.25_Y1000.csv
"""
from __future__ import annotations

if __package__ in (None, ""):               # botão Run do VSCode: põe a raiz do pacote no caminho
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd

from modelo import caminhos, regras
from modelo import parametros as par

FATOR_PV, BANCO = par.FATOR_PV_ADOTADO, par.BANCO_EXEMPLO_KWH
SAIDA = caminhos.SAIDA / f"bissecao_{caminhos.nome_caso(FATOR_PV, BANCO)}.csv"


def main() -> None:
    base = pd.read_parquet(caminhos.ENTRADA)
    df = base.assign(P_pv_kW=FATOR_PV * base["P_pv_kW"])
    testes, original = [], regras.regra1_mantem

    def anota(df_, E, L, envelhecendo=True):            # guarda cada teste, sem mudar a conta
        r = original(df_, E, L, envelhecendo)
        testes.append(dict(teste=len(testes) + 1, banco="envelhecendo" if envelhecendo else "novo",
                           nivel_kW=L, maior_rede_kW=float(r[1].P_grid_kW.max()), mantem=r[0]))
        return r

    regras.regra1_mantem = anota
    try:
        P_ps, _, _ = regras.nivel_de_corte(df, BANCO)
    finally:
        regras.regra1_mantem = original
    d = pd.DataFrame(testes)
    d["nivel_final_kW"] = P_ps
    caminhos.SAIDA.mkdir(exist_ok=True)
    d.to_csv(SAIDA, index=False)
    print(d.to_string(index=False))
    print("nível de corte:", P_ps, "kW ->", SAIDA)


if __name__ == "__main__":
    main()
