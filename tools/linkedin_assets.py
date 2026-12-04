"""Gera as peças de divulgação (LinkedIn e GitHub) a partir do próprio modelo.

Direção visual: jornal financeiro impresso. Papel creme texturizado, títulos em
serifa pesada, fios e versaletes de cabeçalho, acentos em vermelho-escuro e
faixas de gravura (guilhoché) geradas por código. Nenhuma imagem de terceiros.

Todos os números vêm de dcf.py / report.py, como no relatório executivo.
Saídas em docs/linkedin/:

    carrossel.pdf           documento para post do LinkedIn, 16:9 (1920 × 1080), pensado para desktop
    slide-01.png ... .png   cada página como imagem (a primeira serve de capa)
    linkedin-banner.png     imagem de fundo do perfil (1584 × 396)
    social-preview.png      prévia do repositório no GitHub (1280 × 640)

Uso (requer Google Chrome instalado; o Playwright é baixado só para esta execução):

    uv run --with playwright python tools/linkedin_assets.py
"""

from __future__ import annotations

import base64
import math
import random
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import dcf  # noqa: E402
import report  # noqa: E402
from report import brl, num, pct, pp  # noqa: E402

OUT = ROOT / "docs" / "linkedin"
AUTHOR = "Lucas Amorim"
REPO = "github.com/SEU-USUARIO/dcf-ambev"
FONTS = ROOT / "static" / "fonts"

PAPER, INK, INK_2, MUTED = "#ebe4d6", "#1b1915", "#4a453c", "#7d766a"
RED, SAGE, CHAR = "#8e2b22", "#5f6e57", "#2a2825"
# Tons das faixas de gravura (inspirados em cédulas, desenhados por código).
STRIPS = [("#e7b3b9", "#b34f62"), ("#e4ddc6", "#6d6656"), ("#cfe0da", "#3f7d74"),
          ("#e6d2a8", "#8a6a2c"), ("#e9bcc4", "#a2405a")]  # fmt: skip


def _font(name: str) -> str:
    return "data:font/woff2;base64," + base64.b64encode((FONTS / name).read_bytes()).decode()


NOISE = (
    "data:image/svg+xml;utf8,"
    "<svg xmlns='http://www.w3.org/2000/svg' width='400' height='400'>"
    "<filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='3' stitchTiles='stitch'/>"
    "<feColorMatrix type='saturate' values='0'/></filter>"
    "<rect width='100%25' height='100%25' filter='url(%23n)' opacity='.55'/></svg>"
)

