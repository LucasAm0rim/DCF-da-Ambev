"""Os números digitados no README e no PORTFOLIO devem coincidir com o modelo."""

from pathlib import Path

import pytest

import dcf
import report

ROOT = Path(__file__).parents[1]
DATA = report.compute(dcf.load_inputs())


@pytest.mark.parametrize("name", ["README.md", "PORTFOLIO.md"])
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
