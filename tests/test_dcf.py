"""Testes das fórmulas do DCF.

O caso "manual" usa números redondos calculados à mão (detalhados abaixo),
de modo que qualquer pessoa possa refazer a conta numa planilha.
"""

from dataclasses import replace

import pytest

import dcf
from dcf import Assumptions, DCFInputError, HistoricalBase

# ----------------------------------------------------------------------------
# Caso manual (2 anos)
#   Receita base 100; crescimento 10%; margem 20%; imposto 25%; D&A 5%;
#   CapEx 6%; ΔCG 10% da receita incremental; WACC 10%; g 2%.
#
#   Ano 1: receita 110; EBIT 22; NOPAT 16,5; D&A 5,5; CapEx 6,6; ΔCG 1,0
#          FCFF = 16,5 + 5,5 − 6,6 − 1,0 = 14,4 ; VP = 14,4/1,1 = 13,0909
#   Ano 2: receita 121; EBIT 24,2; NOPAT 18,15; D&A 6,05; CapEx 7,26; ΔCG 1,1
#          FCFF = 15,84 ; VP = 15,84/1,21 = 13,0909
#   VT = 15,84 × 1,02 / 0,08 = 201,96 ; VP(VT) = 201,96/1,21 = 166,9091
#   EV = 193,0909 ; Equity = EV + 10 = 203,0909 ; por ação (10 ações) = 20,3091
#   Upside vs. R$ 20 = 1,5455%
# ----------------------------------------------------------------------------

MANUAL_BASE = HistoricalBase(
    revenue=100.0, ebit=20.0, d_and_a=5.0, capex=6.0,
    net_cash=10.0, diluted_shares=10.0, share_price=20.0,
)  # fmt: skip
MANUAL_ASSUMPTIONS = Assumptions(
    revenue_growth=0.10, ebit_margin=0.20, tax_rate=0.25, da_to_revenue=0.05,
    capex_to_revenue=0.06, nwc_to_incremental_revenue=0.10, wacc=0.10, terminal_growth=0.02,
)  # fmt: skip


# ---------------------------- fórmulas elementares ---------------------------


def test_nopat():
    assert dcf.nopat(100, 0.34) == pytest.approx(66)


def test_fcff_formula():
    # 100×(1−0,25) + 10 − 15 − 5 = 65
    assert dcf.fcff(100, 0.25, 10, 15, 5) == pytest.approx(65)


def test_delta_working_capital_positive_and_release():
    assert dcf.delta_working_capital(50, 0.02) == pytest.approx(1.0)
    assert dcf.delta_working_capital(-50, 0.02) == pytest.approx(-1.0)  # liberação


def test_discount_factor():
    assert dcf.discount_factor(0.10, 0) == 1
    assert dcf.discount_factor(0.10, 2) == pytest.approx(1 / 1.21)


def test_gordon_terminal_value():
    assert dcf.gordon_terminal_value(100, 0.10, 0.02) == pytest.approx(100 * 1.02 / 0.08)


def test_upside():
    assert dcf.upside(12, 10) == pytest.approx(0.20)
    assert dcf.upside(8, 10) == pytest.approx(-0.20)


# --------------------------------- validação ---------------------------------


@pytest.mark.parametrize(("wacc", "g"), [(0.05, 0.05), (0.04, 0.05)])
def test_wacc_must_exceed_g(wacc, g):
    with pytest.raises(DCFInputError, match="WACC"):
        dcf.gordon_terminal_value(100, wacc, g)
    with pytest.raises(DCFInputError):
        dcf.run_dcf(MANUAL_BASE, replace(MANUAL_ASSUMPTIONS, wacc=wacc, terminal_growth=g))


@pytest.mark.parametrize(
    "changes",
    [{"tax_rate": 1.0}, {"tax_rate": -0.1}, {"capex_to_revenue": -0.01}, {"revenue_growth": -1}],
)
def test_invalid_assumptions_rejected(changes):
    with pytest.raises(DCFInputError):
        dcf.validate_assumptions(replace(MANUAL_ASSUMPTIONS, **changes))