CSS = f"""
@font-face {{ font-family: Playfair; src: url('{_font("playfair-display-latin-wght-normal.woff2")}'); font-weight: 400 900; }}
@font-face {{ font-family: SourceSerif; src: url('{_font("source-serif-4-latin-wght-normal.woff2")}'); font-weight: 200 900; }}
@font-face {{ font-family: SourceSerif; font-style: italic; src: url('{_font("source-serif-4-latin-wght-italic.woff2")}'); font-weight: 200 900; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: SourceSerif, Georgia, serif; color: {INK}; -webkit-font-smoothing: antialiased;
    font-variant-numeric: lining-nums; font-feature-settings: "lnum" 1; }}

.page {{ position: relative; overflow: hidden; background: {PAPER}; page-break-after: always; }}
.slide {{ width: 1920px; height: 1080px; padding: 54px 96px 0; display: flex; flex-direction: column; }}
/* papel: granulado, dobras e vinheta */
.page::before {{ content: ""; position: absolute; inset: 0; background-image: url("{NOISE}");
    mix-blend-mode: multiply; opacity: .22; pointer-events: none; z-index: 0; }}
.page::after {{ content: ""; position: absolute; inset: 0; pointer-events: none; z-index: 0;
    background:
      linear-gradient(104deg, transparent 38%, rgba(255,255,255,.28) 39%, transparent 41%),
      linear-gradient(176deg, transparent 61%, rgba(0,0,0,.035) 61.5%, transparent 64%),
      radial-gradient(ellipse at 50% 45%, transparent 55%, rgba(60,45,20,.16) 100%); }}
.page > * {{ position: relative; z-index: 1; }}

/* cabeçalho de jornal */
.mast .r3 {{ height: 3px; background: {INK}; }}
.mast .r1 {{ height: 1px; background: {INK}; margin-top: 4px; }}
.mrow {{ display: flex; align-items: center; gap: 26px; padding: 14px 0; }}
.mrow .blk {{ width: 64px; height: 28px; background: {RED}; }}
.mrow .sc {{ font-size: 19px; letter-spacing: .28em; text-transform: uppercase; font-weight: 600; }}
.mrow .bar {{ width: 1px; height: 26px; background: {INK}; }}
.mrow .fill {{ flex: 1; }}
.mrow .lines {{ width: 160px; height: 22px; background: repeating-linear-gradient({INK} 0 2px, transparent 2px 6px); }}
.compact .mrow {{ gap: 16px; padding: 10px 0; }}
.compact .mrow .sc {{ font-size: 14px; letter-spacing: .2em; }}
.compact .mrow .date {{ font-size: 15px; }}
.compact .mrow .blk {{ width: 44px; height: 20px; }}
.compact .mrow .lines {{ width: 90px; }}
.mrow .date {{ font-size: 19px; font-style: italic; color: {INK_2}; }}

/* rodapé */
.page > .foot {{ position: absolute; left: 96px; right: 96px; bottom: 36px; display: flex; gap: 14px; height: 56px; z-index: 3; }}
.foot .s {{ width: 70px; background: {SAGE}; }}
.foot .m {{ flex: 1; background: {CHAR}; color: #e9e1d0; display: flex; align-items: center;
    justify-content: space-between; padding: 0 34px; font-size: 19px; letter-spacing: .22em; text-transform: uppercase; }}

.kicker {{ font-size: 20px; letter-spacing: .3em; text-transform: uppercase; color: {RED}; font-weight: 700; }}
h1 {{ font-family: Playfair; font-weight: 900; font-size: 168px; line-height: .9; letter-spacing: -.015em; }}
h2 {{ font-family: Playfair; font-weight: 900; font-size: 112px; line-height: 1.0; letter-spacing: -.012em; }}
.deck {{ font-style: italic; font-size: 34px; line-height: 1.32; color: {INK_2}; }}
.deck b {{ font-style: normal; color: {INK}; }}
.rule {{ height: 1.5px; background: {INK}; }}
.rule2 {{ border-top: 1.5px solid {INK}; border-bottom: 1px solid {INK}; height: 6px; }}
.vrule {{ width: 1.5px; background: {INK}; align-self: stretch; }}
.redbar {{ position: absolute; right: 40px; top: 150px; width: 26px; height: 520px; background: {RED};
    -webkit-mask: linear-gradient(transparent, #000 4%, #000 82%, transparent); }}
.num {{ font-family: Playfair; font-weight: 900; letter-spacing: -.02em; line-height: .95; }}
.lbl {{ font-size: 20px; letter-spacing: .22em; text-transform: uppercase; color: {INK_2}; font-weight: 600; }}
.body {{ font-size: 27px; line-height: 1.42; color: {INK_2}; }}
.body b {{ color: {INK}; }}
.halftone {{ background-image: radial-gradient(circle, {INK} 1.4px, transparent 1.9px); background-size: 7px 7px; }}
.hatch {{ background: repeating-linear-gradient(-45deg, {INK} 0 2px, transparent 2px 7px); }}
.quote {{ font-family: Playfair; font-weight: 700; font-style: italic; font-size: 46px; line-height: 1.15; }}
"""


# --------------------------------------------------------------------------- #
# Elementos gráficos gerados por código
# --------------------------------------------------------------------------- #


