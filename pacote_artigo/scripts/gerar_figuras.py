"""
Figuras 1 a 11 do artigo (600 dpi, largura de coluna IEEE; PNG e SVG).

    Fig. 1   diagrama unifilar do sistema e sentido positivo dos fluxos (só desenho)
    Fig. 2   demanda máxima semanal da rede sem BESS, com e sem PV (série de entrada)
    Fig. 3   fluxograma de uma hora de operação e envelhecimento (só desenho)
    Fig. 4   busca do nível de corte no BESS de 1.000 kWh com PV (saida/bissecao_*.csv)
    Fig. 5   nível de corte x capacidade do BESS (indicadores.csv)
    Fig. 6   operação das quatro regras no dia de exemplo, com e sem PV (trajetórias)
    Fig. 7   SOH ao longo dos dez anos, BESS de 1.000 kWh (soh_horario_*.csv)
    Fig. 8   SOH após dez anos x capacidade do BESS (indicadores.csv)
    Fig. 9   parcela do calendário, perda por ciclagem, ciclos por ano e SOC médio (indicadores.csv)
    Fig. 10  horas dos dez anos por estado da bateria, em cada capacidade (estados.csv)
    Fig. 11  meios ciclos por faixa de taxa C e horas por faixa de aquecimento (taxa_c_temperatura.csv)

Só lê as saídas de `scripts.calcular_indicadores`, de `scripts.bissecao` e da grade; nenhuma
conta de modelo aqui. Os limites de eixo, as cores e a posição dos rótulos são de apresentação.

Uso: python -m scripts.gerar_figuras
Saída: saida/figuras/figNN_*.png e .svg (NN = número da figura no artigo)
"""
from __future__ import annotations

if __package__ in (None, ""):               # botão Run do VSCode: põe a raiz do pacote no caminho
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyBboxPatch, Polygon
from matplotlib.ticker import FuncFormatter

from modelo import caminhos
from modelo import parametros as par

DADOS = caminhos.SAIDA
GRADE = caminhos.GRADE
FIG = caminhos.FIGURAS
NOME_ARQUIVO = {                             # nome da função de desenho -> arquivo com o número da figura
    "fig1_sistema": "fig01_sistema", "fig2_carga": "fig02_carga", "fig3_algoritmo": "fig03_algoritmo",
    "fig_bissecao": "fig04_bissecao", "fig4_nivel_corte": "fig05_nivel_corte",
    "fig5_dia_exemplo": "fig06_dia_exemplo", "fig6_soh_tempo": "fig07_soh_tempo",
    "fig7_soh_capacidade": "fig08_soh_capacidade", "fig8_banco": "fig09_perdas_ciclos_soc",
    "fig9_estados": "fig10_estados", "fig11_taxa_c_temperatura": "fig11_taxa_c_temperatura",
}

COL1, COL2 = 3.5, 7.16                       # largura de uma e de duas colunas IEEE [pol]
REGRAS = ["rapida", "horario", "limiar", "previsao"]
NOME = {"rapida": "Regra 1 – recarga rápida", "horario": "Regra 2 – por horário",
        "limiar": "Regra 3 – limiar baixo", "previsao": "Regra 4 – previsão perfeita"}
CURTO = {"rapida": "Regra 1", "horario": "Regra 2", "limiar": "Regra 3", "previsao": "Regra 4"}
COR_REGRA = {"rapida": "#1f4e9c", "horario": "#555555", "limiar": "#d0622b", "previsao": "#3a8f3a"}
MARCA = {"rapida": "o", "horario": "+", "limiar": "v", "previsao": "s"}
COR_CEN = {0.0: "black", 0.25: "#c0392b"}
NOME_CEN = {0.0: "Sem PV", 0.25: "Com PV"}
CASO = {f: caminhos.nome_caso(f, par.BANCO_EXEMPLO_KWH) for f in par.FATORES_PV}
EIXO_BESS = "Capacidade nominal do BESS (kWh)"
DIA = par.DIA_EXEMPLO                       # dia do exemplo da Fig. 6 (Seção IV-B)

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "DejaVu Serif"],
    "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "legend.fontsize": 7,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "axes.linewidth": 0.6,
    "lines.linewidth": 1.0, "savefig.dpi": 600, "savefig.bbox": "tight",
})


VIRGULA = FuncFormatter(lambda v, _: (f"{v:.10g}").replace(".", ","))
MILHAR = FuncFormatter(lambda v, _: f"{v:,.0f}".replace(",", "."))   # 1.000 kWh, como no texto


def _afastar(itens: list, gap: float) -> list:
    """Rótulos (y, texto, cor, x) de um mesmo lado: afasta na vertical os que ficariam sobrepostos."""
    itens = sorted(itens)
    for k in range(1, len(itens)):
        if itens[k][0] - itens[k - 1][0] < gap:
            itens[k] = (itens[k - 1][0] + gap, *itens[k][1:])
    return itens


def _opaco(fig) -> None:
    from matplotlib.colors import to_rgba_array

    def mistura(cores, alfa):
        c = to_rgba_array(cores).copy()
        a = c[:, 3] * (1.0 if alfa is None else alfa)
        c[:, :3] = c[:, :3] * a[:, None] + (1 - a[:, None])
        c[:, 3] = 1.0
        return c

    for art in fig.findobj():
        alfa = art.get_alpha() if hasattr(art, "get_alpha") else None
        if hasattr(art, "get_facecolor") and hasattr(art, "get_edgecolor") and hasattr(art, "set_facecolor"):
            fc, ec = art.get_facecolor(), art.get_edgecolor()
            if alfa is not None or (len(to_rgba_array(fc)) and (to_rgba_array(fc)[:, 3] < 1).any()):
                fcm = to_rgba_array(fc)
                # a cor de face/borda já vem com o alfa aplicado: não multiplicar de novo
                novo_fc = [c if c[3] == 0 else m for c, m in zip(fcm, mistura(fc, None))]
                ecm = to_rgba_array(ec)
                novo_ec = [c if c[3] == 0 else m for c, m in zip(ecm, mistura(ec, None))]
                art.set_alpha(None)
                art.set_facecolor(novo_fc[0] if len(novo_fc) == 1 else novo_fc)
                art.set_edgecolor(novo_ec[0] if len(novo_ec) == 1 else novo_ec)
        elif alfa is not None and hasattr(art, "get_color") and hasattr(art, "set_color"):
            art.set_color(mistura(art.get_color(), alfa)[0])
            art.set_alpha(None)


