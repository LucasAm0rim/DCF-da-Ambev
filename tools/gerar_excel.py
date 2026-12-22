"""Gera reports/modelo_ambev.xlsx: o mesmo DCF, com fórmulas vivas.

    uv run python tools/gerar_excel.py

As premissas ficam em azul e podem ser alteradas; todo o resto é fórmula. Depois de
gerar, o arquivo é recalculado no LibreOffice (se instalado) para que os valores
apareçam em qualquer visualizador. tests/test_excel.py confere planilha e Python.
"""

from __future__ import annotations

import csv
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as col

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

import json  # noqa: E402

import dcf  # noqa: E402

TARGET = ROOT / "reports" / "modelo_ambev.xlsx"
NAVY, LINE, SOFT = "1F2F4D", "D5DAE3", "EEF2F8"
INPUT = Font(name="Arial", size=10, color="0000FF")
LINK = Font(name="Arial", size=10, color="008000")
BODY = Font(name="Arial", size=10)
BOLD = Font(name="Arial", size=10, bold=True)
NOTE = Font(name="Arial", size=9, color="6E6E73", italic=True)
MI, PCT, BRL, MULT = "#,##0.0;(#,##0.0);-", "0.0%", '"R$" #,##0.00', '0.0"x"'
TEXT_HEADERS = {"Como ler", "Origem", "Justificativa", "Fonte", "Estatística", "Moeda",
                "Como foi calculado e fonte"}  # fmt: skip
TOP = Border(top=Side(style="thin", color=NAVY))


WRAPPED = Alignment(horizontal="left", wrap_text=True, vertical="center", indent=1)


def sheet(book: Workbook, name: str, title: str, note: str, widths: list[int]):
    ws = book.create_sheet(name)
    ws.sheet_view.showGridLines = False
    ws["A1"], ws["A2"] = title, note
    ws["A1"].font, ws["A2"].font = Font(name="Arial", size=14, bold=True, color=NAVY), NOTE
    for i, width in enumerate(widths, start=1):
        ws.column_dimensions[col(i)].width = width
    return ws


def header(ws, row: int, labels: list) -> None:
    for i, label in enumerate(labels, start=1):
        cell = ws.cell(row, i, label)
        cell.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=NAVY)
        cell.alignment = Alignment(
            horizontal="left" if i == 1 or label in TEXT_HEADERS else "right",
            vertical="center",
            wrap_text=True,
            indent=1 if label in TEXT_HEADERS else 0,
        )


def put(ws, ref: str, value, font=BODY, fmt: str | None = None):
    cell = ws[ref]
    cell.value, cell.font = value, font
    cell.alignment = Alignment(vertical="center")
    if fmt:
        cell.number_format = fmt
    elif isinstance(value, str) and not value.startswith("=") and ref[0] != "A":
        cell.alignment = Alignment(horizontal="left", indent=1, vertical="center")
    return cell