def guilloche(w: int, h: int, bg: str, ink: str, seed: int) -> str:
    """Padrão de gravura tipo cédula: ondas sobrepostas formando moiré + hachura fina."""
    rnd = random.Random(seed)
    k1, k2 = rnd.uniform(2.5, 5) * 2 * math.pi / w, rnd.uniform(7, 13) * 2 * math.pi / w
    a1, a2 = h * rnd.uniform(0.18, 0.3), h * rnd.uniform(0.05, 0.1)
    paths = []
    for i in range(46):
        ph = i * 2 * math.pi / 46
        pts = " ".join(
            f"{x:.1f},{h / 2 + a1 * math.sin(k1 * x + ph) + a2 * math.sin(k2 * x - 2 * ph):.1f}"
            for x in range(0, w + 8, 8)
        )
        paths.append(f"<polyline points='{pts}'/>")
    hatch = "".join(
        f"<line x1='{x}' y1='0' x2='{x - h * 0.6:.0f}' y2='{h}'/>" for x in range(0, w + h, 9)
    )
    cx, cy, rr = w * rnd.uniform(0.6, 0.85), h / 2, h * 0.42
    rosette = "".join(
        "<polyline points='" + " ".join(
            f"{cx + (rr * (.62 + .38 * math.cos(9 * t))) * math.cos(t + j * .07):.1f},"
            f"{cy + (rr * (.62 + .38 * math.cos(9 * t))) * math.sin(t + j * .07):.1f}"
            for t in [s * 2 * math.pi / 220 for s in range(221)]
        ) + "'/>"
        for j in range(14)
    )  # fmt: skip
    return (
        f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='0 0 {w} {h}' preserveAspectRatio='none'>"
        f"<rect width='{w}' height='{h}' fill='{bg}'/>"
        f"<g stroke='{ink}' stroke-width='.5' opacity='.28'>{hatch}</g>"
        f"<g fill='none' stroke='{ink}' stroke-width='.9' opacity='.62'>{''.join(paths)}</g>"
        f"<g fill='none' stroke='{ink}' stroke-width='.8' opacity='.55'>{rosette}</g></svg>"
    )


def strips(w: int, h_each: int, n: int, seed: int = 7) -> str:
    out = []
    for i in range(n):
        bg, ink = STRIPS[(i + seed) % len(STRIPS)]
        out.append(
            f"<div style='height:{h_each}px;line-height:0'>{guilloche(w, h_each, bg, ink, seed * 10 + i)}</div>"
        )
    return "".join(out)


def torn(w: int, h: int, seed: int, color: str = CHAR) -> str:
    """Faixa de papel rasgado (borda superior irregular)."""
    rnd = random.Random(seed)
    pts, x = [], 0.0
    while x < w:
        pts.append(f"{x:.0f},{rnd.uniform(0, 26) + 18 * math.sin(x / 210):.0f}")
        x += rnd.uniform(10, 26)
    pts += [f"{w},40", f"{w},{h}", f"0,{h}"]
    return (
        f"<svg width='{w}' height='{h}' viewBox='0 0 {w} {h}' style='display:block'>"
        f"<polygon points='{' '.join(pts)}' fill='{color}'/></svg>"
    )


def mast(right: str, compact: bool = False) -> str:
    cls = "mast compact" if compact else "mast"
    return f"""<div class="{cls}"><div class="r3"></div>
      <div class="mrow"><span class="blk"></span><span class="sc">Valuation</span><span class="bar"></span>
      <span class="sc">Fluxo de caixa descontado</span><span class="bar"></span><span class="sc">Ambev · ABEV3</span>
      <span class="fill"></span><span class="date">{right}</span><span class="lines"></span></div>
      <div class="r3"></div><div class="r1"></div></div>"""


def foot(page: int, total: int) -> str:
    return (
        f'<div class="foot"><span class="s"></span><div class="m"><span>{AUTHOR}</span>'
        f"<span>Estudo acadêmico · não é recomendação</span><span>{page:02d} / {total:02d}</span></div>"
        f'<span class="s"></span></div>'
    )


# --------------------------------------------------------------------------- #
# Slides 16:9
# --------------------------------------------------------------------------- #


