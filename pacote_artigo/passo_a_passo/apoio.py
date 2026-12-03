"""
apoio.py - ferramentas de exibição do passo a passo. Não há conta de modelo aqui.

O passo a passo nunca copia o código do modelo: ele chama as funções de `modelo/` e mostra
    codigo(f)            o código da função, como está no arquivo;
    rastro(f, ...)       a função rodando, linha por linha, com o valor que cada linha deu;
    captura(f, ...)      as variáveis internas da função no fim da conta;
    eq(n)                a equação (n) do artigo, em imagem;
    ponte([...])         a tradução: símbolo do artigo -> nome no código;
    fonte(ref, pág.)     o recorte do PDF da fonte (só onde os PDFs estão: fora do pacote vira texto);
    confere(...)         compara o código com a conta feita à parte: OK ou DIFERENTE.
"""
from __future__ import annotations

import ast
import base64
import html
import inspect
import io
import subprocess
import sys
import textwrap
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
EQUACOES = Path(__file__).resolve().parent / "equacoes"

COLETOR: list | None = None       # o relatório HTML põe aqui uma lista; None = VSCode ou terminal


def no_ipython() -> bool:
    try:
        from IPython import get_ipython
        return get_ipython() is not None
    except ImportError:
        return False


def _sai(h: str, texto: str = "") -> None:
    if COLETOR is not None:
        sys.stdout.flush()
        COLETOR.append(("html", h))
    elif no_ipython():
        from IPython.display import HTML, display
        display(HTML(h))
    elif texto:
        print(texto)


def imagem(caminho, largura: int = 640, titulo: str = "") -> None:
    """Mostra um PNG do disco."""
    caminho = Path(caminho)
    if not caminho.exists():
        print("(imagem não encontrada:", caminho, ")")
        return
    b = base64.b64encode(caminho.read_bytes()).decode()
    _sai(f'{"<div><b>" + html.escape(titulo) + "</b></div>" if titulo else ""}'
         f'<img src="data:image/png;base64,{b}" style="max-width:min(100%,{largura}px);background:#fff;padding:4px">',
         f"[imagem] {caminho}")


def eq(*numeros) -> None:
    """Equações do artigo, em imagem (recortadas do PDF do artigo)."""
    for n in numeros:
        imagem(EQUACOES / f"eq{int(n):02d}.png", 460, f"Artigo, eq. ({n})")


def ponte(linhas, titulo="Tradução: do artigo para o código") -> None:
    """linhas = [(símbolo no artigo, nome no código, o que é), ...]"""
    tabela(pd.DataFrame(linhas, columns=["No artigo", "No código", "O que é"]), titulo=titulo, indice=False)


def tabela(df, casas: int | None = None, titulo: str = "", indice: bool = True, maximo: int = 60) -> None:
    d = df.to_frame() if isinstance(df, pd.Series) else df
    if len(d) > maximo:
        titulo += f" (primeiras {maximo} de {len(d)} linhas)"
        d = d.head(maximo)
    ff = (lambda x: f"{x:,.{casas}f}") if casas is not None else (lambda x: f"{x:.6g}")
    h = d.to_html(index=indice, float_format=ff, border=0, escape=True)
    h = h.replace("<table", '<table style="border-collapse:collapse;font-size:12px"').replace(
        "<td>", '<td style="padding:2px 8px;border-bottom:1px solid #8884;text-align:left">').replace(
        "<th>", '<th style="padding:2px 8px;border-bottom:1px solid #888;text-align:left">')
    _sai((f"<div><b>{html.escape(titulo)}</b></div>" if titulo else "") + f'<div style="overflow-x:auto">{h}</div>',
         (titulo + "\n" if titulo else "") + d.to_string(index=indice, float_format=ff))


def _onde(f) -> str:
    arq = Path(inspect.getsourcefile(f)).resolve()
    try:
        arq = arq.relative_to(RAIZ)
    except ValueError:
        pass
    return f"{arq.as_posix()}, linha {inspect.getsourcelines(f)[1]}"


def codigo(*funcoes) -> None:
    """Mostra o código das funções, como está em modelo/, com o número da linha do arquivo."""
    for f in funcoes:
        linhas, ini = inspect.getsourcelines(f)
        corpo = "".join(f'<span style="opacity:.5">{ini + k:4d}  </span>'
                        + (f'<b>{html.escape(x)}</b>' if "Eq. (" in x or "PASSO" in x else html.escape(x))
                        for k, x in enumerate(linhas))
        _sai(f'<details open><summary><b>Código: {_onde(f)}</b></summary>'
             f'<pre style="font-size:12px;overflow-x:auto;white-space:pre">{corpo}</pre></details>',
             f"--- {_onde(f)}\n" + "".join(f"{ini + k:4d}  {x}" for k, x in enumerate(linhas)))


