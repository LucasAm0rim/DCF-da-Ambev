"""Motor de cálculo do DCF (Fluxo de Caixa Livre para a Firma — FCFF).

Este módulo é puro: não importa Streamlit nem pandas, não acessa rede e não
tem estado global. Toda a interface (app.py) e o relatório (report.py) apenas
consomem as funções daqui.

Convenções
----------
- Valores monetários em R$ milhões, exceto valores por ação (R$/ação).
- Taxas em forma decimal (0,154 = 15,4%).
- Desconto em convenção de fim de período: o fluxo do ano t (t = 1..N) é
  descontado por 1 / (1 + WACC)^t.

Fórmulas (todas expostas em funções próprias)
---------------------------------------------
Receita_t        = Receita_{t-1} × (1 + crescimento)
EBIT_t           = Receita_t × margem EBIT
NOPAT_t          = EBIT_t × (1 − alíquota)
D&A_t            = Receita_t × (D&A / receita)
CapEx_t          = Receita_t × (CapEx / receita)
ΔCG_t            = (Receita_t − Receita_{t-1}) × (ΔCG / receita incremental)
FCFF_t           = NOPAT_t + D&A_t − CapEx_t − ΔCG_t
Fator_t          = 1 / (1 + WACC)^t
VT (Gordon)      = FCFF_N × (1 + g) / (WACC − g),   exige WACC > g
EV               = Σ VP(FCFF_t) + VT × Fator_N
(opcional) FCFF_N normalizado = NOPAT_N + D&A_N − max(CapEx_N, D&A_N) − ΔCG_N
Equity           = EV + caixa líquido
Valor por ação   = Equity / ações diluídas
Upside           = Valor por ação / cotação − 1
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, fields, replace
from pathlib import Path

DEFAULT_INPUTS_PATH = Path(__file__).parent / "data" / "inputs.json"


class DCFInputError(ValueError):
    """Premissa ou dado de entrada inválido para o modelo."""


# --------------------------------------------------------------------------- #
# Estruturas de dados
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class HistoricalBase:
    """Dados históricos do período-base (LTM), em R$ milhões."""

    revenue: float
    ebit: float
    d_and_a: float
    capex: float
    net_cash: float
    diluted_shares: float  # milhões de ações
    share_price: float  # R$/ação
    price_date: str = ""


@dataclass(frozen=True)
class Assumptions:
    """Premissas editáveis do modelo (decimais)."""

    revenue_growth: float
    ebit_margin: float
    tax_rate: float
    da_to_revenue: float
    capex_to_revenue: float
    nwc_to_incremental_revenue: float
    wacc: float
    terminal_growth: float


@dataclass(frozen=True)
class ProjectionYear:
    year: int
    period: int  # t usado no desconto (1..N)
    revenue: float
    ebit: float
    taxes: float
    nopat: float
    d_and_a: float
    capex: float
    delta_nwc: float
    fcff: float
    discount_factor: float
    pv_fcff: float


@dataclass(frozen=True)
class ValuationResult:
    assumptions: Assumptions
    projections: tuple[ProjectionYear, ...]
    sum_pv_fcff: float
    terminal_value: float
    pv_terminal_value: float
    enterprise_value: float
    net_cash: float
    equity_value: float
    diluted_shares: float
    fair_value_per_share: float
    share_price: float
    upside: float
    terminal_value_share: float  # VP(VT) / EV
    implied_ev_ebit_ltm: float
    implied_ev_ebitda_ltm: float
    implied_terminal_fcff_multiple: float  # VT / FCFF_N
    terminal_fcff_base: float  # FCFF_N usado na perpetuidade (após eventual normalização)
    normalized_terminal_capex: bool


@dataclass(frozen=True)
class Diagnostic:
    level: str  # "warning" | "info"
    title: str
    message: str


@dataclass(frozen=True)
class ModelInputs:
    """Tudo o que vem de data/inputs.json, já tipado."""

    base: HistoricalBase
    assumptions: Assumptions
    first_year: int
    years: int
    scenario_deltas: dict[str, dict[str, float]]
    sensitivity: dict[str, float]
    alerts: dict[str, float]
    raw: dict = field(repr=False)


# --------------------------------------------------------------------------- #
# Validação
# --------------------------------------------------------------------------- #


def validate_wacc_above_growth(wacc: float, terminal_growth: float) -> None:
    """O modelo de Gordon só converge se WACC > g.

    VT = Σ_{k≥1} FCFF_N (1+g)^k / (1+WACC)^k é uma série geométrica de razão
    q = (1+g)/(1+WACC). Ela converge apenas se |q| < 1, isto é, WACC > g;
    nesse caso a soma é FCFF_N (1+g) / (WACC − g). Com WACC ≤ g a soma é
    infinita (ou a fórmula fechada troca de sinal) e o valor não tem sentido.
    """
    if wacc <= terminal_growth:
        raise DCFInputError(
            f"WACC ({_pct(wacc, 2)}) precisa ser maior que o crescimento perpétuo g "
            f"({_pct(terminal_growth, 2)}): a perpetuidade de Gordon diverge quando WACC ≤ g."
        )


def validate_assumptions(a: Assumptions) -> None:
    if a.revenue_growth <= -1:
        raise DCFInputError("Crescimento da receita deve ser maior que −100%.")
    if not 0 <= a.tax_rate < 1:
        raise DCFInputError("Alíquota de imposto deve estar entre 0% e 100%.")
    if not -1 < a.ebit_margin < 1:
        raise DCFInputError("Margem EBIT deve estar entre −100% e 100%.")
    for name in ("da_to_revenue", "capex_to_revenue"):
        if getattr(a, name) < 0:
            raise DCFInputError(f"{name} não pode ser negativo.")
    if a.wacc <= -1 or a.terminal_growth <= -1:
        raise DCFInputError("Taxas devem ser maiores que −100%.")
    validate_wacc_above_growth(a.wacc, a.terminal_growth)


def validate_base(b: HistoricalBase) -> None:
    if b.revenue <= 0:
        raise DCFInputError("Receita base deve ser positiva.")
    if b.diluted_shares <= 0:
        raise DCFInputError("Número de ações deve ser positivo.")
    if b.share_price <= 0:
        raise DCFInputError("Cotação deve ser positiva.")


# --------------------------------------------------------------------------- #
# Fórmulas elementares
# --------------------------------------------------------------------------- #


def nopat(ebit: float, tax_rate: float) -> float:
    """NOPAT = EBIT × (1 − t)."""
    return ebit * (1 - tax_rate)


def delta_working_capital(incremental_revenue: float, nwc_ratio: float) -> float:
    """ΔCG = receita incremental × (ΔCG / receita incremental).

    Se a receita cair, o resultado é negativo (liberação de capital de giro).
    """
    return incremental_revenue * nwc_ratio


def fcff(ebit: float, tax_rate: float, d_and_a: float, capex: float, delta_nwc: float) -> float:
    """FCFF = EBIT × (1 − t) + D&A − CapEx − ΔCG."""
    return nopat(ebit, tax_rate) + d_and_a - capex - delta_nwc


def discount_factor(rate: float, period: float) -> float:
    """Fator de desconto = 1 / (1 + taxa)^t."""
    if rate <= -1:
        raise DCFInputError("Taxa de desconto deve ser maior que −100%.")
    return 1 / (1 + rate) ** period


def gordon_terminal_value(last_fcff: float, wacc: float, terminal_growth: float) -> float:
    """VT_N = FCFF_N × (1 + g) / (WACC − g)."""
    validate_wacc_above_growth(wacc, terminal_growth)
    return last_fcff * (1 + terminal_growth) / (wacc - terminal_growth)


def upside(fair_value: float, market_price: float) -> float:
    """Potencial = valor justo / cotação − 1 (negativo = desvalorização)."""
    if market_price <= 0:
        raise DCFInputError("Cotação deve ser positiva.")
    return fair_value / market_price - 1


def derived_ratios(base: HistoricalBase) -> dict[str, float]:
    """Índices calculados diretamente do LTM (para comparar com as premissas)."""
    return {
        "ebit_margin": base.ebit / base.revenue,
        "da_to_revenue": base.d_and_a / base.revenue,
        "capex_to_revenue": base.capex / base.revenue,
        "ebitda_margin": (base.ebit + base.d_and_a) / base.revenue,
    }


# --------------------------------------------------------------------------- #
# Projeção e valuation
# --------------------------------------------------------------------------- #


def project_cash_flows(
    base: HistoricalBase, a: Assumptions, first_year: int = 2027, years: int = 5
) -> tuple[ProjectionYear, ...]:
    """Projeta receita → EBIT → NOPAT → FCFF → VP ano a ano."""
    validate_base(base)
    validate_assumptions(a)
    if years < 1:
        raise DCFInputError("O horizonte de projeção deve ter pelo menos 1 ano.")

    rows: list[ProjectionYear] = []
    previous_revenue = base.revenue
    for t in range(1, years + 1):
        revenue = previous_revenue * (1 + a.revenue_growth)
        ebit = revenue * a.ebit_margin
        taxes = ebit * a.tax_rate
        da = revenue * a.da_to_revenue
        capex = revenue * a.capex_to_revenue
        d_nwc = delta_working_capital(revenue - previous_revenue, a.nwc_to_incremental_revenue)
        flow = fcff(ebit, a.tax_rate, da, capex, d_nwc)
        df = discount_factor(a.wacc, t)
        rows.append(
            ProjectionYear(
                year=first_year + t - 1,
                period=t,
                revenue=revenue,
                ebit=ebit,
                taxes=taxes,
                nopat=ebit - taxes,
                d_and_a=da,
                capex=capex,
                delta_nwc=d_nwc,
                fcff=flow,
                discount_factor=df,
                pv_fcff=flow * df,
            )
        )
        previous_revenue = revenue
    return tuple(rows)


def normalized_terminal_fcff(last: ProjectionYear) -> float:
    """FCFF do ano N com CapEx igualado à D&A (ajuste opcional de consistência).

    FCFF_norm = NOPAT_N + D&A_N − max(CapEx_N, D&A_N) − ΔCG_N.
    Se o CapEx já for ≥ D&A, nada muda. Com CapEx < D&A, perpetuar o FCFF
    original implicaria encolhimento indefinido do imobilizado líquido enquanto
    a receita cresce a g, o que é economicamente inconsistente.
    """
    return last.nopat + last.d_and_a - max(last.capex, last.d_and_a) - last.delta_nwc


def run_dcf(
    base: HistoricalBase,
    a: Assumptions,
    first_year: int = 2027,
    years: int = 5,
    normalize_terminal_capex: bool = False,
) -> ValuationResult:
    """Executa o DCF completo e devolve todos os resultados intermediários.

    normalize_terminal_capex=True usa normalized_terminal_fcff() como base da
    perpetuidade; os fluxos explícitos (2027-2031) não são alterados.
    """
    projections = project_cash_flows(base, a, first_year, years)
    last = projections[-1]
    sum_pv = sum(p.pv_fcff for p in projections)
    terminal_base = normalized_terminal_fcff(last) if normalize_terminal_capex else last.fcff
    tv = gordon_terminal_value(terminal_base, a.wacc, a.terminal_growth)
    pv_tv = tv * last.discount_factor
    ev = sum_pv + pv_tv
    equity = ev + base.net_cash
    per_share = equity / base.diluted_shares
    return ValuationResult(
        assumptions=a,
        projections=projections,
        sum_pv_fcff=sum_pv,
        terminal_value=tv,
        pv_terminal_value=pv_tv,
        enterprise_value=ev,
        net_cash=base.net_cash,
        equity_value=equity,
        diluted_shares=base.diluted_shares,
        fair_value_per_share=per_share,
        share_price=base.share_price,
        upside=upside(per_share, base.share_price),
        terminal_value_share=pv_tv / ev if ev else float("nan"),
        implied_ev_ebit_ltm=ev / base.ebit if base.ebit else float("nan"),
        implied_ev_ebitda_ltm=ev / (base.ebit + base.d_and_a),
        implied_terminal_fcff_multiple=tv / terminal_base if terminal_base else float("nan"),
        terminal_fcff_base=terminal_base,
        normalized_terminal_capex=normalize_terminal_capex,
    )


# --------------------------------------------------------------------------- #
# Cenários e sensibilidade
# --------------------------------------------------------------------------- #

ASSUMPTION_FIELDS = tuple(f.name for f in fields(Assumptions))


def apply_deltas(a: Assumptions, deltas: dict[str, float]) -> Assumptions:
    """Soma variações (em decimal) às premissas indicadas; as demais não mudam."""
    unknown = set(deltas) - set(ASSUMPTION_FIELDS)
    if unknown:
        raise DCFInputError(f"Premissas desconhecidas no cenário: {sorted(unknown)}")
    return replace(a, **{k: getattr(a, k) + v for k, v in deltas.items()})


def run_scenarios(
    base: HistoricalBase,
    a: Assumptions,
    scenario_deltas: dict[str, dict[str, float]],
    first_year: int = 2027,
    years: int = 5,
    normalize_terminal_capex: bool = False,
) -> dict[str, ValuationResult]:
    return {
        name: run_dcf(base, apply_deltas(a, deltas), first_year, years, normalize_terminal_capex)
        for name, deltas in scenario_deltas.items()
    }


def centered_grid(center: float, step: float, steps_each_side: int) -> list[float]:
    """Valores center ± k·step, arredondados para evitar ruído de ponto flutuante."""
    return [round(center + k * step, 10) for k in range(-steps_each_side, steps_each_side + 1)]


def sensitivity_table(
    base: HistoricalBase,
    a: Assumptions,
    wacc_values: list[float],
    growth_values: list[float],
    first_year: int = 2027,
    years: int = 5,
    normalize_terminal_capex: bool = False,
) -> list[list[float | None]]:
    """Valor justo por ação para cada (g, WACC).

    Linhas = g, colunas = WACC. Combinações com WACC ≤ g retornam None
    (não há valor finito pela perpetuidade de Gordon).
    """
    return sensitivity_grid(
        base,
        a,
        "wacc",
        wacc_values,
        "terminal_growth",
        growth_values,
        first_year,
        years,
        normalize_terminal_capex,
    )


def sensitivity_grid(
    base: HistoricalBase,
    a: Assumptions,
    col_field: str,
    col_values: list[float],
    row_field: str,
    row_values: list[float],
    first_year: int = 2027,
    years: int = 5,
    normalize_terminal_capex: bool = False,
) -> list[list[float | None]]:
    """Valor justo por ação variando duas premissas quaisquer (linhas × colunas).

    Combinações inválidas (por exemplo, WACC ≤ g) retornam None.
    """
    for f in (col_field, row_field):
        if f not in ASSUMPTION_FIELDS:
            raise DCFInputError(f"Premissa desconhecida: {f}")
    table: list[list[float | None]] = []
    for rv in row_values:
        row: list[float | None] = []
        for cv in col_values:
            try:
                r = run_dcf(
                    base,
                    replace(a, **{row_field: rv, col_field: cv}),
                    first_year,
                    years,
                    normalize_terminal_capex,
                )
                row.append(r.fair_value_per_share)
            except DCFInputError:
                row.append(None)
        table.append(row)
    return table


@dataclass(frozen=True)
class TornadoBar:
    field: str
    shock: float  # variação aplicada (±, em decimal)
    low: float | None  # valor por ação com premissa − choque
    high: float | None  # valor por ação com premissa + choque
    base: float

    @property
    def spread(self) -> float:
        vals = [v for v in (self.low, self.high) if v is not None]
        return max(vals) - min(vals) if len(vals) == 2 else 0.0


def tornado(
    base: HistoricalBase,
    a: Assumptions,
    shocks: dict[str, float],
    first_year: int = 2027,
    years: int = 5,
    normalize_terminal_capex: bool = False,
) -> list[TornadoBar]:
    """Impacto isolado de cada premissa (± choque) no valor por ação.

    Ordenado do maior para o menor intervalo. Choques que invalidam o modelo
    (como g ≥ WACC) resultam em None naquele lado.
    """
    ref = run_dcf(base, a, first_year, years, normalize_terminal_capex).fair_value_per_share
    bars = []
    for field_name, shock in shocks.items():
        if field_name not in ASSUMPTION_FIELDS:
            raise DCFInputError(f"Premissa desconhecida: {field_name}")
        side: list[float | None] = []
        for sign in (-1, 1):
            try:
                r = run_dcf(
                    base,
                    apply_deltas(a, {field_name: sign * shock}),
                    first_year,
                    years,
                    normalize_terminal_capex,
                )
                side.append(r.fair_value_per_share)
            except DCFInputError:
                side.append(None)
        bars.append(TornadoBar(field_name, shock, side[0], side[1], ref))
    return sorted(bars, key=lambda b: b.spread, reverse=True)


def breakeven_wacc(
    base: HistoricalBase,
    a: Assumptions,
    first_year: int = 2027,
    years: int = 5,
    normalize_terminal_capex: bool = False,
    tol: float = 1e-7,
) -> float | None:
    """WACC que iguala o valor justo à cotação (bisseção), mantendo as demais premissas.

    Útil para ler o preço de mercado "ao contrário": qual custo de capital o
    mercado estaria implicitamente usando com estas premissas operacionais.
    Retorna None se não houver raiz no intervalo (g + 0,1 p.p., 100%).
    """

    def gap(w: float) -> float:
        r = run_dcf(base, replace(a, wacc=w), first_year, years, normalize_terminal_capex)
        return r.fair_value_per_share - base.share_price

    lo, hi = a.terminal_growth + 0.001, 1.0
    if gap(lo) * gap(hi) > 0:
        return None
    while hi - lo > tol:
        mid = (lo + hi) / 2
        if gap(lo) * gap(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2


# --------------------------------------------------------------------------- #
# Diagnósticos de consistência
# --------------------------------------------------------------------------- #


def _pct(x: float, decimals: int = 1) -> str:
    """Percentual com vírgula decimal (pt-BR)."""
    return f"{x * 100:.{decimals}f}%".replace(".", ",")


def diagnostics(
    result: ValuationResult,
    tv_share_warning: float = 0.75,
    min_wacc_g_spread: float = 0.03,
) -> list[Diagnostic]:
    """Sinaliza fragilidades do resultado. Não altera nenhum número."""
    a = result.assumptions
    out: list[Diagnostic] = []

    if result.terminal_value_share > tv_share_warning:
        out.append(
            Diagnostic(
                "warning",
                "Valor terminal domina o Enterprise Value",
                "O valor presente da perpetuidade responde por "
                f"{_pct(result.terminal_value_share, 1)} do EV (limite de alerta: "
                f"{_pct(tv_share_warning, 0)}). O resultado depende mais de WACC e g do que "
                "dos anos projetados explicitamente.",
            )
        )

    if a.wacc - a.terminal_growth < min_wacc_g_spread:
        out.append(
            Diagnostic(
                "warning",
                "Diferença WACC − g estreita",
                f"WACC − g = {_pct(a.wacc - a.terminal_growth, 2)}. Quanto menor o denominador de "
                "Gordon, maior a sensibilidade do valor terminal a pequenas mudanças de premissa.",
            )
        )

    if (
        a.da_to_revenue > a.capex_to_revenue
        and a.terminal_growth > 0
        and not result.normalized_terminal_capex
    ):
        out.append(
            Diagnostic(
                "warning",
                "D&A maior que CapEx na perpetuidade",
                f"D&A/receita ({_pct(a.da_to_revenue, 1)}) supera CapEx/receita "
                f"({_pct(a.capex_to_revenue, 1)}). Mantida para sempre, essa relação implica base "
                "de ativos encolhendo enquanto a receita cresce a g, o que tende a superestimar "
                "o FCFF terminal. Considere normalizar CapEx ≥ D&A no ano terminal.",
            )
        )

    if a.terminal_growth > a.revenue_growth:
        out.append(
            Diagnostic(
                "info",
                "g acima do crescimento explícito",
                "O crescimento perpétuo supera o crescimento do período explícito; "
                "em geral espera-se desaceleração para a perpetuidade.",
            )
        )

    if result.projections[-1].fcff <= 0:
        out.append(
            Diagnostic(
                "warning",
                "FCFF terminal não positivo",
                "O último FCFF projetado é ≤ 0; a perpetuidade de Gordon perde significado.",
            )
        )
    return out


# --------------------------------------------------------------------------- #
# Leitura de dados
# --------------------------------------------------------------------------- #


def load_inputs(path: Path | str = DEFAULT_INPUTS_PATH) -> ModelInputs:
    """Lê data/inputs.json (local, sem rede) e devolve estruturas tipadas."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    h = raw["historical_ltm"]
    m = raw["market"]
    base = HistoricalBase(
        revenue=h["revenue"]["value"],
        ebit=h["ebit"]["value"],
        d_and_a=h["d_and_a"]["value"],
        capex=h["capex"]["value"],
        net_cash=h["net_cash"]["value"],
        diluted_shares=h["diluted_shares"]["value"],
        share_price=m["share_price"]["value"],
        price_date=m.get("price_date", ""),
    )
    assumptions = Assumptions(**{k: raw["assumptions"][k]["value"] for k in ASSUMPTION_FIELDS})
    validate_base(base)
    validate_assumptions(assumptions)
    return ModelInputs(
        base=base,
        assumptions=assumptions,
        first_year=raw["meta"]["first_projection_year"],
        years=raw["meta"]["projection_years"],
        scenario_deltas=raw["scenarios"]["deltas"],
        sensitivity=raw["sensitivity"],
        alerts=raw["alerts"],
        raw=raw,
    )