def slides(d: report.ReportData) -> list[str]:
    r, a, b = d.base, d.assumptions, d.inputs.base
    price, fv = r.share_price, r.fair_value_per_share
    sc = [s.fair_value_per_share for s in d.scenarios.values()]
    bw = d.breakeven_wacc
    date = report.br_date(b.price_date)
    down = r.upside < 0
    n = 7

    # ---- faixa de valor (escala comum)
    ranges = d.value_range()
    lo = math.floor(min(min(x[1] for x in ranges), price) - 0.5)
    hi = math.ceil(max(max(x[2] for x in ranges), price) + 0.5)

    def pos(v: float) -> float:
        return (v - lo) / (hi - lo) * 100

    ticks = "".join(
        f"<div style='position:absolute;left:{pos(t):.2f}%;top:0;bottom:0;border-left:1px dotted {MUTED}'></div>"
        f"<div style='position:absolute;left:{pos(t):.2f}%;bottom:-42px;transform:translateX(-50%);font-size:22px;color:{INK_2};white-space:nowrap'>R$ {t}</div>"
        for t in range(lo, hi + 1)
    )
    labels = "".join(
        f"<div style='height:130px;display:flex;flex-direction:column;justify-content:center'>"
        f"<div style='font-family:Playfair;font-weight:700;font-size:32px;line-height:1.05'>{lbl}</div>"
        f"<div style='font-style:italic;font-size:25px;color:{INK_2};margin-top:6px'>{brl(x0)} – {brl(x1)}</div></div>"
        for lbl, x0, x1 in ranges
    )
    bars_ff = "".join(
        f"<div style='height:130px;position:relative'><div class='hatch' style='position:absolute;top:46px;height:38px;"
        f"left:{pos(x0):.2f}%;width:{pos(x1) - pos(x0):.2f}%;border:2px solid {INK}'></div></div>"
        for _, x0, x1 in ranges
    )
    ff_chart = f"""<div style="display:grid;grid-template-columns:330px 1fr;gap:30px">
      <div>{labels}</div>
      <div style="position:relative">{ticks}
        <div style="position:absolute;left:{pos(fv):.2f}%;top:-14px;bottom:0;border-left:4px solid {INK}"></div>
        <div style="position:absolute;left:{pos(price):.2f}%;top:-14px;bottom:0;border-left:4px dashed {RED}"></div>
        <div style="position:relative">{bars_ff}</div></div></div>"""

    # ---- tornado (4 maiores)
    top = d.tornado[:4]
    mx = max(t.spread for t in top)
    t_rows = "".join(
        f"<div style='display:grid;grid-template-columns:420px 1fr 240px;align-items:center;gap:28px;padding:26px 0;border-bottom:1px solid {INK}'>"
        f"<div><div style='font-family:Playfair;font-weight:700;font-size:32px'>{report.ASSUMPTION_LABELS[t.field]}</div>"
        f"<div style='font-style:italic;font-size:23px;color:{INK_2}'>choque de ±{num(t.shock * 100, 1)} p.p.</div></div>"
        f"<div class='halftone' style='height:44px;width:{t.spread / mx * 100:.1f}%;{'background-color:rgba(142,43,34,.18)' if i == 0 else ''}'></div>"
        f"<div class='num' style='font-size:52px;text-align:right;white-space:nowrap'>{brl(t.spread)}</div></div>"
        for i, t in enumerate(top)
    )

    # ---- FCFF (barras em meio-tom + linha de tinta, valores reais desde zero)
    fc = [p.fcff for p in r.projections]
    cw, ch, pad, top_ = 1728, 210, 60, 70
    bw_ = 150
    gap = (cw - 2 * pad - bw_ * len(fc)) / (len(fc) - 1)
    ymax = max(fc) * 1.12
    xs = [pad + i * (bw_ + gap) + bw_ / 2 for i in range(len(fc))]
    ys = [top_ + ch - v / ymax * ch for v in fc]
    bars = "".join(
        f"<rect x='{x - bw_ / 2:.0f}' y='{y:.0f}' width='{bw_}' height='{top_ + ch - y:.0f}' fill='url(#ht)'/>"
        f"<text x='{x:.0f}' y='{y - 52:.0f}' text-anchor='middle' font-family='Playfair' font-weight='900' font-size='34' fill='{INK}'>{num(v / 1000, 1)}</text>"
        f"<text x='{x:.0f}' y='{top_ + ch + 32:.0f}' text-anchor='middle' font-family='SourceSerif' font-size='24' fill='{INK_2}'>{p.year}</text>"
        for x, y, v, p in zip(xs, ys, fc, r.projections, strict=True)
    )
    line = " ".join(f"{x:.0f},{y - 16:.0f}" for x, y in zip(xs, ys, strict=True))
    fcff_svg = f"""<svg width='{cw}' height='{top_ + ch + 44}' viewBox='0 0 {cw} {top_ + ch + 44}' style='display:block;overflow:visible'>
      <defs><pattern id='ht' width='8' height='8' patternUnits='userSpaceOnUse'><circle cx='4' cy='4' r='2' fill='{INK}'/></pattern>
      <filter id='ink'><feTurbulence baseFrequency='.9' numOctaves='2' seed='3'/><feDisplacementMap in='SourceGraphic' scale='5'/></filter></defs>
      {bars}<polyline points='{line}' fill='none' stroke='{INK}' stroke-width='7' stroke-linejoin='round' filter='url(#ink)'/>
      <line x1='0' y1='{top_ + ch}' x2='{cw}' y2='{top_ + ch}' stroke='{INK}' stroke-width='2'/></svg>"""

    cover_right = f"""<div style="position:relative;width:640px">
      {strips(640, 138, 5, seed=3)}
      <div style="position:absolute;left:-60px;right:0;top:236px;background:{PAPER};padding:22px 40px 24px;
           border-top:3px solid {INK};border-bottom:1px solid {INK};box-shadow:0 10px 0 -6px {INK}">
        <div class="lbl">Valor justo por ação</div>
        <div class="num" style="font-size:140px;margin-top:6px">{brl(fv)}</div>
        <div class="deck" style="font-size:27px;margin-top:20px"><b style="color:{RED}">{pct(abs(r.upside))} {"abaixo" if down else "acima"}</b> da cotação de {brl(price)}</div>
      </div></div>"""

    return [
        # 1. capa
        f"""<section class="page slide">{mast(f"Cotação de {date}")}
          <div class="redbar"></div>
          <div style="display:flex;gap:90px;margin-top:62px;align-items:flex-start">
            <div style="flex:1">
              <div class="kicker">Estudo de valuation</div>
              <h1 style="margin-top:22px">Quanto vale<br>a Ambev?</h1>
              <div class="rule" style="margin:40px 0 28px"></div>
              <div class="deck">Um modelo de fluxo de caixa descontado, testado premissa por premissa, e
                o que a cotação de mercado revela sobre o custo de capital.</div>
              <div style="display:flex;gap:56px;margin-top:44px">
                <div><div class="lbl">Cenários</div><div class="num" style="font-size:44px;margin-top:8px">{brl(min(sc))} – {brl(max(sc))}</div></div>
                <div class="vrule"></div>
                <div><div class="lbl">WACC no preço</div><div class="num" style="font-size:44px;margin-top:8px">{pct(bw, 2) if bw else "n/d"}</div></div>
              </div>
            </div>{cover_right}
          </div>{foot(1, n)}</section>""",
        # 2. método
        f"""<section class="page slide">{mast("O método")}
          <div style="display:flex;align-items:flex-end;gap:70px;margin-top:50px">
            <h2>Do faturamento<br>ao valor.</h2>
            <div class="deck" style="max-width:720px;padding-bottom:10px">Fluxo de caixa livre para a firma, projetado
              por cinco anos e levado à perpetuidade.</div></div>
          <div class="rule2" style="margin:42px 0 0"></div>
          <div style="display:grid;grid-template-columns:1fr 1.5px 1fr 1.5px 1fr 1.5px 1fr;gap:38px;margin-top:38px">
            {
            "".join(
                ("<div class='vrule'></div>" if i else "")
                + f"<div><div class='num' style='font-size:84px;color:{RED}'>{i + 1}</div>"
                f"<div style='font-family:Playfair;font-weight:700;font-size:36px;margin:12px 0 14px;line-height:1.1'>{t}</div>"
                f"<div class='body'>{txt}</div></div>"
                for i, (t, txt) in enumerate(
                    [
                        (
                            "Projeção 2027–2031",
                            f"Receita crescendo <b>{pct(a.revenue_growth)}</b> ao ano, margem EBIT de <b>{pct(a.ebit_margin)}</b>; D&amp;A, CapEx e capital de giro proporcionais à receita.",
                        ),
                        (
                            "Perpetuidade de Gordon",
                            f"WACC de <b>{pct(a.wacc)}</b> e crescimento perpétuo de <b>{pct(a.terminal_growth)}</b>. Combinações com WACC ≤ g são recusadas.",
                        ),
                        (
                            "Da firma ao acionista",
                            f"Enterprise Value de <b>{report.bi(r.enterprise_value)}</b>, mais <b>{report.bi(r.net_cash)}</b> de caixa líquido, dividido pelas ações diluídas.",
                        ),
                        (
                            "Testes de robustez",
                            "Cenários, duas grades de sensibilidade, tornado e o WACC que justifica a cotação.",
                        ),
                    ]
                )
            )
        }
          </div>
          <div style="margin-top:46px;border:1.5px solid {
            INK
        };padding:20px 34px;display:flex;justify-content:space-between;align-items:center">
            <span class="lbl">A equação</span>
            <span style="font-style:italic;font-size:34px">FCFF = EBIT × (1 − t) + D&amp;A − CapEx − ΔCapital de giro</span>
          </div>{foot(2, n)}</section>""",
        # 3. faixa de valor
        f"""<section class="page slide">{mast("Faixa de valor")}
          <div style="display:grid;grid-template-columns:520px 1fr;gap:70px;margin-top:56px">
            <div><h2 style="font-size:100px">Onde o valor pode estar.</h2>
              <div class="rule" style="margin:34px 0 26px"></div>
              <div class="body">Cada análise produz um intervalo. Nenhuma produz um número único.</div>
              <div style="margin-top:38px;display:grid;gap:16px;font-size:25px">
                <div><span style="display:inline-block;width:46px;border-top:4px solid {INK};vertical-align:middle;margin-right:14px"></span>Caso base <b>{brl(fv)}</b></div>
                <div><span style="display:inline-block;width:46px;border-top:4px dashed {RED};vertical-align:middle;margin-right:14px"></span>Cotação <b>{brl(price)}</b></div>
              </div></div>
            <div style="margin-top:24px">{ff_chart}</div>
          </div>{foot(3, n)}</section>""",
        # 4. tornado
        f"""<section class="page slide">{mast("Sensibilidade")}
          <div style="display:grid;grid-template-columns:600px 1fr;gap:90px;margin-top:56px">
            <div><h2>O que<br>mais pesa.</h2>
              <div class="rule" style="margin:34px 0 30px"></div>
              <div style="border-left:10px solid {RED};padding-left:28px" class="quote">O custo de capital move o valor mais do que o dobro de qualquer premissa operacional.</div>
              <div class="body" style="margin-top:30px">Uma premissa por vez, as demais fixas. Antes de refinar
                projeções, a prioridade é validar o WACC.</div></div>
            <div><div class="lbl" style="display:flex;justify-content:space-between;border-bottom:3px solid {INK};padding-bottom:12px">
                <span>Premissa</span><span>Amplitude do valor por ação</span></div>{t_rows}</div>
          </div>{foot(4, n)}</section>""",
        # 5. preço implícito
        f"""<section class="page slide">{mast("Leitura do preço")}
          <div style="margin-top:56px"><h2>O que o preço embute.</h2>
            <div class="deck" style="margin-top:22px;max-width:1300px">Mantidas as premissas operacionais, que custo de
              capital faz o modelo chegar exatamente aos {brl(price)} da cotação?</div></div>
          <div class="rule2" style="margin:46px 0 0"></div>
          <div style="display:grid;grid-template-columns:1fr 1.5px 1fr 1.5px 1fr;gap:60px;margin-top:46px;align-items:start">
            <div><div class="lbl">WACC adotado</div><div class="num" style="font-size:168px;margin-top:14px">{pct(a.wacc)}</div></div>
            <div class="vrule"></div>
            <div><div class="lbl" style="color:{RED}">WACC no preço</div><div class="num" style="font-size:168px;margin-top:14px;color:{RED}">{pct(bw, 2) if bw else "n/d"}</div></div>
            <div class="vrule"></div>
            <div><div class="lbl">Diferença</div><div class="num" style="font-size:84px;margin-top:14px;white-space:nowrap">{pp(bw - a.wacc, 2) if bw else "n/d"}</div>
              <div class="body" style="margin-top:20px">Cabe na margem de erro normal de estimar beta,
                prêmio de risco e taxa livre de risco.</div></div>
          </div>{foot(5, n)}</section>""",
        # 6. fragilidade
        f"""<section class="page slide">{mast("Nota de cautela")}
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:100px;margin-top:56px">
            <div><h2>A fragilidade que deixei à vista.</h2>
              <div class="rule" style="margin:34px 0 28px"></div>
              <div class="body">Nos últimos doze meses, a depreciação supera o investimento. Levado à
                perpetuidade, isso supõe <b>ativos encolhendo enquanto a receita cresce para sempre</b>,
                o que infla o valor terminal. Mantive o caso base e mostrei o ajuste ao lado.</div>
              <div style="margin-top:40px;display:grid;gap:22px">
                <div style="display:grid;grid-template-columns:240px 1fr 110px;align-items:center;gap:22px;font-size:26px">
                  <span>D&amp;A / receita</span><div class="halftone" style="height:34px;width:{a.da_to_revenue / max(a.da_to_revenue, a.capex_to_revenue) * 100:.0f}%"></div><b>{pct(a.da_to_revenue)}</b></div>
                <div style="display:grid;grid-template-columns:240px 1fr 110px;align-items:center;gap:22px;font-size:26px">
                  <span>CapEx / receita</span><div class="hatch" style="height:34px;border:2px solid {INK};width:{a.capex_to_revenue / max(a.da_to_revenue, a.capex_to_revenue) * 100:.0f}%"></div><b>{pct(a.capex_to_revenue)}</b></div>
              </div></div>
            <div style="border-left:1.5px solid {INK};padding-left:80px;display:flex;flex-direction:column;justify-content:center;gap:34px">
              <div><div class="lbl">Caso base</div><div class="num" style="font-size:150px;margin-top:10px">{brl(fv)}</div></div>
              <div class="rule"></div>
              <div><div class="lbl" style="color:{RED}">Com CapEx = D&amp;A na perpetuidade</div>
                <div class="num" style="font-size:150px;margin-top:10px;color:{RED}">{brl(d.alt.fair_value_per_share)}</div></div>
            </div>
          </div>{foot(6, n)}</section>""",
        # 7. conclusão
        f"""<section class="page slide">{mast("Conclusão")}
          <div style="display:grid;grid-template-columns:1fr 600px;gap:90px;margin-top:50px">
            <div><h2>Um intervalo, não um preço-alvo.</h2>
              <div class="deck" style="margin-top:26px">O modelo <b>não encontra diferença robusta</b> entre valor e
                preço. Nos cenários, o valor vai de <b>{brl(min(sc))}</b> a <b>{brl(max(sc))}</b>.</div></div>
            <div style="border-top:3px solid {INK};padding-top:20px;display:grid;gap:14px;font-size:25px">
              <div class="lbl">Por trás do estudo</div>
              <div>Python · Streamlit · Plotly</div>
              <div>Fórmulas isoladas, <b>{_count_tests()} testes</b> automatizados</div>
              <div>Relatório gerado pelo próprio modelo</div>
              <div style="font-style:italic;color:{RED};font-weight:600">{REPO}</div>
            </div>
          </div>
          <div style="position:absolute;left:0;right:0;bottom:0;height:520px">
            <div style="position:absolute;left:96px;right:96px;top:0">
              <div class="lbl" style="margin-bottom:6px">Fluxo de caixa livre projetado, R$ bilhões</div>{fcff_svg}</div>
            <div style="position:absolute;left:0;right:0;bottom:0">{torn(1920, 150, 11)}</div>
          </div>
          {foot(7, n)}</section>""",
    ]


