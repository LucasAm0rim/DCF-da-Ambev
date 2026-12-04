"""Gera as peças de divulgação (LinkedIn e GitHub) a partir do próprio modelo.

Todos os números vêm de dcf.py / report.py, como no relatório executivo.
Saídas em docs/linkedin/:

    carrossel.pdf           documento para post do LinkedIn (1080 × 1350 por página)
    slide-01.png ... .png   cada página como imagem (a primeira serve de capa)
    social-preview.png      prévia do repositório no GitHub (1280 × 640)

Uso (requer Google Chrome instalado; o Playwright é baixado só para esta execução):

    uv run --with playwright python tools/linkedin_assets.py
"""

from __future__ import annotations

import base64
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import dcf  # noqa: E402
import report  # noqa: E402
from report import brl, pct, pp  # noqa: E402

OUT = ROOT / "docs" / "linkedin"
AUTHOR = "Lucas Amorim"
REPO = "github.com/SEU-USUARIO/dcf-ambev"
# Fonte embutida em base64: páginas carregadas da memória não podem ler arquivos locais.
FONT_URI = (
    "data:font/woff2;base64,"
    + base64.b64encode(
        (ROOT / "static" / "fonts" / "inter-latin-wght-normal.woff2").read_bytes()
    ).decode()
)

INK, INK_2, MUTED, LINE, BG, CARD = "#1d1d1f", "#6e6e73", "#86868b", "#d2d2d7", "#f5f5f7", "#fff"
ACCENT, TINT, RED = "#0071e3", "#b9d4f6", "#d70015"

BASE_CSS = f"""
@font-face {{ font-family: Inter; src: url('{FONT_URI}') format('woff2'); font-weight: 100 900; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: Inter, -apple-system, 'Segoe UI', sans-serif; color: {INK};
       -webkit-font-smoothing: antialiased; font-feature-settings: "tnum" 1; }}
.slide {{ width: 1080px; height: 1350px; background: {BG}; padding: 96px 88px 80px;
          display: flex; flex-direction: column; page-break-after: always; overflow: hidden; }}
.kicker {{ font-size: 30px; font-weight: 600; color: {INK}; }}
.kicker span {{ color: {MUTED}; font-weight: 500; margin-left: 10px; }}
h1 {{ font-size: 96px; font-weight: 700; letter-spacing: -.035em; line-height: 1.02; margin-top: 28px; }}
h2 {{ font-size: 76px; font-weight: 700; letter-spacing: -.03em; line-height: 1.05; }}
.lede {{ font-size: 38px; color: {INK_2}; line-height: 1.34; margin-top: 34px; }}
.lede b {{ color: {INK}; font-weight: 600; }}
.card {{ background: {CARD}; border-radius: 36px; padding: 52px 56px; margin-top: 56px; }}
.spacer {{ flex: 1; }}
.foot {{ display: flex; justify-content: space-between; font-size: 24px; color: {MUTED};
         border-top: 1px solid {LINE}; padding-top: 28px; }}
.big {{ font-size: 220px; font-weight: 700; letter-spacing: -.05em; line-height: .95; margin: 56px 0 0 -10px; }}
.neg {{ color: {RED}; }}
.steps > div {{ display: flex; gap: 24px; padding: 24px 0; border-bottom: 1px solid #ececf0; }}
.steps > div:last-child {{ border-bottom: none; }}
.steps .n {{ font-size: 30px; font-weight: 600; color: {ACCENT}; width: 36px; flex-shrink: 0; }}
.steps {{ padding-top: 30px; padding-bottom: 30px; margin-bottom: 40px; }}
.steps .t {{ font-size: 34px; font-weight: 600; }}
.steps .d {{ font-size: 28px; color: {INK_2}; margin-top: 8px; line-height: 1.35; }}
.row {{ margin-bottom: 44px; }}
.row .lbl {{ font-size: 28px; font-weight: 600; }}
.row .lbl span {{ color: {INK_2}; font-weight: 500; margin-left: 12px; }}
.track {{ position: relative; height: 26px; margin-top: 16px; }}
.bar {{ position: absolute; top: 0; height: 26px; border-radius: 13px; background: {TINT}; }}
.vline {{ position: absolute; top: -6px; bottom: -14px; width: 3px; }}
.legend {{ display: flex; gap: 40px; font-size: 24px; color: {INK_2}; margin-top: 10px; }}
.legend i {{ display: inline-block; width: 28px; height: 4px; vertical-align: middle; margin-right: 10px; }}
.stat {{ display: flex; justify-content: space-between; align-items: baseline; padding: 30px 0;
         border-bottom: 1px solid #ececf0; }}
.stat:last-child {{ border-bottom: none; }}
.stat .k {{ font-size: 32px; }}
.stat .v {{ font-size: 44px; font-weight: 700; letter-spacing: -.02em; }}
.note {{ font-size: 26px; color: {MUTED}; line-height: 1.45; margin-top: 30px; }}
"""


