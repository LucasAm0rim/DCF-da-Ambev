"""Testes de robustez do DCF: convenções alternativas e confronto com o mercado.

O caso base (dcf.py) não é alterado. Este módulo responde a duas perguntas:

1. Quanto o valor por ação muda se trocarmos uma *convenção* do modelo, e não uma
   premissa operacional? (momento do fluxo, reinvestimento terminal, ponte EV → Equity)
2. As premissas de WACC e g são coerentes com os juros negociados no mercado?

Assim como dcf.py, é puro: só biblioteca padrão, sem rede e sem interface.

Fórmulas
--------
Meio de período       EV_meio = EV × (1 + WACC)^0,5
Valor pelo ROIC       VT = NOPAT_N × (1 + g) × (1 − g / ROIC_novo) / (WACC − g)
Ponte completa        Equity = (EV + caixa líquido − dividendos a pagar
                                − benefícios pós-emprego) × (1 − fração dos minoritários)
Inflação implícita    (1 + juro prefixado) / (1 + juro real) − 1
Custo do capital      Ke = Rf + β × prêmio de risco,  Rf = juro prefixado − spread soberano
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import dcf


@dataclass(frozen=True)
class RobustnessCase:
    name: str
    explanation: str
    fair_value_per_share: float
    difference: float  # R$/ação em relação ao caso base


@dataclass(frozen=True)
class MarketCheck:
    """Premissas de WACC e g confrontadas com juros de mercado (em decimal)."""

    nominal_yield: float
    real_yield: float
    risk_free: float  # juro prefixado menos o spread soberano
    breakeven_inflation: float
    implied_real_growth: float  # g do modelo descontado da inflação implícita
    spread_over_government: float  # WACC − juro prefixado
    implied_beta: float  # β que reproduz o WACC adotado
    sector_beta: float
    sector_cost_of_equity: float
    sector_fair_value: float  # valor por ação com esse custo de capital, g inalterado


def ltm(item: dict[str, float]) -> float:
    """Últimos doze meses = ano fechado + acumulado atual − acumulado do ano anterior."""
    return item["fy2025"] + item["9m26"] - item["9m25"]


def ltm_effective_tax_rate(bridge: dict[str, dict]) -> float:
    """Alíquota efetiva do LTM = imposto de renda / lucro antes dos impostos."""
    return ltm(bridge["income_tax"]) / ltm(bridge["profit_before_tax"])


def minority_share(bridge: dict[str, dict]) -> float:
    """Fração do lucro consolidado do LTM que pertence aos não controladores."""
    profit = ltm(bridge["profit_before_tax"]) - ltm(bridge["income_tax"])
    return ltm(bridge["minority_profit"]) / profit


def mid_year_enterprise_value(enterprise_value: float, wacc: float) -> float:
    """EV com fluxos no meio de cada ano.

    Antecipar todos os fluxos em meio ano multiplica cada fator de desconto por
    (1 + WACC)^0,5. Como o ajuste é igual para todos, basta aplicá-lo ao EV.
    """
    return enterprise_value * (1 + wacc) ** 0.5


def value_driver_terminal_value(
    last_nopat: float, wacc: float, terminal_growth: float, new_roic: float
) -> float:
    """Valor terminal com o reinvestimento necessário para sustentar g.

    Crescer a g exige reinvestir g / ROIC_novo do NOPAT. Se ROIC_novo = WACC, o
    crescimento não cria valor e o resultado se reduz a NOPAT_{N+1} / WACC.
    """
    dcf.validate_wacc_above_growth(wacc, terminal_growth)
    if new_roic <= 0:
        raise dcf.DCFInputError("O ROIC do novo investimento deve ser positivo.")
    return (last_nopat * (1 + terminal_growth) * (1 - terminal_growth / new_roic)) / (
        wacc - terminal_growth
    )


def full_equity_bridge(
    enterprise_value: float, net_cash: float, claims: float, minority: float
) -> float:
    """Equity do acionista controlador após obrigações e participação de minoritários."""
    if not 0 <= minority < 1:
        raise dcf.DCFInputError("A fração dos minoritários deve estar entre 0% e 100%.")
    return (enterprise_value + net_cash - claims) * (1 - minority)


def robustness_cases(inputs: dcf.ModelInputs, result: dcf.ValuationResult) -> list[RobustnessCase]:
    """Troca uma convenção por vez e, por fim, todas juntas."""
    a, last = result.assumptions, result.projections[-1]
    bridge = inputs.raw["ltm_bridge"]["items"]
    claims = sum(item["value"] for item in inputs.raw["equity_bridge"]["claims"].values())
    minority = minority_share(bridge)

    def per_share(equity: float) -> float:
        return equity / result.diluted_shares

    ev = result.enterprise_value
    tv_roic = value_driver_terminal_value(last.nopat, a.wacc, a.terminal_growth, a.wacc)
    ev_roic = result.sum_pv_fcff + tv_roic * last.discount_factor
    values = [
        (
            "Fluxos no meio do ano",
            "O caixa entra ao longo do ano, e não só em 31 de dezembro.",
            per_share(mid_year_enterprise_value(ev, a.wacc) + result.net_cash),
        ),
        (
            "Terminal com ROIC = WACC",
            "Crescer exige reinvestir g / ROIC; o investimento novo rende só o custo de capital.",
            per_share(ev_roic + result.net_cash),
        ),
        (
            "Ponte completa até o acionista",
            "Desconta dividendos a pagar, benefícios pós-emprego e a parte dos minoritários.",
            per_share(full_equity_bridge(ev, result.net_cash, claims, minority)),
        ),
        (
            "Os três ajustes juntos",
            "Meio de ano, reinvestimento pelo ROIC e ponte completa.",
            per_share(
                full_equity_bridge(
                    mid_year_enterprise_value(ev_roic, a.wacc), result.net_cash, claims, minority
                )
            ),
        ),
    ]
    base = result.fair_value_per_share
    return [RobustnessCase(n, e, v, v - base) for n, e, v in values]


def breakeven_inflation(nominal: float, real: float) -> float:
    """Inflação implícita: (1 + juro prefixado) / (1 + juro real) − 1.

    Inclui prêmio de risco de inflação, então não é uma previsão pura.
    """
    return (1 + nominal) / (1 + real) - 1


def cost_of_equity(risk_free: float, beta: float, equity_risk_premium: float) -> float:
    """CAPM: Ke = Rf + β × prêmio de risco."""
    return risk_free + beta * equity_risk_premium


def implied_beta(rate: float, risk_free: float, equity_risk_premium: float) -> float:
    """β que faz o CAPM chegar à taxa informada."""
    if equity_risk_premium <= 0:
        raise dcf.DCFInputError("O prêmio de risco deve ser positivo.")
    return (rate - risk_free) / equity_risk_premium


def market_check(inputs: dcf.ModelInputs, result: dcf.ValuationResult) -> MarketCheck:
    """Compara WACC e g com a curva de juros e com um CAPM de referência.

    A Ambev tem caixa líquido e dívida muito pequena diante do valor de mercado,
    então o WACC é praticamente igual ao custo do capital próprio.
    """
    m = {k: v["value"] for k, v in inputs.raw["market_check"]["items"].items()}
    a = result.assumptions
    risk_free = m["nominal_yield"] - m["sovereign_spread"]
    erp, beta = m["equity_risk_premium"], m["sector_beta"]
    inflation = breakeven_inflation(m["nominal_yield"], m["real_yield"])
    sector_ke = cost_of_equity(risk_free, beta, erp)
    sector_value = dcf.run_dcf(
        inputs.base,
        replace(a, wacc=sector_ke),
        inputs.first_year,
        inputs.years,
        result.normalized_terminal_capex,
    ).fair_value_per_share
    return MarketCheck(
        nominal_yield=m["nominal_yield"],
        real_yield=m["real_yield"],
        risk_free=risk_free,
        breakeven_inflation=inflation,
        implied_real_growth=(1 + a.terminal_growth) / (1 + inflation) - 1,
        spread_over_government=a.wacc - m["nominal_yield"],
        implied_beta=implied_beta(a.wacc, risk_free, erp),
        sector_beta=beta,
        sector_cost_of_equity=sector_ke,
        sector_fair_value=sector_value,
    )