def build() -> Workbook:
    inputs = dcf.load_inputs()
    raw = inputs.raw
    book = Workbook()
    book.remove(book.active)

    # ---------------------------------------------------------------- Resumo
    ws = sheet(book, "Resumo", "Ambev (ABEV3): valuation por fluxo de caixa descontado",
               "R$ milhões, exceto por ação. Estudo de portfólio; não é recomendação de investimento.",
               [40, 18, 60])  # fmt: skip
    header(ws, 4, ["Resultado", "Valor", "Como ler"])
    summary = [
        ("Valor justo por ação", "=DCF!B28", BRL, "Caso base, com as premissas da aba Premissas."),
        ("Cotação de referência", "=Premissas!B24", BRL, "Fechamento de 02/12/2026."),
        ("Diferença para a cotação", "=B5/B6-1", PCT, "Negativo: o modelo vale menos que o preço."),
        ("Enterprise Value", "=DCF!B24", MI, "Fluxos de 2027 a 2031 mais o valor terminal."),
        ("Peso do valor terminal", "=DCF!B23/DCF!B24", PCT, "Acima de 75% o modelo merece cautela."),
        ("EV / EBITDA implícito", "=DCF!B24/(Premissas!B19+Premissas!B20)", MULT,
         "Compare com a mediana da aba Pares."),
        ("Mediana dos pares", "=Pares!H12", MULT, "Cinco fabricantes de bebidas."),
        ("Beta da ABEV3 em 60 meses", "=Beta!G5", "0.00", "Regressão contra o Ibovespa."),
        ("Custo de capital pelo beta", "=Beta!G12", PCT, "CAPM; compare com o WACC adotado."),
        ("WACC adotado", "=Premissas!B11", PCT, "Premissa de julgamento."),
        ("CapEx médio de dez anos", "=Histórico!H17", PCT, "O modelo usa o nível do LTM, bem menor."),
    ]  # fmt: skip
    for i, (label, formula, fmt, reading) in enumerate(summary, start=5):
        put(ws, f"A{i}", label, BOLD if i == 5 else BODY)
        put(ws, f"B{i}", formula, Font(name="Arial", size=10, bold=i == 5, color="008000"), fmt)
        put(ws, f"C{i}", reading, NOTE)
    put(ws, "A18", "Azul: entrada editável. Preto: fórmula. Verde: ligação com outra aba.", NOTE)
    put(ws, "A19", "Para testar uma ideia, mude só as células azuis da aba Premissas.", NOTE)

    # ------------------------------------------------------------- Premissas
    ws = sheet(book, "Premissas", "Premissas e base LTM",
               "Células azuis são as entradas do modelo.", [46, 14, 16, 100])  # fmt: skip
    header(ws, 4, ["Premissa", "Valor", "Origem", "Justificativa"])
    order = ["revenue_growth", "ebit_margin", "tax_rate", "da_to_revenue", "capex_to_revenue",
             "nwc_to_incremental_revenue", "wacc", "terminal_growth"]  # fmt: skip
    for i, key in enumerate(order, start=5):
        item = raw["assumptions"][key]
        put(ws, f"A{i}", item["label"])
        put(ws, f"B{i}", item["value"], INPUT, PCT).fill = PatternFill("solid", fgColor="FFFFE5")
        put(ws, f"C{i}", item["kind"])
        put(ws, f"D{i}", item["justification"], NOTE).alignment = WRAPPED
        ws.row_dimensions[i].height = 14 * (1 + len(item["justification"]) // 105)
    put(ws, "A14", "Checagem: WACC maior que g")
    put(ws, "B14", '=IF(B11>B12,"ok","ERRO")', BOLD)
    header(ws, 17, ["Base LTM até o 3T26", "R$ mi", "Origem", "Fonte"])
    source = "Ano de 2025 + 9M26 − 9M25, releases da Ambev (ver README)"
    for i, key in enumerate(
        ["revenue", "ebit", "d_and_a", "capex", "net_cash", "diluted_shares"], 18
    ):
        item = raw["historical_ltm"][key]
        label = item["label"] + (" (milhões)" if key == "diluted_shares" else "")
        put(ws, f"A{i}", label)
        put(ws, f"B{i}", item["value"], INPUT, MI)
        put(ws, f"C{i}", item["kind"])
        put(ws, f"D{i}", source, NOTE)
    put(ws, "A24", "Cotação de referência (R$)")
    put(ws, "B24", raw["market"]["share_price"]["value"], INPUT, BRL)
    put(ws, "C24", "mercado")
    put(ws, "D24", "ABEV3, fechamento de 02/12/2026", NOTE)

    # ------------------------------------------------------------------- DCF
    ws = sheet(
        book, "DCF", "Projeção e valor por ação", "R$ milhões.", [40, 15, 15, 15, 15, 15, 15]
    )
    years = [f"{inputs.first_year + k}E" for k in range(inputs.years)]
    header(ws, 4, ["", "LTM", *years])
    labels = {5: "Receita líquida", 6: "EBIT", 7: "(−) Impostos sobre o EBIT", 8: "NOPAT", 9: "(+) D&A",
              10: "(−) CapEx", 11: "(−) Variação do capital de giro", 12: "FCFF", 14: "Período (t)",
              15: "Fator de desconto", 16: "Valor presente do FCFF"}  # fmt: skip
    for row, label in labels.items():
        put(ws, f"A{row}", label, BOLD if row in (8, 12, 16) else BODY)
    for ref, formula in {"B5": "=Premissas!B18", "B6": "=Premissas!B19", "B9": "=Premissas!B20",
                         "B10": "=-Premissas!B21"}.items():  # fmt: skip
        put(ws, ref, formula, LINK, MI)
    for k in range(inputs.years):
        c, p = col(3 + k), col(2 + k)
        cells = {
            5: f"={p}5*(1+Premissas!$B$5)",
            6: f"={c}5*Premissas!$B$6",
            7: f"=-{c}6*Premissas!$B$7",
            8: f"={c}6+{c}7",
            9: f"={c}5*Premissas!$B$8",
            10: f"=-{c}5*Premissas!$B$9",
            11: f"=-({c}5-{p}5)*Premissas!$B$10",
            12: f"=SUM({c}8:{c}11)",
            14: k + 1,
            15: f"=1/(1+Premissas!$B$11)^{c}14",
            16: f"={c}12*{c}15",
        }
        for row, value in cells.items():
            fmt = "0" if row == 14 else "0.0000" if row == 15 else MI
            put(ws, f"{c}{row}", value, BOLD if row in (8, 12, 16) else BODY, fmt)
    for i in range(1, 8):
        ws.cell(12, i).border = ws.cell(16, i).border = TOP
    header(ws, 19, ["Do caixa ao valor por ação", "R$ mi"])
    value_rows = [
        ("Valor terminal em 2031 (Gordon)", "=G12*(1+Premissas!B12)/(Premissas!B11-Premissas!B12)", MI),
        ("", None, None),
        ("Soma dos valores presentes, 2027 a 2031", "=SUM(C16:G16)", MI),
        ("Valor presente do valor terminal", "=B20*G15", MI),
        ("Enterprise Value", "=B22+B23", MI),
        ("(+) Caixa líquido", "=Premissas!B22", MI),
        ("Equity Value", "=B24+B25", MI),
        ("Ações diluídas (milhões)", "=Premissas!B23", MI),
        ("Valor justo por ação", "=B26/B27", BRL),
        ("Diferença para a cotação", "=B28/Premissas!B24-1", PCT),
    ]  # fmt: skip
    for i, (label, formula, fmt) in enumerate(value_rows, start=20):
        if formula:
            strong = i in (24, 26, 28)
            put(ws, f"A{i}", label, BOLD if strong else BODY)
            linked = formula.startswith("=Premissas") and formula.count("!") == 1
            put(ws, f"B{i}", formula, LINK if linked else BOLD if strong else BODY, fmt)
    chart = BarChart()
    chart.title, chart.height, chart.width = "Fluxo de caixa livre (R$ milhões)", 7.5, 15
    chart.add_data(Reference(ws, min_col=3, max_col=7, min_row=12), from_rows=True)
    chart.series[0].graphicalProperties.solidFill = NAVY
    chart.gapWidth = 80
    chart.set_categories(Reference(ws, min_col=3, max_col=7, min_row=4))
    chart.legend, chart.roundedCorners, chart.title.overlay = None, False, False
    chart.x_axis.delete = chart.y_axis.delete = False
    ws.add_chart(chart, "D19")

    # --------------------------------------------------------- Sensibilidade
    ws = sheet(book, "Sensibilidade", "Valor por ação: WACC e crescimento perpétuo",
               "Fórmulas vivas: mudam com a aba Premissas. O centro é o caso base.",
               [16, 13, 13, 13, 13, 13])  # fmt: skip
    header(ws, 4, ["g \\ WACC"] + [None] * 5)
    s = inputs.sensitivity
    for j in range(5):
        cell = ws.cell(4, 2 + j, f"=Premissas!$B$11+({j - 2})*{s['wacc_step']}")
        cell.number_format = PCT
        ws.cell(5 + j, 1, f"=Premissas!$B$12+({j - 2})*{s['g_step']}").number_format = PCT
        ws.cell(5 + j, 1).font = BOLD
    for i in range(5):
        for j in range(5):
            w, g = f"{col(2 + j)}$4", f"$A{5 + i}"
            flows = f"SUMPRODUCT(DCF!$C$12:$G$12,(1+{w})^(-DCF!$C$14:$G$14))"
            terminal = f"DCF!$G$12*(1+{g})/({w}-{g})/(1+{w})^DCF!$G$14"
            formula = f"=IF({w}>{g},({flows}+{terminal}+DCF!$B$25)/DCF!$B$27,NA())"
            cell = ws.cell(5 + i, 2 + j, formula)
            cell.number_format, cell.font = BRL, BOLD if i == j == 2 else BODY
    price = "Premissas!$B$24"
    area = "B5:F9"
    blue, red = PatternFill("solid", bgColor="D6E6FA"), PatternFill("solid", bgColor="FBE3E3")
    ws.conditional_formatting.add(area, CellIsRule("greaterThanOrEqual", [price], fill=blue))
    ws.conditional_formatting.add(area, CellIsRule("lessThan", [price], fill=red))
    put(ws, "A11", "Azul: acima da cotação. Vermelho: abaixo.", NOTE)

    # ------------------------------------------------------------- Histórico
    ws = sheet(book, "Histórico", "Dez anos de demonstrações",
               "R$ milhões. Fonte: SEC, dados XBRL do Form 20-F da Ambev.", [10] + [14] * 13)  # fmt: skip
    header(ws, 4, ["Ano", "Receita", "EBIT", "D&A", "CapEx", "Margem EBIT", "D&A / receita",
                   "CapEx / receita", "Clientes", "Estoques", "Fornecedores", "Giro operacional",
                   "Capital investido", "ROIC"])  # fmt: skip
    ws.row_dimensions[4].height = 28
    with (ROOT / "data" / "historico_anual.csv").open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    for i, r in enumerate(rows, start=5):
        put(ws, f"A{i}", r["ano"], BOLD)
        for column, key in zip("BCDEIJK", ["receita", "ebit", "d_e_a", "capex", "contas_a_receber",
                                           "estoques", "fornecedores"], strict=True):  # fmt: skip
            put(ws, f"{column}{i}", float(r[key]), INPUT, MI)
        for column, source_col in zip("FGH", "CDE", strict=True):
            put(ws, f"{column}{i}", f"={source_col}{i}/B{i}", BODY, PCT)
        assets = "+".join(r[k] for k in ("imobilizado", "intangivel", "agio"))
        put(ws, f"L{i}", f"=I{i}+J{i}-K{i}", BODY, MI)
        put(ws, f"M{i}", f"=L{i}+{assets}", BODY, MI)
        put(ws, f"N{i}", f"=C{i}*(1-Premissas!$B$7)/M{i}", BODY, PCT)
    last = 4 + len(rows)
    put(ws, "A17", "Média", BOLD)
    for column in "FGHN":
        put(ws, f"{column}17", f"=AVERAGE({column}5:{column}{last})", BOLD, PCT).border = TOP
    put(ws, "A18", "Capital investido = giro + imobilizado + intangível + ágio. "
        "O ROIC usa a alíquota da aba Premissas.", NOTE)  # fmt: skip
    line = LineChart()
    line.title, line.height, line.width = "CapEx e D&A, % da receita", 8, 18
    line.add_data(
        Reference(ws, min_col=7, max_col=8, min_row=4, max_row=last), titles_from_data=True
    )
    line.set_categories(Reference(ws, min_col=1, min_row=5, max_row=last))
    for series, color in zip(line.series, (NAVY, "B08D3C"), strict=True):
        series.smooth = False
        series.graphicalProperties.line.solidFill = color
    line.roundedCorners, line.legend.overlay, line.title.overlay = False, False, False
    line.x_axis.delete = line.y_axis.delete = False
    line.y_axis.number_format = "0%"
    ws.add_chart(line, "A21")

    # ------------------------------------------------------------------ Beta
    ws = sheet(book, "Beta", "Beta da ABEV3 contra o Ibovespa",
               "Fechamentos mensais; ABEV3 ajustada por proventos. Fonte: Yahoo Finance.",
               [11, 13, 13, 12, 12, 34, 13])  # fmt: skip
    header(
        ws,
        4,
        ["Mês", "ABEV3 (R$)", "Ibovespa", "Retorno ABEV3", "Retorno Ibov.", "Estatística", "Valor"],
    )
    ws.row_dimensions[4].height = 28
    with (ROOT / "data" / "cotacoes_mensais.csv").open(encoding="utf-8") as file:
        prices = list(csv.DictReader(file))
    for i, r in enumerate(prices, start=5):
        put(ws, f"A{i}", r["mes"])
        put(ws, f"B{i}", float(r["abev3_ajustado"]), INPUT, "0.00")
        put(ws, f"C{i}", float(r["ibovespa"]), INPUT, "#,##0")
        if i > 5:
            put(ws, f"D{i}", f"=B{i}/B{i - 1}-1", BODY, PCT)
            put(ws, f"E{i}", f"=C{i}/C{i - 1}-1", BODY, PCT)
    end = 4 + len(prices)
    y, x = f"D6:D{end}", f"E6:E{end}"
    market = {k: v["value"] for k, v in raw["market_check"]["items"].items()}
    stats = [
        ("Beta (inclinação da regressão)", f"=SLOPE({y},{x})", "0.00", BOLD),
        ("R²", f"=RSQ({y},{x})", "0.00", BODY),
        ("Erro padrão do beta", f"=SQRT((1-G6)/(COUNT({y})-2))*STDEV({y})/STDEV({x})", "0.00", BODY),
        ("Meses", f"=COUNT({y})", "0", BODY),
        ("Tesouro Prefixado 2035", market["nominal_yield"], "0.00%", INPUT),
        ("(−) Spread soberano do Brasil", market["sovereign_spread"], "0.00%", INPUT),
        ("Prêmio de risco de ações", market["equity_risk_premium"], "0.00%", INPUT),
        ("Custo de capital pelo beta", "=G9-G10+G5*G11", PCT, BOLD),
        ("Limite inferior (95%)", "=G9-G10+(G5-1.96*G7)*G11", PCT, BODY),
        ("Limite superior (95%)", "=G9-G10+(G5+1.96*G7)*G11", PCT, BODY),
        ("O WACC adotado está na faixa?",
         '=IF(AND(Premissas!B11>=G13,Premissas!B11<=G14),"sim","não")', None, BOLD),
    ]  # fmt: skip
    for i, (label, value, fmt, font) in enumerate(stats, start=5):
        put(ws, f"F{i}", label)
        put(ws, f"G{i}", value, font, fmt).alignment = Alignment(horizontal="right")

    # ----------------------------------------------------------------- Pares
    ws = sheet(book, "Pares", "EV/EBITDA dos pares", "Milhões da moeda de cada empresa; EBITDA de 2025.",
               [20, 9, 12, 12, 16, 16, 14, 12, 90])  # fmt: skip
    header(ws, 4, ["Empresa", "Moeda", "Preço", "Ações", "Dívida líquida", "Minoritários", "EBITDA",
                   "EV/EBITDA", "Como foi calculado e fonte"])  # fmt: skip
    peers = json.loads((ROOT / "data" / "pares.json").read_text(encoding="utf-8"))
    for i, p in enumerate(peers["peers"], start=5):
        put(ws, f"A{i}", p["name"], BOLD)
        put(ws, f"B{i}", p["currency"])
        for column, key in zip(
            "CDEFG", ["price", "shares", "net_debt", "minority", "ebitda"], strict=True
        ):
            put(ws, f"{column}{i}", p[key], INPUT, "#,##0.00" if column == "C" else MI)
        put(ws, f"H{i}", f"=(C{i}*D{i}+E{i}+F{i})/G{i}", BOLD, MULT)
        put(ws, f"I{i}", f"{p['note']} {p['source']}: {p['url']}", NOTE).alignment = WRAPPED
        ws.row_dimensions[i].height = 14 * (
            2 + (len(p["note"]) + len(p["source"]) + len(p["url"])) // 105
        )
    put(ws, "A12", "Mediana", BOLD)
    put(ws, "H12", "=MEDIAN(H5:H9)", BOLD, MULT)
    put(ws, "A13", "Ambev, na cotação", BOLD)
    minority = peers["ambev_minority"]["value"]
    put(ws, "F13", minority, INPUT, MI)
    put(
        ws,
        "H13",
        "=(Premissas!B24*Premissas!B23-Premissas!B22+F13)/(Premissas!B19+Premissas!B20)",
        BOLD,
        MULT,
    )

    for ws in book:
        ws.freeze_panes = "B5"
        ws.page_setup.orientation, ws.page_setup.fitToHeight = "landscape", 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
    book.properties.creator, book.properties.title = "Lucas Amorim", "DCF da Ambev (ABEV3)"
    return book


def recalculate(path: Path) -> bool:
    """Grava os valores calculados pelo LibreOffice, para abrir em qualquer visualizador."""
    office = shutil.which("soffice")
    if not office:
        return False
    with tempfile.TemporaryDirectory() as folder:
        command = [office, "--headless", "--convert-to", "xlsx:Calc MS Excel 2007 XML",
                   "--outdir", folder, str(path)]  # fmt: skip
        subprocess.run(command, check=True, capture_output=True, timeout=120)
        shutil.copy(Path(folder) / path.name, path)
    return True


if __name__ == "__main__":
    TARGET.parent.mkdir(exist_ok=True)
    build().save(TARGET)
    print(
        f"{TARGET.name} gerado" + (" e recalculado." if recalculate(TARGET) else " sem recálculo.")
    )
