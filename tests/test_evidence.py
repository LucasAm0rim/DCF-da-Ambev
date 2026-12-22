"""Histórico, beta, pares e simulação: contas refeitas por caminhos independentes."""

import math
import statistics

import pytest

import dcf
import evidence

INPUTS = dcf.load_inputs()
RESULT = dcf.run_dcf(INPUTS.base, INPUTS.assumptions, INPUTS.first_year, INPUTS.years)
EV = evidence.collect(INPUTS, RESULT)
CASES = {c.name: c for c in EV.cases}


def test_history_covers_ten_consecutive_years():
    years = [y.year for y in EV.history]
    assert years == list(range(2016, 2026))


def test_history_matches_the_2025_figures_used_in_the_ltm_bridge():
    """O XBRL da SEC e o release da companhia devem dar o mesmo ano de 2025."""
    bridge = INPUTS.raw["ltm_bridge"]["items"]
    last = EV.history[-1]
    for key, value in {
        "revenue": last.revenue,
        "ebit": last.ebit,
        "d_and_a": last.d_and_a,
        "capex": last.capex,
        "lease_payments": last.leases,
    }.items():
        assert value == pytest.approx(bridge[key]["fy2025"], abs=0.15)


def test_regression_recovers_a_known_line():
    index = (0.01, -0.02, 0.03, 0.05, -0.04)
    beta, error, r2 = evidence.regress_beta(tuple(0.002 + 0.7 * x for x in index), index)
    assert beta == pytest.approx(0.7)
    assert error == pytest.approx(0, abs=1e-7)
    assert r2 == pytest.approx(1)


def test_beta_and_standard_error_match_the_textbook_formulas():
    """β = covariância / variância; o erro padrão vem dos resíduos, não do R²."""
    x, y = EV.beta.index_returns, EV.beta.stock_returns
    slope = statistics.covariance(x, y) / statistics.variance(x)
    alpha = statistics.mean(y) - slope * statistics.mean(x)
    residuals = sum((b - alpha - slope * a) ** 2 for a, b in zip(x, y, strict=True))
    spread = sum((a - statistics.mean(x)) ** 2 for a in x)
    assert EV.beta.beta == pytest.approx(slope)
    assert EV.beta.standard_error == pytest.approx(math.sqrt(residuals / (len(x) - 2) / spread))
    assert EV.beta.observations == 60


def test_regression_rejects_short_or_uneven_series():
    with pytest.raises(dcf.DCFInputError):
        evidence.regress_beta((0.1, 0.2), (0.1, 0.2))
    with pytest.raises(dcf.DCFInputError):
        evidence.regress_beta((0.1, 0.2, 0.3), (0.1, 0.2))


def test_peers_have_sources_and_the_median_is_the_middle_one():
    assert len(EV.peers) == 5
    assert all(p.url.startswith("https://") and p.source for p in EV.peers)
    assert EV.peer_median == sorted(p.multiple for p in EV.peers)[2]


def test_simulation_is_reproducible_and_ordered():
    again = evidence.collect(INPUTS, RESULT).simulation
    assert again.values == EV.simulation.values
    points = [EV.simulation.percentile(q) for q in (0.05, 0.25, 0.5, 0.75, 0.95)]
    assert points == sorted(points)
    assert 0 < EV.simulation.probability_above_price < 1


def test_simulation_ranges_contain_the_base_case():
    for key, (low, mode, high) in EV.simulation.ranges.items():
        assert low <= mode <= high
        assert mode == pytest.approx(getattr(INPUTS.assumptions, key))


@pytest.mark.parametrize(
    ("name", "sign"),
    [
        ("WACC pelo beta da ABEV3", -1),
        ("Crescimento como no histórico", 1),
        ("Terminal com o ROIC histórico", -1),
        ("Arrendamentos como investimento", -1),
        ("CapEx na média de dez anos", -1),
        ("Giro como no histórico", 1),
        ("Múltiplo mediano dos pares", 1),
    ],
)
def test_each_evidence_moves_the_value_in_the_expected_direction(name, sign):
    case = CASES[name]
    assert math.copysign(1, case.difference) == sign
    assert case.difference == pytest.approx(case.fair_value_per_share - RESULT.fair_value_per_share)


def test_implied_assumptions_reproduce_the_price():
    from dataclasses import replace

    for key, value in {
        "revenue_growth": EV.implied_growth,
        "ebit_margin": EV.implied_margin,
    }.items():
        a = replace(INPUTS.assumptions, **{key: value})
        r = dcf.run_dcf(INPUTS.base, a, INPUTS.first_year, INPUTS.years)
        assert r.fair_value_per_share == pytest.approx(RESULT.share_price, abs=0.01)


def test_leases_start_with_ifrs_16():
    assert [y.year for y in EV.history if y.leases is not None] == list(range(2019, 2026))


def test_combined_steps_add_up_to_the_combined_value():
    total = RESULT.fair_value_per_share + sum(v for _, v in EV.combined_steps)
    assert total == pytest.approx(EV.combined.fair_value_per_share)


def test_combined_case_pairs_historical_investment_with_historical_growth():
    """Investimento de dez anos com crescimento menor puxaria o valor para baixo."""
    used = EV.combined.assumptions
    assert used.revenue_growth == pytest.approx(EV.average_growth)
    assert used.capex_to_revenue == pytest.approx(EV.average_capex + EV.lease_ratio)
    assert used.wacc == pytest.approx(EV.cost_of_equity)
    assert used.ebit_margin == INPUTS.assumptions.ebit_margin
    # O caso reunido dispensa a normalização: já investe mais do que deprecia.
    assert used.capex_to_revenue > used.da_to_revenue


def test_combined_wacc_reproduces_the_price():
    from dataclasses import replace

    a = replace(EV.combined.assumptions, wacc=EV.combined_wacc)
    r = dcf.run_dcf(INPUTS.base, a, INPUTS.first_year, INPUTS.years)
    assert r.fair_value_per_share == pytest.approx(RESULT.share_price, abs=0.01)