def banner() -> str:
    """Fundo do perfil do LinkedIn (a foto cobre o canto inferior esquerdo no desktop)."""
    return f"""<section class="page" style="width:1584px;height:396px;padding:0">
      <div style="position:absolute;left:0;top:0;bottom:0;width:560px">{strips(560, 79, 5, seed=1)}</div>
      <div style="position:absolute;left:560px;top:0;bottom:0;width:14px;background:{RED}"></div>
      <div style="position:absolute;left:640px;right:70px;top:46px">
        <div class="mast"><div class="r3"></div><div class="r1"></div></div>
        <div class="kicker" style="margin-top:22px">Valuation · Modelagem financeira · Python</div>
        <div style="font-family:Playfair;font-weight:900;font-size:60px;line-height:1;margin-top:14px;white-space:nowrap">Números que se sustentam<br>em premissas.</div>
        <div style="margin-top:18px;font-style:italic;font-size:22px;color:{INK_2}">Estudo em destaque: Ambev (ABEV3) por fluxo de caixa descontado</div>
      </div></section>"""


def social_preview(d: report.ReportData) -> str:
    r = d.base
    return f"""<section class="page" style="width:1280px;height:640px;padding:40px 64px">
      {mast("Estudo acadêmico", compact=True)}
      <div style="display:flex;gap:60px;margin-top:40px">
        <div style="flex:1"><div class="kicker">Estudo de valuation</div>
          <div style="font-family:Playfair;font-weight:900;font-size:96px;line-height:.92;margin-top:16px">Quanto vale<br>a Ambev?</div>
          <div class="deck" style="font-size:24px;margin-top:22px">Fluxo de caixa descontado em Python, com cenários,
            sensibilidade e testes.</div></div>
        <div style="position:relative;width:400px">{strips(400, 72, 5, seed=3)}
          <div style="position:absolute;left:-40px;right:-10px;top:110px;background:{PAPER};padding:12px 24px;border-top:3px solid {INK};border-bottom:1px solid {INK}">
            <div class="lbl" style="font-size:14px">Valor justo por ação</div>
            <div class="num" style="font-size:84px">{brl(r.fair_value_per_share)}</div></div></div>
      </div></section>"""


