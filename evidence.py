"""Evidências externas ao caso base: histórico, beta, ROIC, pares e simulação.

O caso base (dcf.py) não é alterado. Este módulo pergunta se cada premissa resiste
aos dados: dez anos de demonstrações, 60 meses de bolsa e múltiplos de cinco pares.

Assim como dcf.py, é puro: só biblioteca padrão, sem rede e sem interface. Os
arquivos lidos ficam em data/ e são gerados por tools/coletar_dados.py.

Fórmulas
--------
Giro operacional     clientes + estoques − fornecedores
Capital investido    giro operacional + imobilizado + intangível + ágio
ROIC                 EBIT × (1 − alíquota do modelo) / capital investido
Beta                 inclinação da regressão r_ABEV3 = α + β · r_Ibovespa (retornos mensais)
Erro padrão de β     √[(1 − R²) / (n − 2)] × σ_ABEV3 / σ_Ibovespa
Múltiplo             (valor de mercado + dívida líquida + minoritários) / EBITDA
"""

from __future__ import annotations

import csv
import json
import math
import random
import statistics
from dataclasses import dataclass, replace
from itertools import pairwise
from pathlib import Path

import dcf
import robustness

DATA = Path(__file__).parent / "data"
SIMULATIONS = 20_000
SEED = 2026


# --------------------------------------------------------------------------- #
# Dez anos de demonstrações
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class HistoryYear:
    """Um exercício da Ambev, em R$ milhões, como publicado no Form 20-F."""

    year: int
    revenue: float
    ebit: float
    d_and_a: float
    capex: float
    leases: float | None  # principal pago; a IFRS 16 só vale a partir de 2019
    receivables: float
    inventories: float
    payables: float
    fixed_assets: float
    intangibles: float
    goodwill: float

    @property
    def ebit_margin(self) -> float:
        return self.ebit / self.revenue

    @property
    def da_to_revenue(self) -> float:
        return self.d_and_a / self.revenue

    @property
    def capex_to_revenue(self) -> float:
        return self.capex / self.revenue

    @property
    def leases_to_revenue(self) -> float | None:
        return None if self.leases is None else self.leases / self.revenue

    @property
    def working_capital(self) -> float:
        return self.receivables + self.inventories - self.payables

    @property
    def invested_capital(self) -> float:
        return self.working_capital + self.fixed_assets + self.intangibles + self.goodwill

    def roic(self, tax_rate: float) -> float:
        """Usa a alíquota do modelo: a efetiva oscila demais (de −5% a 39% no período)."""
        return dcf.nopat(self.ebit, tax_rate) / self.invested_capital


def load_history(path: Path = DATA / "historico_anual.csv") -> tuple[HistoryYear, ...]:
    with path.open(encoding="utf-8") as file:
        return tuple(
            HistoryYear(
                year=int(r["ano"]),
                revenue=float(r["receita"]),
                ebit=float(r["ebit"]),
                d_and_a=float(r["d_e_a"]),
                capex=float(r["capex"]),
                leases=float(r["arrendamentos"]) if r["arrendamentos"] else None,
                receivables=float(r["contas_a_receber"]),
                inventories=float(r["estoques"]),
                payables=float(r["fornecedores"]),
                fixed_assets=float(r["imobilizado"]),
                intangibles=float(r["intangivel"]),
                goodwill=float(r["agio"]),
            )
            for r in csv.DictReader(file)
        )


def annual_growth(history: tuple[HistoryYear, ...]) -> float:
    """Crescimento composto da receita entre o primeiro e o último ano."""
    first, last = history[0], history[-1]
    return (last.revenue / first.revenue) ** (1 / (last.year - first.year)) - 1


def incremental_working_capital(history: tuple[HistoryYear, ...]) -> float:
    """ΔGiro / ΔReceita no período inteiro. Negativo: crescer liberou caixa."""
    first, last = history[0], history[-1]
    return (last.working_capital - first.working_capital) / (last.revenue - first.revenue)


# --------------------------------------------------------------------------- #
# Beta
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class BetaEstimate:
    beta: float
    standard_error: float
    r_squared: float
    observations: int
    first_month: str
    last_month: str
    stock_returns: tuple[float, ...]
    index_returns: tuple[float, ...]

    @property
    def interval(self) -> tuple[float, float]:
        """Intervalo de 95% pela aproximação normal."""
        margin = 1.96 * self.standard_error
        return self.beta - margin, self.beta + margin


