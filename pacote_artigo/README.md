# Regras de recarga e envelhecimento de um BESS LFP em corte de pico industrial

Código que reproduz todos os números, tabelas e figuras do artigo: a simulação hora a hora,
por dez anos (2016–2025), de um sistema de armazenamento por baterias (BESS) de células de
LiFePO4/grafite fazendo corte de pico numa carga industrial de dois turnos, com e sem
geração fotovoltaica (PV), em nove capacidades de BESS (500 a 4.500 kWh) e quatro regras de recarga.
São 72 casos. O envelhecimento segue o modelo semiempírico de Naumann et al. (calendário [8]
e ciclagem [9]), com a bateria envelhecendo durante a operação.

Os números entre colchetes, como [8], são as referências do artigo; a lista, com DOI, está
em [REFERENCIAS.md](REFERENCIAS.md), junto com as fontes que só o código usa ([C1] a [C4]).

## O que o pacote reproduz

| Do artigo | Gerado por | Arquivo de saída |
|---|---|---|
| Fig. 1 (diagrama unifilar; só desenho) | `scripts/gerar_figuras.py` | `saida/figuras/fig01_sistema.png` |
| Fig. 2 (demanda máxima semanal da rede sem BESS) | `scripts/gerar_figuras.py` | `saida/figuras/fig02_carga.png` |
| Fig. 3 (operação e envelhecimento em cada hora; só desenho) | `scripts/gerar_figuras.py` | `saida/figuras/fig03_algoritmo.png` |
| Fig. 4 (níveis testados na busca do nível de corte, BESS de 1.000 kWh com PV) | `scripts/bissecao.py` e `scripts/gerar_figuras.py` | `saida/figuras/fig04_bissecao.png` |
| Fig. 5 (nível de corte de cada capacidade) | `scripts/gerar_figuras.py` | `saida/figuras/fig05_nivel_corte.png` |
| Fig. 6 (operação das quatro regras em 4/10/2023) | `scripts/gerar_figuras.py` | `saida/figuras/fig06_dia_exemplo.png` |
| Fig. 7 (SOH ao longo dos dez anos, BESS de 1.000 kWh) | `scripts/gerar_figuras.py` | `saida/figuras/fig07_soh_tempo.png` |
| Fig. 8 (SOH após dez anos em cada capacidade) | `scripts/gerar_figuras.py` | `saida/figuras/fig08_soh_capacidade.png` |
| Fig. 9 (calendário, ciclagem, ciclos e SOC médio por capacidade) | `scripts/gerar_figuras.py` | `saida/figuras/fig09_perdas_ciclos_soc.png` |
| Fig. 10 (horas por estado da bateria) | `scripts/gerar_figuras.py` | `saida/figuras/fig10_estados.png` |
| Fig. 11 (taxa C dos meios ciclos e aquecimento da célula) | `scripts/gerar_figuras.py` | `saida/figuras/fig11_taxa_c_temperatura.png` |
| Tabela I (parâmetros do sistema) | `scripts/gerar_tabelas.py` | `saida/tabelas/tabela1.csv` |
| Tabela II (parâmetros do método) | `scripts/gerar_tabelas.py` | `saida/tabelas/tabela2.csv` |
| Tabela III (aquecimento da célula em regime, eq. (10)) | `scripts/gerar_tabelas.py` | `saida/tabelas/tabela3.csv` |
| Tabela IV (horas acima do nível de corte) | `scripts/gerar_tabelas.py` | `saida/tabelas/tabela4.csv` |
| Demais números do texto da Seção IV | `scripts/gerar_tabelas.py` | `saida/tabelas/numeros_secao4.csv` |
| Todas as tabelas, arredondadas como no artigo | `scripts/gerar_tabelas.py` | `saida/tabelas/tabelas.md` |

Todos os números da Seção IV saem de `saida/indicadores.csv` (uma linha por caso e regra) e dos
arquivos auxiliares de `scripts/calcular_indicadores.py`. O arquivo com que o artigo foi escrito
está em `referencia/indicadores_artigo.csv`, e `scripts/comparar_com_artigo.py` compara os dois.

