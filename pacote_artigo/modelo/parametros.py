"""
Parâmetros do modelo: Tabelas I e II do artigo, com a origem de cada valor.

Convenção das etiquetas de origem:
  [n]                  referência n do artigo (lista completa em REFERENCIAS.md, com DOI);
  [C1]..[C4]           fontes usadas só pelo código, fora da lista do artigo (REFERENCIAS.md);
  "escolha deste trabalho"  valor sem fonte bibliográfica, decidido pelo autor;
  "tolerância numérica"     guarda de arredondamento, sem efeito físico.
Páginas: a numeração impressa; quando difere, a do PDF vem entre parênteses.

As tabelas de dados da célula (eficiência e resistência interna) ficam em `celula.py`.

COMO RODAR: botão Run neste arquivo mostra todos os parâmetros com a origem (Seção 0 do passo a passo).
"""
from __future__ import annotations

if __name__ == "__main__":                 # botão Run: roda a Seção 0 do passo a passo e abre o resultado
    import sys
    from pathlib import Path as _Path
    sys.path[0] = str(_Path(__file__).resolve().parents[1])
    from passo_a_passo.relatorio import abrir
    abrir("0")
    sys.exit()

# ---------------------------------------------------------------------------
# Período e passo (Tabela I; Tabela II)
# ---------------------------------------------------------------------------
ANO_INI, ANO_FIM = 2016, 2025
"""Período simulado (Tabela I): os dez anos de 2016 a 2025. Escolha deste trabalho."""

DT_H = 1.0
"""Passo de tempo [h] (Tabela II): a resolução horária dos dados (Seção II)."""

DT_S = 3600.0
"""O mesmo passo em segundos [s]."""

# ---------------------------------------------------------------------------
# Carga industrial (Seção II-A)
# ---------------------------------------------------------------------------
SUBGRUPO_CTR = "A4"
"""Subgrupo tarifário das curvas típicas da ANEEL [16] (média tensão, 2,3 kV a 25 kV)."""

K_GRUPOS = 3
"""Número de grupos do k-means sobre as curvas de dia útil (Seção II-A). O método de
agrupamento segue [17]; o número de grupos é escolha deste trabalho. (carga plana, dois turnos e pico agudo)"""

N_INICIALIZACOES_KMEANS = 10
SEMENTE_KMEANS = 42
"""k-means: melhor de 10 inicializações (menor soma dos quadrados dentro dos grupos),
sementes 42 a 51 para reprodutibilidade. Escolha deste trabalho."""

P_PICO_MW = 1.0
"""Pico da carga [MW] (Tabela I: 1.000 kW): parâmetro de projeto, escolha deste trabalho."""

EPE_TENSAO = "A-4 - 2,3 a 25 kV"
EPE_SETOR = "Industrial"
EPE_MERCADO = "Livre"
"""Recorte do consumo mensal da EPE [18] que dá a variação ao longo do ano (Seção II-A):
classe industrial, subgrupo A4, mercado livre (colunas 'Tipo Tensão - N2',
'Setor Econômico - N1' e 'TipoConsumidor' de 'Dados brutos.xlsx')."""

# ---------------------------------------------------------------------------
# Geração fotovoltaica (Seção II-B)
# ---------------------------------------------------------------------------
LATITUDE_A807_GRAUS = -25.4486111
LONGITUDE_A807_GRAUS = -49.23055554
"""Coordenadas da estação A807 do INMET, do cadastro de estações do INMET [C2]."""

LONGITUDE_MERIDIANO_FUSO_GRAUS = -45.0
"""Meridiano do fuso UTC-3: 3 fusos de 1 h x 15 graus de longitude por fuso = 45 graus a oeste de
Greenwich (sinal negativo). Os 15 graus por fuso e a origem em Greenwich estão em [21], p. 402
(p. 424 do PDF); a Tab. 7.4 de [21] só traz os fusos dos EUA. Só entra no teste de noite das
leituras em branco (pv.preencher)."""

FUSO_HORAS = 3
"""Hora local = UTC - 3 em todas as horas. Os dados do INMET vêm em UTC. O horário de verão, que
vigorou até fevereiro de 2019, não é considerado: escolha deste trabalho (não consta no texto do artigo).
Corrigido em 24/11/2026: antes dizia que não havia horário de verão em 2016-2025."""