def simple_returns(prices: list[float]) -> tuple[float, ...]:
    return tuple(b / a - 1 for a, b in pairwise(prices))


def regress_beta(stock: tuple[float, ...], index: tuple[float, ...]) -> tuple[float, float, float]:
    """(β, erro padrão de β, R²) por mínimos quadrados ordinários."""
    if len(stock) != len(index) or len(stock) < 3:
        raise dcf.DCFInputError("O beta exige duas séries do mesmo tamanho, com 3 ou mais pontos.")
    beta = statistics.linear_regression(index, stock).slope
    # O arredondamento pode levar a correlação de um ajuste perfeito a 1,0000000002.
    r2 = min(statistics.correlation(index, stock) ** 2, 1.0)
    ratio = statistics.stdev(stock) / statistics.stdev(index)
    return beta, math.sqrt((1 - r2) / (len(stock) - 2)) * ratio, r2


def estimate_beta(path: Path = DATA / "cotacoes_mensais.csv") -> BetaEstimate:
    with path.open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    stock = simple_returns([float(r["abev3_ajustado"]) for r in rows])
    index = simple_returns([float(r["ibovespa"]) for r in rows])
    beta, error, r2 = regress_beta(stock, index)
    return BetaEstimate(
        beta, error, r2, len(stock), rows[1]["mes"], rows[-1]["mes"], stock, index
    )  # fmt: skip


# --------------------------------------------------------------------------- #
# Pares
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Peer:
    name: str
    country: str
    enterprise_value: float
    ebitda: float
    source: str
    url: str

    @property
    def multiple(self) -> float:
        return self.enterprise_value / self.ebitda


def load_own_minority(path: Path = DATA / "pares.json") -> float:
    """Participação de não controladores da Ambev, para medir o múltiplo na mesma base."""
    return json.loads(path.read_text(encoding="utf-8"))["ambev_minority"]["value"]


def load_peers(path: Path = DATA / "pares.json") -> tuple[Peer, ...]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return tuple(
        Peer(
            name=p["name"],
            country=p["country"],
            enterprise_value=p["price"] * p["shares"] + p["net_debt"] + p["minority"],
            ebitda=p["ebitda"],
            source=p["source"],
            url=p["url"],
        )
        for p in raw["peers"]
    )


# --------------------------------------------------------------------------- #
# Simulação
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class Simulation:
    ranges: dict[str, tuple[float, float, float]]  # premissa -> (mínimo, moda, máximo)
    values: tuple[float, ...]  # valor por ação, em ordem crescente
    probability_above_price: float

    def percentile(self, p: float) -> float:
        return self.values[min(len(self.values) - 1, int(p * len(self.values)))]


def simulation_ranges(
    inputs: dcf.ModelInputs, a: dcf.Assumptions, history: tuple[HistoryYear, ...]
) -> dict[str, tuple[float, float, float]]:
    """Faixas de cada premissa. A moda é a premissa do modelo; os limites vêm dos dados.

    - crescimento: ± 3 p.p., cobrindo de queda real a algo próximo do histórico;
    - margem EBIT: menor e maior dos últimos sete anos (mesma norma contábil, IFRS 16);
    - CapEx: do nível do modelo até o maior dos últimos sete anos;
    - WACC: do juro prefixado do Tesouro ao custo de capital com o beta setorial;
    - g: de 3,5% até a inflação implícita nos títulos públicos.
    """
    recent = history[-7:]
    market = {k: v["value"] for k, v in inputs.raw["market_check"]["items"].items()}
    risk_free = market["nominal_yield"] - market["sovereign_spread"]
    limits = {
        "revenue_growth": (a.revenue_growth - 0.03, a.revenue_growth + 0.03),
        "ebit_margin": (min(y.ebit_margin for y in recent), max(y.ebit_margin for y in recent)),
        "capex_to_revenue": (a.capex_to_revenue, max(y.capex_to_revenue for y in recent)),
        "wacc": (
            market["nominal_yield"],
            robustness.cost_of_equity(
                risk_free, market["sector_beta"], market["equity_risk_premium"]
            ),
        ),
        "terminal_growth": (
            0.035,
            robustness.breakeven_inflation(market["nominal_yield"], market["real_yield"]),
        ),
    }
    # Se o usuário levar a premissa para fora da faixa, a faixa a acompanha.
    return {
        k: (min(lo, getattr(a, k)), getattr(a, k), max(hi, getattr(a, k)))
        for k, (lo, hi) in limits.items()
    }