def salvar(fig, nome: str) -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    for ax in fig.axes:
        if getattr(ax.yaxis, "_milhar", False):          # kW e h acima de 999: separador de milhar
            ax.yaxis.set_major_formatter(MILHAR)
        elif ax.get_yscale() == "linear" and ax.yaxis.get_visible() and not getattr(ax, "_categorico", False):
            ax.yaxis.set_major_formatter(VIRGULA)
        if getattr(ax, "_eixo_banco", False):
            ax.xaxis.set_major_formatter(MILHAR)
    nome = NOME_ARQUIVO.get(nome, nome)                  # nome com o número da figura no artigo
    fig.savefig(FIG / f"{nome}.png")
    # SVG ao lado: vetor para o PDF; o PNG fica de reserva.
    # Letras como contorno, para sair igual ao PNG sem depender da fonte instalada.
    # Transparência vira cor opaca equivalente sobre o branco: o Word rasteriza (borra) o que
    # tem transparência. Só muda onde duas cores transparentes se cruzam.
    _opaco(fig)
    with plt.rc_context({"svg.fonttype": "path"}):
        fig.savefig(FIG / f"{nome}.svg")
    plt.close(fig)
    print("OK", nome)


# ---------- Fig. 1: diagrama unifilar do sistema ----------
def fig1_sistema() -> None:
    """Diagrama unifilar: PV -> inversor -> barramento;
    BESS -> PCS -> barramento; carga direto no barramento; barramento -> transformador -> rede.
    Potências nas linhas que chegam ao barramento. Tensões: 380 V ([C4]) e faixa do A4
    ([16], dicionário de dados); P_grid nos dois sentidos (exportação quando negativa).
    """
    from matplotlib.patches import Circle, Rectangle
    with plt.rc_context({"mathtext.fontset": "stix"}):
        fig, ax = plt.subplots(figsize=(COL2, 2.6))
        ax.set_ylim(-0.25, 3.75)
        ax.set_aspect("equal")
        ax.axis("off")
        LW, FS = 0.9, 6.8

        def linha(x0, x1, y):
            ax.plot([x0, x1], [y, y], color="#222", lw=LW, zorder=1)

        def caixa(x, y, s=0.62):
            ax.add_patch(Rectangle((x - s / 2, y - s / 2), s, s, fc="white", ec="#222", lw=LW, zorder=2))

        def rotulo(x, y, txt):
            ax.text(x, y - 0.40, txt, ha="center", va="top", fontsize=FS, linespacing=1.15)

        def conversor(x, y, txt):
            caixa(x, y)
            ax.plot([x - 0.31, x + 0.31], [y - 0.31, y + 0.31], color="#222", lw=0.6, zorder=3)
            ax.text(x - 0.16, y + 0.13, "=", ha="center", va="center", fontsize=7, zorder=3)
            ax.text(x + 0.15, y - 0.15, "~", ha="center", va="center", fontsize=8, zorder=3)
            rotulo(x, y, txt)

        def pv(x, y):
            caixa(x, y)
            ax.plot([x - 0.31, x, x + 0.31], [y + 0.31, y - 0.05, y + 0.31], color="#222", lw=0.6, zorder=3)
            rotulo(x, y, "Módulos PV\n(908,7 kWp)")

        def bateria(x, y):
            caixa(x, y)
            for dx, h in [(-0.15, 0.30), (-0.07, 0.15), (0.03, 0.30), (0.11, 0.15)]:
                ax.plot([x + dx, x + dx], [y - h / 2, y + h / 2], color="#222", lw=0.9, zorder=3)
            rotulo(x, y, "BESS: células LFP\n(500 a 4.500 kWh)")

        def industria(x, y):                          # silhueta simples: telhado em serra, chaminé, janelas
            b, w = y - 0.30, 0.80
            x0 = x - w / 2
            corpo = [[x0, b], [x0 + w, b], [x0 + w, b + 0.42], [x0 + 0.62, b + 0.30], [x0 + 0.62, b + 0.42],
                     [x0 + 0.42, b + 0.30], [x0 + 0.42, b + 0.42], [x0 + 0.22, b + 0.30], [x0 + 0.22, b + 0.62],
                     [x0 + 0.10, b + 0.62], [x0 + 0.10, b + 0.30], [x0, b + 0.30]]
            ax.add_patch(Polygon(corpo, fc="#222", ec="#222", lw=0.5, zorder=2))
            for k in range(4):
                ax.add_patch(Rectangle((x0 + 0.08 + 0.18 * k, b + 0.10), 0.10, 0.08, fc="white", ec="none", zorder=3))
            t = np.linspace(0, 1, 30)
            ax.plot(x0 + 0.16 + 0.22 * t, b + 0.70 + 0.05 * np.sin(2 * np.pi * t), color="#222", lw=1.0, zorder=3)
            rotulo(x, y, "Carga industrial\n(pico de 1.000 kW)")

        def transformador(x, y):
            for dx in (-0.12, 0.12):
                ax.add_patch(Circle((x + dx, y), 0.19, fc="white", ec="#222", lw=LW, zorder=3))
            ax.add_patch(Circle((x - 0.12, y), 0.19, fc="none", ec="#222", lw=LW, zorder=4))
            ax.text(x, y + 0.27, "Transformador\nideal", ha="center", va="bottom", fontsize=FS, linespacing=1.1)

        def fluxo(x0, x1, y, txt, dupla=False):
            ax.annotate("", xy=(x1, y + 0.13), xytext=(x0, y + 0.13), zorder=1,
                        arrowprops=dict(arrowstyle="<|-|>" if dupla else "-|>", lw=0.7, color="#333",
                                        shrinkA=0, shrinkB=0, mutation_scale=7))
            ax.text((x0 + x1) / 2, y + 0.20, txt, ha="center", va="bottom", fontsize=FS + 0.4)

        X1, X2, XB = 0.55, 1.95, 3.75
        yp, yb, yc = 3.0, 1.65, 0.35
        pv(X1, yp); conversor(X2, yp, "Inversor")
        bateria(X1, yb); conversor(X2, yb, "Inversor (PCS,\n550 kW)")
        industria(X1, yc)
        for y in (yp, yb):
            linha(X1 + 0.31, X2 - 0.31, y)
            linha(X2 + 0.31, XB, y)
        linha(X1 + 0.40, XB, yc)
        fluxo(X2 + 0.55, XB - 0.15, yp, "$P_{PV}$")
        fluxo(X2 + 0.55, XB - 0.15, yb, "$r_{disch}$ / $r_{ch}$", dupla=True)
        fluxo(XB - 0.15, X1 + 0.95, yc, "$P_{load}$")
        ax.plot([XB, XB], [yc - 0.30, yp + 0.30], color="black", lw=2.8, solid_capstyle="butt", zorder=2)
        # 380 V: [C4]; A4 de 2,3 a 25 kV: dicionário de dados de [16]
        ax.text(XB, yp + 0.36, "Barramento CA\n380 V trifásico", ha="center", va="bottom", fontsize=FS,
                linespacing=1.1)
        XT, XR = XB + 1.55, XB + 3.15
        linha(XB, XR - 0.55, yb)
        transformador(XT, yb)
        fluxo(XT - 0.40, XB + 0.15, yb, "$P_{grid}$", dupla=True)   # < 0: excesso de PV vai à rede (bloco1_soc l.219)
        ax.text((XT - 0.40 + XB + 0.15) / 2, yb - 0.10, "importação (+)\nexportação (−)", ha="center", va="top",
                fontsize=FS - 0.6, linespacing=1.15)
        ax.add_patch(FancyBboxPatch((XR - 0.78, yb - 0.42), 1.56, 0.84, boxstyle="round,pad=0.02,rounding_size=0.15",
                                    fc="white", ec="#3b5a8a", lw=1.0, zorder=2))
        ax.text(XR, yb, "Rede de\ndistribuição\n(A4: 2,3 a 25 kV)", ha="center", va="center", fontsize=FS,
                zorder=3, linespacing=1.15)
        itens = ["Legenda", "PV – geração fotovoltaica", "BESS – armazenamento em baterias",
                 "PCS – conversor de potência", "→  sentido positivo do fluxo",
                 "↔  fluxo nos dois sentidos"]
        lx, ly = XR + 1.0, yp + 0.45
        alt = 0.27 * len(itens) + 0.1
        ax.add_patch(Rectangle((lx, ly - alt), 2.62, alt, fc="white", ec="#222", lw=0.6, zorder=1))
        for k, t in enumerate(itens):
            ax.text(lx + 0.08, ly - 0.17 - 0.27 * k, t, fontsize=FS - 0.5, va="center",
                    weight="bold" if k == 0 else "normal")
        ax.set_xlim(0, lx + 2.67)
        salvar(fig, "fig1_sistema")