def foot(page: int, total: int) -> str:
    return f'<div class="foot"><span>{AUTHOR} · Estudo acadêmico, não é recomendação</span><span>{page}/{total}</span></div>'


def slides(d: report.ReportData) -> list[str]:
    r, a = d.base, d.assumptions
    price = r.share_price
    sc = [s.fair_value_per_share for s in d.scenarios.values()]
    bw = d.breakeven_wacc
    alt = d.alt.fair_value_per_share
    tornado = d.tornado[:4]
    ranges = d.value_range()
    lo = min(min(x[1] for x in ranges), price) * 0.97
    hi = max(max(x[2] for x in ranges), price) * 1.01

    def pos(v: float) -> float:
        return (v - lo) / (hi - lo) * 100

    rows = "".join(
        f'<div class="row"><div class="lbl">{lbl}<span>{brl(a_)} – {brl(b_)}</span></div>'
        f'<div class="track"><div class="bar" style="left:{pos(a_):.2f}%;width:{pos(b_) - pos(a_):.2f}%"></div>'
        f'<div class="vline" style="left:{pos(r.fair_value_per_share):.2f}%;background:{ACCENT}"></div>'
        f'<div class="vline" style="left:{pos(price):.2f}%;background:repeating-linear-gradient({INK} 0 6px,transparent 6px 12px)"></div>'
        f"</div></div>"
        for lbl, a_, b_ in ranges
    )
    t_rows = "".join(
        f'<div class="stat"><span class="k">{report.ASSUMPTION_LABELS[b.field]} '
        f'<span style="color:{MUTED}">±{report.num(b.shock * 100, 1)} p.p.</span></span>'
        f'<span class="v">{brl(b.spread)}</span></div>'
        for b in tornado
    )
    down = r.upside < 0
    n = 7
    return [
        # 1. capa
        f"""<section class="slide">
          <div class="kicker">Ambev S.A.<span>ABEV3</span></div>
          <h1>Quanto vale<br>a Ambev?</h1>
          <div class="big">{brl(r.fair_value_per_share)}</div>
          <div class="lede">Valor justo por ação pelo meu modelo de fluxo de caixa descontado.
            <b class="{"neg" if down else ""}">{pct(abs(r.upside))} {"abaixo" if down else "acima"}</b> da cotação de
            <b>{brl(price)}</b> em {report.br_date(d.inputs.base.price_date)}.</div>
          <div class="spacer"></div>
          <div class="card" style="margin:0 0 48px;padding:36px 56px">
            <div class="stat"><span class="k">Faixa dos cenários</span><span class="v" style="font-size:38px">{brl(min(sc))} a {brl(max(sc))}</span></div>
            <div class="stat"><span class="k">WACC que justifica o preço</span><span class="v" style="font-size:38px">{pct(bw, 2) if bw else "n/d"}</span></div>
          </div>{foot(1, n)}</section>""",
        # 2. método
        f"""<section class="slide">
          <h2>O método.</h2>
          <div class="lede">Fluxo de caixa livre para a firma, do faturamento ao valor por ação.</div>
          <div class="card steps">
            <div><span class="n">1</span><span><div class="t">Projeção de 2027 a 2031</div>
              <div class="d">Receita +{pct(a.revenue_growth)} a.a., margem EBIT de {pct(a.ebit_margin)},
              D&amp;A, CapEx e capital de giro proporcionais à receita.</div></span></div>
            <div><span class="n">2</span><span><div class="t">Perpetuidade de Gordon</div>
              <div class="d">WACC de {pct(a.wacc)} e crescimento perpétuo de {pct(a.terminal_growth)}.
              O modelo recusa qualquer combinação com WACC ≤ g.</div></span></div>
            <div><span class="n">3</span><span><div class="t">Da firma ao acionista</div>
              <div class="d">Enterprise Value de {report.bi(r.enterprise_value)}, mais
              {report.bi(r.net_cash)} de caixa líquido, dividido pelas ações diluídas.</div></span></div>
            <div><span class="n">4</span><span><div class="t">Testes de robustez</div>
              <div class="d">Cenários, duas grades de sensibilidade, tornado e o WACC implícito no preço.</div></span></div>
          </div><div class="spacer"></div>{foot(2, n)}</section>""",
        # 3. faixa de valor
        f"""<section class="slide">
          <h2>Onde o valor<br>pode estar.</h2>
          <div class="lede">Cada análise gera um intervalo. Nenhuma gera um número único.</div>
          <div class="card">{rows}
            <div class="legend"><span><i style="background:{ACCENT}"></i>Caso base {brl(r.fair_value_per_share)}</span>
            <span><i style="background:repeating-linear-gradient(90deg,{INK} 0 6px,transparent 6px 12px)"></i>Cotação {brl(price)}</span></div>
          </div><div class="spacer"></div>{foot(3, n)}</section>""",
        # 4. tornado
        f"""<section class="slide">
          <h2>O que mais pesa.</h2>
          <div class="lede">Quanto o valor por ação varia quando mudo uma premissa de cada vez.</div>
          <div class="card">{t_rows}</div>
          <div class="note">O custo de capital move o valor mais que o dobro de qualquer premissa
            operacional. Antes de refinar projeções, a prioridade é validar o WACC.</div>
          <div class="spacer"></div>{foot(4, n)}</section>""",
        # 5. preço implícito
        f"""<section class="slide">
          <h2>O que o preço<br>embute.</h2>
          <div class="lede">Mantidas as premissas operacionais, a cotação de {brl(price)} é
            justificada com um WACC de <b>{pct(bw, 2) if bw else "n/d"}</b>.</div>
          <div class="card">
            <div class="stat"><span class="k">WACC adotado</span><span class="v">{pct(a.wacc)}</span></div>
            <div class="stat"><span class="k">WACC implícito no preço</span><span class="v">{pct(bw, 2) if bw else "n/d"}</span></div>
            <div class="stat"><span class="k">Diferença</span><span class="v">{pp(bw - a.wacc, 2) if bw else "n/d"}</span></div>
          </div>
          <div class="note">Uma diferença desse tamanho cabe na margem de erro normal de estimar
            beta, prêmio de risco e taxa livre de risco.</div>
          <div class="spacer"></div>{foot(5, n)}</section>""",
        # 6. fragilidade
        f"""<section class="slide">
          <h2>A fragilidade<br>que deixei à vista.</h2>
          <div class="lede">No LTM, a depreciação ({pct(a.da_to_revenue)} da receita) supera o
            CapEx ({pct(a.capex_to_revenue)}). Levado à perpetuidade, isso supõe ativos
            encolhendo enquanto a receita cresce para sempre.</div>
          <div class="card">
            <div class="stat"><span class="k">Caso base</span><span class="v">{brl(r.fair_value_per_share)}</span></div>
            <div class="stat"><span class="k">Com CapEx = D&amp;A na perpetuidade</span><span class="v">{brl(alt)}</span></div>
          </div>
          <div class="note">Mantive o caso base como especificado e mostrei o ajuste ao lado,
            em vez de escolher a versão mais conveniente.</div>
          <div class="spacer"></div>{foot(6, n)}</section>""",
        # 7. conclusão
        f"""<section class="slide">
          <h2>Conclusão.</h2>
          <div class="lede">O modelo <b>não encontra uma diferença robusta</b> entre valor e preço.
            O resultado é um intervalo, de {brl(min(sc))} a {brl(max(sc))} nos cenários, e não um
            preço-alvo.</div>
          <div class="card">
            <div class="stat"><span class="k">Python, Streamlit e Plotly</span><span class="v" style="font-size:32px">app interativo</span></div>
            <div class="stat"><span class="k">Fórmulas isoladas e testadas</span><span class="v" style="font-size:32px">{_count_tests()} testes</span></div>
            <div class="stat"><span class="k">Código aberto</span><span class="v" style="font-size:28px;color:{ACCENT}">{REPO}</span></div>
          </div>
          <div class="note">Estudo acadêmico e de portfólio, com dados do Form 20-F 2025 e do
            release do 3T26 da Ambev. Não é recomendação de compra ou venda.</div>
          <div class="spacer"></div>{foot(7, n)}</section>""",
    ]