LIMITE_INTERPOLACAO_H = 3
"""Lacuna da série do INMET de até 3 h: interpolação linear; acima disso, média da mesma hora
no mesmo mês dos dez anos (Tabela I). Escolha deste trabalho."""

G_STC_WM2 = 1000.0
"""Irradiância das condições-padrão de teste (STC) [W/m2], que define o watt-pico [21]."""

KJ_POR_WH = 3.6
"""Conversão de unidade: 1 W = 1 J/s = 3.600 J/h = 3,6 kJ/h (daí 1 Wh = 3,6 kJ). O INMET publica a
irradiação acumulada em 1 h, em kJ/m2, ou seja, kJ/(m2 h); a irradiância média da hora é
G [W/m2] = (kJ/(m2 h)) / 3,6."""

NOCT_C = 43.0
GAMA_PMAX_POR_C = -0.0029
"""Módulo Trina Vertex N TSM-NEG19RC.20 (Tabela I): NOCT de 43 C e coeficiente de
temperatura da potência máxima de -0,29 %/C, da folha de dados [25]."""

T_CELULA_PV_MIN_C, T_CELULA_PV_MAX_C = -40.0, 70.0
"""Faixa de temperatura de operação do módulo, da folha de dados [25]. A série é recusada
se a temperatura de célula estimada sair dela."""

ETA_INVERSOR_PV = 0.983
"""Eficiência europeia do inversor do PV, Solis S5-GC100K (Tabela I), da folha de dados [28]."""

PERDA_CABOS = 0.0085
PERDA_DESCASAMENTO = 0.0125
PERDA_ESPECTRO = 0.01
PERDA_SUJIDADE = 0.05
PERDA_SOMBREAMENTO = 0.0
"""Perdas do PV (Tabela I). Cabos, descasamento e espectro: ponto médio das faixas de [26],
Tab. 3, p. 5 do PDF (0,2-1,5 %; 0-2,5 %; 0-2 %). Sujidade: ponto médio da faixa de 0-10 % de
[27], Seção 4.9, p. 113 (p. 114 do PDF). Usar o ponto médio é escolha deste trabalho.
Sombreamento nulo: hipótese de planta no solo sem obstáculos, escolha deste trabalho."""

FATOR_PERDAS_PV = ((1 - PERDA_CABOS) * (1 - PERDA_DESCASAMENTO) * (1 - PERDA_SUJIDADE)
                   * (1 - PERDA_ESPECTRO) * (1 - PERDA_SOMBREAMENTO))
"""Produto das perdas, como no exemplo 9.3 de [21], p. 527 (p. 549 do PDF)."""

FATOR_PV_ADOTADO = 0.25
"""Fração do PV dimensionado pelo consumo anual que é instalada (Tabela I, "um quarto").
Escolha deste trabalho (Seção II-B)."""

# ---------------------------------------------------------------------------
# Célula e banco (Seção II-C; Tabela I)
# ---------------------------------------------------------------------------
Q_CELULA_AH = 3.0
"""Capacidade da célula Sony/Murata US26650FTC1 [Ah], [9] Tab. 2, p. 2."""

I_CARGA_MAX_A = 2.85
"""Corrente máxima contínua de carga da célula [A], [9] Tab. 2, p. 2."""

C_CARGA_MAX_H = I_CARGA_MAX_A / Q_CELULA_AH
"""Taxa C máxima de carga [1/h] = 2,85 A / 3,0 Ah = 0,95 C (Tabela I; C_ch,max da eq. (7))."""

SOC_MIN, SOC_MAX = 0.10, 0.90
"""Janela de SOC (Tabela I), a mesma de [23], Tab. 2, p. 8."""

SOC_INICIAL = SOC_MAX
"""SOC no início da primeira hora: a bateria começa cheia (Tabela II). Escolha deste trabalho."""

P_PCS_MAX_KW = 550.0
"""Potência máxima do PCS (Tabela I): TECO TE-PCS-500K-TL, 550 kVA em [24], p. 3.
Tomar 550 kVA como 550 kW (fator de potência 1) é escolha deste trabalho (Tabela I)."""