# ---------- Fig. 2: caracterização da carga (no formato de [10], Figs. 1 e 2) ----------
def fig2_carga() -> None:
    """Só a demanda máxima semanal, em uma coluna: o histograma (antigo painel b) saiu em 2026-12-03 —
    não era discutido no texto."""
    b = pd.read_parquet(caminhos.ENTRADA)
    liq = b["P_carga_kW"] - 0.25 * b["P_pv_kW"]
    fig, a = plt.subplots(figsize=(COL1, 1.9))
    dmax = b["P_carga_kW"].resample("W").max()
    lmax = liq.resample("W").max()
    a.plot(dmax.index, dmax, color="black", lw=0.45, label="Sem PV")
    a.plot(lmax.index, lmax, color="#c0392b", lw=0.45, alpha=0.85, label="Com PV (908,7 kWp)")
    a.set_xlim(pd.Timestamp("2016-01-01"), pd.Timestamp("2026-01-01"))
    a.set_ylabel("Demanda máxima semanal (kW)")
    a.yaxis._milhar = True
    a.legend(frameon=False, loc="lower left", ncol=2)
    a.set_xlabel("Ano")
    salvar(fig, "fig2_carga")


# ---------- Fig. 3: fluxograma (Cienfuegos Fig. 5) ----------
def _caixa(ax, x, y, w, h, txt, cor="#dfe6f3"):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.01,rounding_size=0.015",
                                fc=cor, ec="#3b5a8a", lw=0.7))
    ax.text(x, y, txt, ha="center", va="center", fontsize=6.3)


def _losango(ax, x, y, w, h, txt):
    ax.add_patch(Polygon([(x - w / 2, y), (x, y + h / 2), (x + w / 2, y), (x, y - h / 2)], closed=True,
                         fc="#d8ecd2", ec="#4f7f3f", lw=0.7))
    ax.text(x, y, txt, ha="center", va="center", fontsize=6.0)


def _seta(ax, x0, y0, x1, y1, txt=None, lado="right"):
    ax.annotate("", xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle="-|>", lw=0.6, color="#444"))
    if txt:
        ax.text((x0 + x1) / 2 + (0.012 if lado == "right" else -0.012), (y0 + y1) / 2, txt, fontsize=6,
                ha="left" if lado == "right" else "right", va="center", color="#333")


# Números das equações do artigo (Seção III) escritos em cada caixa do fluxograma.
EQ_FIG3 = {"cap": "(16)", "term": "(10)", "cal": "(11)–(12)", "cyc": "(13)–(14)", "soh": "(15)",
           "desc": "(6)", "rec": "(7)", "r4": "(8)–(9)", "soc": "(3)–(5)"}


def fig3_algoritmo() -> None:
    """Fluxograma de uma hora, com a realimentação do SOH na capacidade da hora seguinte."""
    fs = 7.0
    with plt.rc_context({"mathtext.fontset": "stix"}):
        fig, ax = plt.subplots(figsize=(COL2, 6.9))
        _fig2_desenho(fig, ax, fs, EQ_FIG3)
        salvar(fig, "fig3_algoritmo")


