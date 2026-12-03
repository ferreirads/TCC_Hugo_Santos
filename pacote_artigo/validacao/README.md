# Validação do modelo

Esta pasta reúne as provas de que o código faz o que o artigo descreve e de que o modelo da
bateria concorda com medições da própria célula. Elas cobrem, uma a uma, as etapas 1 a 11 do
[passo a passo](../passo_a_passo/README.md), do dado bruto aos resultados.

Há dois tipos de prova, e eles não se confundem:

- **Conferência:** o código faz o que a equação diz. Prova-se refazendo a conta por outro caminho:
  uma segunda implementação, um integrador numérico, o código original do SimSES [29], o PyBaMM
  ou o pvlib, com as mesmas entradas.
- **Validação:** o modelo concorda com o mundo real. Prova-se comparando com ensaios medidos.

Os números entre colchetes são as referências do artigo ([REFERENCIAS.md](../REFERENCIAS.md)).
Erros em pontos percentuais (p.p.) de capacidade, salvo onde indicado.

## Etapa por etapa

Os testes citados como `[13.n]` são os 21 testes de validade da Seção 13 do passo a passo, cada um
com a conta feita à parte (`python -m passo_a_passo.relatorio 13`, cerca de 3 min). Última rodada
(3/12/2026): 117 OK, 0 DIFERENTE, 1 ACHADO. O achado é o `[13.16]`: o centro da geração
fotovoltaica fica adiantado do meio-dia solar de 2016 a 2022, o que indica o relógio da estação
A807 adiantado nesses anos; a série não foi corrigida. Os testes automáticos (`python -m pytest
tests -q`): 114 passam; 2 pedem a pasta opcional do SimSES em MATLAB.

**1. Dados brutos (ANEEL, EPE, INMET)**
- Conferência: `python -m scripts.conferir_brutos` compara o sha256 de cada arquivo com os usados
  no artigo (`dados/brutos/SHA256SUMS.txt`); a série refeita a partir deles sai idêntica, bit a
  bit, à que acompanha o pacote.

**2. Carga industrial**
- Conferência: `tests/test_entrada.py` (tipo de cada dia, feriados, índice mensal, pico de projeto)
  e o teste `[13.17]` do passo a passo.
- Validação: não há medição de uma fábrica para comparar. A carga é montada a partir das curvas
  típicas da ANEEL [16], que são médias de muitos consumidores e de muitos dias; o artigo declara
  essa limitação (Seção V).

**3. Geração fotovoltaica**
- Conferência: `tests/test_entrada.py` e `[13.16]`; e a prova externa **v5** (pvlib): temperatura
  do módulo, potência CC e potência CA iguais às do pvlib até o arredondamento (≤ 4 × 10⁻¹⁶ kW/kWp);
  a série de entrada do pacote difere da refeita pelo pvlib em até 1,4 × 10⁻¹² kW. A posição do
  sol do modelo (fórmulas aproximadas de [21]) difere do algoritmo SPA em até 1,36° (média
  0,24°); como ela só decide se uma hora sem leitura era noite, usar o SPA muda 48 horas e a
  energia dos dez anos em −0,0006 %.
- Validação: não há geração medida de uma usina no local; o pvlib confere as contas, não as
  perdas escolhidas (Tabela I).

**4. Série de entrada**
- Conferência: `tests/test_entrada.py::test_serie_de_entrada_tem_os_valores_da_tabela_i`.

**5. Célula (eficiência e resistência interna), eqs. (4) e (5)**
- Conferência: `tests/test_celula.py` compara as tabelas da célula com os arquivos originais do
  SimSES em MATLAB [22] (com a pasta `dados/simses/`).
- Validação: **v6**, perda de energia de um ciclo completo contra a medição na mesma célula. Entre
  0,25 C e 1 C, o modelo fica a até 0,32 p.p. do medido; a 0,1 C fica 1,0 p.p. abaixo (ver v6).

**6. Operação, eqs. (2), (3) e (6) a (9)**
- Conferência: `[13.1]` a `[13.7]` (balanço nos 72 casos, segunda implementação da operação,
  extremos, invariância de escala, energia dos picos por força bruta); `tests/test_operacao.py`;
  `tests/test_simses_literal.py` (regra 4 igual à classe original do SimSES).
- Conferência externa: **v4**, as quatro regras em todas as horas dos 72 casos.

**7. Temperatura da célula, eq. (10)**
- Conferência: `[13.8]` (solução exata contra `scipy.integrate.solve_ivp`) e a prova externa
  **v3 (b)** (PyBaMM).