def _count_tests() -> int:
    """Número de testes coletados pelo pytest (inclui casos parametrizados)."""
    out = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    ).stdout  # fmt: skip
    match = re.search(r"(\d+) tests? collected", out)
    if not match:
        raise RuntimeError("Não foi possível contar os testes:\n" + out)
    return int(match.group(1))


def _nbsp(html: str) -> str:
    """Mantém 'R$' junto do número na quebra de linha."""
    return html.replace("R$ ", "R$&nbsp;")


def _doc(body: str) -> str:
    return f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{_nbsp(body)}</body></html>"


def main() -> None:
    from playwright.sync_api import sync_playwright

    data = report.compute(dcf.load_inputs())
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("slide-*.png"):
        old.unlink()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")

        def render(html: str, w: int, h: int):
            page = browser.new_page(viewport={"width": w, "height": h})
            page.set_content(_doc(html), wait_until="load")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(400)
            return page

        page = render("".join(slides(data)), 1920, 1080)
        page.pdf(path=str(OUT / "carrossel.pdf"), width="1920px", height="1080px", print_background=True,
                 margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})  # fmt: skip
        for i, el in enumerate(page.locator("section.slide").all(), start=1):
            el.screenshot(path=str(OUT / f"slide-{i:02d}.png"))
        render(banner(), 1584, 396).screenshot(path=str(OUT / "linkedin-banner.png"))
        render(social_preview(data), 1280, 640).screenshot(path=str(OUT / "social-preview.png"))
        browser.close()
    print(f"Peças geradas em {OUT}")


if __name__ == "__main__":
    main()