def _fig2_desenho(fig, ax, fs: float, eq: dict) -> None:
    ax.set_xlim(-0.03, 1.05)
    ax.set_ylim(0.0, 1.0)
    ax.axis("off")

    def caixa(x, y, w, h, txt, cor="#dfe6f3"):
        ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                                    boxstyle="round,pad=0.006,rounding_size=0.012",
                                    fc=cor, ec="#3b5a8a", lw=0.7, zorder=2))
        ax.text(x, y, txt, ha="center", va="center", fontsize=fs, zorder=3, linespacing=1.35)

    def losango(x, y, w, h, txt):
        ax.add_patch(Polygon([(x - w / 2, y), (x, y + h / 2), (x + w / 2, y), (x, y - h / 2)], closed=True,
                             fc="#d8ecd2", ec="#4f7f3f", lw=0.7, zorder=2))
        ax.text(x, y, txt, ha="center", va="center", fontsize=fs, zorder=3, linespacing=1.3)

    def linha(xs, ys):
        ax.plot(xs, ys, color="#444", lw=0.7, zorder=1, solid_capstyle="butt")

    def seta(x0, y0, x1, y1):
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0), zorder=1,
                    arrowprops=dict(arrowstyle="-|>", lw=0.7, color="#444", shrinkA=0, shrinkB=0))

    def rotulo(x, y, txt, ha="center"):
        ax.text(x, y, txt, ha=ha, va="center", fontsize=fs - 0.5, color="#222", zorder=3,
                bbox=dict(fc="white", ec="none", pad=0.4))

    # entradas e início da hora
    caixa(0.5, 0.960, 0.66, 0.050, "Entradas: carga e geração PV de cada hora (Seção II);\n"
                                   "nível de corte $P_{ps}$ do BESS (Seção III-A)", cor="#eeeeee")
    seta(0.5, 0.935, 0.5, 0.897)
    caixa(0.5, 0.872, 0.50, 0.050, "Início da hora $i$\n" + r"capacidade disponível $E_i = E_{nom}\,SOH_{i-1}/100\,\%$  " + eq["cap"])
    seta(0.5, 0.847, 0.5, 0.818)

    # descarga
    losango(0.5, 0.765, 0.34, 0.105, "$P_{net} > P_{ps}$\ne $SOC_{i-1} > SOC_{min}$ ?")
    caixa(0.11, 0.765, 0.20, 0.105, "Descarga  " + eq["desc"] + "\nmenor valor entre:\nexcesso sobre $P_{ps}$,\nlimite do PCS e\nenergia até $SOC_{min}$",
          cor="#f6e2d6")
    seta(0.33, 0.765, 0.21, 0.765)
    rotulo(0.27, 0.780, "Sim")
    seta(0.5, 0.7125, 0.5, 0.6775)
    rotulo(0.53, 0.695, "Não", ha="left")

    # há espaço para recarregar?
    losango(0.5, 0.635, 0.30, 0.085, "$SOC_{i-1} < SOC_{max}$ ?")
    caixa(0.925, 0.635, 0.12, 0.050, "Sem recarga", cor="#eeeeee")
    seta(0.65, 0.635, 0.865, 0.635)
    rotulo(0.76, 0.650, "Não")
    seta(0.5, 0.5925, 0.5, 0.562)
    rotulo(0.53, 0.583, "Sim", ha="left")
    caixa(0.5, 0.542, 0.30, 0.040, "Regra de recarga  " + eq["rec"])

    # as quatro regras
    xs = [0.27, 0.45, 0.63, 0.81]
    linha([0.5, 0.5], [0.522, 0.507])
    linha([xs[0], xs[-1]], [0.507, 0.507])
    textos = ["Regra 1 – rápida\n\nse $P_{net} < P_{ps}$,\nrecarrega\naté $P_{ps}$",
              "Regra 2 – horário\n\nigual à regra 1,\nsó na janela\n" + r"$t_{ON} \leq t \leq t_{OFF}$",
              "Regra 3 – limiar\n\nse $P_{net} < P_{low}$,\nrecarrega\naté $P_{low}$",
              "Regra 4 – previsão\n\nrecarrega só o\nque falta para\n$E_{pico}$  " + eq["r4"]]
    for x, t in zip(xs, textos):
        seta(x, 0.507, x, 0.487)
        caixa(x, 0.425, 0.165, 0.120, t, cor="#f6e2d6")
        seta(x, 0.365, x, 0.335)

    # coletor do fim da hora: descarga pela esquerda, sem recarga pela direita
    linha([0.11, 0.11], [0.7125, 0.335])
    linha([0.925, 0.925], [0.610, 0.335])
    linha([0.11, 0.925], [0.335, 0.335])
    seta(0.5, 0.335, 0.5, 0.307)
    caixa(0.5, 0.285, 0.44, 0.044, "Fim da hora: rede  (2)  e SOC  " + eq["soc"])
    seta(0.5, 0.263, 0.5, 0.238)
    caixa(0.5, 0.216, 0.44, 0.044, "Temperatura da célula  " + eq["term"])
    seta(0.5, 0.194, 0.5, 0.169)
    caixa(0.5, 0.145, 0.66, 0.048, "Perda por calendário  " + eq["cal"] + "  e por ciclagem  " + eq["cyc"] + "\n"
                                  + r"$\rightarrow$  estado de saúde $SOH_i$  " + eq["soh"], cor="#fbe9b7")
    seta(0.5, 0.121, 0.5, 0.098)

    # fim dos dez anos?
    losango(0.5, 0.055, 0.30, 0.085, "Última hora\ndos dez anos?")
    caixa(0.11, 0.055, 0.20, 0.060, "Resultados\n(Seção IV)", cor="#eeeeee")
    seta(0.35, 0.055, 0.21, 0.055)
    rotulo(0.28, 0.070, "Sim")
    # realimentação: próxima hora com a capacidade reduzida pelo SOH desta hora
    linha([0.65, 1.02], [0.055, 0.055])
    linha([1.02, 1.02], [0.055, 0.872])
    seta(1.02, 0.872, 0.75, 0.872)
    rotulo(0.80, 0.070, "Não: hora $i+1$")
    rotulo(0.885, 0.887, "$SOH_i$ reduz $E_{i+1}$")


