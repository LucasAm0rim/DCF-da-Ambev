"""Interface Streamlit do DCF da Ambev (ABEV3).

Esta camada apenas coleta premissas, chama dcf.py / report.py e apresenta os
resultados. Nenhuma fórmula financeira é implementada aqui.

    uv run streamlit run app.py
"""

from __future__ import annotations

import itertools
import math
from html import escape

import plotly.graph_objects as go
import streamlit as st

import dcf
import report
from report import bi, brl, mi, mult, num, pct, pp

st.set_page_config(
    page_title="Ambev · Valuation",
    page_icon=":material/show_chart:",
    layout="wide",
    initial_sidebar_state="auto",
)

# --------------------------------------------------------------------------- #
# Linguagem visual: tipografia em primeiro plano, superfícies brancas sobre
# cinza-claro, um único azul de destaque e muito espaço em branco.
# --------------------------------------------------------------------------- #

FONT = "-apple-system, BlinkMacSystemFont, 'SF Pro Text', Inter, 'Segoe UI', Roboto, sans-serif"
INK = "#1d1d1f"
INK_2 = "#6e6e73"
MUTED = "#86868b"
LINE = "#d2d2d7"
HAIR = "#ececf0"
BG = "#f5f5f7"
CARD = "#ffffff"
ACCENT = "#0071e3"
ACCENT_SOFT = "#a8cbf3"
ACCENT_TINT = "#b9d4f6"
GRAY_BAR = "#d2d2d7"
GRAY_DARK = "#48484a"
RED = "#d70015"
GREEN = "#248a3d"
AMBER = "#ff9f0a"
# Cenários são ordinais (pior → melhor): cinza, azul, grafite, sempre rotulados no eixo.
SCENARIO_COLORS = {"Pessimista": "#aeaeb2", "Base": ACCENT, "Otimista": GRAY_DARK}

