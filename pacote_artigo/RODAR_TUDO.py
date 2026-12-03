"""RODAR_TUDO.py - clique no botão Run (triângulo) deste arquivo no VSCode.

Roda o passo a passo inteiro: dados, carga, PV, célula, operação, temperatura, envelhecimento, nível de
corte, os 72 casos de dez anos, figuras, tabelas, comparação com o artigo e testes. No fim abre no
navegador um relatório só, com os números e as imagens de cada etapa (saida/passo_a_passo/tudo.html).

Refaz os 72 casos, então demora alguns minutos. Para rodar etapa por etapa, abra
passo_a_passo/passo_a_passo.py e use Run Cell.
"""
from passo_a_passo.relatorio import abrir

if __name__ == "__main__":
    abrir(tudo=True)