# ---------- Fig. 5: nível de corte x capacidade, com os valores (no formato de [10], Fig. 9) ----------
def fig4_nivel(ind: pd.DataFrame) -> None:
    """Nível de cada BESS, com o valor no ponto e, em cinza entre as curvas, a diferença sem PV − com PV."""
    fig, ax = plt.subplots(figsize=(COL1, 2.6))
    r1 = ind[ind.regra == "rapida"]
    curvas = {}
    for f, mk, dy in ((0.0, "s", 5), (0.25, "o", -6)):
        d = r1[r1.fator_pv == f].sort_values("Y_kWh")
        curvas[f] = d.set_index("Y_kWh").linha_kW
        ax.plot(d.Y_kWh, d.linha_kW, marker=mk, ms=3.5, mfc="white", color=COR_CEN[f], label=NOME_CEN[f])
        for y, v in zip(d.Y_kWh, d.linha_kW):
            ax.annotate(f"{v:.0f}", (y, v), textcoords="offset points", xytext=(0, dy), ha="center",
                        va="bottom" if dy > 0 else "top", fontsize=6, color=COR_CEN[f])
    dif = curvas[0.0] - curvas[0.25]
    for y, v in dif.items():
        meio = (curvas[0.0][y] + curvas[0.25][y]) / 2
        ax.text(y + 70, meio, f"Δ{v:.0f}", ha="left", va="center", fontsize=5.4, color="#888", style="italic")
    ax.set_ylabel("Nível de corte de pico (kW)")
    ax.set_xlabel(EIXO_BESS)
    ax.set_ylim(610, 945)
    ax.set_xticks(range(500, 4501, 500))
    ax.set_xlim(300, 4800)
    ax._eixo_banco = True
    ax.legend(frameon=True, fancybox=False, edgecolor="#999", loc="upper right")
    salvar(fig, "fig4_nivel_corte")


# ---------- Fig. 4: bisseção do nível de corte (a mesma figura da Seção 10 do passo a passo) ----------
def fig_bissecao() -> None:
    """Cada nível testado na busca do banco de 1.000 kWh com PV, na ordem: banco novo (aproximação) e
    banco envelhecendo; verde = a regra 1 mantém o nível nos dez anos, vermelho = falha.
    Dados: artigo_bissecao.py (os testes da própria busca de produção)."""
    d = pd.read_csv(DADOS / "bissecao_pv0.25_Y1000.csv")
    final = float(d.nivel_final_kW.iloc[0])
    novo = float(d[(d.banco == "novo") & d.mantem].nivel_kW.min())
    fig, ax = plt.subplots(figsize=(COL1, 2.4))
    for banco, mk, rot in (("novo", "o", "BESS novo"), ("envelhecendo", "s", "BESS envelhecendo")):
        for ok, cor, txt in ((True, "#2e7d32", "mantém"), (False, "#c0392b", "falha")):
            x = d[(d.banco == banco) & (d.mantem == ok)]
            ax.plot(x.teste, x.nivel_kW, mk, ms=3.6, color=cor, mfc=cor if banco == "envelhecendo" else "white",
                    mew=0.9, ls="none", label=f"{rot}: {txt}")
    # as duas retas entram na legenda
    ax.axhline(final, ls="--", color="k", lw=0.7, label="nível final")
    ax.text(d.teste.max() + 0.6, final + 5, f"{final:.0f} kW", va="bottom", ha="left", fontsize=6.2)
    ax.axhline(novo, ls=":", color="#777", lw=0.7, label="aproximação com o BESS novo")
    ax.text(d.teste.max() + 0.6, novo - 6, f"{novo:.0f} kW", va="top", ha="left", fontsize=6.2, color="#555")
    ax.axvline(d[d.banco == "envelhecendo"].teste.min() - 0.5, color="#bbb", lw=0.6)
    ax.set_xlabel("Teste (simulação de dez anos com a regra 1)")
    ax.set_ylabel("Nível testado (kW)")
    ax.set_xticks(range(1, int(d.teste.max()) + 1, 2))
    ax.set_xlim(0.3, d.teste.max() + 3.2)
    ax.set_ylim(330, 910)
    ax.legend(frameon=False, fontsize=5.6, loc="lower right", ncol=2, handlelength=1.8, columnspacing=1.0)
    salvar(fig, "fig_bissecao")


# ---------- Fig. 5: dia de exemplo (Cienfuegos Fig. 6) ----------
DIST_LIMIAR = {0.25: 150.0, 0.0: 100.0}      # regra 3: linha - limiar (regras_recarga.DIST_LIMIAR_KW)
JANELA = {0.25: (9, 13), 0.0: (22, 6)}       # regra 2: janela (regras_recarga.JANELA_H)


def _rotular_soc(ax, h: np.ndarray, soc: np.ndarray) -> None:
    """Menor SOC do dia e o SOC cheio que vem depois dele (o de antes, se a bateria não volta a encher no
    mesmo dia: regra 2 com PV, regra 4 sem PV). São os valores que o texto da Seção IV-B cita."""
    i0 = int(np.argmin(soc))
    depois = soc[i0:]
    if depois.max() - soc[i0] >= 0.05:
        i1 = i0 + int(np.argmax(depois >= depois.max() - 0.005))
    else:
        i1 = int(np.argmax(soc[:i0 + 1]))
    for i, va, dy in ((i0, "top", -2.5), (i1, "bottom", 2.5)):
        ha = "left" if h[i] < 2 else "right" if h[i] > 22 else "center"     # longe das bordas do painel
        ax.annotate(_virg(soc[i], 2), (h[i], soc[i]), textcoords="offset points", xytext=(0, dy),
                    ha=ha, va=va, fontsize=5, color="#c45a1c")