## Estrutura

```
pacote_artigo/
├── README.md                  este arquivo
├── REFERENCIAS.md             referências citadas no código, com DOI
├── LICENSE                    licença MIT do código
├── AVISOS_DE_TERCEIROS.md     licença BSD-3 do SimSES (tabelas da célula)
├── requirements.txt           versões fixadas
├── RODAR_TUDO.py              refaz tudo e abre um relatório único (botão Run do VSCode)
├── modelo/                    o modelo, um módulo por etapa do método
│   ├── parametros.py          Tabelas I e II: cada valor com a sua origem
│   ├── celula.py              eficiência e resistência interna medidas da célula [22], eqs. (4)-(5)
│   ├── carga.py, pv.py,       série horária de entrada (Seção II)
│   │   serie.py
│   ├── operacao.py            balanço, SOC, descarga e regras de recarga, eqs. (2), (3), (6)-(9)
│   ├── termico.py             temperatura da célula, eq. (10)
│   ├── envelhecimento.py      calendário, meios ciclos, ciclagem e SOH, eqs. (11)-(15)
│   ├── acoplamento.py         bateria envelhecendo na operação, eq. (16)
│   ├── regras.py              nível de corte, eq. (1), e as quatro regras em cada capacidade
│   ├── indicadores.py         indicadores da Seção IV
│   └── caminhos.py            pastas do pacote (todas relativas à raiz)
├── scripts/                   etapas executáveis (ver "Como rodar")
├── tests/                     testes (pytest)
├── passo_a_passo/             cada etapa em células, com a conta à mostra (ver o README de lá)
├── validacao/                 provas contra outros programas e contra medições
├── dados/
│   ├── entrada/               série horária de carga e PV, 2016-2025 (acompanha o pacote)
│   ├── brutos/                dados brutos, baixados à parte; SHA256SUMS.txt confere
│   └── simses/                SimSES em MATLAB, opcional (só para os testes da célula)
├── referencia/
│   └── indicadores_artigo.csv indicadores com que o artigo foi escrito
└── saida/                     criada ao rodar (fora do git)
```

## Instalação

Requisito: **Python 3.12 ou mais novo**, em Windows, Linux ou macOS. A versão mínima é a que o
numpy 2.5.1 e o scipy 1.18.0 de `requirements.txt` exigem; o pacote recusa rodar numa versão
anterior. As bibliotecas são todas multiplataforma, os caminhos são relativos à raiz do pacote
(`pathlib`) e nada depende de MATLAB, Office ou de um shell específico. Os resultados acima
foram conferidos com o Python 3.14.6 no Windows 11; Linux e macOS não foram rodados pelo autor.

Todos os comandos deste README são os mesmos nos três sistemas e rodam a partir desta pasta (a
que contém `modelo/`). Onde o comando `python` não existir (em alguns Linux e no macOS), usar
`python3`.

```bash
python -m pip install -r requirements.txt
```

Opcional: instalar num ambiente virtual, criado com `python -m venv .venv` e ativado antes do
`pip` (no Windows, `.venv\Scripts\activate`; no Linux e no macOS, `source .venv/bin/activate`).

## Dados de entrada

### Série de entrada (acompanha o pacote)

`dados/entrada/carga_pv_2016_2025.parquet` tem a carga (`P_carga_kW`) e o PV dimensionado pelo
consumo anual (`P_pv_kW`, 3.634,9 kWp), hora a hora de 1/1/2016 a 31/12/2025 (87.672 horas), em
hora local (UTC-3). O cenário com PV usa um quarto dessa geração, e o cenário sem PV, zero.
`carga_pv_2016_2025.json` traz o tamanho do PV, a produtividade, o consumo anual e o número de
distribuidoras (Tabela I). A série é suficiente para rodar a grade, os indicadores, as figuras e
as tabelas; os dados brutos só são necessários para refazê-la.

### Dados brutos (não acompanham o pacote)