def test_invalid_base_rejected():
    with pytest.raises(DCFInputError):
        dcf.run_dcf(replace(MANUAL_BASE, diluted_shares=0), MANUAL_ASSUMPTIONS)


# -------------------------------- caso manual --------------------------------


def test_manual_projection():
    rows = dcf.project_cash_flows(MANUAL_BASE, MANUAL_ASSUMPTIONS, first_year=2027, years=2)
    y1, y2 = rows
    assert (y1.year, y2.year) == (2027, 2028)
    assert y1.revenue == pytest.approx(110)
    assert y1.nopat == pytest.approx(16.5)
    assert y1.delta_nwc == pytest.approx(1.0)
    assert y1.fcff == pytest.approx(14.4)
    assert y1.pv_fcff == pytest.approx(14.4 / 1.1)
    assert y2.revenue == pytest.approx(121)
    assert y2.delta_nwc == pytest.approx(1.1)
    assert y2.fcff == pytest.approx(15.84)
    assert y2.pv_fcff == pytest.approx(15.84 / 1.21)


def test_manual_valuation():
    r = dcf.run_dcf(MANUAL_BASE, MANUAL_ASSUMPTIONS, years=2)
    assert r.terminal_value == pytest.approx(201.96)
    assert r.pv_terminal_value == pytest.approx(201.96 / 1.21)
    assert r.enterprise_value == pytest.approx(193.090909, rel=1e-6)
    assert r.equity_value == pytest.approx(203.090909, rel=1e-6)
    assert r.fair_value_per_share == pytest.approx(20.3090909, rel=1e-6)
    assert r.upside == pytest.approx(20.3090909 / 20 - 1, rel=1e-6)
    assert r.terminal_value_share == pytest.approx((201.96 / 1.21) / 193.090909, rel=1e-6)


# ------------------------------- invariantes --------------------------------


@pytest.mark.parametrize("years", [1, 3, 5, 10])
def test_steady_state_equals_single_gordon(years):
    """Se o crescimento explícito = g e os índices são constantes, o FCFF cresce
    exatamente a g todos os anos; logo EV = FCFF_1 / (WACC − g), qualquer que
    seja o horizonte explícito. Testa a coerência entre projeção e perpetuidade."""
    a = replace(MANUAL_ASSUMPTIONS, revenue_growth=0.03, terminal_growth=0.03)
    r = dcf.run_dcf(MANUAL_BASE, a, years=years)
    fcff1 = r.projections[0].fcff
    assert r.enterprise_value == pytest.approx(fcff1 / (a.wacc - a.terminal_growth), rel=1e-9)


def test_ev_decreases_with_wacc_and_increases_with_g():
    a = MANUAL_ASSUMPTIONS
    ev = dcf.run_dcf(MANUAL_BASE, a).enterprise_value
    assert dcf.run_dcf(MANUAL_BASE, replace(a, wacc=0.11)).enterprise_value < ev
    assert dcf.run_dcf(MANUAL_BASE, replace(a, terminal_growth=0.03)).enterprise_value > ev


def test_equity_bridge():
    r = dcf.run_dcf(MANUAL_BASE, MANUAL_ASSUMPTIONS)
    assert r.equity_value == pytest.approx(r.enterprise_value + MANUAL_BASE.net_cash)
    assert r.enterprise_value == pytest.approx(r.sum_pv_fcff + r.pv_terminal_value)


# --------------------------- cenários e sensibilidade -------------------------


def test_apply_deltas_only_changes_listed_fields():
    a2 = dcf.apply_deltas(MANUAL_ASSUMPTIONS, {"wacc": 0.01, "ebit_margin": -0.02})
    assert a2.wacc == pytest.approx(0.11)
    assert a2.ebit_margin == pytest.approx(0.18)
    assert a2.tax_rate == MANUAL_ASSUMPTIONS.tax_rate