def fig5_dia(ind: pd.DataFrame) -> None:
    """Mesmo dia nos dois cenários: coluna esquerda com PV, direita sem PV."""
    fig, axs = plt.subplots(4, 2, figsize=(COL2, 6.2), sharex=True)
    for j, f in enumerate((0.25, 0.0)):
        caso = CASO[f]
        linha = float(ind[(ind.caso == caso) & (ind.regra == "rapida")].linha_kW.iloc[0])
        for i, regra in enumerate(REGRAS):
            ax = axs[i, j]
            tr = pd.read_parquet(GRADE / regra / f"{caso}.parquet").set_index("timestamp")
            d = tr.loc[DIA]
            h = np.arange(len(d)) + 0.5
            liq = d["P_carga_kW"] - d["P_pv_kW"]
            l1, = ax.plot(h, liq, color="#4a90d9", lw=0.9, label="Carga líquida sem bateria")
            l2, = ax.plot(h, d["P_grid_kW"], color="#1f4e9c", lw=1.6, ls="--", label="Rede com bateria")
            l4 = ax.axhline(linha, color="#777", ls=":", lw=0.8, label="Nível, limiar e janela")
            # números pequenos dos pontos citados no texto
            ax.text(0.3, linha - 12, f"nível {linha:.0f} kW", ha="left", va="top", fontsize=5, color="#555")
            if regra == "limiar":
                ax.axhline(linha - DIST_LIMIAR[f], color="#777", ls=":", lw=0.8)
                ax.text(0.3, linha - DIST_LIMIAR[f] - 12, f"limiar {linha - DIST_LIMIAR[f]:.0f} kW", ha="left",
                        va="top", fontsize=5, color="#555")
            if regra == "horario":
                t_on, t_off = JANELA[f]
                for t in (t_on, t_off + 1):
                    ax.axvline(t, color="#777", ls=":", lw=0.8)
            if i == 0:
                k = int(np.argmax(liq.to_numpy()))
                ax.annotate(f"{liq.iloc[k]:.0f} kW", (h[k], liq.iloc[k]), textcoords="offset points",
                            xytext=(0, 2), ha="center", va="bottom", fontsize=5, color="#4a90d9")
            if j == 0:
                ax.set_ylabel("Potência (kW)")
            ax.set_title(f"{'abcdefgh'[2 * i + j]}) {NOME[regra]}, {NOME_CEN[f].replace("Com", "com").replace("Sem", "sem")}", fontsize=7.5)
            ax.set_ylim(ax.get_ylim()[0], max(ax.get_ylim()[1], 1090))
            a2 = ax.twinx()
            l3, = a2.plot(h, d["SOC_pu"], color="#e6732e", ls=(0, (1, 1)), lw=1.4, label="SOC da bateria")
            a2.set_ylim(0, 1)
            _rotular_soc(a2, h, d["SOC_pu"].to_numpy())
            if j == 1:
                a2.set_ylabel("SOC (p.u.)", color="#e6732e")
            a2.tick_params(axis="y", colors="#e6732e")
        axs[-1, j].set_xlabel("Hora do dia")
        axs[-1, j].set_xticks(range(0, 25, 3))
        axs[-1, j].set_xlim(0, 24)
    fig.legend(handles=[l1, l2, l3, l4], loc="upper center", ncol=4, frameon=True, fancybox=False,
               edgecolor="#999", bbox_to_anchor=(0.5, 1.02))
    fig.tight_layout(rect=(0, 0, 1, 0.98))
    salvar(fig, "fig5_dia_exemplo")


# ---------- Fig. 6: SOH ao longo dos anos (Collath Fig. 4) ----------
def fig6_soh_tempo() -> None:
    fig, axs = plt.subplots(1, 2, figsize=(COL2, 2.3), sharey=True, gridspec_kw={"wspace": 0.25})
    for ax, f in zip(axs, (0.25, 0.0)):
        s = pd.read_csv(DADOS / f"soh_horario_{CASO[f]}.csv", parse_dates=["timestamp"])
        anos = (s.timestamp - s.timestamp.iloc[0]).dt.total_seconds() / 86400 / 365.25
        for regra in REGRAS:
            ax.plot(anos, s[regra], color=COR_REGRA[regra], label=CURTO[regra],
                    ls={"rapida": "-", "horario": "--", "limiar": "-.", "previsao": ":"}[regra],
                    lw=1.4 if regra == "previsao" else 1.0)
            ax.plot(anos.iloc[-1], s[regra].iloc[-1], "o", ms=2.5, mfc="white", color=COR_REGRA[regra])
        fins = sorted(((s[r].iloc[-1], r) for r in REGRAS), reverse=True)
        ax.annotate(f"{fins[0][0]:.1f} %".replace(".", ","), (10, fins[0][0]), xytext=(4, 0),
                    textcoords="offset points", ha="left", va="center", fontsize=6.5,
                    color=COR_REGRA[fins[0][1]], annotation_clip=False)
        bx = [v for v, _ in fins[1:]]
        ax.annotate(f"{min(bx):.1f}–\n{max(bx):.1f} %".replace(".", ","), (10, (min(bx) + max(bx)) / 2),
                    xytext=(4, 0), textcoords="offset points", ha="left", va="center", fontsize=6.5,
                    annotation_clip=False)
        ax.set_xlim(0, 10)
        ax.set_ylim(79, 100.5)
        ax.set_xlabel("Tempo (anos)")
        ax.set_title(f"{'ab'[(0.25, 0.0).index(f)]}) {NOME_CEN[f]}, BESS de 1.000 kWh", loc="left")
        ax.grid(False)
    axs[0].set_ylabel("SOH (%)")
    axs[1].legend(frameon=True, fancybox=False, edgecolor="#999", loc="upper right")
    salvar(fig, "fig6_soh_tempo")


