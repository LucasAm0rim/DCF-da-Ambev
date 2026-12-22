"""Gera reports/resumo_ambev.pdf: o estudo em duas páginas, com números do modelo.

    uv run python tools/gerar_resumo.py

Os gráficos são SVG desenhados aqui, sem biblioteca. A impressão usa o Chrome ou o
Chromium instalado; sem ele, o script grava só o HTML.
"""

from __future__ import annotations

import base64
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

import dcf  # noqa: E402
import report  # noqa: E402
from report import brl, mult, num, pct  # noqa: E402

TARGET = ROOT / "reports" / "resumo_ambev.pdf"
INK, NAVY, GOLD, WINE, RULE, MUTED = (
    "#1c1b19",
    "#1f2f4d",
    "#a9823a",
    "#7a2331",
    "#cfc6b4",
    "#6b655a",
)

HALO = 'stroke="#fbf8f1" stroke-width="4" paint-order="stroke"'  # separa o número da grade


def font(name: str, family: str, style: str = "normal") -> str:
    data = base64.b64encode((ROOT / "static" / "fonts" / name).read_bytes()).decode()
    return (
        f"@font-face{{font-family:'{family}';font-style:{style};font-weight:200 900;"
        f"src:url(data:font/woff2;base64,{data}) format('woff2')}}"
    )


def text(x, y, content, anchor="start", size=11, color=INK, weight=400, extra="") -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" font-size="{size}" fill="{color}" '
        f'font-weight="{weight}" {extra}>{content}</text>'
    )


def svg(width: int, height: int, body: str, label: str) -> str:
    return f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{label}">{body}</svg>'


def ranges_chart(d: report.ReportData) -> str:
    """Todas as análises na mesma régua, contra a cotação."""
    e, sim = d.evidence, d.evidence.simulation
    grid = [v for row in d.sensitivity for v in row if v is not None]
    scenarios = [s.fair_value_per_share for s in d.scenarios.values()]
    robust = [c.fair_value_per_share for c in d.robustness]
    cash = [c.fair_value_per_share for c in e.cases if "Múltiplo" not in c.name]
    rows = [
        ("Cenários", min(scenarios), max(scenarios)),
        ("WACC × g", min(grid), max(grid)),
        ("Outras convenções", min(robust), max(robust)),
        ("Uma evidência por vez", min(cash), max(cash)),
        ("Simulação, 90% dos casos", sim.percentile(0.05), sim.percentile(0.95)),
    ]
    left, right, low, high = 160, 650, 9.0, 21.0

    def x(v: float) -> float:
        return left + (v - low) / (high - low) * (right - left)

    out = []
    for tick in range(10, 22, 2):
        out.append(
            f'<line x1="{x(tick)}" x2="{x(tick)}" y1="26" y2="222" stroke="{RULE}" stroke-width=".6"/>'
        )
        out.append(text(x(tick), 238, f"R$ {tick}", "middle", 10, MUTED))
    for i, (name, lo, hi) in enumerate(rows):
        y = 42 + i * 31
        out.append(text(left - 12, y + 9, name, "end", 11.5))
        out.append(
            f'<rect x="{x(lo):.1f}" y="{y}" width="{x(hi) - x(lo):.1f}" height="13" fill="#c9d0dc"/>'
        )
        out.append(text(x(lo) - 4, y + 10, num(lo, 2), "end", 9.5, MUTED, extra=HALO))
        out.append(text(x(hi) + 4, y + 10, num(hi, 2), "start", 9.5, MUTED, extra=HALO))
    y = 42 + len(rows) * 31
    peers = next(c for c in e.cases if "Múltiplo" in c.name).fair_value_per_share
    out.append(text(left - 12, y + 9, "Múltiplo dos pares", "end", 11.5))
    out.append(f'<circle cx="{x(peers):.1f}" cy="{y + 6}" r="5" fill="{GOLD}"/>')
    out.append(text(x(peers) + 10, y + 10, num(peers, 2), "start", 9.5, MUTED, extra=HALO))
    for value, label, color, anchor, dx in (
        (e.combined.fair_value_per_share, "Premissas medidas", WINE, "end", -5),
        (d.base.share_price, "Cotação", INK, "start", 5),
    ):
        out.append(
            f'<line x1="{x(value):.1f}" x2="{x(value):.1f}" y1="16" y2="222" stroke="{color}" stroke-width="1.6"/>'
        )
        out.append(text(x(value) + dx, 20, f"{label} {brl(value)}", anchor, 11, color, 600))
    return svg(690, 246, "".join(out), "Faixa de valor por ação em cada análise")