def test_apply_deltas_rejects_unknown_field():
    with pytest.raises(DCFInputError):
        dcf.apply_deltas(MANUAL_ASSUMPTIONS, {"beta": 0.1})


def test_scenarios_are_ordered():
    deltas = {
        "Pessimista": {"revenue_growth": -0.02, "ebit_margin": -0.02, "wacc": 0.01},
        "Base": {},
        "Otimista": {"revenue_growth": 0.02, "ebit_margin": 0.02, "wacc": -0.01},
    }
    res = dcf.run_scenarios(MANUAL_BASE, MANUAL_ASSUMPTIONS, deltas)
    assert (
        res["Pessimista"].fair_value_per_share
        < res["Base"].fair_value_per_share
        < res["Otimista"].fair_value_per_share
    )


def test_sensitivity_table_shape_and_invalid_cells():
    waccs = [0.02, 0.10]
    gs = [0.02, 0.03]
    table = dcf.sensitivity_table(MANUAL_BASE, MANUAL_ASSUMPTIONS, waccs, gs)
    assert len(table) == 2 and all(len(row) == 2 for row in table)
    assert table[0][0] is None  # WACC = g
    assert table[1][0] is None  # WACC < g
    base_value = dcf.run_dcf(MANUAL_BASE, MANUAL_ASSUMPTIONS).fair_value_per_share
    assert table[0][1] == pytest.approx(base_value)


def test_centered_grid():
    assert dcf.centered_grid(0.154, 0.01, 2) == [0.134, 0.144, 0.154, 0.164, 0.174]


def test_breakeven_wacc_reprices_to_market():
    w = dcf.breakeven_wacc(MANUAL_BASE, MANUAL_ASSUMPTIONS)
    assert w is not None
    r = dcf.run_dcf(MANUAL_BASE, replace(MANUAL_ASSUMPTIONS, wacc=w))
    assert r.fair_value_per_share == pytest.approx(MANUAL_BASE.share_price, rel=1e-5)


# ------------------------------- diagnósticos --------------------------------


def test_diagnostics_flag_terminal_value_and_da_above_capex():
    a = replace(MANUAL_ASSUMPTIONS, da_to_revenue=0.08, capex_to_revenue=0.05)
    r = dcf.run_dcf(MANUAL_BASE, a)
    titles = {d.title for d in dcf.diagnostics(r, tv_share_warning=0.5)}
    assert "Valor terminal domina o Enterprise Value" in titles
    assert "D&A maior que CapEx na perpetuidade" in titles


# ------------------------------ dados da Ambev --------------------------------


def test_inputs_json_loads_with_specified_initial_assumptions():
    m = dcf.load_inputs()
    a = m.assumptions
    assert m.base.revenue == pytest.approx(89015.7)
    assert m.base.diluted_shares == pytest.approx(15476.3)
    assert (m.first_year, m.years) == (2027, 5)
    assert a.revenue_growth == 0.05
    assert a.ebit_margin == 0.261
    assert a.tax_rate == 0.205
    assert a.da_to_revenue == 0.075
    assert a.capex_to_revenue == 0.046
    assert a.nwc_to_incremental_revenue == 0.02
    assert a.wacc == 0.154
    assert a.terminal_growth == 0.05


def test_derived_ratios_match_ltm_based_assumptions():
    """As premissas marcadas como 'derivada' devem bater com o LTM (arredondadas)."""
    m = dcf.load_inputs()
    r = dcf.derived_ratios(m.base)
    assert r["ebit_margin"] == pytest.approx(m.assumptions.ebit_margin, abs=0.0005)
    assert r["da_to_revenue"] == pytest.approx(m.assumptions.da_to_revenue, abs=0.0005)
    assert r["capex_to_revenue"] == pytest.approx(m.assumptions.capex_to_revenue, abs=0.0005)


