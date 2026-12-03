"""
relatorio.py - roda as células de passo_a_passo.py fora do VSCode interativo e abre o resultado no navegador.

É o que o botão Run (triângulo) dos arquivos de modelo/ chama. Uso também pelo terminal, na raiz do pacote:
    python -m passo_a_passo.relatorio 6          só a Seção 6
    python -m passo_a_passo.relatorio 2 3        Seções 2 e 3
    python -m passo_a_passo.relatorio tudo       tudo, inclusive refazer os 72 casos (demora)
Opção --nao-abrir: só grava o HTML em saida/passo_a_passo/.
"""
from __future__ import annotations

import contextlib
import html
import io
import os
import re
import sys
import time
import traceback
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
ARQ = Path(__file__).resolve().parent / "passo_a_passo.py"
DESTINO = RAIZ / "saida" / "passo_a_passo"


def celulas() -> list[dict]:
    """Células do arquivo: {tipo, id, secao, titulo, texto, demorado}."""
    out, secao = [], "0"
    for parte in re.split(r"(?m)^# %% ", ARQ.read_text(encoding="utf-8"))[1:]:
        tit, corpo = (parte.split("\n", 1) + [""])[:2]
        if tit.startswith("[markdown]"):
            txt = "\n".join(re.sub(r"^# ?", "", x) for x in corpo.split("\n") if x.startswith("#"))
            m = re.match(r"#+ (?:Seção )?(\d+)", txt)
            secao = m[1] if m else secao
            out.append({"tipo": "md", "id": "", "secao": secao, "titulo": "", "texto": txt, "demorado": False})
        else:
            m = re.match(r"\[(\d+)\.([\w]+)\]\s*(.*)", tit)
            if not m:
                raise ValueError(f"célula sem [seção.número]: {tit}")
            secao = m[1]
            out.append({"tipo": "cod", "id": f"{m[1]}.{m[2]}", "secao": m[1], "titulo": m[3], "texto": corpo,
                        "demorado": "(demorado)" in m[3]})
    return out