ETA_PCS = 0.97
"""Eficiência do PCS, a mesma na carga e na descarga (Tabela I, "eficiência adotada").
Valor adotado neste trabalho; a folha de dados [24] dá a eficiência europeia de 0,987."""

T_AMB_C = 25.0
"""Temperatura ambiente constante [C] (Tabela I), referência usual de [8], pp. 158 e 163."""
TENSAO_BARRAMENTO_V = 380.0
"""Tensão de linha do barramento da unidade [V], sistema 380/220 V padronizado no PRODIST
Módulo 8 [C4], Anexo 8.A, Tab. 5. Só aparece no desenho da Fig. 1: o modelo trabalha com potência
e não usa a tensão."""
FAIXA_A4_KV = (2.3, 25.0)
"""Faixa de tensão de fornecimento do subgrupo A4 [kV], do dicionário de dados das curvas típicas
da ANEEL [16]. Só aparece no desenho da Fig. 1."""
SOH_FIM_DE_VIDA_PCT = 80.0
"""Fim de vida (EOL) usual, SOH de 80 % (Tabela II): "the often used end of life (EOL) limit of
state of health (SOH) <80%", [8] p. 158 (p. 6 do PDF). Só referência de leitura dos resultados
(Seção V); a simulação não para nesse valor."""

# ---------------------------------------------------------------------------
# Casos simulados (Tabela I)
# ---------------------------------------------------------------------------
FATORES_PV = (0.25, 0.0)
"""Cenários: com PV (um quarto do PV pelo consumo anual) e sem PV."""

BANCOS_KWH = tuple(500.0 * k for k in range(1, 10))
"""Bancos de 500 a 4.500 kWh, passo de 500 kWh (Tabela I). Escolha deste trabalho."""

REGRAS = ("rapida", "horario", "limiar", "previsao")
"""Regras de recarga 1 a 4 (Seções III-D e III-E), pelos nomes usados nos arquivos de saída."""

BANCO_EXEMPLO_KWH = 1000.0
DIA_EXEMPLO = "2023-10-04"
"""Banco de exemplo das Figs. 5, 6 e 9 e dia da Fig. 5 (artigo v7). Escolhas deste trabalho."""

# ---------------------------------------------------------------------------
# Método (Tabela II)
# ---------------------------------------------------------------------------
RESOLUCAO_NIVEL_KW = 1.0
"""Resolução da bisseção do nível de corte P_ps [kW] (Tabela II). Escolha deste trabalho."""

PASSO_LIMITE_INFERIOR_KW = 40.0
"""Passo com que o limite inferior da bisseção desce a partir do nível do banco novo, até um
nível que a regra 1 não mantém (Seção III-A). Só posiciona o intervalo de busca. Escolha
deste trabalho."""

JANELA_REGRA2_H = {True: (9, 13), False: (22, 6)}
"""Regra 2, janela de recarga t_ON..t_OFF [h] (Tabela II). Com PV: 9 h às 13 h, [10] Tab. 1,
p. 9. Sem PV: 22 h às 6 h, escolha deste trabalho (em [10], 5,5 h às 17,5 h). Chave: com PV?"""

DISTANCIA_LIMIAR_KW = {True: 150.0, False: 100.0}
"""Regra 3, P_ps - P_low [kW] (Tabela II): metade das distâncias dos exemplos de [10]
(sem PV: 1.500 - 1.300 = 200 kW; com PV: 1.300 - 1.000 = 300 kW; P_low na Tab. 1, p. 9, e
P_ps nas legendas das Figs. 6 e 7, pp. 10 e 11), porque o pico da carga deste trabalho é
cerca da metade do de [10]. Escolha deste trabalho. Chave: com PV?
(Páginas corrigidas em 22/11/2026: antes diziam "p. 10" e "p. 9".)"""

HORIZONTE_REGRA4_H = 72
"""Regra 4, horizonte da previsão H [h] (Tabela II), o do código do SimSES [29], arquivo
`peak_shaving_perfect_foresight.py`, l. 29."""

RESERVA_REGRA4_SOC = 0.20
"""Regra 4, margem de SOC m (Tabela II; "reserva" na v6): 0,10 acima do SOC mínimo, a mesma distância do
SimSES [29], cujo SOC mínimo é zero. Escolha deste trabalho."""