A série é gerada a partir de três bases públicas. Para refazê-la, baixar cada uma, pôr na
pasta indicada e conferir com `python -m scripts.conferir_brutos`, que compara o sha256 de cada
arquivo com os usados no artigo (`dados/brutos/SHA256SUMS.txt`). As três fontes são
atualizadas pelos órgãos que as publicam, e um arquivo mais novo dá outra série.

1. **Curvas de carga típicas da ANEEL [16]** — `dados/brutos/CTR_ANEEL/ctr-curvas-carga-consumidor-tipo.parquet`
   Portal de dados abertos da ANEEL, conjunto "CTR - Curva de Carga",
   https://dadosabertos.aneel.gov.br/dataset/ctr-curva-de-carga, recurso das curvas por consumidor
   tipo, em Parquet. Usada a versão baixada em 16/8/2026, com data de geração do conjunto
   (coluna `DatGeracaoConjuntoDados`) de 2026-08-01. O portal declara atualização mensal.
2. **Consumo mensal da EPE [18]** — `dados/brutos/EPE_ANUARIO/Dados brutos.xlsx`
   Anuário Estatístico de Energia Elétrica da Empresa de Pesquisa Energética, planilha
   "Dados brutos" do plano de dados abertos da EPE (Anuário 2025), com o consumo mensal por
   classe, subgrupo de tensão e tipo de consumidor de 2011 a 2025. Baixada em 1/9/2026. O
   endereço exato da página de download não foi registrado (ver a nota de [18] em REFERENCIAS.md).
3. **Estação automática A807 do INMET (Curitiba) [20]** — `dados/brutos/INMET_A807/*.csv`
   Portal https://tempo.inmet.gov.br, estações automáticas, estação A807, dados horários. Usados
   os 20 arquivos anuais exportados pelo portal, de 15/8/2006 a 15/8/2026, com os nomes
   `2006-2007.csv` a `2025-2026.csv` (lista em `SHA256SUMS.txt`), baixados em 16/8/2026 e
   19/8/2026. Colunas usadas: `Data`, `Hora (UTC)`, `Radiacao (KJ/m²)` e `Temp. Ins. (C)`;
   separador `;` e vírgula decimal.

Os brutos podem ficar em outra pasta: `scripts/gerar_serie.py` aceita `--ctr`, `--epe` e `--a807`.

### Dados do SimSES (opcional)

