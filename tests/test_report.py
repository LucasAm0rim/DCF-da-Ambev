"""O relatório executivo deve refletir exatamente o modelo."""

import re

import dcf
import report


def test_ptbr_formatting():
    assert report.num(1234567.891, 1) == "1.234.567,9"
    assert report.pct(-0.0617, signed=True) == "−6,2%"
    assert report.pct(0.222, signed=True) == "+22,2%"
    assert report.pp(-0.007, 2) == "−0,70 p.p."


def test_report_numbers_come_from_model():
    data = report.compute(dcf.load_inputs())
    md = report.build_markdown(data)
    assert report.brl(data.base.fair_value_per_share) in md
    assert report.mi(data.base.enterprise_value) in md
    for s in data.scenarios.values():
        assert report.brl(s.fair_value_per_share) in md
    assert not re.search(r"\bnan\b", md.lower())


def test_report_is_not_a_recommendation():
    md = report.build_markdown(report.compute(dcf.load_inputs()))
    assert "Não constitui recomendação" in md
    for word in ("compre", "venda recomendada", "preço-alvo de"):
        assert word not in md.lower()