# ---------- Fig. 8: SOH final x capacidade, com os valores (no formato de [10], Fig. 10) ----------
def _virg(v: float, casas: int = 1) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def fig7_soh_capacidade(ind: pd.DataFrame) -> None:
    """Um painel por cenário. A regra 4 tem o valor acima do marcador; as regras 1 a 3, que ficam a
    menos de 1,2 ponto entre si, têm os três valores empilhados abaixo, na cor de cada regra."""
    fig, axs = plt.subplots(1, 2, figsize=(COL2, 2.9), sharey=True, gridspec_kw={"wspace": 0.06})
    for ax, f in zip(axs, (0.25, 0.0)):
        for regra in REGRAS:
            d = ind[(ind.fator_pv == f) & (ind.regra == regra)].sort_values("Y_kWh")
            ax.plot(d.Y_kWh, d.SOH_pct, color=COR_REGRA[regra], marker=MARCA[regra], ms=3.4,
                    mfc="white" if MARCA[regra] != "+" else COR_REGRA[regra], lw=0.8,
                    ls="-" if regra == "previsao" else ":", label=NOME[regra])
        for y in sorted(ind.Y_kWh.unique()):
            v = {r: float(ind[(ind.fator_pv == f) & (ind.regra == r) & (ind.Y_kWh == y)].SOH_pct.iloc[0])
                 for r in REGRAS}
            ax.annotate(_virg(v["previsao"]), (y, v["previsao"]), textcoords="offset points", xytext=(0, 4),
                        ha="center", va="bottom", fontsize=5.6, color=COR_REGRA["previsao"])
            base = min(v["rapida"], v["horario"], v["limiar"])
            for k, r in enumerate(sorted(("rapida", "horario", "limiar"), key=lambda r: -v[r])):
                ax.annotate(_virg(v[r]), (y, base), textcoords="offset points", xytext=(0, -5 - 6.2 * k),
                            ha="center", va="top", fontsize=5.4, color=COR_REGRA[r])
        ax.set_xlabel(EIXO_BESS)
        ax.set_xticks(range(500, 4501, 1000))
        ax.set_xlim(250, 4750)
        ax.set_ylim(77.6, 88.4)
        ax._eixo_banco = True
        ax.set_title(f"{'ab'[(0.25, 0.0).index(f)]}) {NOME_CEN[f]}", loc="left")
    axs[0].set_ylabel("SOH após 10 anos (%)")
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, ncol=4, frameon=True, fancybox=False, edgecolor="#999", fontsize=6.4,
               loc="upper center", bbox_to_anchor=(0.5, 1.06))
    salvar(fig, "fig7_soh_capacidade")


# ---------- Fig. 9: indicadores por capacidade, quatro regras ----------
def _rotular_regras(ax, xs, series: dict, casas: int, fs: float = 4.5, passo: float = 5.0) -> None:
    """Número de cada regra em cada ponto, no esquema da Fig. 8 do artigo.
    Em cada capacidade, os valores são separados no maior intervalo entre eles: o grupo de cima leva os
    números acima do maior valor e o de baixo, abaixo do menor, na ordem dos valores e na cor da regra.
    Se as quatro regras estão juntas (intervalo < 8 % da faixa do painel), vão todas abaixo."""
    tudo = np.concatenate([np.asarray(v, float) for v in series.values()])
    faixa = float(tudo.max() - tudo.min()) or 1.0
    extremos = []                                     # (valor, deslocamento em pontos), p/ ajustar o eixo
    for k, x in enumerate(xs):
        v = sorted(((float(series[r][k]), r) for r in series), reverse=True)
        gaps = [v[i][0] - v[i + 1][0] for i in range(len(v) - 1)]
        corte = int(np.argmax(gaps)) + 1 if max(gaps) >= 0.08 * faixa else len(v)
        cima, baixo = v[:corte], v[corte:]
        if not baixo:                                 # um grupo só: tudo abaixo
            cima, baixo = [], v
        for n, (val, r) in enumerate(reversed(cima)):  # o mais alto fica em cima
            dy = 2.5 + passo * n
            ax.annotate(_virg(val, casas), (x, cima[0][0]), textcoords="offset points", xytext=(0, dy),
                        ha="center", va="bottom", fontsize=fs, color=COR_REGRA[r])
            extremos.append((cima[0][0], dy + fs))
        for n, (val, r) in enumerate(baixo):
            dy = -2.5 - passo * n
            ax.annotate(_virg(val, casas), (x, baixo[-1][0]), textcoords="offset points", xytext=(0, dy),
                        ha="center", va="top", fontsize=fs, color=COR_REGRA[r])
            extremos.append((baixo[-1][0], dy - fs))
    # eixo y com espaço para os números: resolve hi = v + d*(hi - lo)/h_pts por ponto fixo
    fig = ax.figure
    h_pts = ax.get_position().height * fig.get_figheight() * 72
    lo, hi = float(tudo.min()), float(tudo.max())
    for _ in range(20):
        esc = (hi - lo) / h_pts
        hi = max([float(tudo.max())] + [v + d * esc for v, d in extremos if d > 0]) + 1.5 * esc
        lo = min([float(tudo.min())] + [v + d * esc for v, d in extremos if d < 0]) - 1.5 * esc
    ax.set_ylim(lo, hi)


def fig8_banco(ind: pd.DataFrame) -> None:
    """Quatro regras, uma coluna por cenário e
    uma linha por indicador; as letras a)–d) seguem os indicadores, como no texto."""
    ind = ind.assign(frac_cal=100 * ind.Q_cal_pct / (ind.Q_cal_pct + ind.Q_cyc_pct))
    paineis = (("frac_cal", "Calendário na\nperda total (%)", 0),
               ("Q_cyc_pct", "Perda por\nciclagem (%)", 1),
               ("FEC_ano", "Ciclos equivalentes\npor ano", 0),
               ("SOC_medio", "SOC médio", 2))
    fig, axs = plt.subplots(4, 2, figsize=(COL2, 6.6), sharex=True,
                            gridspec_kw={"hspace": 0.12, "wspace": 0.16})
    for i, ((col, rot, casas), letra) in enumerate(zip(paineis, "abcd")):
        for j, f in enumerate((0.25, 0.0)):
            ax = axs[i, j]
            series = {}
            for regra in REGRAS:
                d = ind[(ind.fator_pv == f) & (ind.regra == regra)].sort_values("Y_kWh")
                ax.plot(d.Y_kWh, d[col], color=COR_REGRA[regra], marker=MARCA[regra], ms=2.8,
                        mfc="white" if MARCA[regra] != "+" else COR_REGRA[regra], lw=0.8,
                        ls="-" if regra == "previsao" else ":", label=NOME[regra])
                series[regra] = d[col].to_numpy()
                xs = d.Y_kWh.to_numpy()
            _rotular_regras(ax, xs, series, casas)
            ax.set_title(f"{letra}) {NOME_CEN[f]}", loc="left", fontsize=7, pad=2)
            if j == 0:
                ax.set_ylabel(rot, fontsize=7)
            ax._eixo_banco = True
            ax.set_xlim(200, 4800)
            ax.set_xticks(range(500, 4501, 1000))
    for ax in axs[-1]:
        ax.set_xlabel(EIXO_BESS)
    h, l = axs[0, 0].get_legend_handles_labels()
    fig.legend(h, l, ncol=4, frameon=True, fancybox=False, edgecolor="#999", fontsize=6.4,
               loc="upper center", bbox_to_anchor=(0.5, 0.935))
    salvar(fig, "fig8_banco")