def social_preview(d: report.ReportData) -> str:
    r = d.base
    return f"""<section style="width:1280px;height:640px;background:{BG};padding:72px 80px;display:flex;
      flex-direction:column;justify-content:space-between">
      <div><div class="kicker">Ambev S.A.<span>ABEV3 · Valuation por DCF</span></div>
      <div style="font-size:150px;font-weight:700;letter-spacing:-.05em;line-height:1;margin-top:28px">{brl(r.fair_value_per_share)}</div>
      <div class="lede" style="font-size:32px;margin-top:22px">Valor justo estimado por ação, contra cotação de {brl(r.share_price)}.<br>
      Cenários de {brl(min(s.fair_value_per_share for s in d.scenarios.values()))} a
      {brl(max(s.fair_value_per_share for s in d.scenarios.values()))}.</div></div>
      <div class="foot" style="font-size:22px"><span>Python · Streamlit · FCFF · Sensibilidade · Testes</span><span>{AUTHOR}</span></div>
    </section>"""


def _count_tests() -> int:
    """Número de testes coletados pelo pytest (inclui casos parametrizados)."""
    out = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    ).stdout
    match = re.search(r"(\d+) tests? collected", out)
    if not match:
        raise RuntimeError("Não foi possível contar os testes:\n" + out)
    return int(match.group(1))


