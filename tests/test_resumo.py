"""O resumo em PDF nasce do modelo, sem números digitados à mão."""

import importlib.util
from pathlib import Path

import dcf
import report

ROOT = Path(__file__).parents[1]
SPEC = importlib.util.spec_from_file_location("resumo", ROOT / "tools" / "gerar_resumo.py")
resumo = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(resumo)


def test_summary_follows_the_model():
    data = report.compute(dcf.load_inputs())
    html = resumo.build(data)
    for value in (
        report.brl(data.base.fair_value_per_share),
        report.brl(data.evidence.combined.fair_value_per_share),
        report.pct(data.evidence.combined_wacc),
        "Não é recomendação",
    ):
        assert value in html
    assert html.count('<section class="p">') == 2


def test_summary_changes_with_the_assumptions():
    from dataclasses import replace

    inputs = dcf.load_inputs()
    data = report.compute(inputs, replace(inputs.assumptions, ebit_margin=0.30))
    assert report.brl(data.base.fair_value_per_share) in resumo.build(data)
    assert "R$ 14,92" not in resumo.build(data)