# ---------- Fig. 9: horas por estado da bateria, banco de 1.000 kWh ----------
def fig9_estados() -> None:
    """Horas por estado nos nove BESS, em áreas empilhadas. Números nas pontas (500 e 4.500 kWh) das faixas com 6 % das horas ou mais."""
    e = pd.read_csv(DADOS / "estados.csv")
    partes = (("frac_descarga", "Descarregando", "#e6732e"),
              ("frac_recarga", "Recarregando", "#4a90d9"),
              ("frac_parada_soc_alto", "Parada, SOC ≥ 0,7", "#555555"),
              ("frac_parada_soc_meio", "Parada, 0,3 ≤ SOC < 0,7", "#aaaaaa"),
              ("frac_parada_soc_baixo", "Parada, SOC < 0,3", "#3a8f3a"))
    escuro = ("#555555", "#3a8f3a", "#e6732e", "#4a90d9")
    fig, axs = plt.subplots(2, 4, figsize=(COL2, 3.5), sharex=True, sharey=True,
                            gridspec_kw={"hspace": 0.22, "wspace": 0.22})
    for i, f in enumerate((0.25, 0.0)):
        for j, regra in enumerate(REGRAS):
            ax = axs[i, j]
            d = e[(np.isclose(e.fator_pv, f)) & (e.regra == regra)].sort_values("Y_kWh")
            x = d.Y_kWh.to_numpy()
            ys = [100 * d[c].to_numpy() for c, _, _ in partes]
            ax.stackplot(x, ys, colors=[c for _, _, c in partes], labels=[r for _, r, _ in partes], lw=0)
            base = np.zeros_like(x, dtype=float)
            for y, (_, _, cor) in zip(ys, partes):
                for k, ha, dx in ((0, "left", 60), (-1, "right", -60)):
                    if y[k] >= 6:
                        ax.text(x[k] + dx, base[k] + y[k] / 2, f"{y[k]:.0f}", ha=ha, va="center",
                                fontsize=5, color="white" if cor in escuro else "black")
                base = base + y
            ax.set_xlim(x[0], x[-1])
            ax.set_ylim(0, 100)
            cen = NOME_CEN[f].replace("Com", "com").replace("Sem", "sem")
            ax.set_title(f"{'abcdefgh'[4 * i + j]}) {CURTO[regra]}, {cen}", loc="left", fontsize=6.6, pad=2)
            ax._eixo_banco = True
            ax.set_xticks([500, 2500, 4500])
            ax.tick_params(axis="x", labelsize=5.6)
        axs[i, 0].set_ylabel("Horas dos dez anos (%)", fontsize=6.6)
    for ax in axs[-1]:
        ax.set_xlabel("BESS (kWh)", fontsize=6.6)
    h, l = axs[0, 0].get_legend_handles_labels()
    fig.legend(h, l, ncol=5, frameon=False, fontsize=5.8, loc="upper center", bbox_to_anchor=(0.5, 1.0),
               handlelength=1.2, columnspacing=0.9)
    salvar(fig, "fig9_estados")


# ---------- Fig. 11: taxa C dos meios ciclos e aquecimento da célula, 72 casos  ----------
def _pct(v: float) -> str:
    return "<0,1" if 0 < v < 0.05 else _virg(v)


def fig11_taxa_c_temperatura() -> None:
    """a) meios ciclos por faixa de taxa C; b) horas por faixa de aquecimento T_cel - T_amb. Soma dos 36
    casos de cada cenário (quatro regras x nove BESS). Faixas: escolha de apresentação."""
    t = pd.read_csv(DADOS / "taxa_c_temperatura.csv")
    plt.rcParams["mathtext.fontset"] = "stix"           # T e T_amb na mesma letra do texto
    rot_c = ["< 0,05", "0,05–0,1", "0,1–0,2", "0,2–0,5", "≥ 0,5"]
    rot_t = ["< 0,01", "0,01–0,1", "0,1–0,5", "0,5–1", "≥ 1"]
    fig, axs = plt.subplots(1, 2, figsize=(COL2, 2.3), gridspec_kw={"wspace": 0.22})
    for ax, pref, rot, xl, letra in ((axs[0], "meios_C_", rot_c, "Taxa C média do meio ciclo (h$^{-1}$)", "a)"),
                                     (axs[1], "horas_dT_", rot_t, r"Aquecimento da célula, $T - T_{\mathrm{amb}}$ (K)", "b)")):
        x = np.arange(len(rot))
        w = 0.38
        for dx, f in ((-w / 2, 0.25), (w / 2, 0.0)):
            r = t[np.isclose(t.fator_pv, f)].iloc[0]
            v = [100 * r[f"{pref}{k}"] for k in range(len(rot))]
            ax.bar(x + dx, v, width=w, color=COR_CEN[f], label=NOME_CEN[f])
            for xi, vi in zip(x + dx, v):
                ax.text(xi, vi + 1.5, _pct(vi), ha="center", va="bottom", fontsize=5.2)
        ax.set_xticks(x)
        ax.set_xticklabels(rot, fontsize=6.4)
        ax.set_ylim(0, 108)
        ax.set_xlabel(xl)
        ax.set_title(letra, loc="left")
    axs[0].set_ylabel("Meios ciclos (%)")
    axs[1].set_ylabel("Horas dos dez anos (%)")
    axs[0].legend(frameon=False, fontsize=6.4, loc="upper right")
    salvar(fig, "fig11_taxa_c_temperatura")


def main() -> None:
    for antiga in list(FIG.glob("fig*.png")) + list(FIG.glob("fig*.svg")):   # numeração antiga fora
        antiga.unlink()
    ind = pd.read_csv(DADOS / "indicadores.csv")
    fig1_sistema()
    fig2_carga()
    fig3_algoritmo()
    fig_bissecao()
    fig4_nivel(ind)
    fig5_dia(ind)
    fig6_soh_tempo()
    fig7_soh_capacidade(ind)
    fig8_banco(ind)
    fig9_estados()
    fig11_taxa_c_temperatura()


if __name__ == "__main__":
    main()