def _nbsp(html: str) -> str:
    """Mantém 'R$' junto do número na quebra de linha."""
    return html.replace("R$ ", "R$&nbsp;")


def main() -> None:
    from playwright.sync_api import sync_playwright

    data = report.compute(dcf.load_inputs())
    OUT.mkdir(parents=True, exist_ok=True)
    pages = [_nbsp(s) for s in slides(data)]
    doc = f"<html><head><meta charset='utf-8'><style>{BASE_CSS}</style></head><body>{''.join(pages)}</body></html>"
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 1080, "height": 1350})
        page.set_content(doc, wait_until="load")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(300)
        page.pdf(path=str(OUT / "carrossel.pdf"), width="1080px", height="1350px",
                 print_background=True, margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})  # fmt: skip
        for i, el in enumerate(page.locator("section.slide").all(), start=1):
            el.screenshot(path=str(OUT / f"slide-{i:02d}.png"))
        page = browser.new_page(viewport={"width": 1280, "height": 640})
        page.set_content(
            f"<html><head><meta charset='utf-8'><style>{BASE_CSS}</style></head><body>{_nbsp(social_preview(data))}</body></html>",
            wait_until="load",
        )
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(300)
        page.screenshot(path=str(OUT / "social-preview.png"))
        browser.close()
    print(f"Peças geradas em {OUT}")


if __name__ == "__main__":
    main()
