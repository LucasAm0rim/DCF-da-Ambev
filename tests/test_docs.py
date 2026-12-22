"""Os números digitados no README e no PORTFOLIO devem coincidir com o modelo."""

import re
from pathlib import Path

import pytest

import dcf
import report

ROOT = Path(__file__).parents[1]
DATA = report.compute(dcf.load_inputs())


@pytest.mark.parametrize("name", ["README.md", "PORTFOLIO.md", "docs/metodologia.md"])
def test_evidence_numbers_match_the_model(name):
    text = (ROOT / name).read_text(encoding="utf-8")
    e = DATA.evidence
    for case in e.cases:
        assert report.brl(case.fair_value_per_share) in text, f"{case.name} em {name}"
    assert report.brl(e.combined.fair_value_per_share) in text
    for value in (report.pct(e.average_roic), report.mult(e.peer_median)):
        assert value in text, f"{value} não aparece em {name}"


def test_readme_quotes_the_simulation_and_the_beta():
    text, e = (ROOT / "README.md").read_text(encoding="utf-8"), DATA.evidence
    low, high = e.cost_of_equity_interval
    for value in (
        report.num(e.beta.beta, 2),
        report.pct(e.cost_of_equity),
        report.pct(low),
        report.pct(high),
        report.pct(e.average_capex),
        report.pct(e.average_growth),
        report.pct(e.lease_ratio),
        report.pct(e.combined_wacc),
        report.mult(e.own_multiple),
        report.brl(e.simulation.percentile(0.5)),
        report.pct(e.simulation.probability_above_price, 0) + " dos casos",
    ):
        assert value in text, value


@pytest.mark.parametrize("name", ["README.md", "PORTFOLIO.md", "docs/metodologia.md"])
def test_local_links_exist(name):
    path = ROOT / name
    for target in re.findall(r"\]\((?!https?://|#)([^)#]+)", path.read_text(encoding="utf-8")):
        assert (path.parent / target).exists(), f"{name}: {target}"


@pytest.mark.parametrize("name", ["PORTFOLIO.md", "docs/metodologia.md"])
def test_headline_numbers_match_the_model(name):
    text = (ROOT / name).read_text(encoding="utf-8")
    values = [s.fair_value_per_share for s in DATA.scenarios.values()]
    values += [c.fair_value_per_share for c in DATA.robustness]
    values += [DATA.alt.fair_value_per_share, DATA.market.sector_fair_value]
    for value in values:
        assert report.brl(value) in text, f"{report.brl(value)} não aparece em {name}"
    assert report.pct(DATA.breakeven_wacc, 2) in text
    assert report.pct(DATA.base.terminal_value_share) in text


@pytest.mark.parametrize("name", ["README.md", "PORTFOLIO.md"])
def test_docs_have_no_placeholder_links(name):
    assert "SEU-PERFIL" not in (ROOT / name).read_text(encoding="utf-8")