def _md(t: str) -> str:
    """Markdown simples: títulos, listas, tabelas, negrito e código."""
    inl = lambda s: re.sub(r"`([^`]+)`", r"<code>\1</code>", re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", html.escape(s, quote=False)))  # noqa: E731
    o, lista, tab = [], None, []

    def fecha():
        nonlocal lista, tab
        if lista:
            o.append(f"</{lista}>")
        if tab:
            lin = [x for x in tab if not re.fullmatch(r"\|[\s\-|:]+\|", x)]
            o.append("<table>" + "".join("<tr>" + "".join(f"<{'th' if k == 0 else 'td'}>{inl(c.strip())}</{'th' if k == 0 else 'td'}>"
                                         for c in x.strip("|").split("|")) + "</tr>" for k, x in enumerate(lin)) + "</table>")
        lista, tab = None, []
    for x in t.split("\n"):
        if x.startswith("|"):
            tab.append(x)
            continue
        m = re.match(r"(#+) (.*)", x)
        li = re.match(r"\s*(?:(\d+)\.|-) (.*)", x)
        if li and not m:
            tipo = "ol" if li[1] else "ul"
            if tab or lista != tipo:
                fecha()
                o.append(f"<{tipo}>")
                lista = tipo
            o.append(f"<li>{inl(li[2])}</li>")
            continue
        fecha()
        if m:
            n = min(len(m[1]) + 1, 4)
            o.append(f"<h{n}>{inl(m[2])}</h{n}>")
        elif x.strip():
            o.append(f"<p>{inl(x)}</p>")
    fecha()
    return "".join(o)


CSS = """body{font:15px/1.45 system-ui,Segoe UI,sans-serif;max-width:1050px;margin:0 auto;padding:16px;background:#fff;color:#1b1f24}
h2{border-top:3px solid #1f4e9c;padding-top:14px;margin-top:40px}table{border-collapse:collapse}td,th{border-bottom:1px solid #8884;padding:3px 8px;text-align:left;vertical-align:top}
.cel{border:1px solid #8885;border-radius:8px;padding:10px 14px;margin:12px 0;overflow-x:auto}.cel h3{margin:.1em 0 .4em}pre{overflow-x:auto;background:#8881;padding:6px;border-radius:6px}
pre.s{white-space:pre-wrap}.ok{color:#1a7f37}.ruim{color:#c0392b;font-weight:700}.ach{color:#b36b00;font-weight:700}nav a{margin-right:10px}summary{cursor:pointer}code{background:#8882;padding:0 3px;border-radius:3px}
@media(prefers-color-scheme:dark){body{background:#12161b;color:#e6e9ee}.ok{color:#56d364}.ruim{color:#ff7b72}.ach{color:#e3a94b}a{color:#7ab8e0}}"""


def _texto_html(t: str) -> str:
    def cor(x):
        c = "ok" if x.startswith("OK ") else "ruim" if x.startswith("DIFERENTE") else "ach" if x.startswith("ACHADO") else ""
        return f'<span class="{c}">{html.escape(x)}</span>' if c else html.escape(x)
    return '<pre class="s">' + "\n".join(cor(x) for x in t.rstrip("\n").split("\n")) + "</pre>" if t.strip() else ""


class _Escreve(io.TextIOBase):
    """stdout que guarda o texto na mesma fila das figuras, na ordem em que saem."""

    def __init__(self, fila, eco):
        self.fila, self.eco = fila, eco

    def write(self, s):
        if self.fila and self.fila[-1][0] == "txt":
            self.fila[-1] = ("txt", self.fila[-1][1] + s)
        else:
            self.fila.append(("txt", s))
        self.eco.write(s)
        return len(s)

    def flush(self):
        self.eco.flush()


def rodar(secoes, tudo: bool = False, eco=None) -> tuple[str, dict]:
    """Executa a célula [0.0] e as seções pedidas. Devolve (html, contagem)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from passo_a_passo import apoio
    eco = eco or sys.stdout
    cont = {"OK": 0, "DIFERENTE": 0, "ACHADO": 0, "erro": 0}
    ns: dict = {"__name__": "passo_a_passo_relatorio", "__file__": str(ARQ)}
    partes, indice, resumo, t_ini = [], [], [], time.time()
    antes = plt.show
    try:
        for c in celulas():
            if c["tipo"] == "md":
                if c["secao"] in secoes:
                    m = re.search(r"(?m)^#+ (.*)", c["texto"])
                    if m and re.match(r"#+ Seção", c["texto"]):
                        indice.append((c["secao"], m[1]))
                        partes.append(f'<a id="s{c["secao"]}"></a>')
                    partes.append(_md(c["texto"]))
                continue
            if c["secao"] not in secoes and c["id"] != "0.0":
                continue
            if c["demorado"] and not tudo:
                partes.append(f'<div class="cel"><h3>[{c["id"]}] {html.escape(c["titulo"])}</h3><p>Pulada aqui porque demora. '
                              'Rode a célula no VSCode, ou RODAR_TUDO.py.</p></div>')
                continue
            fila: list = []
            apoio.COLETOR = fila
            plt.show = lambda *a, **k: fila.append(("html", apoio.fig_para_html()))
            eco.write(f"\n== [{c['id']}] {c['titulo']}\n")
            t0 = time.time()
            with contextlib.redirect_stdout(_Escreve(fila, eco)):
                try:
                    exec(compile(c["texto"], f"passo_a_passo.py [{c['id']}]", "exec"), ns)
                except Exception:  # noqa: BLE001  (o erro aparece no relatório e a execução segue)
                    cont["erro"] += 1
                    print("ERRO nesta célula:\n" + traceback.format_exc(limit=-3))
            txt = "\n".join(x[1] for x in fila if x[0] == "txt")
            aqui = {k: len(re.findall(rf"(?m)^{k} ", txt)) for k in ("OK", "DIFERENTE", "ACHADO")}
            aqui["erro"] = int("ERRO nesta célula:" in txt)
            if c["id"] != "0.0" or "0" in secoes:            # a célula [0.0] só prepara; não conta como conferência
                for k in ("OK", "DIFERENTE", "ACHADO"):
                    cont[k] += aqui[k]
            if any(aqui.values()) and (c["id"] != "0.0" or "0" in secoes):
                resumo.append((c["id"], c["titulo"], aqui))
            if c["id"] == "0.0" and "0" not in secoes:
                continue
            saida = "".join(_texto_html(v) if t == "txt" else v for t, v in fila)
            partes.append(f'<a id="c{c["id"]}"></a><div class="cel"><h3>[{c["id"]}] {html.escape(c["titulo"])}</h3>'
                          f'<details><summary>código desta célula ({time.time() - t0:.0f} s)</summary><pre>{html.escape(c["texto"].strip())}</pre></details>{saida}</div>')
    finally:
        plt.show = antes
        apoio.COLETOR = None
    res = (f'<p><b class="ok">{cont["OK"]} OK</b> · <b class="{"ruim" if cont["DIFERENTE"] else ""}">{cont["DIFERENTE"]} DIFERENTE</b> · '
           f'<b class="{"ach" if cont["ACHADO"] else ""}">{cont["ACHADO"]} ACHADO</b> · <b class="{"ruim" if cont["erro"] else ""}">{cont["erro"]} erro</b> · '
           f'{time.time() - t_ini:.0f} s · {time.strftime("%d/%m/%Y %H:%M")}</p>')
    linhas = "".join(f'<tr><td><a href="#c{i}">[{i}]</a></td><td>{html.escape(t)}</td><td class="ok">{a["OK"]}</td>'
                     f'<td class="{"ruim" if a["DIFERENTE"] + a["erro"] else ""}">{a["DIFERENTE"] + a["erro"]}</td><td class="{"ach" if a["ACHADO"] else ""}">{a["ACHADO"]}</td></tr>' for i, t, a in resumo)
    res += f'<details open><summary><b>Resumo, célula por célula</b></summary><table><tr><th>Célula</th><th>O que confere</th><th>OK</th><th>DIFERENTE</th><th>ACHADO</th></tr>{linhas}</table></details>'
    nav = "<nav>" + "".join(f'<a href="#s{s}">{html.escape(t)}</a><br>' for s, t in indice) + "</nav>"
    return (f'<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f'<title>Passo a passo do modelo</title><style>{CSS}</style><h1>Passo a passo do modelo</h1>{res}{nav}{"".join(partes)}</html>'), cont


def abrir(*secoes: str, tudo: bool = False, navegador: bool = True) -> dict:
    """Roda as seções, grava o HTML em saida/passo_a_passo/ e abre no navegador."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    todas = list(dict.fromkeys(c["secao"] for c in celulas()))
    quais = todas if tudo or not secoes else [str(s) for s in secoes]
    if not set(quais) <= set(todas):
        raise SystemExit(f"seções existentes: {', '.join(todas)}")
    h, cont = rodar(quais, tudo)
    DESTINO.mkdir(parents=True, exist_ok=True)
    arq = DESTINO / ("tudo.html" if quais == todas else "secao_" + "_".join(quais) + ".html")
    arq.write_text(h, encoding="utf-8")
    print(f"\n{cont['OK']} OK, {cont['DIFERENTE']} DIFERENTE, {cont['ACHADO']} ACHADO, {cont['erro']} erro\nRelatório: {arq}")
    if navegador and not os.environ.get("PASSO_SEM_NAVEGADOR"):
        webbrowser.open(arq.as_uri())
    return cont


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    abrir(*[x for x in a if x != "tudo"], tudo="tudo" in a, navegador="--nao-abrir" not in sys.argv)