**8. Envelhecimento, eqs. (11) a (15)**
- Conferência: `[13.9]` a `[13.12]`; `tests/test_envelhecimento.py`; **v1** (SimSES em Python);
  **v3 (a)** (calendário resolvido pelo PyBaMM).
- Validação: **v2**, contra os ensaios medidos de Naumann et al. [8], [9].

**9. Bateria envelhecendo na operação, eq. (16)**
- Conferência: `[13.13]` (o mesmo cálculo hora a hora, sem o laço) e `[13.14]` (outro ponto de
  partida do laço); `tests/test_acoplamento.py`.
- Validação: os dois perfis dinâmicos da **v2** são ensaios de envelhecimento em operação.

**10. Nível de corte e regras, eq. (1)**
- Conferência: `[13.15]` (a regra 1 mantém o nível, e 1 kW abaixo não); `tests/test_regras.py`;
  **v4**.

**11. Resultados (72 casos, figuras e tabelas)**
- Conferência: `python -m scripts.comparar_com_artigo` compara os 72 casos com
  `referencia/indicadores_artigo.csv` e dá diferença zero nas 23 colunas numéricas;
  `tests/test_resultados.py` falha se algum valor mudar; `[13.20]` repete a conta.

## Provas externas desta pasta

Todas leem as 72 trajetórias de `saida/grade/` (rodar antes `python -m scripts.rodar_grade`) e
gravam o resultado em `saida/validacao/`.

### v1 - envelhecimento contra o SimSES em Python

`python -m validacao.v1_simses_envelhecimento --simses PASTA`

Passa as 72 trajetórias pelas classes originais do SimSES 1.3.12 [29] (calendário e ciclagem da
célula Sony LFP, linha "Naumann", e o detector de meios ciclos do SimSES em Python).

| Grandeza | Maior diferença nos 72 casos |
|---|---|
| Perda por calendário | < 0,000001 p.p. |
| Perda por ciclagem | 0,077 p.p. |
| SOH final | 0,077 p.p. |
| Melhor regra (maior SOH) | a mesma em 18 de 18 bancos e cenários |
| Ordem das quatro regras | a mesma em 16 de 18 |

A diferença na ciclagem vem do detector de meios ciclos: o do modelo é o do SimSES em MATLAB
[22]. Nos dois casos em que a ordem muda (sem PV, 500 e 1.000 kWh), as regras 1 a 3 ficam a menos
de 0,15 p.p. uma da outra.

### v2 - envelhecimento contra os ensaios medidos

`python -m validacao.v2_ensaios_medidos`

Pontos lidos dos vetores das figuras dos artigos, em `dados/ensaios_naumann.csv`. Erro = modelo −
medido.

| Ensaio | Medido no fim | Modelo no fim | Erro médio | Erro máximo |
|---|---|---|---|---|
| Calendário 25 °C, SOC 100 %, 885 dias [8] | 10,99 % | 10,55 % | −0,55 | 0,93 |
| Calendário 40 °C [8] | 13,68 % | 14,68 % | +0,47 | 1,38 |
| Calendário 60 °C [8] | 22,56 % | 21,79 % | −1,59 | 2,08 |
| Ciclagem 1 C, DOC 80 %, 40 °C [9] | 17,89 % | 18,54 % | +1,33 | 2,08 |
| Ciclagem 0,5 C [9] | 10,00 % | 10,53 % | +0,83 | 1,22 |
| Ciclagem 0,2 C [9] | 5,21 % | 5,68 % | +0,40 | 0,59 |
| Perfil dinâmico PV-HESS, 885 dias, 40,8 °C [9] | 13,51 % | 14,08 a 14,22 % | +0,72 a +0,80 | 1,03 |
| Perfil dinâmico PV-PCR, 885 dias, 40,6 °C [9] | 10,50 % | 10,51 a 10,74 % | +0,41 a +0,54 | 0,68 |

Na ciclagem, a tabela mostra o modelo como ele é usado, com o fator de profundidade k_DOC(0,8). A
Fig. 6b de [9] traz o ajuste sem esse fator; com k_DOC = 1, o erro médio cai para +0,02 a +0,14.
Nos perfis dinâmicos, o intervalo é o das duas reconstruções do perfil (pela curva de SOC e pela
curva de taxa C da Fig. 2 de [9]). Nesses perfis, os autores publicam 3,64 % e 0,25 % de perda por
ciclagem; o modelo dá 4,8 % e 1,2 a 1,4 %, porque o FEC virtual leva só a ciclagem ([C3]; Seção
III-G). Na perda total, o modelo fica tão perto do medido quanto o resultado dos autores (12,85 % e
9,59 %), só que por cima em vez de por baixo.

