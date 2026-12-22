"""A planilha publicada tem fórmulas vivas e chega aos mesmos números do Python."""

from pathlib import Path

import pytest
from openpyxl import load_workbook

import dcf
import report

PATH = Path(__file__).parents[1] / "reports" / "modelo_ambev.xlsx"
DATA = report.compute(dcf.load_inputs())
FORMULAS = load_workbook(PATH)
VALUES = load_workbook(PATH, data_only=True)


def test_results_are_formulas_not_typed_numbers():
    for sheet, ref in [("DCF", "B28"), ("DCF", "G12"), ("Beta", "G5"), ("Pares", "H12")]:
        assert str(FORMULAS[sheet][ref].value).startswith("=")


def test_no_formula_ends_in_error():
    for sheet in VALUES:
        for row in sheet.iter_rows():
            for cell in row:
                assert not str(cell.value).startswith("#"), f"{sheet.title}!{cell.coordinate}"
                if str(FORMULAS[sheet.title][cell.coordinate].value).startswith("="):
                    assert cell.value is not None, f"{sheet.title}!{cell.coordinate}"


def test_spreadsheet_agrees_with_the_model():
    r, e = DATA.base, DATA.evidence
    expected = {
        ("DCF", "B24"): r.enterprise_value,
        ("DCF", "B26"): r.equity_value,
        ("DCF", "B28"): r.fair_value_per_share,
        ("DCF", "B29"): r.upside,
        ("Beta", "G5"): e.beta.beta,
        ("Beta", "G6"): e.beta.r_squared,
        ("Beta", "G7"): e.beta.standard_error,
        ("Beta", "G12"): e.cost_of_equity,
        ("Pares", "H12"): e.peer_median,
        ("Pares", "H13"): e.own_multiple,
        ("Histórico", "H17"): e.average_capex,
        ("Histórico", "N17"): e.average_roic,
    }
    evidence_rows = [5, 6, 7, 8, 9, 10, 11, 14]
    values = [r.fair_value_per_share, *(c.fair_value_per_share for c in e.cases)]
    names = ["Caso base", *(c.name for c in e.cases)]
    for row, name, value in zip(evidence_rows, names, values, strict=True):
        assert VALUES["Evidências"][f"A{row}"].value == name
        expected["Evidências", f"K{row}"] = value
    expected["Evidências", "K12"] = e.combined.fair_value_per_share
    for (sheet, ref), value in expected.items():
        assert VALUES[sheet][ref].value == pytest.approx(value, rel=1e-6), f"{sheet}!{ref}"


def test_sensitivity_grid_agrees_with_the_model():
    sheet, inputs = VALUES["Sensibilidade"], DATA.inputs
    for row in range(5, 10):
        for column in range(2, 7):
            from dataclasses import replace

            a = replace(
                inputs.assumptions,
                wacc=sheet.cell(4, column).value,
                terminal_growth=sheet.cell(row, 1).value,
            )
            r = dcf.run_dcf(inputs.base, a, inputs.first_year, inputs.years)
            assert sheet.cell(row, column).value == pytest.approx(r.fair_value_per_share, rel=1e-6)