def simulate(
    inputs: dcf.ModelInputs,
    a: dcf.Assumptions,
    history: tuple[HistoryYear, ...],
    draws: int = SIMULATIONS,
    seed: int = SEED,
) -> Simulation:
    """Sorteia as cinco premissas, de forma independente, em distribuições triangulares."""
    ranges = simulation_ranges(inputs, a, history)
    generator = random.Random(seed)
    values = []
    for _ in range(draws):
        sample = {k: generator.triangular(lo, hi, mode) for k, (lo, mode, hi) in ranges.items()}
        if sample["wacc"] <= sample["terminal_growth"]:
            continue  # combinação sem valor finito: só ocorre com premissas extremas na interface
        result = dcf.run_dcf(inputs.base, replace(a, **sample), inputs.first_year, inputs.years)
        values.append(result.fair_value_per_share)
    values.sort()
    above = sum(v > inputs.base.share_price for v in values) / len(values)
    return Simulation(ranges, tuple(values), above)


# --------------------------------------------------------------------------- #
# O preço lido ao contrário
# --------------------------------------------------------------------------- #


def implied_assumption(
    inputs: dcf.ModelInputs, a: dcf.Assumptions, name: str, low: float, high: float
) -> float | None:
    """Valor da premissa que iguala o valor justo à cotação (bisseção), ou None."""

    def gap(value: float) -> float:
        changed = replace(a, **{name: value})
        result = dcf.run_dcf(inputs.base, changed, inputs.first_year, inputs.years)
        return result.fair_value_per_share - inputs.base.share_price

    if gap(low) * gap(high) > 0:
        return None
    while high - low > 1e-7:
        middle = (low + high) / 2
        if gap(low) * gap(middle) <= 0:
            high = middle
        else:
            low = middle
    return (low + high) / 2


# --------------------------------------------------------------------------- #
# Quanto cada evidência move o valor
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class EvidenceCase:
    name: str
    explanation: str
    fair_value_per_share: float
    difference: float


@dataclass(frozen=True)
class Evidence:
    history: tuple[HistoryYear, ...]
    beta: BetaEstimate
    cost_of_equity: float  # CAPM com o beta estimado
    cost_of_equity_interval: tuple[float, float]
    peers: tuple[Peer, ...]
    peer_median: float
    own_multiple: float  # EV de mercado da Ambev / EBITDA LTM
    average_growth: float  # crescimento composto da receita no histórico
    average_roic: float
    average_capex: float
    capex_to_da: float  # CapEx somado / D&A somada no período
    working_capital_ratio: float
    implied_growth: float | None  # crescimento embutido no preço
    implied_margin: float | None  # margem EBIT embutida no preço
    simulation: Simulation
    cases: tuple[EvidenceCase, ...]
    lease_ratio: float  # arrendamentos pagos / receita, no LTM
    combined: dcf.ValuationResult  # todas as evidências de fluxo de caixa juntas
    combined_steps: tuple[tuple[str, float], ...]  # efeito em R$ de cada troca, em sequência
    combined_wacc: float | None  # WACC que leva o caso reunido até a cotação


