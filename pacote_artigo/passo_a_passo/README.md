# Passo a passo do modelo

Um arquivo só, `passo_a_passo.py`, com todas as etapas do modelo em células. Nada aqui copia o modelo: as células chamam as funções de `modelo/` e mostram o código, os valores linha por linha, as figuras e a conferência.

**Três jeitos de rodar**

1. **Célula por célula, no VSCode:** abra `passo_a_passo.py`, clique em *Run Cell* na `[0.0]` e depois em qualquer outra. Linhas com `# <- troque` podem ser mudadas.
2. **Um arquivo do modelo:** abra, por exemplo, `modelo/operacao.py` e clique no botão Run (triângulo). Roda a seção dele e abre o resultado no navegador.
3. **Tudo:** botão Run em `RODAR_TUDO.py`. Refaz os 72 casos e abre um relatório único.

| Arquivo | Seção | Assunto |
|---|---|---|
| `modelo/parametros.py` | 0 | parâmetros, com a origem |
| `modelo/caminhos.py` | 1 | dados brutos: ANEEL, EPE e INMET |
| `modelo/carga.py` | 2 | carga |
| `modelo/pv.py` | 3 | geração fotovoltaica |
| `modelo/serie.py` | 4 | série de entrada |
| `modelo/celula.py` | 5 | eqs. (4) e (5): eficiência e resistência da célula |
| `modelo/operacao.py` | 6 | eqs. (2), (3) e (6) a (9) |
| `modelo/termico.py` | 7 | eq. (10) |
| `modelo/envelhecimento.py` | 8 | eqs. (11) a (15) |
| `modelo/acoplamento.py` | 9 | eq. (16) |
| `modelo/regras.py` | 10 | eq. (1) e as quatro regras |
| `modelo/indicadores.py` | 11 | 72 casos, figuras e tabelas |
| `tests/` | 12 | testes automáticos |
| tudo | 13 | testes de validade, com a conta à mão de cada um (cerca de 3 min) |

**Testes de validade (Seção 13):** `python -m passo_a_passo.relatorio 13` roda os 21 e abre o relatório; ou Run Cell em cada um. O 13.19 põe doze erros de propósito e mostra que os testes acusam.

**O que aparece:** `OK` (código igual à conta feita à parte), `DIFERENTE` (não bate) e `ACHADO` (decisão em aberto).

**Os recortes das fontes** aparecem quando os PDFs das referências estão no computador do autor (eles não acompanham o pacote); sem eles, sai só a referência com a página.

As Seções 1 a 3 precisam dos dados brutos (ver o README do pacote). As Seções 6 a 11 precisam dos 72 casos em `saida/`: se não existirem, rode a célula `[11.1]`. Para usar o modo célula por célula é preciso o `ipykernel` (`python -m pip install ipykernel`).