def bridge_chart(d: report.ReportData) -> str:
    """Do caso base ao valor com as premissas medidas."""
    e, base = d.evidence, d.base.fair_value_per_share
    names = {
        "Crescimento de dez anos": ("Crescimento", "histórico"),
        "WACC pelo beta": ("WACC", "pelo beta"),
        "CapEx de dez anos": ("CapEx", "histórico"),
        "Arrendamentos": ("Arrenda-", "mentos"),
        "Capital de giro": ("Giro", "histórico"),
    }
    steps = list(e.combined_steps)
    floor, top, h0, h1 = 11.0, 17.0, 188, 24

    def y(v: float) -> float:
        return h0 - (v - floor) / (top - floor) * (h0 - h1)

    width, gap = 66, 96
    out = [f'<line x1="10" x2="680" y1="{h0}" y2="{h0}" stroke="{INK}" stroke-width=".8"/>']
    running = base

    def label(i: int, lines: tuple[str, str]) -> None:
        cx = 24 + i * gap + width / 2
        out.append(text(cx, h0 + 16, lines[0], "middle", 10.5))
        out.append(text(cx, h0 + 29, lines[1], "middle", 10.5))

    def bar(i: int, lo: float, hi: float, color: str, caption: str, weight=400) -> None:
        bx = 24 + i * gap
        out.append(
            f'<rect x="{bx}" y="{y(hi):.1f}" width="{width}" height="{y(lo) - y(hi):.1f}" fill="{color}"/>'
        )
        out.append(text(bx + width / 2, y(hi) - 6, caption, "middle", 11.5, INK, weight))

    bar(0, floor, base, NAVY, brl(base), 600)
    label(0, ("Caso", "base"))
    for i, (name, delta) in enumerate(steps, start=1):
        after = running + delta
        bar(i, min(running, after), max(running, after), GOLD if delta > 0 else "#b9b2a4",
            ("+" if delta > 0 else "−") + num(abs(delta), 2))  # fmt: skip
        out.append(
            f'<line x1="{24 + (i - 1) * gap + width}" x2="{24 + i * gap}" y1="{y(running):.1f}" y2="{y(running):.1f}" stroke="{MUTED}" stroke-width=".7"/>'
        )
        label(i, names[name])
        running = after
    n = len(steps) + 1
    out.append(
        f'<line x1="{24 + (n - 1) * gap + width}" x2="{24 + n * gap}" y1="{y(running):.1f}" y2="{y(running):.1f}" stroke="{MUTED}" stroke-width=".7"/>'
    )
    bar(n, floor, running, WINE, brl(running), 600)
    label(n, ("Premissas", "medidas"))
    return svg(690, 226, "".join(out), "Do caso base ao valor com premissas medidas")