CSS = f"""
<style>
  .stApp {{ background: {BG}; }}
  .stApp, .stApp p, .stApp li, .stApp button, .stApp input, .stApp label, .stApp td, .stApp th {{
      font-family: {FONT}; -webkit-font-smoothing: antialiased; }}
  [data-testid="stHeader"] {{ background: rgba(245,245,247,.72);
      backdrop-filter: saturate(180%) blur(20px); }}
  .block-container {{ max-width: 1160px; padding-top: 3.2rem; padding-bottom: 4rem; }}

  /* barra lateral */
  [data-testid="stSidebar"] {{ background: #fbfbfd; border-right: 1px solid {HAIR}; }}
  [data-testid="stSidebar"] .side-title {{ font-size: 21px; font-weight: 600; color: {INK};
      letter-spacing: -.01em; margin-bottom: .15rem; }}
  [data-testid="stSidebar"] .side-sub {{ font-size: 13px; color: {MUTED}; line-height: 1.45; }}
  [data-testid="stSidebar"] .side-group {{ font-size: 13px; font-weight: 600; color: {MUTED};
      margin: 1.6rem 0 .1rem 0; }}

  /* abertura */
  .hero {{ padding: .4rem 0 2.4rem 0; }}
  .hero .kicker {{ font-size: 17px; font-weight: 600; color: {INK}; }}
  .hero .kicker span {{ color: {MUTED}; font-weight: 500; margin-left: .4rem; }}
  .hero .price {{ font-size: clamp(56px, 8vw, 96px); font-weight: 700; color: {INK};
      letter-spacing: -.04em; line-height: 1.02; margin: .5rem 0 .9rem -.04em; }}
  .hero .lede {{ font-size: 21px; color: {INK_2}; line-height: 1.38; max-width: 720px;
      letter-spacing: .004em; }}
  .hero .lede b {{ color: {INK}; font-weight: 600; }}
  .neg {{ color: {RED} !important; }}
  .pos {{ color: {GREEN} !important; }}
  .hero .fine {{ font-size: 12px; color: {MUTED}; margin-top: 1.2rem; max-width: 720px;
      line-height: 1.5; }}

  /* faixa de números */
  .stats {{ display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); background: {CARD};
      border-radius: 18px; padding: 1.35rem 0; }}
  .stat {{ padding: 0 1.3rem; border-left: 1px solid {HAIR}; }}
  .stat:first-child {{ border-left: none; }}
  .stat .l {{ font-size: 12px; color: {MUTED}; }}
  .stat .v {{ font-size: 24px; font-weight: 600; color: {INK}; letter-spacing: -.015em;
      margin-top: .3rem; white-space: nowrap; }}
  .stat .s {{ font-size: 12px; color: {MUTED}; margin-top: .2rem; }}
  @media (max-width: 1180px) {{
    .stats {{ grid-template-columns: repeat(3, 1fr); row-gap: 1.4rem; }}
    .stat:nth-child(4) {{ border-left: none; }} }}
  @media (max-width: 640px) {{
    .stats {{ grid-template-columns: repeat(2, 1fr); }}
    .stat:nth-child(odd) {{ border-left: none; }}
    .stat:nth-child(even) {{ border-left: 1px solid {HAIR}; }}
    .hero .lede {{ font-size: 18px; }} }}

  /* aviso */
  .notice {{ background: {CARD}; border-radius: 18px; padding: 1.05rem 1.4rem; margin-top: .9rem;
      font-size: 15px; color: {INK_2}; line-height: 1.47; }}
  .notice b {{ color: {INK}; font-weight: 600; }}
  .dot {{ display: inline-block; width: 8px; height: 8px; border-radius: 50%;
      margin-right: .55rem; vertical-align: 1px; }}

  /* títulos */
  .h2 {{ font-size: 32px; font-weight: 700; color: {INK}; letter-spacing: -.022em;
      line-height: 1.12; margin: 3.4rem 0 .35rem 0; }}
  .h3 {{ font-size: 21px; font-weight: 600; color: {INK}; letter-spacing: -.012em;
      margin: 0 0 .15rem 0; }}
  .sub {{ font-size: 17px; color: {INK_2}; line-height: 1.47; margin: 0 0 1.3rem 0;
      max-width: 760px; }}
  .cap {{ font-size: 14px; color: {MUTED}; line-height: 1.45; margin: 0 0 .6rem 0; }}

  /* cartões (st.container com key "card_*") */
  [class*="st-key-card"] {{ background: {CARD}; border-radius: 18px; padding: 1.5rem 1.6rem 1rem; }}

  /* abas como controle segmentado (Streamlit >= 1.5x usa react-aria) */
  [role="tablist"] {{ display: inline-flex; gap: 2px; background: #e8e8ed; padding: 3px;
      border-radius: 10px; width: fit-content; max-width: 100%; overflow-x: auto;
      margin-top: 3rem; border: none !important; box-shadow: none !important; }}
  [role="tablist"]::before, [role="tablist"]::after,
  [data-testid="stTab"]::before, [data-testid="stTab"]::after {{ display: none !important; }}
  [data-testid="stTab"] {{ padding: 6px 16px !important; border-radius: 8px !important;
      background: transparent; border: none !important; box-shadow: none; margin: 0 !important;
      cursor: pointer; white-space: nowrap; }}
  [data-testid="stTab"][aria-selected="true"] {{ background: {CARD} !important;
      box-shadow: 0 1px 3px rgba(0,0,0,.10), 0 1px 1px rgba(0,0,0,.04) !important; }}
  [data-testid="stTab"] p {{ font-size: 14px; font-weight: 500; color: {INK} !important; }}
  [role="tablist"] .react-aria-SelectionIndicator {{ display: none !important; }}
  [role="tabpanel"] {{ padding-top: .4rem; }}

  /* tabelas */
  .tbl {{ background: {CARD}; border-radius: 18px; padding: .5rem 1.3rem; overflow-x: auto;
      margin: 0 0 1rem 0; }}
  table.fin {{ width: 100%; border-collapse: collapse; font-size: 14px; margin: 0;
      font-variant-numeric: tabular-nums; }}
  table.fin th {{ text-align: right; font-size: 12px; font-weight: 500; color: {MUTED};
      padding: .8rem .7rem .55rem; border-bottom: 1px solid {LINE}; white-space: nowrap; }}
  table.fin, table.fin th, table.fin td {{ border-left: none !important; border-right: none !important;
      border-top: none; }}
  table.fin {{ border: none !important; }}
  table.fin th:first-child, table.fin td:first-child, table.fin th.wrap {{ text-align: left; }}
  table.fin td {{ text-align: right; padding: .58rem .7rem; border-bottom: 1px solid {HAIR};
      color: {INK}; white-space: nowrap; }}
  table.fin td:first-child {{ white-space: normal; min-width: 150px; }}
  table.fin tr:last-child td {{ border-bottom: none; }}
  table.fin td.wrap {{ white-space: normal; color: {INK_2}; font-size: 13px; min-width: 280px;
      line-height: 1.45; text-align: left; }}
  table.fin tr.total td {{ font-weight: 600; border-top: 1px solid {LINE}; }}
  table.fin tr.ratio td {{ color: {MUTED}; font-size: 13px; }}
  table.fin tr.changed td:first-child {{ font-weight: 600; }}
  table.fin td .d {{ display: block; font-size: 11px; color: {MUTED}; }}
  table.fin .hist {{ background: #fafafc; }}
  table.fin td.base-cell {{ box-shadow: inset 0 0 0 2px {INK}; font-weight: 600; }}
  table.heat td, table.heat th {{ text-align: center; padding-left: .35rem; padding-right: .35rem; }}
  table.heat td:first-child {{ min-width: 0; }}
  .tbl:has(table.heat) {{ padding: .5rem .8rem; }}
  table.heat td:first-child {{ color: {INK_2}; }}
  .kind {{ font-size: 12px; color: {INK_2}; white-space: nowrap; }}
  .kind i {{ display: inline-block; width: 7px; height: 7px; border-radius: 50%;
      margin-right: .4rem; vertical-align: 1px; }}

  .footer {{ margin-top: 4rem; padding-top: 1.2rem; border-top: 1px solid {LINE};
      font-size: 12px; color: {MUTED}; line-height: 1.6; }}
  .footer a, .fine a {{ color: {INK_2}; }}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


def md(text: str) -> None:
    """Markdown com '$' escapado (o Streamlit trataria pares de $ como LaTeX)."""
    st.markdown(text.replace("$", r"\$"))


def html(block: str) -> None:
    """HTML compactado (sem quebras/indentação, que o Markdown trataria como código)."""
    st.markdown(
        " ".join(ln.strip() for ln in block.splitlines() if ln.strip()), unsafe_allow_html=True
    )


def title(text: str, sub: str = "") -> None:
    html(f'<div class="h2">{text}</div>' + (f'<div class="sub">{sub}</div>' if sub else ""))


KIND_COLOR = {"histórico": MUTED, "derivada": ACCENT, "premissa": AMBER, "mercado": GREEN}
KIND_LABEL = {
    "histórico": "Histórico",
    "derivada": "Derivada do LTM",
    "premissa": "Premissa",
    "mercado": "Mercado",
}


def kind(k: str) -> str:
    return f'<span class="kind"><i style="background:{KIND_COLOR[k]}"></i>{KIND_LABEL[k]}</span>'


# --------------------------------------------------------------------------- #
# Dados
# --------------------------------------------------------------------------- #


@st.cache_data
def _load() -> dcf.ModelInputs:
    return dcf.load_inputs()


inputs = _load()
RAW = inputs.raw
BASE = inputs.base
DERIVED = dcf.derived_ratios(BASE)
META = RAW["meta"]

# (chave, mínimo %, máximo %, passo %)
SLIDERS = {
    "Operação": [
        ("revenue_growth", -5.0, 15.0, 0.1),
        ("ebit_margin", 10.0, 40.0, 0.1),
        ("tax_rate", 0.0, 40.0, 0.1),
    ],
    "Reinvestimento": [
        ("da_to_revenue", 0.0, 15.0, 0.1),
        ("capex_to_revenue", 0.0, 15.0, 0.1),
        ("nwc_to_incremental_revenue", -20.0, 30.0, 0.5),
    ],
    "Custo de capital": [
        ("wacc", 6.0, 25.0, 0.1),
        ("terminal_growth", 0.0, 10.0, 0.1),
    ],
}


def _default_pct(key: str) -> float:
    return round(RAW["assumptions"][key]["value"] * 100, 2)


def _options(lo: float, hi: float, step: float) -> list[float]:
    n = round((hi - lo) / step)
    return [round(lo + i * step, 2) for i in range(n + 1)]


def _fmt_pct(v: float) -> str:
    return num(v, 1) + "%"


def _reset() -> None:
    for key in dcf.ASSUMPTION_FIELDS:
        st.session_state[key] = _default_pct(key)
    st.session_state["normalize"] = False


for _k in dcf.ASSUMPTION_FIELDS:
    st.session_state.setdefault(_k, _default_pct(_k))
st.session_state.setdefault("normalize", False)

# --------------------------------------------------------------------------- #
# Barra lateral
# --------------------------------------------------------------------------- #

with st.sidebar:
    html(
        '<div class="side-title">Premissas</div>'
        '<div class="side-sub">Ajuste e veja o valor mudar. O ícone ? explica cada uma.</div>'
    )
    for group, items in SLIDERS.items():
        html(f'<div class="side-group">{group}</div>')
        for key, lo, hi, step in items:
            meta = RAW["assumptions"][key]
            origin = "Derivada do LTM" if meta["kind"] == "derivada" else "Premissa de julgamento"
            extra = f"\n\nNo LTM: **{pct(DERIVED[key], 2)}**." if key in DERIVED else ""
            st.select_slider(
                meta["label"],
                options=_options(lo, hi, step),
                format_func=_fmt_pct,
                key=key,
                help=f"**{origin}.** {meta['justification']}{extra}"
                f"\n\nValor inicial: {_fmt_pct(_default_pct(key))}.",
            )
    html('<div class="side-group">Ajuste</div>')
    st.toggle(
        "CapEx igual à D&A na perpetuidade",
        key="normalize",
        help="Com D&A acima do CapEx, a perpetuidade supõe ativos encolhendo para sempre. "
        "Este ajuste iguala os dois só no fluxo do valor terminal.",
    )
    changed = [
        RAW["assumptions"][k]["label"]
        for k in dcf.ASSUMPTION_FIELDS
        if abs(st.session_state[k] - _default_pct(k)) > 1e-9
    ]
    st.write("")
    st.button(
        "Restaurar valores iniciais",
        on_click=_reset,
        width="stretch",
        type="tertiary",
        disabled=not changed and not st.session_state["normalize"],
    )
    if changed:
        st.caption(f"{len(changed)} alterada(s): " + ", ".join(changed).lower() + ".")

assumptions = dcf.Assumptions(**{k: st.session_state[k] / 100 for k in dcf.ASSUMPTION_FIELDS})
normalize = bool(st.session_state["normalize"])

# --------------------------------------------------------------------------- #
# WACC > g
# --------------------------------------------------------------------------- #

try:
    dcf.validate_wacc_above_growth(assumptions.wacc, assumptions.terminal_growth)
except dcf.DCFInputError as exc:
    title("Não há valor finito com essas premissas.", escape(str(exc)))
    st.markdown(
        "A perpetuidade soma infinitos fluxos que crescem a *g* e são descontados ao WACC. "
        "A soma só converge quando o desconto supera o crescimento:"
    )
    st.latex(
        r"VT=\sum_{k=1}^{\infty}\frac{FCFF_N(1+g)^k}{(1+WACC)^k}"
        r"\;\text{converge}\iff\frac{1+g}{1+WACC}<1\iff WACC>g"
    )
    st.caption("Reduza o crescimento perpétuo ou aumente o WACC na barra lateral.")
    st.stop()

data = report.compute(inputs, assumptions, normalize)
r = data.base
a = r.assumptions
years = [p.year for p in r.projections]
year_labels = [f"{y}E" for y in years]
scen_vals = [s.fair_value_per_share for s in data.scenarios.values()]

# --------------------------------------------------------------------------- #
# Abertura
# --------------------------------------------------------------------------- #

down = r.upside < 0
direction = "abaixo" if down else "acima"
html(
    f"""