### v3 - calendário, temperatura e SOC contra o PyBaMM

`python -m validacao.v3_pybamm`

O PyBaMM (PyBaMM 26.6.2.0) resolve, com o seu próprio integrador, as mesmas equações e os mesmos
dados da célula.

> **A refazer.** Os números desta seção são da rodada de 1/12/2026, feita com uma versão anterior
> do modelo da célula, em que as perdas vinham de um circuito (tensão de circuito aberto mais
> R_i I) em vez das curvas de eficiência medidas. As trajetórias dos 72 casos mudaram com isso, e
> esta prova ainda não foi rodada sobre as trajetórias atuais.

**(a) Calendário, eq. (11), dez anos.** A lei da raiz do tempo aplicada hora a hora equivale à
equação diferencial d(Q_cal²)/dt = k_T(T)² k_SOC(SOC)², resolvida pelo PyBaMM sobre a trajetória
de um caso de cada regra (banco de 1.000 kWh, com PV):

| Regra | Modelo | PyBaMM | Diferença |
|---|---|---|---|
| 1 | 17,465651 % | 17,465650 % | −0,0000012 p.p. |
| 2 | 17,079249 % | 17,079247 % | −0,0000014 p.p. |
| 3 | 17,422307 % | 17,422306 % | −0,0000008 p.p. |
| 4 | 12,000330 % | 12,000330 % | −0,0000001 p.p. |

O integrador precisa parar em cada virada de hora. Numa primeira rodada, com o integrador do SciPy
indo do início ao fim num passo adaptativo só, a regra 2 saiu 0,45 p.p. acima: o passo longo
pulava as variações de hora em hora. O erro era do integrador, não do modelo; o script usa a forma
correta.

**(b) Temperatura, eq. (10), e (c) SOC.** O circuito de Thevenin do PyBaMM, sem ramos RC, com a
mesma resistência interna (carga e descarga, por SOC e temperatura) e as mesmas constantes
térmicas, recebe a corrente de cada hora de 2023 e parte do SOC e da temperatura do início da
hora. O PyBaMM precisa ainda de uma tensão de circuito aberto, que o modelo do artigo não usa:
vai a curva medida da mesma célula distribuída com o SimSES [22] (`dados/ocv_sony_us26650.csv`);
ela não entra no calor, só na tensão e no SOC de (c).

| Caso (2023) | Horas com corrente | Temperatura: maior diferença | SOC por hora: mediana / máximo | Tensão |
|---|---|---|---|---|
| Regra 2, com PV, 500 kWh | 142 | 0,40 °C | 0,24 / 1,39 p.p. | 3,19 a 3,45 V |
| Regra 2, sem PV, 500 kWh | 709 | 0,39 °C | 0,33 / 1,26 p.p. | 3,19 a 3,45 V |
| Regra 1, com PV, 1.000 kWh | 305 | 0,02 °C | 0,23 / 0,89 p.p. | 3,18 a 3,37 V |
| Regra 1, sem PV, 1.000 kWh | 1.648 | 0,03 °C | 0,17 / 0,93 p.p. | 3,20 a 3,37 V |
| Regra 4, com PV, 1.000 kWh | 594 | 0,04 °C | 0,01 / 0,80 p.p. | 3,19 a 3,36 V |
| Regra 1, com PV, 4.500 kWh | 2.073 | 0,001 °C | 0,09 / 0,40 p.p. | 3,20 a 3,35 V |

As diferenças vêm de duas simplificações do modelo, ambas dentro da hora: a resistência fica no
valor do início da hora (o PyBaMM a atualiza continuamente), e o SOC é contado em energia, com a
eficiência da tabela medida (Seção III-B), enquanto o PyBaMM o conta em carga (Ah). Elas crescem com a taxa C:
são maiores no banco de 500 kWh, que recarrega mais rápido, e somem no de 4.500 kWh. A tensão fica
sempre dentro da janela da célula (2,0 a 3,6 V).

### v4 - regras de recarga em todas as horas

`python -m validacao.v4_regras`

Sobre as 72 trajetórias (87.672 horas cada): a regra 1 comparada, hora a hora, com o pedido da
classe `SimplePeakShaving` do SimSES [29]; as regras 2 e 3, com as condições que [10] escreve para
elas, verificadas na trajetória gravada (os autores de [10] não publicaram código).