def investment_chart(d: report.ReportData) -> str:
    """CapEx e arrendamentos contra a D&A, em % da receita."""
    history = d.evidence.history
    left, h0, scale, gap = 34, 176, 12.0, 32

    def y(v: float) -> float:
        return h0 - v * 100 * scale

    out = []
    for tick in range(0, 13, 4):
        out.append(
            f'<line x1="{left}" x2="358" y1="{y(tick / 100)}" y2="{y(tick / 100)}" stroke="{RULE}" stroke-width=".6"/>'
        )
        out.append(text(left - 6, y(tick / 100) + 3.5, f"{tick}%", "end", 9.5, MUTED))
    points = []
    for i, h in enumerate(history):
        bx, lease = left + 6 + i * gap, h.leases_to_revenue or 0
        out.append(
            f'<rect x="{bx}" y="{y(h.capex_to_revenue):.1f}" width="20" height="{h0 - y(h.capex_to_revenue):.1f}" fill="{NAVY}"/>'
        )
        if lease:
            t = y(h.capex_to_revenue + lease)
            out.append(
                f'<rect x="{bx}" y="{t:.1f}" width="20" height="{y(h.capex_to_revenue) - t - 1:.1f}" fill="#a9b4c8"/>'
            )
        out.append(text(bx + 10, h0 + 14, f"{h.year}"[2:], "middle", 9.5, MUTED))
        points.append(f"{bx + 10},{y(h.da_to_revenue):.1f}")
    out.append(
        f'<polyline points="{" ".join(points)}" fill="none" stroke="{GOLD}" stroke-width="2"/>'
    )
    model = y(d.assumptions.capex_to_revenue)
    out.append(
        f'<line x1="{left}" x2="358" y1="{model:.1f}" y2="{model:.1f}" stroke="{WINE}" stroke-width="1.4" stroke-dasharray="4 3"/>'
    )
    lx = 0
    for name, color, w in (
        ("CapEx", NAVY, 58),
        ("Arrendamentos", "#a9b4c8", 98),
        ("D&amp;A", GOLD, 52),
    ):
        out.append(
            f'<rect x="{lx}" y="5" width="9" height="9" fill="{color}"/>'
            + text(lx + 13, 13, name, size=10)
        )
        lx += w
    out.append(
        f'<line x1="{lx}" x2="{lx + 14}" y1="9.5" y2="9.5" stroke="{WINE}" stroke-width="1.4" stroke-dasharray="4 3"/>'
    )
    out.append(
        text(lx + 18, 13, f"CapEx no caso base, {pct(d.assumptions.capex_to_revenue)}", size=10)
    )
    return svg(364, 196, "".join(out), "Investimento e depreciação em relação à receita")