def _escalar(v) -> bool:
    return isinstance(v, (bool, int, float, str, np.generic)) or v is None


def _fmt(v) -> str:
    if isinstance(v, (float, np.floating)):
        return f"{float(v):.8g}"
    return repr(v.item() if isinstance(v, np.generic) else v)


def _comandos(f):
    """Linha do arquivo -> (primeira linha, texto) do comando a que ela pertence."""
    linhas, ini = inspect.getsourcelines(f)
    arv = ast.parse(textwrap.dedent("".join(linhas)))
    mapa = {}
    for no in ast.walk(arv):
        if not isinstance(no, ast.stmt) or isinstance(no, (ast.FunctionDef, ast.ClassDef)):
            continue
        fim = no.body[0].lineno - 1 if getattr(no, "body", None) else no.end_lineno
        while fim > no.lineno and linhas[fim - 1].strip().startswith(("#", "else")) or (fim > no.lineno and not linhas[fim - 1].strip()):
            fim -= 1
        txt = textwrap.dedent("".join(linhas[no.lineno - 1:fim])).rstrip()
        for k in range(no.lineno, fim + 1):
            if k not in mapa or no.lineno > mapa[k][0]:
                mapa[k] = (no.lineno, txt)
    return {k + ini - 1: (a + ini - 1, t) for k, (a, t) in mapa.items()}


def rastro(f, *args, maximo: int = 70, desde=None, ate=None, mostrar: bool = True, dentro=(), **kw):
    """Roda f(*args, **kw) e mostra cada linha executada com as variáveis que ela mudou.

    É o próprio código do modelo rodando; nada é recalculado aqui. Devolve o resultado de f.
    desde / ate: números de linha do arquivo, para mostrar só um trecho; maximo: quantas linhas mostrar.
    dentro: funções chamadas por f que também aparecem no rastro."""
    cmd, reg, estados = {}, [], {}
    for g in (f, *dentro):
        cmd.update(_comandos(g))
    codigos = {g.__code__ for g in (f, *dentro)}

    def anota(fr):
        estado = estados[fr]
        novo = {k: v for k, v in fr.f_locals.items() if _escalar(v)}
        mud = {k: v for k, v in novo.items() if k not in estado["loc"] or _fmt(estado["loc"][k]) != _fmt(v)}
        if estado["lin"] is not None and len(reg) < maximo:
            a, t = cmd.get(estado["lin"], (estado["lin"], ""))
            if t and (desde is None or a >= desde) and (ate is None or a <= ate):
                val = "; ".join(f"{k} = {_fmt(v)}" for k, v in mud.items())
                if reg and reg[-1][0] == a and not (reg[-1][2] and val):
                    reg[-1] = (a, t, reg[-1][2] or val)
                else:
                    reg.append((a, t, val))
        estado["loc"] = novo

    def local(fr, ev, _):
        if ev in ("line", "return"):
            anota(fr)
            estados[fr]["lin"] = fr.f_lineno
        return local

    def geral(fr, ev, _):
        if ev == "call" and fr.f_code in codigos:
            estados[fr] = {"lin": None, "loc": {}}
            return local
        return None
    antes = sys.gettrace()
    sys.settrace(geral)
    try:
        res = f(*args, **kw)
    finally:
        sys.settrace(antes)
    if mostrar:
        lin = "".join(f'<tr><td style="opacity:.5;vertical-align:top;padding:1px 6px">{a}</td>'
                      f'<td style="vertical-align:top;padding:1px 8px"><pre style="margin:0;font-size:12px;white-space:pre-wrap">{html.escape(t)}</pre></td>'
                      f'<td style="vertical-align:top;padding:1px 8px"><pre style="margin:0;font-size:12px;white-space:pre-wrap"><b>{html.escape(v)}</b></pre></td></tr>'
                      for a, t, v in reg)
        _sai(f'<div><b>Rastro de {_onde(f)}</b> (linha do arquivo | comando | valor que saiu)</div>'
             f'<div style="overflow-x:auto"><table style="border-collapse:collapse;text-align:left">{lin}</table></div>',
             f"Rastro de {_onde(f)}\n" + "\n".join(f"{a:4d}  {t}\n        -> {v}" for a, t, v in reg))
    return res