# Modelo térmico de um nó da célula [22] (Tabela II). Valores do arquivo
# `03_TechParameters/CLFP_Sony_US26650_Experiment_OCV_R.mat`, estrutura `Cell`.
C_TH_JK = 78.6692
"""Capacidade térmica C_th = m cp = 0,085 kg x 925,52 J/(kg K) [J/K], [22]."""

R_TH_KW = 10.4638
"""Resistência térmica R_th = 1/(alfa A) = 1/(15 W/(m2 K) x 0,006371 m2) [K/W], [22],
arredondada a quatro casas."""

# Perda por calendário, [8] Tab. 7, p. 163 (coluna Q_loss)
K_REF_CAL = 0.0012571
"""k_ref [%/s^0,5]: taxa a 25 C e SOC = 1."""
E_A_J_MOL = 17126.0
"""Energia de ativação [J/mol]."""
T_REF_K = 298.15
"""Temperatura de referência [K]."""
R_GAS = 8.314
"""Constante dos gases [J/(mol K)], [8] p. 163."""
C_CAL = 2.8575
D_CAL = 0.60225
"""Coeficientes do fator de SOC, eq. (12) de [8]."""

FAIXA_CALENDARIO = {"T_cel_C": (25.0, 60.0), "SOC_pu": (0.0, 1.0)}
"""Faixa do ajuste do calendário: 25, 40 e 60 C e SOC de 0 a 1, [8] Tab. 4, p. 157, e
Seção 3.2.4, pp. 163-164. A conta é recusada fora dela."""

# Perda por ciclagem, [9] Tab. 6, p. 8 (coluna Q_loss)
A_CIC = 0.0630
"""a [% h]: inclinação do fator de taxa C, eq. (8) de [9]."""
B_CIC = 0.0971
"""b [%]: intercepto do fator de taxa C, eq. (8) de [9]."""
C_CIC = 4.0253
D_CIC = 1.0923
"""Coeficientes do fator de profundidade, eq. (10) de [9]."""
Z_CIC = 0.5
"""Expoente do FEC para a perda de capacidade, [9] Seção 3.2.3, p. 7."""

FAIXA_CICLAGEM = {"C_rate": (0.2, 2.0), "DOC": (0.01, 1.0)}
"""Faixa do ensaio de ciclagem, [9] Tab. 3, p. 3. Abaixo de 0,2 C a reta do fator de taxa C
é estendida (escolha deste trabalho); a fração de meios ciclos nessa situação sai em
`indicadores.csv` (coluna frac_meios_abaixo_0p2C)."""

# Detecção de meios ciclos, [22] `02_Scenarios/createScenario/createTechParamPVHomeStorage.m`,
# l. 44-46: limiares escritos em função do passo, aqui avaliados com o passo de 1 h.
LIMIAR_SOC_PARADO = 10 * 2.2769e-08 * DT_S
"""Variação de SOC na hora abaixo da qual a bateria conta como parada [p.u.], [22]."""
LIMIAR_RITMO = 0.01 * DT_S / 60
"""Mudança de ritmo do SOC que fecha um meio ciclo [p.u.], [22]."""
PROFUNDIDADE_MINIMA = 1e-12
"""Profundidade abaixo da qual o trecho é ruído numérico e não conta como meio ciclo [p.u.].
Escolha deste trabalho."""

TOL_SOH_PP = 1e-4
"""Tolerância do laço do SOH [ponto percentual] (Tabela II). Escolha deste trabalho."""
MAX_VOLTAS_SOH = 30
"""Limite de voltas do laço do SOH; se não convergir, a execução para. Escolha deste trabalho."""

# ---------------------------------------------------------------------------
# Tolerâncias numéricas (sem efeito físico)
# ---------------------------------------------------------------------------
TOL_REDE_KW = 1e-6
"""Folga de arredondamento no teste "rede <= nível de corte" [kW]: tolerância numérica."""
TOL_SOC = 1e-9
"""Folga de arredondamento na janela de SOC [p.u.]: tolerância numérica."""
TOL_DESCARGA_KW = 1e-9
"""Potência acima da qual uma hora conta como hora com descarga [kW]: tolerância numérica."""