def collect(inputs: dcf.ModelInputs, result: dcf.ValuationResult) -> Evidence:
    """Reúne as evidências e recalcula o valor com cada uma, mantendo o resto do modelo."""
    a, base = result.assumptions, inputs.base
    history, beta, peers = load_history(), estimate_beta(), load_peers()
    market = {k: v["value"] for k, v in inputs.raw["market_check"]["items"].items()}
    risk_free = market["nominal_yield"] - market["sovereign_spread"]
    premium = market["equity_risk_premium"]
    ke = robustness.cost_of_equity(risk_free, beta.beta, premium)
    low, high = (robustness.cost_of_equity(risk_free, b, premium) for b in beta.interval)
    roic = statistics.fmean(y.roic(a.tax_rate) for y in history)
    capex = statistics.fmean(y.capex_to_revenue for y in history)
    giro = incremental_working_capital(history)
    growth = annual_growth(history)
    median = statistics.median(p.multiple for p in peers)
    ebitda = base.ebit + base.d_and_a

    def revalue(**changes: float) -> float:
        return dcf.run_dcf(
            base,
            replace(a, **changes),
            inputs.first_year,
            inputs.years,
            result.normalized_terminal_capex,
        ).fair_value_per_share

    # A depreciação do direito de uso volta ao fluxo na D&A, mas o pagamento do
    # arrendamento não está no CapEx. Somá-lo ao investimento fecha a conta.
    items = inputs.raw["ltm_bridge"]["items"]
    leases = robustness.ltm(items["lease_payments"]) / base.revenue

    # O caso reunido aplica as trocas uma após a outra. Não usa a normalização do CapEx
    # nem o ROIC: o reinvestimento observado já supera a depreciação.
    changes = [
        # O investimento de dez anos sustentou o crescimento de dez anos: um não entra sem o outro.
        ("Crescimento de dez anos", {"revenue_growth": growth}),
        ("WACC pelo beta", {"wacc": ke}),
        ("CapEx de dez anos", {"capex_to_revenue": capex}),
        ("Arrendamentos", {"capex_to_revenue": capex + leases}),
        ("Capital de giro", {"nwc_to_incremental_revenue": giro}),
    ]
    current, combined, steps = a, result, []
    for name, change in changes:
        current = replace(current, **change)
        before = combined.fair_value_per_share
        combined = dcf.run_dcf(base, current, inputs.first_year, inputs.years)
        steps.append((name, combined.fair_value_per_share - before))

    last = result.projections[-1]
    terminal = robustness.value_driver_terminal_value(last.nopat, a.wacc, a.terminal_growth, roic)
    ev_roic = result.sum_pv_fcff + terminal * last.discount_factor
    minority = robustness.minority_share(items)
    multiples_equity = (median * ebitda + base.net_cash) * (1 - minority)
    values = [
        (
            "WACC pelo beta da ABEV3",
            f"CAPM com beta de {beta.beta:.2f}".replace(".", ",") + ", medido em 60 meses.",
            revalue(wacc=ke),
        ),
        (
            "Crescimento como no histórico",
            "Receita cresce até 2031 no ritmo composto de 2016 a 2025.",
            revalue(revenue_growth=growth),
        ),
        (
            "Terminal com o ROIC histórico",
            "Reinveste g / ROIC, com o ROIC médio de 2016 a 2025.",
            (ev_roic + result.net_cash) / result.diluted_shares,
        ),
        (
            "CapEx na média de dez anos",
            "Troca o CapEx do LTM, menor que o de todos esses anos, pela média.",
            revalue(capex_to_revenue=capex),
        ),
        (
            "Arrendamentos como investimento",
            "Soma ao CapEx o principal pago em arrendamentos, que a D&A já devolve ao fluxo.",
            revalue(capex_to_revenue=a.capex_to_revenue + leases),
        ),
        (
            "Giro como no histórico",
            "Crescer liberou caixa, porque fornecedores financiam a operação.",
            revalue(nwc_to_incremental_revenue=giro),
        ),
        (
            "Múltiplo mediano dos pares",
            "EV/EBITDA mediano de cinco fabricantes de bebidas, descontados os minoritários.",
            multiples_equity / base.diluted_shares,
        ),
    ]
    reference = result.fair_value_per_share
    return Evidence(
        history=history,
        beta=beta,
        cost_of_equity=ke,
        cost_of_equity_interval=(low, high),
        peers=peers,
        peer_median=median,
        own_multiple=(base.share_price * base.diluted_shares - base.net_cash + load_own_minority())
        / ebitda,
        average_growth=growth,
        average_roic=roic,
        average_capex=capex,
        capex_to_da=sum(y.capex for y in history) / sum(y.d_and_a for y in history),
        working_capital_ratio=giro,
        implied_growth=implied_assumption(inputs, a, "revenue_growth", -0.10, 0.30),
        implied_margin=implied_assumption(inputs, a, "ebit_margin", 0.05, 0.60),
        simulation=simulate(inputs, a, history),
        cases=tuple(EvidenceCase(n, e, v, v - reference) for n, e, v in values),
        lease_ratio=leases,
        combined=combined,
        combined_steps=tuple(steps),
        combined_wacc=dcf.breakeven_wacc(base, current, inputs.first_year, inputs.years),
    )