<div class="hero">
  <div class="kicker">{escape(META["company"])}<span>{escape(META["ticker"])}</span></div>
  <div class="price">{brl(r.fair_value_per_share)}</div>
  <div class="lede">Valor justo por ação, estimado por fluxo de caixa descontado.
    <b class="{"neg" if down else "pos"}">{pct(abs(r.upside))} {direction}</b> da cotação de
    <b>{brl(r.share_price)}</b> em {report.br_date(BASE.price_date)}. Nos cenários, o valor vai de
    <b>{brl(min(scen_vals))}</b> a <b>{brl(max(scen_vals))}</b>.</div>
  <div class="fine">Base: últimos doze meses até o 3º trimestre de 2026, com dados do Form 20-F
    de 2025 e do release do 3T26. Estudo acadêmico; não é recomendação de investimento.
    {" Premissas alteradas pelo usuário." if changed else ""}
    {" CapEx terminal normalizado." if normalize else ""}</div>
</div>
"""
)

tv_limit = inputs.alerts["terminal_value_share_warning"]
bw = data.breakeven_wacc
stats = [
    ("Enterprise Value", bi(r.enterprise_value), f"{mult(r.implied_ev_ebitda_ltm)} o EBITDA"),
    ("Equity Value", bi(r.equity_value), f"com {bi(r.net_cash)} de caixa"),
    ("WACC", pct(a.wacc), f"g de {pct(a.terminal_growth)}"),
    ("Valor terminal", pct(r.terminal_value_share), "do Enterprise Value"),
    ("WACC no preço", pct(bw, 2) if bw else "—", f"{pp(bw - a.wacc, 2)} vs. adotado" if bw else ""),
    ("Cotação", brl(r.share_price), report.br_date(BASE.price_date)),
]
html(
    '<div class="stats">'
    + "".join(
        f'<div class="stat"><div class="l">{lbl}</div><div class="v">{v}</div>'
        f'<div class="s">{s}</div></div>'
        for lbl, v, s in stats
    )
    + "</div>"
)

for d in data.diagnostics:
    color = AMBER if d.level == "warning" else ACCENT
    html(
        f'<div class="notice"><span class="dot" style="background:{color}"></span>'
        f"<b>{escape(d.title)}.</b> {escape(d.message)}</div>"
    )

# --------------------------------------------------------------------------- #
# Gráficos e tabelas: utilitários
# --------------------------------------------------------------------------- #

PLOT_CONFIG = {"displayModeBar": False, "locale": "pt-BR"}


def style_fig(fig: go.Figure, height: int = 320, legend: bool = True) -> go.Figure:
    fig.update_layout(
        height=height,
        margin={"l": 4, "r": 8, "t": 8, "b": 4},
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"family": FONT, "color": INK_2, "size": 12},
        separators=",.",
        showlegend=legend,
        legend={"orientation": "h", "y": 1.0, "yanchor": "bottom", "x": 0, "xanchor": "left",
                "font": {"size": 12, "color": INK_2}},
        hoverlabel={"bgcolor": CARD, "bordercolor": LINE, "font": {"family": FONT, "color": INK}},
        bargap=0.42,
    )  # fmt: skip
    fig.update_xaxes(showgrid=False, linecolor=LINE, tickfont={"color": INK_2}, ticks="")
    fig.update_yaxes(gridcolor=HAIR, zeroline=False, tickfont={"color": MUTED, "size": 11},
                     tickformat=",.0f")  # fmt: skip
    return fig


def card_chart(key: str, fig: go.Figure, heading: str, caption: str = "") -> None:
    with st.container(key=f"card_{key}"):
        html(
            f'<div class="h3">{heading}</div>'
            + (f'<div class="cap">{caption}</div>' if caption else "")
        )
        st.plotly_chart(fig, width="stretch", config=PLOT_CONFIG)


def html_table(
    header: list[str],
    rows: list[tuple[list[str], str]],
    hist_cols: tuple[int, ...] = (),
    wrap_cols: tuple[int, ...] = (),
) -> str:
    def cls(i: int) -> str:
        return " ".join(n for n, cols in (("hist", hist_cols), ("wrap", wrap_cols)) if i in cols)

    ths = "".join(f'<th class="{cls(i)}">{h}</th>' for i, h in enumerate(header))
    body = "".join(
        f'<tr class="{row_cls}">'
        + "".join(f'<td class="{cls(i)}">{c}</td>' for i, c in enumerate(cells))
        + "</tr>"
        for cells, row_cls in rows
    )
    return f'<div class="tbl"><table class="fin"><thead><tr>{ths}</tr></thead><tbody>{body}</tbody></table></div>'


def _mix(hex_a: str, hex_b: str, t: float) -> str:
    ca = [int(hex_a[i : i + 2], 16) for i in (1, 3, 5)]
    cb = [int(hex_b[i : i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb, strict=True))


def diverging_bg(value: float, price: float, cap: float = 0.30) -> str:
    """Azul acima da cotação, vermelho abaixo; branco em torno do preço."""
    dev = max(-cap, min(cap, value / price - 1))
    return _mix(CARD, "#5aa0ec" if dev > 0 else "#f08a8a", abs(dev) / cap * 0.55)


def heat_table(corner, row_vals, col_vals, grid, base_row, base_col) -> str:
    ths = f"<th>{corner}</th>" + "".join(f"<th>{pct(c)}</th>" for c in col_vals)
    body = []
    for rv, row in zip(row_vals, grid, strict=True):
        tds = [f"<td>{pct(rv)}</td>"]
        for cv, v in zip(col_vals, row, strict=True):
            if v is None:
                tds.append(f'<td style="color:{MUTED}">—</td>')
                continue
            is_base = abs(rv - base_row) < 1e-9 and abs(cv - base_col) < 1e-9
            tds.append(
                f'<td class="{"base-cell" if is_base else ""}" '
                f'style="background:{diverging_bg(v, r.share_price)}" '
                f'title="{pct(v / r.share_price - 1, signed=True)} vs. cotação">{num(v, 2)}</td>'
            )
        body.append("<tr>" + "".join(tds) + "</tr>")
    return (
        f'<div class="tbl"><table class="fin heat"><thead><tr>{ths}</tr></thead>'
        f"<tbody>{''.join(body)}</tbody></table></div>"
    )


# --------------------------------------------------------------------------- #
# Faixa de valor
# --------------------------------------------------------------------------- #

title(
    "Onde o valor pode estar.",
    "Cada barra é o intervalo produzido por uma análise. A linha pontilhada é a cotação; "
    "a azul, o caso base.",
)
ranges = data.value_range()
ff = go.Figure(
    go.Bar(
        y=[lbl for lbl, _, _ in ranges],
        x=[hi - lo for _, lo, hi in ranges],
        base=[lo for _, lo, _ in ranges],
        orientation="h",
        marker={"color": ACCENT_TINT, "cornerradius": 6},
        customdata=[[lo, hi] for _, lo, hi in ranges],
        hovertemplate="%{y}<br>R$ %{customdata[0]:,.2f} a R$ %{customdata[1]:,.2f}<extra></extra>",
        width=0.46,
        showlegend=False,
    )
)
# Rótulo e intervalo numa linha acima de cada barra: legível em qualquer largura de tela.
for lbl, lo, hi in ranges:
    ff.add_annotation(
        x=0, xref="paper", y=lbl, yshift=15, xanchor="left", yanchor="bottom", showarrow=False,
        text=f"<b>{lbl}</b>   <span style='color:{INK_2}'>{brl(lo)} – {brl(hi)}</span>",
        font={"size": 13, "color": INK}, bgcolor=CARD,
    )  # fmt: skip
ff.add_vline(x=r.share_price, line={"color": INK, "dash": "dot", "width": 1.5})
ff.add_vline(x=r.fair_value_per_share, line={"color": ACCENT, "width": 2})
for x, text, color, anchor, shift in (
    (r.share_price, f"Cotação {brl(r.share_price)}", INK, "left", 6),
    (r.fair_value_per_share, f"Base {brl(r.fair_value_per_share)}", ACCENT, "right", -6),
):
    ff.add_annotation(x=x, y=1, yref="paper", yanchor="bottom", text=text, showarrow=False,
                      xanchor=anchor, xshift=shift, font={"size": 12, "color": color})  # fmt: skip
all_vals = [v for _, lo, hi in ranges for v in (lo, hi)] + [r.share_price]
span = max(all_vals) - min(all_vals)
style_fig(ff, height=60 + 70 * len(ranges), legend=False)
ff.update_traces(width=0.3)
ff.update_layout(margin={"l": 4, "r": 8, "t": 30, "b": 4})
ff.update_xaxes(range=[min(all_vals) - span * 0.04, max(all_vals) + span * 0.04], showgrid=True,
                gridcolor=HAIR, tickprefix="R$ ", tickformat=",.0f", linecolor=HAIR)  # fmt: skip
ff.update_yaxes(autorange="reversed", showticklabels=False, gridcolor="rgba(0,0,0,0)")
with st.container(key="card_range"):
    st.plotly_chart(ff, width="stretch", config=PLOT_CONFIG)

# --------------------------------------------------------------------------- #
# Abas
# --------------------------------------------------------------------------- #

tab_over, tab_proj, tab_scen, tab_evid, tab_rep, tab_src, tab_met = st.tabs(
    [
        "Visão geral",
        "Projeções",
        "Cenários",
        "Evidências",
        "Relatório",
        "Premissas e fontes",
        "Metodologia",
    ]
)

# ------------------------------ Visão geral ---------------------------------
with tab_over:
    title(
        "Do faturamento ao valor.",
        f"Receita crescendo {pct(a.revenue_growth)} ao ano, margem EBIT de {pct(a.ebit_margin)} "
        f"e desconto a {pct(a.wacc)}.",
    )
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        revs = [BASE.revenue, *[p.revenue for p in r.projections]]
        fig = go.Figure()
        fig.add_bar(
            x=["LTM"], y=[BASE.revenue], name="Histórico",
            marker={"color": GRAY_BAR, "cornerradius": 6},
            text=[num(BASE.revenue, 0)], textposition="outside", cliponaxis=False,
            hovertemplate="LTM 3T26<br>R$ %{y:,.1f} mi<extra></extra>",
        )  # fmt: skip
        fig.add_bar(
            x=year_labels, y=revs[1:], name="Projeção",
            marker={"color": ACCENT, "cornerradius": 6},
            text=[num(v, 0) for v in revs[1:]], textposition="outside", cliponaxis=False,
            hovertemplate="%{x}<br>R$ %{y:,.1f} mi<extra></extra>",
        )  # fmt: skip
        fig.update_traces(textfont={"size": 11, "color": INK_2})
        fig.update_yaxes(range=[0, max(revs) * 1.16])
        card_chart("rev", style_fig(fig), "Receita líquida", "R$ milhões")
    with c2:
        fig = go.Figure()
        fig.add_bar(
            x=year_labels, y=[p.fcff for p in r.projections], name="FCFF",
            marker={"color": ACCENT, "cornerradius": 6},
            hovertemplate="%{x}<br>FCFF R$ %{y:,.1f} mi<extra></extra>",
        )  # fmt: skip
        fig.add_bar(
            x=year_labels, y=[p.pv_fcff for p in r.projections], name="Valor presente",
            marker={"color": ACCENT_SOFT, "cornerradius": 6},
            customdata=[p.discount_factor for p in r.projections],
            hovertemplate="%{x}<br>Valor presente R$ %{y:,.1f} mi"
            "<br>Fator %{customdata:.4f}<extra></extra>",
        )  # fmt: skip
        fig.update_layout(barmode="group", bargroupgap=0.1)
        card_chart(
            "fcff", style_fig(fig), "Fluxo de caixa livre", "R$ milhões, nominal e descontado"
        )

    st.write("")
    c3, c4 = st.columns(2, gap="medium")
    with c3:
        p0 = r.projections[0]
        labels = ["EBIT", "Impostos", "D&A", "CapEx", "Capital<br>de giro", "FCFF"]
        values = [p0.ebit, -p0.taxes, p0.d_and_a, -p0.capex, -p0.delta_nwc, p0.fcff]
        fig = go.Figure(
            go.Waterfall(
                x=labels,
                y=[p0.ebit, -p0.taxes, p0.d_and_a, -p0.capex, -p0.delta_nwc, 0],
                measure=["absolute", "relative", "relative", "relative", "relative", "total"],
                increasing={"marker": {"color": ACCENT}},
                decreasing={"marker": {"color": GRAY_BAR}},
                totals={"marker": {"color": INK}},
                connector={"line": {"color": LINE, "width": 1}},
                text=[
                    ("+" if v > 0 and 0 < i < 5 else "") + num(v, 0) for i, v in enumerate(values)
                ],
                textposition="outside",
                cliponaxis=False,
                hovertemplate="%{x}<br>R$ %{y:,.1f} mi<extra></extra>",
            )
        )
        fig.update_traces(textfont={"size": 11, "color": INK_2})
        fig.update_yaxes(range=[0, p0.ebit * 1.3])
        card_chart(
            "build",
            style_fig(fig, legend=False),
            f"Do EBIT ao caixa, {years[0]}",
            f"O FCFF equivale a {pct(p0.fcff / p0.ebit)} do EBIT.",
        )
    with c4:
        vals = [r.sum_pv_fcff, r.pv_terminal_value, r.enterprise_value, r.net_cash, r.equity_value]
        fig = go.Figure(
            go.Waterfall(
                x=[f"Fluxos<br>{years[0]}–{years[-1]}", "Valor<br>terminal", "Enterprise<br>Value",
                   "Caixa<br>líquido", "Equity<br>Value"],
                y=[r.sum_pv_fcff, r.pv_terminal_value, 0, r.net_cash, 0],
                measure=["relative", "relative", "total", "relative", "total"],
                increasing={"marker": {"color": ACCENT}},
                totals={"marker": {"color": INK}},
                connector={"line": {"color": LINE, "width": 1}},
                text=[bi(v) for v in vals],
                textposition="outside",
                cliponaxis=False,
                hovertemplate="%{x}<br>R$ %{y:,.1f} mi<extra></extra>",
            )
        )  # fmt: skip
        fig.update_traces(textfont={"size": 11, "color": INK_2})
        fig.update_yaxes(range=[0, r.equity_value * 1.15])
        card_chart(
            "bridge",
            style_fig(fig, legend=False),
            "Do caixa ao valor",
            f"{pct(r.terminal_value_share)} do Enterprise Value vem da perpetuidade.",
        )

# ------------------------------ Projeções -----------------------------------
with tab_proj:
    title(
        "Demonstrativo projetado.",
        "A primeira coluna traz os dados históricos informados; as demais são estimativas do modelo. "
        "Valores em R$ milhões.",
    )
    revs = [BASE.revenue, *[p.revenue for p in r.projections]]
    nd = f'<span style="color:{MUTED}">—</span>'

    def line(label: str, hist: str, attr: str, dec: int = 1, cls: str = ""):
        return ([label, hist, *[num(getattr(p, attr), dec) for p in r.projections]], cls)

    rows = [
        line("Receita líquida", num(BASE.revenue), "revenue"),
        (
            ["Crescimento", nd, *[pct(revs[i + 1] / revs[i] - 1) for i in range(len(years))]],
            "ratio",
        ),
        line("EBIT", num(BASE.ebit), "ebit"),
        (
            [
                "Margem EBIT",
                pct(DERIVED["ebit_margin"]),
                *[pct(p.ebit / p.revenue) for p in r.projections],
            ],
            "ratio",
        ),
        line("Impostos sobre o EBIT", nd, "taxes"),
        line("NOPAT", nd, "nopat", cls="total"),
        line("Depreciação e amortização", num(BASE.d_and_a), "d_and_a"),
        line("CapEx", num(BASE.capex), "capex"),
        line("Variação do capital de giro", nd, "delta_nwc"),
        line("FCFF", nd, "fcff", cls="total"),
        line("Fator de desconto", nd, "discount_factor", dec=4),
        line("Valor presente", nd, "pv_fcff", cls="total"),
    ]
    html(html_table(["", "LTM 3T26", *year_labels], rows, hist_cols=(1,)))
    html(
        '<div class="cap">Impostos e capital de giro do LTM não constam dos dados fornecidos, '
        "por isso aparecem em branco no histórico.</div>"
    )

    html('<div class="h3" style="margin-top:2.2rem">Do fluxo ao valor por ação</div>')
    note = f'style="color:{MUTED}"'
    bridge = [
        ([f"Valor presente dos fluxos {years[0]}–{years[-1]}", mi(r.sum_pv_fcff), ""], ""),
        (
            [
                f"Valor terminal em {years[-1]}",
                mi(r.terminal_value),
                f"{num(r.terminal_fcff_base)} × (1 + {pct(a.terminal_growth)}) ÷ "
                f"({pct(a.wacc)} − {pct(a.terminal_growth)})"
                + (", com CapEx = D&A" if normalize else ""),
            ],
            "",
        ),
        (
            [
                "Valor presente do terminal",
                mi(r.pv_terminal_value),
                f"× {num(r.projections[-1].discount_factor, 4)}",
            ],
            "",
        ),
        (["Enterprise Value", mi(r.enterprise_value), ""], "total"),
        (["Caixa líquido", mi(r.net_cash), "histórico"], ""),
        (["Equity Value", mi(r.equity_value), ""], "total"),
        (["Ações diluídas (milhões)", num(r.diluted_shares), "histórico"], ""),
        (["Valor justo por ação", brl(r.fair_value_per_share), ""], "total"),
        (["Cotação", brl(r.share_price), report.br_date(BASE.price_date)], ""),
        (["Diferença", pct(r.upside, signed=True), "valor justo ÷ cotação − 1"], "total"),
    ]
    html(
        html_table(
            ["", "Valor", "Cálculo"],
            [([c[0], c[1], f"<span {note}>{c[2]}</span>"], k) for c, k in bridge],
        )
    )

    with st.expander("Fórmulas"):
        st.latex(r"\text{Receita}_t=\text{Receita}_{t-1}\,(1+\text{crescimento})")
        st.latex(
            r"\text{EBIT}_t=\text{Receita}_t\times\text{margem}\qquad \text{NOPAT}_t=\text{EBIT}_t(1-\tau)"
        )
        st.latex(
            r"\Delta CG_t=(\text{Receita}_t-\text{Receita}_{t-1})\times\frac{\Delta CG}{\Delta \text{Receita}}"
        )
        st.latex(r"FCFF_t=\text{EBIT}_t(1-\tau)+D\&A_t-\text{CapEx}_t-\Delta CG_t")
        st.latex(r"VP_t=\frac{FCFF_t}{(1+WACC)^t}\qquad VT_N=\frac{FCFF_N(1+g)}{WACC-g}")
        st.latex(
            r"EV=\sum_{t=1}^{N}VP_t+\frac{VT_N}{(1+WACC)^N}\qquad \text{Equity}=EV+\text{caixa líquido}"
        )

    csv_lines = ["linha;" + ";".join(str(y) for y in years)] + [
        f"{label};" + ";".join(f"{getattr(p, attr):.4f}".replace(".", ",") for p in r.projections)
        for label, attr in report.PROJECTION_LINES
    ]
    st.download_button(
        "Baixar projeções em CSV",
        "\n".join(csv_lines).encode("utf-8-sig"),
        file_name="abev3_dcf_projecoes.csv",
        mime="text/csv",
        type="tertiary",
    )

# ----------------------------- Cenários -------------------------------------
with tab_scen:
    names = list(data.scenarios)
    res = [data.scenarios[n] for n in names]
    title(
        "Três cenários.",
        "Pessimista e otimista mudam crescimento, margem, WACC e g em relação à base. "
        "O resto fica igual.",
    )
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        fig = go.Figure(
            go.Bar(
                x=[
                    f"<b>{n}</b><br>{brl(s.fair_value_per_share)}"
                    for n, s in zip(names, res, strict=True)
                ],
                y=scen_vals,
                marker={
                    "color": [SCENARIO_COLORS.get(n, ACCENT) for n in names],
                    "cornerradius": 6,
                },
                customdata=[pct(s.upside, signed=True) for s in res],
                hovertemplate="%{x}<br>%{customdata} vs. cotação<extra></extra>",
                width=0.5,
            )
        )
        fig.add_hline(
            y=r.share_price,
            line={"color": INK, "dash": "dot", "width": 1.5},
            annotation_text=f"Cotação {brl(r.share_price)}",
            annotation_position="top left",
            annotation_font={"color": INK, "size": 12},
        )
        style_fig(fig, height=360, legend=False)
        fig.update_yaxes(range=[0, max(*scen_vals, r.share_price) * 1.18], tickprefix="R$ ")
        fig.update_xaxes(tickangle=0)
        card_chart("scen", fig, "Valor justo por ação")
    with c2:

        def _delta(cell: str) -> str:
            return cell.replace(" (", '<span class="d">').replace(")", "</span>")

        rows = [
            ([label, *[_delta(v) for v in vals]], "changed" if chg else "")
            for label, vals, chg in report.scenario_assumption_rows(data)
        ]
        rows += [
            (["Valor justo", *[brl(s.fair_value_per_share) for s in res]], "total"),
            (["Diferença para a cotação", *[pct(s.upside, signed=True) for s in res]], ""),
        ]
        html(html_table(["", *names], rows))

    title(
        "O que mais pesa.",
        "Uma premissa de cada vez, com as demais fixas. O custo de capital move o valor mais do "
        "que qualquer variável operacional.",
    )
    bars = list(reversed(data.tornado))
    t_labels = [f"{report.ASSUMPTION_LABELS[b.field]}  ±{num(b.shock * 100, 1)} p.p." for b in bars]
    fig = go.Figure()
    for side, color, name in (
        ("low", "#aeaeb2", "Premissa reduzida"),
        ("high", ACCENT, "Premissa aumentada"),
    ):
        fig.add_bar(
            y=t_labels,
            x=[(getattr(b, side) - b.base) if getattr(b, side) is not None else 0 for b in bars],
            base=[b.base for b in bars], orientation="h", name=name,
            marker={"color": color, "cornerradius": 4},
            text=[brl(getattr(b, side)) if getattr(b, side) is not None else "—" for b in bars],
            textposition="outside", cliponaxis=False, textfont={"size": 11, "color": INK_2},
            customdata=[getattr(b, side) or 0 for b in bars],
            hovertemplate="%{y}<br>" + name + ": R$ %{customdata:,.2f}<extra></extra>",
        )  # fmt: skip
    fig.add_vline(x=r.fair_value_per_share, line={"color": INK, "width": 1})
    style_fig(fig, height=80 + 40 * len(bars))
    fig.update_layout(barmode="overlay", bargap=0.38, margin={"l": 4, "r": 40, "t": 8, "b": 4})
    vals_t = [v for b in bars for v in (b.low, b.high) if v is not None]
    pad = (max(vals_t) - min(vals_t)) * 0.18
    fig.update_xaxes(range=[min(vals_t) - pad, max(vals_t) + pad], showgrid=True, gridcolor=HAIR,
                     tickprefix="R$ ", tickformat=",.2f")  # fmt: skip
    fig.update_yaxes(
        tickformat=None, tickfont={"color": INK, "size": 13}, gridcolor="rgba(0,0,0,0)"
    )
    with st.container(key="card_tornado"):
        html(
            '<div class="cap">Com a margem EBIT fixa, mais D&A significa mais EBITDA. '
            "Por isso o valor sobe com ela.</div>"
        )
        st.plotly_chart(fig, width="stretch", config=PLOT_CONFIG)

    title(
        "Sensibilidade.",
        f"Valor justo por ação. Azul fica acima da cotação de {brl(r.share_price)}, vermelho "
        "abaixo. O contorno marca o caso atual.",
    )
    c3, c4 = st.columns(2, gap="medium")
    with c3:
        html('<div class="h3" style="margin-bottom:.6rem">WACC e crescimento perpétuo</div>')
        html(heat_table("g \\ WACC", data.g_grid, data.wacc_grid, data.sensitivity,
                        a.terminal_growth, a.wacc))  # fmt: skip
    with c4:
        html('<div class="h3" style="margin-bottom:.6rem">Crescimento e margem EBIT</div>')
        html(heat_table("Cresc. \\ margem", data.growth_grid, data.margin_grid,
                        data.op_sensitivity, a.revenue_growth, a.ebit_margin))  # fmt: skip

    title(
        "E se as convenções fossem outras?",
        "Mesmas premissas, com uma escolha de método trocada por vez. A última linha junta as três.",
    )
    rows = [
        (
            [
                c.name,
                brl(c.fair_value_per_share),
                ("+" if c.difference > 0 else "") + num(c.difference, 2),
                pct(c.fair_value_per_share / r.share_price - 1, signed=True),
                c.explanation,
            ],
            "",
        )
        for c in data.robustness
    ]
    html(
        html_table(
            ["", "Valor por ação", "Vs. caso atual (R$)", "Vs. cotação", "O que muda"],
            rows,
            wrap_cols=(4,),
        )
    )

    title("WACC e g diante do mercado.", "Referências de juros e de risco em 02/12/2026.")
    md(report.market_check_text(data))

# ----------------------------- Evidências ------------------------------------
with tab_evid:
    ev = data.evidence
    title(
        "As premissas resistem aos dados?",
        "Dez anos de demonstrações, 60 meses de bolsa e cinco pares. Cada linha troca uma "
        "premissa pelo valor medido e mantém o resto.",
    )
    html(
        html_table(
            ["", "Valor por ação", "Vs. caso atual (R$)", "Vs. cotação", "O que muda"],
            [
                (
                    [
                        c.name,
                        brl(c.fair_value_per_share),
                        ("+" if c.difference > 0 else "") + num(c.difference, 2),
                        pct(c.fair_value_per_share / r.share_price - 1, signed=True),
                        c.explanation,
                    ],
                    "",
                )
                for c in ev.cases
            ],
            wrap_cols=(4,),
        )
    )

    title("E se todas valessem juntas?")
    for paragraph in report.combined_paragraphs(data):
        md(paragraph)
    step_values = [v for _, v in ev.combined_steps]
    levels = [*itertools.accumulate([r.fair_value_per_share, *step_values]), r.share_price]
    low, top = min(levels), max(levels)
    floor = max(0, math.floor(low - 0.6 * (top - low) - 0.5))
    names = [n.replace(" ", "<br>", 1) for n, _ in ev.combined_steps]
    fig = go.Figure(
        go.Waterfall(
            x=["Caso<br>atual", *names, "Tudo<br>junto"],
            y=[r.fair_value_per_share, *step_values, 0],
            measure=["absolute", *["relative"] * len(step_values), "total"],
            increasing={"marker": {"color": ACCENT}},
            decreasing={"marker": {"color": GRAY_BAR}},
            totals={"marker": {"color": INK}},
            connector={"line": {"color": LINE, "width": 1}},
            text=[
                brl(r.fair_value_per_share),
                *[("+" if v > 0 else "") + num(v, 2) for v in step_values],
                brl(ev.combined.fair_value_per_share),
            ],
            textposition="outside", cliponaxis=False,
            hovertemplate="%{x}<br>R$ %{y:.2f}<extra></extra>",
        )
    )  # fmt: skip
    fig.add_hline(
        y=r.share_price, line={"color": INK_2, "dash": "dot", "width": 1.5},
        annotation_text=f"Cotação {brl(r.share_price)}", annotation_position="top right",
        annotation_font={"color": INK_2, "size": 12},
    )  # fmt: skip
    style_fig(fig, height=340, legend=False)
    fig.update_xaxes(tickangle=0)
    fig.update_yaxes(range=[floor, top + 0.18 * (top - floor)], tickprefix="R$ ")
    card_chart(
        "combined",
        fig,
        "Do caso atual ao valor com as premissas medidas",
        f"Reais por ação; o eixo começa em R$ {floor}",
    )

    st.write("")
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        yrs = [str(y.year) for y in ev.history]
        fig = go.Figure()
        fig.add_bar(
            x=yrs, y=[y.capex_to_revenue * 100 for y in ev.history], name="CapEx",
            marker={"color": ACCENT_TINT, "cornerradius": 5},
            hovertemplate="%{x}<br>CapEx %{y:.1f}% da receita<extra></extra>",
        )  # fmt: skip
        fig.add_scatter(
            x=yrs, y=[y.da_to_revenue * 100 for y in ev.history], name="D&A", mode="lines",
            line={"color": INK, "width": 2},
            hovertemplate="%{x}<br>D&A %{y:.1f}% da receita<extra></extra>",
        )  # fmt: skip
        fig.add_scatter(
            x=yrs, y=[a.capex_to_revenue * 100] * len(yrs), mode="lines",
            name=f"CapEx no modelo ({pct(a.capex_to_revenue)})",
            line={"color": ACCENT, "width": 2, "dash": "dot"}, hoverinfo="skip",
        )  # fmt: skip
        style_fig(fig, height=340)
        fig.update_yaxes(ticksuffix="%", rangemode="tozero")
        card_chart("capex", fig, "Quanto a Ambev reinveste", "% da receita, 2016 a 2025")
    with c2:
        b = ev.beta
        xs = [v * 100 for v in b.index_returns]
        ys = [v * 100 for v in b.stock_returns]
        mean_x, mean_y = sum(xs) / len(xs), sum(ys) / len(ys)
        ends = [min(xs), max(xs)]
        fig = go.Figure()
        fig.add_scatter(
            x=xs, y=ys, mode="markers", name="Meses",
            marker={"color": ACCENT_SOFT, "size": 8, "line": {"color": CARD, "width": 1}},
            hovertemplate="Ibovespa %{x:.1f}%<br>ABEV3 %{y:.1f}%<extra></extra>",
        )  # fmt: skip
        fig.add_scatter(
            x=ends, y=[mean_y + b.beta * (x - mean_x) for x in ends], mode="lines",
            name=f"Beta {num(b.beta, 2)}", line={"color": INK, "width": 2}, hoverinfo="skip",
        )  # fmt: skip
        style_fig(fig, height=340)
        fig.update_xaxes(ticksuffix="%", title={"text": "Ibovespa no mês", "font": {"size": 12}})
        fig.update_yaxes(ticksuffix="%", title={"text": "ABEV3 no mês", "font": {"size": 12}})
        card_chart(
            "beta",
            fig,
            "Quanto a ação segue a bolsa",
            f"{b.observations} retornos mensais, R² de {num(b.r_squared, 2)}",
        )

    st.write("")
    c3, c4 = st.columns(2, gap="medium")
    with c3:
        sim = ev.simulation
        fig = go.Figure(
            go.Histogram(
                x=sim.values, nbinsx=60, histnorm="percent", marker={"color": ACCENT_TINT},
                hovertemplate="R$ %{x}<br>%{y:.1f}% dos sorteios<extra></extra>",
            )
        )  # fmt: skip
        for value, text, color, anchor in (
            (r.share_price, "Cotação", INK, "left"),
            (sim.percentile(0.5), "Mediana", ACCENT, "right"),
        ):
            fig.add_vline(x=value, line={"color": color, "width": 2})
            fig.add_annotation(
                x=value, y=1, yref="paper", yanchor="bottom", xanchor=anchor, showarrow=False,
                text=f"{text} {brl(value)}", font={"size": 12, "color": color},
            )  # fmt: skip
        style_fig(fig, height=340, legend=False)
        fig.update_layout(margin={"l": 4, "r": 8, "t": 28, "b": 4}, bargap=0.05)
        fig.update_xaxes(tickprefix="R$ ", tickformat=",.0f")
        fig.update_yaxes(ticksuffix="%")
        card_chart(
            "sim",
            fig,
            "Vinte mil combinações de premissas",
            f"{pct(sim.probability_above_price, 0)} ficam acima da cotação",
        )
    with c4:
        ranked = sorted(
            [(p.name, p.multiple, ACCENT_SOFT) for p in ev.peers]
            + [("Ambev", ev.own_multiple, ACCENT)],
            key=lambda t: t[1],
        )
        fig = go.Figure(
            go.Bar(
                y=[n for n, _, _ in ranked], x=[m for _, m, _ in ranked], orientation="h",
                marker={"color": [c for _, _, c in ranked], "cornerradius": 5},
                text=[report.mult(m) for _, m, _ in ranked], textposition="outside",
                cliponaxis=False, hovertemplate="%{y}: %{x:.1f}x<extra></extra>",
            )
        )  # fmt: skip
        fig.add_vline(x=ev.peer_median, line={"color": INK, "dash": "dot", "width": 1.5})
        style_fig(fig, height=340, legend=False)
        fig.update_xaxes(showticklabels=False, range=[0, max(m for _, m, _ in ranked) * 1.15])
        fig.update_yaxes(tickformat=None, tickfont={"color": INK, "size": 13},
                         gridcolor="rgba(0,0,0,0)")  # fmt: skip
        card_chart(
            "peers",
            fig,
            "Quanto o mercado paga pelo EBITDA",
            f"EV/EBITDA de 2025; mediana dos pares em {report.mult(ev.peer_median)}",
        )

    title("Como ler.")
    for paragraph in report.evidence_paragraphs(data):
        md(paragraph)

# ------------------------------ Relatório -----------------------------------
with tab_rep:
    report_md = report.build_markdown(data)
    title("Relatório executivo.", "Gerado pelo próprio modelo, com as premissas atuais.")
    st.download_button(
        "Baixar em Markdown",
        report_md.encode("utf-8"),
        file_name="abev3_relatorio_executivo.md",
        mime="text/markdown",
        type="tertiary",
    )
    with st.container(key="card_report"):
        # Títulos um nível menores na tela; o arquivo baixado mantém a hierarquia original.
        md("\n".join(("##" + ln) if ln.startswith("#") else ln for ln in report_md.splitlines()))

# -------------------------- Premissas e fontes ------------------------------
with tab_src:
    title("Dados históricos.", "Últimos doze meses até o 3º trimestre de 2026.")
    rows = [
        ([item["label"], num(item["value"]), item["unit"], kind(item["kind"])], "")
        for item in RAW["historical_ltm"].values()
    ]
    sp = RAW["market"]["share_price"]
    rows.append(
        (
            [
                sp["label"],
                num(sp["value"], 2),
                f"{sp['unit']}, {report.br_date(BASE.price_date)}",
                kind("mercado"),
            ],
            "",
        )
    )
    html(html_table(["", "Valor", "Unidade", "Origem"], rows))
    links = "; ".join(
        f'<a href="{s["url"]}" target="_blank">{escape(s["label"])}</a>' for s in META["sources"]
    )
    html(f'<div class="cap">Fontes: {links}. {escape(META["data_provenance"])}</div>')

    title("Premissas.", "O que foi calculado a partir dos dados e o que é julgamento.")
    rows = []
    for key in dcf.ASSUMPTION_FIELDS:
        m = RAW["assumptions"][key]
        current = getattr(assumptions, key)
        changed_flag = abs(current - m["value"]) > 1e-9
        rows.append(
            (
                [
                    m["label"],
                    pct(m["value"]),
                    f"<b>{pct(current)}</b>" if changed_flag else pct(current),
                    pct(DERIVED[key], 2)
                    if key in DERIVED
                    else f'<span style="color:{MUTED}">—</span>',
                    kind(m["kind"]),
                    escape(m["justification"]),
                ],
                "changed" if changed_flag else "",
            )
        )
    html(
        html_table(
            ["", "Inicial", "Atual", "No LTM", "Origem", "Justificativa"], rows, wrap_cols=(5,)
        )
    )

    title("Antes de usar, validar.", "Pontos que dependem de informação fora deste projeto.")
    for t, txt in report.validation_items(assumptions):
        md(f"- **{t}.** {txt}")

# ------------------------------ Metodologia ---------------------------------
with tab_met:
    title("Como o modelo funciona.")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        md(
            """
