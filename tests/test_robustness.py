"""Testes do módulo de robustez e da reconstrução do LTM."""

from dataclasses import replace

import pytest
from test_dcf import MANUAL_ASSUMPTIONS, MANUAL_BASE

import dcf
import robustness

INPUTS = dcf.load_inputs()
BRIDGE = INPUTS.raw["ltm_bridge"]["items"]


# ------------------------------ dados do LTM ----------------------------------


@pytest.mark.parametrize("key", ["revenue", "ebit", "d_and_a", "capex"])
def test_ltm_is_rebuilt_from_reported_periods(key):
    """O LTM usado no modelo deve ser 2025 + 9M26 − 9M25 (tolerância de arredondamento)."""
    assert robustness.ltm(BRIDGE[key]) == pytest.approx(
        INPUTS.raw["historical_ltm"][key]["value"], abs=0.15
    )


def test_tax_rate_matches_effective_rate_of_the_ltm():
    rate = robustness.ltm_effective_tax_rate(BRIDGE)
    assert rate == pytest.approx(INPUTS.assumptions.tax_rate, abs=0.0005)


# --------------------------- convenções alternativas ---------------------------


def test_mid_year_equals_discounting_each_flow_half_a_year_earlier():
    r = dcf.run_dcf(MANUAL_BASE, MANUAL_ASSUMPTIONS, years=2)
    w = MANUAL_ASSUMPTIONS.wacc
    flows = sum(p.fcff / (1 + w) ** (p.period - 0.5) for p in r.projections)
    expected = flows + r.terminal_value / (1 + w) ** 1.5
    assert robustness.mid_year_enterprise_value(r.enterprise_value, w) == pytest.approx(expected)


@pytest.mark.parametrize("g", [0.0, 0.02, 0.05])
def test_growth_creates_no_value_when_roic_equals_wacc(g):
    """Com ROIC = WACC, VT = NOPAT_{N+1} / WACC, qualquer que seja g."""
    tv = robustness.value_driver_terminal_value(100, 0.10, g, 0.10)
    assert tv == pytest.approx(100 * (1 + g) / 0.10)


def test_value_driver_agrees_with_gordon_for_the_same_reinvestment():
    """Se o FCFF terminal já embute reinvestimento de g / ROIC, os métodos coincidem."""
    nopat, wacc, g, roic = 100, 0.12, 0.03, 0.20
    gordon = dcf.gordon_terminal_value(nopat * (1 - g / roic), wacc, g)
    assert robustness.value_driver_terminal_value(nopat, wacc, g, roic) == pytest.approx(gordon)


def test_value_driver_rejects_invalid_inputs():
    with pytest.raises(dcf.DCFInputError):
        robustness.value_driver_terminal_value(100, 0.05, 0.05, 0.10)
    with pytest.raises(dcf.DCFInputError):
        robustness.value_driver_terminal_value(100, 0.10, 0.02, 0)


def test_full_equity_bridge():
    # (1.000 + 200 − 100) × (1 − 10%) = 990
    assert robustness.full_equity_bridge(1000, 200, 100, 0.10) == pytest.approx(990)
    with pytest.raises(dcf.DCFInputError):
        robustness.full_equity_bridge(1000, 200, 100, 1.0)


def test_robustness_cases_measure_distance_from_the_base_case():
    r = dcf.run_dcf(INPUTS.base, INPUTS.assumptions)
    cases = {c.name: c for c in robustness.robustness_cases(INPUTS, r)}
    assert len(cases) == 4
    for c in cases.values():
        assert c.fair_value_per_share - r.fair_value_per_share == pytest.approx(c.difference)
    assert cases["Fluxos no meio do ano"].difference > 0
    assert cases["Terminal com ROIC = WACC"].difference < 0
    assert cases["Ponte completa até o acionista"].difference < 0


# ----------------------------- juros de mercado --------------------------------


def test_breakeven_inflation_uses_fisher_and_not_subtraction():
    assert robustness.breakeven_inflation(0.155, 0.05) == pytest.approx(0.10)


def test_implied_beta_inverts_the_capm():
    ke = robustness.cost_of_equity(0.12, 0.8, 0.07)
    assert robustness.implied_beta(ke, 0.12, 0.07) == pytest.approx(0.8)


def test_market_check_does_not_change_the_base_case():
    r = dcf.run_dcf(INPUTS.base, INPUTS.assumptions)
    check = robustness.market_check(INPUTS, r)
    expected = dcf.run_dcf(
        INPUTS.base, replace(INPUTS.assumptions, wacc=check.sector_cost_of_equity)
    )
    assert check.sector_fair_value == pytest.approx(expected.fair_value_per_share)
    assert INPUTS.assumptions.wacc == 0.154