As tabelas da célula estão copiadas em `modelo/celula.py`. Para conferi-las contra os arquivos
originais, baixar o SimSES em MATLAB [22] (https://mediatum.ub.tum.de/1401541), pôr a pasta
`OpenSimSES` em `dados/simses/` e rodar os testes. Os arquivos são lidos em Python
(`scipy.io.loadmat`); o MATLAB não é necessário. A pasta também pode ficar em outro lugar,
indicada pela variável de ambiente `SIMSES_DIR`.

## Validação

A pasta [validacao/](validacao/README.md) reúne, etapa por etapa, as provas de que o código faz o
que o artigo descreve e de que o modelo da bateria concorda com medições da própria célula:
envelhecimento contra as classes originais do SimSES e contra os ensaios medidos de [8] e [9];
calendário e temperatura contra o PyBaMM; regras de recarga hora a hora; geração fotovoltaica
contra o pvlib; perda de energia da célula contra a medição de Schimpe et al. (2018). Os limites
de cada prova estão escritos lá.

## Passo a passo interativo

`passo_a_passo/passo_a_passo.py` roda cada etapa do modelo em células (*Run Cell* no VSCode), com o código, os
valores linha por linha, as figuras e a conferência. O botão Run de cada arquivo de `modelo/` roda a sua seção, e o
de `RODAR_TUDO.py` roda tudo e abre um relatório único. Ver [passo_a_passo/README.md](passo_a_passo/README.md).

## Como rodar

Tudo de uma vez, a partir da série que acompanha o pacote:

```bash
python -m scripts.reproduzir
```

O mesmo, passo a passo, com o tempo medido num computador com 18 núcleos lógicos e 7,4 GB de
memória (Windows 11):

| Ordem | Comando | O que faz | Tempo |
|---|---|---|---|
| 0 | `python -m scripts.conferir_brutos` | confere o sha256 dos brutos (só para refazer a série) | segundos |
| 0 | `python -m scripts.gerar_serie` | brutos -> série de entrada (só para refazê-la) | ≈ 1 min |
| 1 | `python -m scripts.rodar_grade` | 72 casos -> `saida/grade/` | ≈ 7 min com 4 processos |
| 2 | `python -m scripts.calcular_indicadores` | grade -> `saida/indicadores.csv` e os dados das Figs. 7, 10 e 11 e da Tabela III | ≈ 15 s |
| 3 | `python -m scripts.bissecao` | cada nível testado na busca da Fig. 4 | ≈ 1 min |
| 4 | `python -m scripts.gerar_figuras` | Figs. 1 a 11 -> `saida/figuras/` | ≈ 20 s |
| 5 | `python -m scripts.gerar_tabelas` | Tabelas I a IV e números da Seção IV -> `saida/tabelas/` | segundos |
| 6 | `python -m scripts.comparar_com_artigo` | compara com `referencia/indicadores_artigo.csv` | segundos |

`python -m scripts.reproduzir --com-brutos` inclui o passo 0.

Conferência feita em 3/12/2026, neste computador, com as versões de `requirements.txt`:
`comparar_com_artigo` deu diferença zero em todas as colunas numéricas dos 72 casos, as Tabelas I
a IV saíram iguais às do artigo e as onze figuras, idênticas pixel a pixel às do artigo. A série
refeita dos brutos já tinha saído idêntica à que acompanha o pacote em 18/11/2026. As figuras
usam a fonte Times New Roman; sem ela, o matplotlib usa a DejaVu Serif e os PNG mudam só na fonte.

A grade reparte 18 tarefas (uma por capacidade e cenário) entre processos; o padrão é 4
(`--processos N`). Cada processo ocupa algumas centenas de MB de memória; com pouca memória
livre, reduzir N. O resultado não depende de N.

Testes:

```bash
python -m pytest tests -q
```

`tests/test_resultados.py` só roda depois do passo 6 e falha se algum valor de
`indicadores.csv` diferir do arquivo do artigo.

## Mapa das equações

| Eq. do artigo | O que é | Onde está |
|---|---|---|
| (1) | nível de corte P_ps: menor nível que a regra 1 mantém nos dez anos | `modelo/regras.py`: `nivel_de_corte`, `regra1_mantem`, `_bissecao` |
| (2) | balanço de potência na rede | `modelo/operacao.py`: `simular_operacao` |
| (3) | SOC no fim da hora | `modelo/operacao.py`: `simular_operacao` |
| (4) | taxa C da hora | `modelo/operacao.py`: `simular_operacao` |
| (5) | eficiência da célula na taxa C, carga e descarga | `modelo/celula.py`: `eta_carga`, `eta_descarga` |
| (6) | potência de descarga, comum às quatro regras | `modelo/operacao.py`: `descarga` |
| (7) | potência de recarga, regras 1 a 3 (e a 4, com o pedido de (9)) | `modelo/operacao.py`: `folga_da_regra`, `recarga`, `pedido_da_regra4`; parâmetros em `modelo/regras.py`: `parametros_regra` |
| (8) | saldo de cada hora futura, regra 4 | `modelo/operacao.py`: `energia_pico` |
| (9) | energia exigida pelos picos, regra 4 | `modelo/operacao.py`: `energia_pico` |
| (10) | temperatura da célula | `modelo/termico.py`: `temperatura_no_fim_da_hora`; R_i em `modelo/celula.py`: `r_interna` |
| (11), (12) | perda por calendário | `modelo/envelhecimento.py`: `perda_calendario`, `k_temp`, `k_soc` |
| (13), (14) | perda por ciclagem | `modelo/envelhecimento.py`: `perda_ciclagem`, `k_crate`, `k_doc`; meios ciclos em `detectar_meios_ciclos`; degrau horário em `serie_horaria_ciclagem` |
| (15) | SOH | `modelo/envelhecimento.py`: `perdas` |
| (16) | capacidade disponível E_i | `modelo/acoplamento.py`: `operar_envelhecendo`, `soh_de_uso` |
| — | eficiência eta_ch da regra 4 | `modelo/regras.py`: `eta_ch_medida` |
| — | série de entrada (Seção II) | `modelo/carga.py`, `modelo/pv.py`, `modelo/serie.py` |

Cada módulo começa com as equações que implementa e a referência de cada uma (autor, equação e
página); cada parâmetro de `modelo/parametros.py` traz a sua origem.

## Colunas de `indicadores.csv`

| Coluna | Significado |
|---|---|
| `regra` | `rapida`, `horario`, `limiar`, `previsao` (regras 1 a 4) |
| `caso`, `fator_pv`, `Y_kWh` | caso; fração do PV pelo consumo anual (0,25 ou 0); capacidade do BESS [kWh] |
| `linha_kW` | nível de corte P_ps [kW], o mesmo nas quatro regras do caso |
| `eta_carga_medida` | eta_ch da regra 4, medida na regra 1 do caso |
| `n_linhas` | horas simuladas |
| `C_rate_max`, `pico_rede_kW` | maior taxa C horária [1/h]; maior potência da rede [kW] |
| `SOH_pct`, `Q_cal_pct`, `Q_cyc_pct` | SOH e perdas por calendário e ciclagem no fim dos dez anos [%] |
| `n_meios`, `DOC_medio`, `DOC_max` | número de meios ciclos; profundidade média (simples) e máxima |
| `C_meio_medio`, `C_meio_max` | taxa C dos meios ciclos, média simples e máxima [1/h] |
| `frac_meios_abaixo_0p2C` | fração dos meios ciclos abaixo de 0,2 C (abaixo da faixa do ensaio de [9]) |
| `T_cel_medio_C`, `T_cel_max_C` | temperatura média e máxima da célula [°C] |
| `dias_com_descarga` | dias com alguma hora de descarga |
| `descarga_MWh_ano` | energia descarregada por ano [MWh] |
| `SOC_medio` | SOC médio |
| `FEC_ano` | ciclos completos equivalentes por ano (soma de DOC/2 / 10 anos) |
| `horas_acima`, `excesso_max_kW` | horas com a rede acima do nível de corte; maior excesso [kW] |
| `C_medio_com_corrente` | taxa C média nas horas com corrente [1/h] |

## Escolhas deste trabalho

Valores e regras sem fonte bibliográfica, decididos pelo autor. Todos estão em
`modelo/parametros.py`, marcados como "escolha deste trabalho":

- período 2016–2025; pico da carga de 1.000 kW; k-means com 3 grupos, 10 inicializações e sementes 42 a 51;
- média horária das curvas de 15 min da ANEEL; lacunas do INMET de até 3 h interpoladas;
- ponto médio das faixas de perda do PV de [26] e [27]; sombreamento nulo; um quarto do PV pelo consumo anual;
- bateria começando cheia (SOC inicial de 0,90);
- capacidades de 500 a 4.500 kWh; BESS de 1.000 kWh e dia 4/10/2023 como exemplos;
- resolução de 1 kW na bisseção do nível de corte e passo de 40 kW para posicionar o limite inferior;
- regra 2 sem PV das 22 h às 6 h; regra 3 com metade das distâncias de [10]; reserva de 0,20 e eta_ch medida na regra 4;
- reta do fator de taxa C estendida abaixo de 0,2 C; FEC virtual só com a perda por ciclagem, como em [C3];
- profundidade mínima de meio ciclo de 1e-12 (ruído numérico); tolerância de 0,0001 ponto e até 30 voltas no laço do SOH.

## Licença

Código sob a licença MIT ([LICENSE](LICENSE)). As tabelas da célula e a classe copiada num
teste vêm do SimSES, sob a licença BSD 3-Clause ([AVISOS_DE_TERCEIROS.md](AVISOS_DE_TERCEIROS.md)).

Repositório: https://github.com/ferreirads/TCC_Hugo_Santos