O valor da empresa é o valor presente do **fluxo de caixa livre para a firma**: o caixa das
operações depois de impostos e investimentos. Como esse caixa pertence a acionistas e credores,
ele é descontado pelo **WACC**. Somando o caixa líquido, chega-se ao valor do acionista.

1. **De 2027 a 2031**, a receita cresce a uma taxa fixa a partir do LTM. Margem, D&A, CapEx e
   capital de giro acompanham a receita.
2. **Depois de 2031**, o fluxo cresce a *g* para sempre (modelo de Gordon). Só vale com
   **WACC maior que g**, condição checada antes de qualquer conta.
3. **Desconto no fim de cada ano**: o fluxo do ano *t* é dividido por (1 + WACC)^t.
4. **Do Enterprise Value ao acionista**: soma o caixa líquido e divide pelas ações diluídas.
5. **WACC no preço**: a taxa que faz o modelo chegar exatamente à cotação.
"""
        )
    with c2:
        md(
            """
**Limitações**

- Capital de giro como percentual da receita nova, sem prazos médios.
- Índices constantes nos cinco anos, sem transição para a perpetuidade.
- Com D&A acima do CapEx, a perpetuidade supõe ativos encolhendo. Em dez anos, isso não ocorreu.
- WACC fixo e arbitrado, confrontado com um CAPM setorial e com o beta medido da ABEV3.
- Operação em vários países tratada como receita em reais.
- Da firma ao acionista, só o caixa líquido. O efeito de minoritários, dividendos a pagar e
  benefícios pós-emprego aparece nos testes de robustez; coligadas e arrendamentos ficam fora.
- Uma alíquota única sobre o EBIT, sem JCP ou incentivos.
- O 4T26 não é modelado separadamente, e 2027 é descontado como ano cheio.
- Os testes refazem o LTM a partir dos releases, mas o programa não consulta as fontes sozinho.
"""
        )

# --------------------------------------------------------------------------- #
# Rodapé
# --------------------------------------------------------------------------- #

html(
    f"""
<div class="footer">
Fontes: {"; ".join(f'<a href="{s["url"]}" target="_blank">{escape(s["label"])}</a>' for s in META["sources"])}.
Valores em R$ milhões, exceto por ação. O modelo roda localmente, sem conexão externa.
Estudo acadêmico e de portfólio. Não é recomendação de investimento nem relatório de análise
nos termos da Resolução CVM 20/2021.
</div>
"""
)