def captura(f, *args, **kw):
    """Roda f e devolve (resultado, variáveis internas no fim). Serve para ver o meio da conta sem copiá-la."""
    loc = {}

    def local(fr, ev, _):
        if ev == "return":
            loc.update(fr.f_locals)
        return local

    def geral(fr, ev, _):
        if ev == "call" and fr.f_code is f.__code__:
            fr.f_trace_lines = False
            return local
        return None
    antes = sys.gettrace()
    sys.settrace(geral)
    try:
        return f(*args, **kw), loc
    finally:
        sys.settrace(antes)


NUMERO_NO_ARTIGO = {"7": "8", "8": "9", "9": "10", "10": "11", "11": "12", "13": "14", "15": "17", "19": "21", "24": "26", "30": "32"}
"""Chave da fonte no índice de PDFs do projeto -> número da referência no artigo (REFERENCIAS.md)."""


def fonte(ref: str, pag: int, eqs=(), trechos=(), nota: str = "") -> None:
    """Recorte do PDF da fonte, quando a pasta de PDFs do autor está no disco; senão, só a referência."""
    rot = f"Fonte [{NUMERO_NO_ARTIGO.get(ref, ref)}], p. {pag} do PDF" + (f", eq. ({', '.join(eqs)})" if eqs else "") + (f": {nota}" if nota else "")
    tools = RAIZ.parent / "Codigo" / "tools"
    if (tools / "comissionamento_pagina.py").exists():
        try:
            sys.path.insert(0, str(tools))
            import comissionamento_pagina as cp
            img, _, falta = cp.recorte_png(cp.PDF[ref], pag, list(trechos), list(eqs))
            if img and not falta:
                _sai(f'<div><b>{html.escape(rot)}</b></div><img src="{img}" style="max-width:min(100%,620px)">', rot)
                return
        except Exception as e:  # noqa: BLE001  (sem o PDF ou sem o pymupdf, fica o texto)
            rot += f" (recorte indisponível: {type(e).__name__})"
        finally:
            if str(tools) in sys.path:
                sys.path.remove(str(tools))
    print(rot)


def confere(nome, codigo_, conta, tol=1e-9) -> bool:
    """Compara o número do código com o da conta e imprime OK ou DIFERENTE."""
    try:
        ok = abs(float(codigo_) - float(conta)) <= tol * max(1.0, abs(float(conta)))
    except (TypeError, ValueError):
        ok = codigo_ == conta
    f = lambda x: f"{float(x):.8g}" if isinstance(x, (float, np.floating)) else str(x)  # noqa: E731
    print(f"{'OK' if ok else 'DIFERENTE'} {nome}: código = {f(codigo_)} | conta = {f(conta)}")
    return bool(ok)


def confere_max(nome, residuo, tol) -> bool:
    """Maior erro em módulo de uma comparação feita em muitas horas."""
    m = float(np.abs(np.asarray(residuo, float)).max())
    print(f"{'OK' if m <= tol else 'DIFERENTE'} {nome}: maior diferença = {m:.2e} (tolerância {tol:.0e})")
    return m <= tol


def roda(modulo: str, *args: str) -> int:
    """python -m modulo args, na raiz do pacote, mostrando a saída conforme sai."""
    print(">", "python -m", modulo, *args, flush=True)
    p = subprocess.Popen([sys.executable, "-X", "utf8", "-m", modulo, *args], cwd=RAIZ, text=True, encoding="utf-8",
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    for x in p.stdout:
        print(x, end="", flush=True)
    return p.wait()


def precisa(*caminhos_) -> bool:
    """Os arquivos existem? Se não, explica o que fazer."""
    falta = [str(c) for c in caminhos_ if not Path(c).exists()]
    if falta:
        raise FileNotFoundError("não achei: " + "; ".join(falta) + ". Dados brutos: ver README. Saídas: rode a célula [11.1].")
    return True


def figura(largura=7.0, altura=3.2, n=1, **kw):
    import matplotlib.pyplot as plt
    return plt.subplots(n, 1, figsize=(largura, altura), **kw)


def estilo() -> None:
    import matplotlib.pyplot as plt
    matplotlib.rcdefaults()
    if no_ipython() and COLETOR is None:
        matplotlib.use("module://matplotlib_inline.backend_inline")
    plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.3, "figure.dpi": 100})


def fig_para_html() -> str:
    import matplotlib.pyplot as plt
    b = io.BytesIO()
    plt.gcf().savefig(b, format="png", dpi=100, bbox_inches="tight")
    plt.close("all")
    return f'<img src="data:image/png;base64,{base64.b64encode(b.getvalue()).decode()}" style="max-width:100%">'
