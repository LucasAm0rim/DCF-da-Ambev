"""O app precisa abrir sem erro e reagir às premissas."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import dcf
import report

APP = str(Path(__file__).parents[1] / "app.py")


@pytest.fixture
def app():
    return AppTest.from_file(APP, default_timeout=60).run()


def _text(app) -> str:
    return " ".join(m.value for m in app.markdown)


def test_app_opens_with_the_base_case(app):
    data = report.compute(dcf.load_inputs())
    assert not app.exception
    text = _text(app)
    assert report.brl(data.base.fair_value_per_share) in text
    for case in data.robustness:
        assert report.brl(case.fair_value_per_share) in text


def test_app_explains_when_wacc_does_not_exceed_growth(app):
    app.session_state["wacc"] = 8.0
    app.session_state["terminal_growth"] = 8.0
    app.run()
    assert not app.exception
    assert "Não há valor finito" in _text(app)