| Verificação | Horas que falham |
|---|---|
| Regra 1: recarrega ou descarrega sem o SimSES pedir | 0 |
| Regra 1: recarrega mais do que o SimSES pede | 0 |
| Regra 1: o SimSES pede recarga, o SOC está abaixo do máximo e o modelo não recarrega | 0 |
| Regra 2: recarga fora da janela de horário | 0 |
| Regra 3: recarga com a carga líquida acima do limiar | 0 |
| Regra 3: recarga com a rede acima do limiar | 0 |
| Todas: recarga que leva a rede acima do nível de corte | 0 |

### v5 - geração fotovoltaica contra o pvlib

`python -m validacao.v5_pv_pvlib` (precisa dos dados brutos do INMET)

Resultado na etapa 3, acima.

### v6 - perda de energia da célula contra a medição

`python -m validacao.v6_celula_schimpe`

Schimpe et al. (2018) [S] mediram, na mesma célula Sony 26650 LFP, a perda de energia de um
ciclo completo (carga e descarga a corrente constante e depois tensão constante; DOD de 100 %;
30 °C). Os pontos foram lidos dos vetores da Fig. 6 (p. 8), em `dados/ida_e_volta_schimpe.csv`;
a leitura dá 2,41 % a 0,1 C e 14,52 % a 2 C, e o texto (p. 6) diz 2,4 % e 14,5 %. No modelo, a
perda de um ciclo completo à mesma taxa C é 1 − η_carga(C) η_descarga(C), com as curvas de
eficiência da célula distribuídas com o SimSES [22] (eqs. (4) e (5)):

| Taxa C | Medido | Modelo | Diferença | Parte da perda que o modelo representa |
|---|---|---|---|---|
| 0,1 C | 2,41 % | 1,41 % | −1,00 p.p. | 58 % |
| 0,25 C | 3,65 % | 3,88 % | +0,23 p.p. | 106 % |
| 0,5 C | 5,46 % | 5,77 % | +0,31 p.p. | 106 % |
| 1 C | 8,85 % | 9,17 % | +0,32 p.p. | 104 % |
| 2 C | 14,52 % | 12,08 % | −2,44 p.p. | 83 % |

**Leitura:** entre 0,25 C e 1 C, as curvas do modelo reproduzem a perda medida a até 0,32 p.p.
Nos extremos, o modelo perde menos que a célula: 1,0 p.p. a 0,1 C e 2,4 p.p. a 2 C. A 2 C a
diferença não pesa, porque a maior taxa C de uma hora nos 72 casos é cerca de 0,7 C (Tabela III).
A 0,1 C pesa mais, porque a maior parte dos meios ciclos fica abaixo dessa taxa (Fig. 11a): ali o
modelo é **otimista** na eficiência, e a recarga real pediria um pouco mais de energia da rede.
O ensaio é a 30 °C e com a fase de tensão constante no fim de cada meio ciclo; o modelo não tem
nenhuma das duas, e o efeito disso nos 72 casos não foi medido.

[S] M. Schimpe, M. Naumann, N. Truong, H. C. Hesse, S. Santhanagopalan, A. Saxon e A. Jossen,
"Energy efficiency evaluation of a stationary lithium-ion battery container storage system via
electro-thermal modeling and detailed component analysis," *Applied Energy*, vol. 210,
pp. 211–229, 2018, doi: 10.1016/j.apenergy.2017.10.129. Manuscrito aceito em
https://www.osti.gov/servlets/purl/1409737.

## Limites

- Os ensaios de [8] e [9] vão até 885 dias; o artigo simula dez anos. A extrapolação é a do
  próprio modelo de [8], [9] (raiz do tempo e do FEC).
- Os ensaios de calendário foram a 25, 40 e 60 °C, e os perfis dinâmicos a cerca de 40 °C; no
  artigo, a célula fica perto de 25 °C.
- Abaixo de 0,2 C, a reta do fator de taxa C de [9] é estendida (Seção III-G).
- O PyBaMM e o pvlib conferem as contas com os mesmos dados de entrada; não conferem os dados.
- Não há medição de carga de uma fábrica nem de geração de uma usina no local.
- A 0,1 C, as curvas de eficiência do modelo perdem 1,0 p.p. a menos que a célula medida (v6);
  o efeito disso nos 72 casos não foi medido.

## Instalação

```bash
python -m pip install -r validacao/requirements.txt
```

O SimSES 1.3.12 em Python (v1) não acompanha o pacote: baixar de
https://gitlab.lrz.de/open-ees-ses/simses (licença BSD 3-Clause) e indicar a pasta com `--simses`
ou com a variável de ambiente `SIMSES_PY_DIR`. Resultados obtidos com Python 3.14.6 no Windows 11.
