# Dados medidos usados na validação

| Arquivo | O que é | De onde |
|---|---|---|
| `ensaios_naumann.csv` | perda de capacidade medida (%), por ensaio: calendário (x em dias), ciclagem (x em FEC) e perfis dinâmicos (x em dias) | calendário: [8] Fig. 6b, p. 164; ciclagem: [9] Fig. 6b, p. 8; perfis dinâmicos: [9] Fig. 8, p. 10 |
| `perfil_PV-HESS.csv`, `perfil_PV-PCR.csv` | SOC de um dia de cada ensaio dinâmico, passo de 1 min, por duas vias: a curva de SOC e a curva de taxa C integrada | [9] Fig. 2, p. 5, com os extremos da Tabela 4, p. 4 |
| `perfis_dinamicos.csv` | repetições do perfil em 885 dias, temperatura e perdas publicadas pelos autores | [9] Tabela 4, p. 4, e Seção 3.3.2, pp. 10-11 |
| `ida_e_volta_schimpe.csv` | perda de energia de um ciclo completo (%) por taxa C, série "Losses Experiment Electrical" | Schimpe et al. (2018), Fig. 6, p. 8 (ver v6 no README da validação) |
| `ocv_sony_us26650.csv` | tensão de circuito aberto da célula (V) por SOC, 6.042 pontos; só para o circuito do PyBaMM na v3 | SimSES em MATLAB [22], campo `SOC_Uocv` de `03_TechParameters/CLFP_Sony_US26650_Experiment_OCV_R.mat` (licença em `AVISOS_DE_TERCEIROS.md`) |

Os pontos foram lidos dos **vetores** das figuras dos PDFs (a posição de cada marcador, convertida
pelos eixos), e não a olho. Os marcadores da legenda e os de outras séries que caem na mesma área
foram descartados. Os perfis dinâmicos são reconstruções aproximadas: a figura não traz a escala
fina do tempo, e o passo de 1 min é suposto. O script de extração não acompanha o pacote, porque
precisa dos PDFs.