def test_ambev_base_case_runs_and_is_consistent():
    m = dcf.load_inputs()
    r = dcf.run_dcf(m.base, m.assumptions, m.first_year, m.years)
    assert [p.year for p in r.projections] == [2027, 2028, 2029, 2030, 2031]
    assert r.fair_value_per_share > 0
    assert r.fair_value_per_share == pytest.approx(r.equity_value / 15476.3)


# ------------------------- normalização do CapEx terminal ---------------------


def test_normalized_terminal_capex_only_changes_perpetuity():
    a = replace(MANUAL_ASSUMPTIONS, da_to_revenue=0.08, capex_to_revenue=0.05)
    plain = dcf.run_dcf(MANUAL_BASE, a, years=2)
    norm = dcf.run_dcf(MANUAL_BASE, a, years=2, normalize_terminal_capex=True)
    assert norm.sum_pv_fcff == pytest.approx(plain.sum_pv_fcff)  # fluxos explícitos iguais
    last = plain.projections[-1]
    # FCFF_N normalizado = NOPAT + D&A − D&A − ΔCG = NOPAT − ΔCG
    assert norm.terminal_fcff_base == pytest.approx(last.nopat - last.delta_nwc)
    assert norm.terminal_value < plain.terminal_value


def test_normalization_is_neutral_when_capex_exceeds_da():
    plain = dcf.run_dcf(MANUAL_BASE, MANUAL_ASSUMPTIONS)  # CapEx 6% > D&A 5%
    norm = dcf.run_dcf(MANUAL_BASE, MANUAL_ASSUMPTIONS, normalize_terminal_capex=True)
    assert norm.enterprise_value == pytest.approx(plain.enterprise_value)


def test_implied_multiples():
    r = dcf.run_dcf(MANUAL_BASE, MANUAL_ASSUMPTIONS)
    assert r.implied_ev_ebit_ltm == pytest.approx(r.enterprise_value / 20)
    assert r.implied_ev_ebitda_ltm == pytest.approx(r.enterprise_value / 25)


# ------------------------- grade genérica e tornado ---------------------------


def test_sensitivity_grid_matches_single_runs():
    xs, ys = [0.18, 0.22], [0.05, 0.15]
    grid = dcf.sensitivity_grid(
        MANUAL_BASE, MANUAL_ASSUMPTIONS, "ebit_margin", xs, "revenue_growth", ys
    )
    expected = dcf.run_dcf(
        MANUAL_BASE, replace(MANUAL_ASSUMPTIONS, ebit_margin=0.22, revenue_growth=0.05)
    ).fair_value_per_share
    assert grid[0][1] == pytest.approx(expected)


def test_sensitivity_table_is_grid_wrapper():
    waccs, gs = [0.09, 0.11], [0.01, 0.02]
    assert dcf.sensitivity_table(MANUAL_BASE, MANUAL_ASSUMPTIONS, waccs, gs) == (
        dcf.sensitivity_grid(MANUAL_BASE, MANUAL_ASSUMPTIONS, "wacc", waccs, "terminal_growth", gs)
    )


def test_tornado_sorted_and_directional():
    bars = dcf.tornado(
        MANUAL_BASE, MANUAL_ASSUMPTIONS, {"wacc": 0.01, "tax_rate": 0.01, "ebit_margin": 0.01}
    )
    spreads = [b.spread for b in bars]
    assert spreads == sorted(spreads, reverse=True)
    w = next(b for b in bars if b.field == "wacc")
    assert w.low > w.base > w.high  # WACC menor → valor maior
    m = next(b for b in bars if b.field == "ebit_margin")
    assert m.low < m.base < m.high


def test_tornado_invalid_side_is_none():
    a = replace(MANUAL_ASSUMPTIONS, wacc=0.10, terminal_growth=0.095)
    bars = dcf.tornado(MANUAL_BASE, a, {"terminal_growth": 0.01})
    assert bars[0].high is None and bars[0].low is not None