def table(header: list[str], rows: list[list[str]], strong: tuple[int, ...] = ()) -> str:
    head = "".join(f"<th>{h}</th>" for h in header)
    body = "".join(
        f'<tr class="{"s" if i in strong else ""}">' + "".join(f"<td>{c}</td>" for c in r) + "</tr>"
        for i, r in enumerate(rows)
    )
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def build(d: report.ReportData) -> str:
    r, a, e = d.base, d.assumptions, d.evidence
    c, bond = e.combined, d.inputs.raw["market_check"]["items"]["nominal_yield"]["value"]
    low, high = e.cost_of_equity_interval
    kpis = [
        (brl(r.fair_value_per_share), "caso base"),
        (brl(c.fair_value_per_share), "com premissas medidas"),
        (brl(r.share_price), "cotação em 02/12/2026"),
        (mult(e.own_multiple), f"EV/EBITDA; pares, {mult(e.peer_median)}"),
    ]
    boxes = "".join(f"<div><b>{v}</b><span>{t}</span></div>" for v, t in kpis)
    evidence = table(
        ["Uma troca por vez", "R$/ação", "Dif."],
        [
            [
                x.name,
                num(x.fair_value_per_share, 2),
                ("+" if x.difference > 0 else "") + num(x.difference, 2),
            ]
            for x in e.cases
        ]
        + [
            [
                "Evidências de caixa reunidas",
                num(c.fair_value_per_share, 2),
                num(c.fair_value_per_share - r.fair_value_per_share, 2),
            ]
        ],
        strong=(len(e.cases),),
    )
    projection = table(
        ["R$ bilhões", *[f"{p.year}E" for p in c.projections]],
        [
            ["Receita", *[num(p.revenue / 1000) for p in c.projections]],
            ["EBIT", *[num(p.ebit / 1000) for p in c.projections]],
            ["CapEx e arrendamentos", *[num(p.capex / 1000) for p in c.projections]],
            ["Fluxo de caixa livre", *[num(p.fcff / 1000) for p in c.projections]],
        ],
        strong=(3,),
    )
    ca = c.assumptions
    premises = table(
        ["Premissa", "Base", "Medida"],
        [
            ["Crescimento da receita", pct(a.revenue_growth), pct(ca.revenue_growth)],
            ["Margem EBIT", pct(a.ebit_margin), pct(ca.ebit_margin)],
            ["Investimento / receita", pct(a.capex_to_revenue), pct(ca.capex_to_revenue)],
            ["D&amp;A / receita", pct(a.da_to_revenue), pct(ca.da_to_revenue)],
            [
                "Giro / receita nova",
                pct(a.nwc_to_incremental_revenue),
                pct(ca.nwc_to_incremental_revenue),
            ],
            ["WACC", pct(a.wacc), pct(ca.wacc)],
            ["Crescimento perpétuo", pct(a.terminal_growth), pct(ca.terminal_growth)],
        ],
    )
    css = (
        font("playfair-display-latin-wght-normal.woff2", "Playfair")
        + font("source-serif-4-latin-wght-normal.woff2", "Fonte Texto")
        + font("source-serif-4-latin-wght-italic.woff2", "Fonte Texto", "italic")
        + f"""
@page{{size:A4;margin:0}}*{{box-sizing:border-box}}
body{{margin:0;font:400 10.6pt/1.44 'Fonte Texto';color:{INK};-webkit-print-color-adjust:exact}}
.p{{width:210mm;height:297mm;padding:15mm 18mm 12mm;background:#fbf8f1;position:relative;page-break-after:always}}
.p:last-child{{page-break-after:auto}}
.k{{display:flex;justify-content:space-between;font-size:9.5pt;color:{MUTED};border-bottom:.6pt solid {INK};padding-bottom:2.4mm}}
h1{{font:500 31pt/1.1 Playfair;margin:7mm 0 3mm;color:{NAVY}}}
.d{{font-style:italic;font-size:12.6pt;line-height:1.42;margin:0 0 6mm;max-width:164mm}}
.b{{display:grid;grid-template-columns:repeat(4,1fr);border-top:.6pt solid {RULE};border-bottom:.6pt solid {RULE};margin-bottom:6mm}}
.b div{{padding:3mm 3mm 3mm 0}}.b b{{display:block;font:500 19pt/1.15 Playfair;color:{NAVY};font-feature-settings:"lnum"}}
.b div:nth-child(2) b{{color:{WINE}}}.b span{{font-size:9.4pt;color:{MUTED}}}
h2{{font:600 13.6pt/1.25 Playfair;color:{NAVY};margin:5.5mm 0 1.6mm}}p{{margin:0 0 2.4mm}}
svg{{width:100%;display:block;font-family:'Fonte Texto'}}
.g{{display:grid;grid-template-columns:1.12fr 1fr;gap:8mm}}
table{{width:100%;border-collapse:collapse;font-size:9.5pt;font-feature-settings:"lnum","tnum"}}
th{{font-weight:600;text-align:right;border-bottom:.8pt solid {INK};padding:1mm 0}}td{{text-align:right;border-bottom:.4pt solid {RULE};padding:1.02mm 0}}
th+th,td+td{{padding-left:3.4mm;white-space:nowrap}}th:first-child,td:first-child{{text-align:left}}.s td{{font-weight:600;color:{WINE}}}
.f{{position:absolute;left:18mm;right:18mm;bottom:10mm;font-size:8.6pt;line-height:1.4;color:{MUTED};border-top:.6pt solid {RULE};padding-top:2mm}}
"""
    )
    above = pct(e.simulation.probability_above_price, 0)
    return f"""<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Ambev: o que o preço pede</title><style>{css}</style>
<section class="p"><div class="k"><span>Estudo de caso em valuation</span><span>Lucas Amorim, dezembro de 2026</span></div>
<h1>Ambev: o que o preço pede</h1>
<p class="d">Um fluxo de caixa descontado põe a ação perto da cotação. Quando cada premissa é trocada pelo que os dados mostram, o valor cai, e a explicação está no investimento.</p>
<div class="b">{boxes}</div>
<h2>Do caso base às premissas medidas</h2>
<p>O caso base usa os últimos doze meses. Neles, o CapEx foi de {pct(a.capex_to_revenue)} da receita, menos que em qualquer ano de 2016 a 2025. Com dez anos de histórico, os arrendamentos e o beta da ação, o valor vai a {brl(c.fair_value_per_share)}, {pct(abs(c.upside))} abaixo da cotação.</p>
{bridge_chart(d)}
<h2>Onde o valor pode estar</h2>
<p>As análises de fluxo de caixa se concentram abaixo do preço, e só hipóteses otimistas o superam com folga. Os múltiplos dos concorrentes ficam acima.</p>
{ranges_chart(d)}
<div class="f">Estudo acadêmico e de portfólio. Não é recomendação de compra, venda ou manutenção, nem relatório de análise nos termos da Resolução CVM 20/2021. O eixo do primeiro gráfico começa em R$ 11.</div></section>
<section class="p"><div class="k"><span>Ambev: o que o preço pede</span><span>2</span></div>
<div class="g"><div><h2>Investimento é o ponto frágil</h2>{investment_chart(d)}</div>
<div><h2>O que isso significa</h2><p>A depreciação volta ao fluxo de caixa, mas parte dela vem de bens arrendados, cujo pagamento não aparece no CapEx. Somados, CapEx médio e arrendamentos chegam a {pct(ca.capex_to_revenue)} da receita, acima da D&amp;A.</p>
<p>O preço pede então um WACC de {pct(e.combined_wacc)}. Ele cabe na faixa do beta ({pct(low)} a {pct(high)}), mas equivale ao Tesouro Prefixado 2035, de {pct(bond, 2)}.</p></div></div>
<div class="g"><div><h2>Cada evidência</h2>{evidence}</div><div><h2>Premissas</h2>{premises}</div></div>
<h2>Projeção com as premissas medidas</h2>{projection}
<div class="g"><div><h2>O que daria razão ao mercado</h2><p>Margem EBIT acima de {pct(ca.ebit_margin)}, investimento que continue abaixo da média histórica, ou juros longos menores. Os pares, a {mult(e.peer_median)} o EBITDA, apontam nessa direção, embora AB InBev e Heineken sejam avaliadas em moedas de juro menor.</p></div>
<div><h2>O que ainda não sei</h2><p>O beta tem erro padrão de {num(e.beta.standard_error, 2)}. Na simulação, só {above} dos casos passam da cotação, mas as faixas sorteadas são escolhas minhas. Câmbio e regiões não são modelados em separado.</p></div></div>
<div class="f">Fontes: Ambev, Form 20-F de 2016 a 2025 e releases do 4T25 e do 3T26 (SEC); Yahoo Finance; Tesouro Direto; Damodaran; releases dos pares. Modelo, dados, Excel e testes em github.com/LucasAm0rim/DCF-da-Ambev.</div></section></html>"""


if __name__ == "__main__":
    html = build(report.compute(dcf.load_inputs()))
    chrome = next(filter(None, map(shutil.which, ("google-chrome", "chromium", "chrome"))), None)
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "resumo.html"
        source.write_text(html, encoding="utf-8")
        if chrome is None:
            shutil.copy(source, TARGET.with_suffix(".html"))
            sys.exit("Chrome não encontrado: gravei reports/resumo_ambev.html para imprimir à mão.")
        command = [chrome, "--headless", "--no-sandbox", "--no-pdf-header-footer",
                   f"--print-to-pdf={TARGET}", source.as_uri()]  # fmt: skip
        subprocess.run(command, check=True, capture_output=True, timeout=90)
    print(f"{TARGET.name} gerado.")
