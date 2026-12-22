"""Baixa os dados públicos que sustentam as premissas e grava em data/.

Uso (precisa de internet; o modelo em si roda sem conexão):

    uv run python tools/coletar_dados.py

Fontes
------
- SEC, API XBRL (companyfacts): demonstrações anuais da Ambev (Form 20-F).
- Yahoo Finance: fechamentos mensais ajustados por proventos da ABEV3 e do Ibovespa.

Os arquivos gerados ficam versionados, para que os resultados não mudem quando uma
fonte externa mudar. Os múltiplos dos pares (data/pares.json) são transcritos dos
releases, com link para cada um.
"""

from __future__ import annotations

import csv
import json
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

DATA = Path(__file__).parents[1] / "data"
AGENT = {"User-Agent": "Lucas Amorim portfolio"}  # a SEC pede que o robô se identifique
SEC_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK0001565025.json"
YAHOO_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{}?range=10y&interval=1mo"

# coluna do CSV -> conceito IFRS na taxonomia da SEC
CONCEPTS = {
    "receita": "Revenue",
    "ebit": "ProfitLossFromOperatingActivities",
    "d_e_a": (
        "AdjustmentsForDepreciationAndAmortisationExpenseAndImpairmentLoss"
        "ReversalOfImpairmentLossRecognisedInProfitOrLoss"
    ),
    "capex": (
        "PurchaseOfPropertyPlantAndEquipmentIntangibleAssetsOtherThanGoodwill"
        "InvestmentPropertyAndOtherNoncurrentAssets"
    ),
    "arrendamentos": "PaymentsOfLeaseLiabilitiesClassifiedAsFinancingActivities",
    "lucro_antes_ir": "ProfitLossBeforeTax",
    "lucro_liquido": "ProfitLoss",
    "contas_a_receber": "TradeAndOtherCurrentReceivables",
    "estoques": "Inventories",
    "fornecedores": "TradeAndOtherCurrentPayables",
    "imobilizado": "PropertyPlantAndEquipment",
    "intangivel": "IntangibleAssetsOtherThanGoodwill",
    "agio": "Goodwill",
}
# A Ambev deixou de usar esse conceito no XBRL em 2024. Os dois valores vêm da
# demonstração do fluxo de caixa no release do 4T25 (Form 6-K). Antes de 2019 não há
# valor: a IFRS 16 ainda não valia.
FROM_RELEASE = {"arrendamentos": {2024: 1330.7, 2025: 1152.3}}
FIRST_YEAR, LAST_YEAR = 2016, 2025
FIRST_MONTH, LAST_MONTH = "2021-11", "2026-11"  # 60 retornos mensais


def fetch(url: str) -> dict:
    request = urllib.request.Request(url, headers=AGENT)
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def annual_values(facts: dict, concept: str) -> dict[int, float]:
    """Valor de cada ano na versão mais recente publicada (inclui reapresentações)."""
    entries = facts[concept]["units"]["BRL"]
    found: dict[int, tuple[str, float]] = {}
    for item in entries:
        end = item["end"]
        full_year = "start" not in item or item["start"] == f"{end[:4]}-01-01"
        if item["form"] != "20-F" or not end.endswith("12-31") or not full_year:
            continue
        year = int(end[:4])
        if year not in found or item["filed"] > found[year][0]:
            found[year] = (item["filed"], item["val"] / 1e6)
    return {year: value for year, (_, value) in found.items()}


def save_history() -> None:
    facts = fetch(SEC_URL)["facts"]["ifrs-full"]
    columns = {name: annual_values(facts, concept) for name, concept in CONCEPTS.items()}
    for name, values in FROM_RELEASE.items():
        columns[name] |= values
    with (DATA / "historico_anual.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["ano", *CONCEPTS])
        for year in range(FIRST_YEAR, LAST_YEAR + 1):
            cells = [columns[name].get(year) for name in CONCEPTS]
            writer.writerow([year, *("" if v is None else round(v, 1) for v in cells)])


def monthly_closes(symbol: str) -> dict[str, float]:
    chart = fetch(YAHOO_URL.format(symbol))["chart"]["result"][0]
    closes = chart["indicators"]["adjclose"][0]["adjclose"]
    shift = timedelta(seconds=chart["meta"]["gmtoffset"])
    return {
        (datetime.fromtimestamp(ts, UTC) + shift).strftime("%Y-%m"): close
        for ts, close in zip(chart["timestamp"], closes, strict=True)
        if close is not None
    }


def save_prices() -> None:
    stock, index = monthly_closes("ABEV3.SA"), monthly_closes("%5EBVSP")
    with (DATA / "cotacoes_mensais.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["mes", "abev3_ajustado", "ibovespa"])
        for month in sorted(stock.keys() & index.keys()):
            if FIRST_MONTH <= month <= LAST_MONTH:
                writer.writerow([month, round(stock[month], 4), round(index[month], 2)])


if __name__ == "__main__":
    save_history()
    save_prices()
    print("data/historico_anual.csv e data/cotacoes_mensais.csv atualizados.")
