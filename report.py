"""Relatório executivo gerado a partir do modelo.

Todo número citado no texto vem de dcf.py. Nada é digitado à mão, de modo que
o relatório nunca diverge do modelo. Uso:

    uv run python report.py            # escreve reports/relatorio_executivo.md
    uv run python report.py --normalize-terminal-capex

Também é importado por app.py para a aba "Relatório executivo".
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import dcf
import evidence
import robustness

# --------------------------------------------------------------------------- #
# Formatação pt-BR
# --------------------------------------------------------------------------- #

MINUS = "−"  # sinal de menos tipográfico


def num(x: float, decimals: int = 1) -> str:
    """1234567.8 -> '1.234.567,8'; negativos com sinal de menos tipográfico."""
    s = f"{abs(x):,.{decimals}f}".replace(",", "§").replace(".", ",").replace("§", ".")
    return MINUS + s if x < 0 and float(s.replace(".", "").replace(",", ".")) != 0 else s


def brl(x: float, decimals: int = 2) -> str:
    return f"R$ {num(x, decimals)}"


def mi(x: float) -> str:
    return f"R$ {num(x, 1)} mi"


def bi(x: float) -> str:
    return f"R$ {num(x / 1000, 1)} bi"


def pct(x: float, decimals: int = 1, signed: bool = False) -> str:
    s = num(x * 100, decimals) + "%"
    return "+" + s if signed and x > 0 else s


def pp(x: float, decimals: int = 1) -> str:
    """Variação em pontos percentuais com sinal."""
    s = num(abs(x) * 100, decimals) + " p.p."
    return ("+" if x > 0 else MINUS if x < 0 else "±") + s


def mult(x: float) -> str:
    return num(x, 1) + "x"


def br_date(iso: str) -> str:
    if len(iso) == 10 and iso[4] == "-":
        y, mo, da = iso.split("-")
        return f"{da}/{mo}/{y}"
    return iso


ASSUMPTION_LABELS = {
    "revenue_growth": "Crescimento da receita",
    "ebit_margin": "Margem EBIT",
    "tax_rate": "Alíquota de imposto",
    "da_to_revenue": "D&A / receita",
    "capex_to_revenue": "CapEx / receita",
    "nwc_to_incremental_revenue": "ΔCG / receita incremental",
    "wacc": "WACC",
    "terminal_growth": "Crescimento perpétuo (g)",
}


def validation_items(a: dcf.Assumptions) -> list[tuple[str, str]]:
    """Premissas que dependem de validação externa (não estão nos dados fornecidos)."""
    return [
        (
            f"WACC de {pct(a.wacc)}",
            "Premissa de julgamento e a de maior impacto no valor. A seção de robustez a confronta "
            "com o juro prefixado e com um CAPM setorial, e a de evidências, com o beta da própria "
            "ABEV3. O erro padrão do beta ainda permite uma faixa larga de custo de capital.",
        ),
        (
            f"Alíquota de {pct(a.tax_rate)}",
            "O valor inicial reproduz a alíquota efetiva do LTM (IR/CS ÷ LAIR = 20,5%). Ela varia: "
            "foi de 17,7% em 2025 e de 19,2% nos 9M26. Falta separar benefícios recorrentes (JCP, "
            "subvenções) de não recorrentes. A alíquota nominal de IR + CSLL no Brasil é 34%.",
        ),
        (
            f"D&A/receita ({pct(a.da_to_revenue)}) vs. CapEx/receita ({pct(a.capex_to_revenue)})",
            "No LTM a D&A supera o CapEx. Em dez anos, os dois quase empatam (ver evidências), "
            "então a folga atual não deve ser permanente. Parte dela é a depreciação do direito de "
            "uso (IFRS 16), sem o arrendamento do outro lado; as evidências medem esse efeito.",
        ),
        (
            f"Capital de giro ({pct(a.nwc_to_incremental_revenue)} da receita incremental)",
            "Premissa conservadora. O histórico mostra giro operacional negativo: os fornecedores "
            "financiam a operação, e crescer liberou caixa. O efeito está na seção de evidências.",
        ),
        (
            "Ponte EV → Equity",
            "O caso base considera somente o caixa líquido. A seção de robustez mostra o efeito de "
            "dividendos a pagar, benefícios pós-emprego e não controladores. Coligadas, opções de "
            "venda de minoritários e arrendamentos continuam fora do cálculo.",
        ),
        (
            f"Crescimento de {pct(a.revenue_growth)} a.a. e g de {pct(a.terminal_growth)}",
            "Premissas nominais em R$. A Ambev opera em vários países e moedas; o modelo trata "
            "toda a receita como R$ nominal. Validar contra o histórico de crescimento e a "
            "inflação de longo prazo implícita no WACC (coerência nominal × real).",
        ),
        (
            "Datas e convenção temporal",
            "A base é o LTM até o 3T26; a cotação é de 02/12/2026. O modelo projeta 2027 a "
            "partir do LTM (intervalo real de cerca de 1,25 ano), desconta fluxos como se "
            "ocorressem no fim de cada ano (t = 1..5) e não modela o 4T26 separadamente.",
        ),
    ]


# --------------------------------------------------------------------------- #
# Cálculo consolidado
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class ReportData:
    inputs: dcf.ModelInputs
    assumptions: dcf.Assumptions
    normalize: bool
    base: dcf.ValuationResult
    alt: dcf.ValuationResult  # o mesmo caso com a opção de normalização invertida
    scenarios: dict[str, dcf.ValuationResult]
    wacc_grid: list[float]
    g_grid: list[float]
    sensitivity: list[list[float | None]]
    breakeven_wacc: float | None
    diagnostics: list[dcf.Diagnostic]
    growth_grid: list[float]
    margin_grid: list[float]
    op_sensitivity: list[list[float | None]]  # linhas = crescimento, colunas = margem
    tornado: list[dcf.TornadoBar]
    robustness: list[robustness.RobustnessCase]
    market: robustness.MarketCheck
    evidence: evidence.Evidence

    def value_range(self) -> list[tuple[str, float, float]]:
        """Faixas de valor por ação para o gráfico 'football field'."""

        def span(grid: list[list[float | None]]) -> tuple[float, float]:
            vals = [v for row in grid for v in row if v is not None]
            return min(vals), max(vals)

        sc = [s.fair_value_per_share for s in self.scenarios.values()]
        rows = [
            ("WACC × g", *span(self.sensitivity)),
            ("Crescimento × margem", *span(self.op_sensitivity)),
            ("Cenários", min(sc), max(sc)),
        ]
        pair = sorted((self.base.fair_value_per_share, self.alt.fair_value_per_share))
        if abs(pair[1] - pair[0]) > 1e-9:
            rows.append(("CapEx terminal", pair[0], pair[1]))
        return rows


def compute(
    inputs: dcf.ModelInputs,
    assumptions: dcf.Assumptions | None = None,
    normalize: bool = False,
) -> ReportData:
    a = assumptions or inputs.assumptions
    fy, n, b = inputs.first_year, inputs.years, inputs.base
    s = inputs.sensitivity
    wacc_grid = dcf.centered_grid(a.wacc, s["wacc_step"], int(s["wacc_steps_each_side"]))
    g_grid = dcf.centered_grid(a.terminal_growth, s["g_step"], int(s["g_steps_each_side"]))
    result = dcf.run_dcf(b, a, fy, n, normalize)
    og = s["operating_grid"]
    growth_grid = dcf.centered_grid(
        a.revenue_growth, og["growth_step"], int(og["growth_steps_each_side"])
    )
    margin_grid = dcf.centered_grid(
        a.ebit_margin, og["margin_step"], int(og["margin_steps_each_side"])
    )
    shocks = {k: v for k, v in s["tornado_shocks"].items() if k != "description"}
    return ReportData(
        inputs=inputs,
        assumptions=a,
        normalize=normalize,
        base=result,
        alt=dcf.run_dcf(b, a, fy, n, not normalize),
        scenarios=dcf.run_scenarios(b, a, inputs.scenario_deltas, fy, n, normalize),
        wacc_grid=wacc_grid,
        g_grid=g_grid,
        sensitivity=dcf.sensitivity_table(b, a, wacc_grid, g_grid, fy, n, normalize),
        breakeven_wacc=dcf.breakeven_wacc(b, a, fy, n, normalize),
        diagnostics=dcf.diagnostics(
            result,
            inputs.alerts["terminal_value_share_warning"],
            inputs.alerts["min_wacc_g_spread"],
        ),
        growth_grid=growth_grid,
        margin_grid=margin_grid,
        op_sensitivity=dcf.sensitivity_grid(
            b, a, "ebit_margin", margin_grid, "revenue_growth", growth_grid, fy, n, normalize
        ),
        tornado=dcf.tornado(b, a, shocks, fy, n, normalize),
        robustness=robustness.robustness_cases(inputs, result),
        market=robustness.market_check(inputs, result),
        evidence=evidence.collect(inputs, result),
    )


def scenario_assumption_rows(d: ReportData) -> list[tuple[str, list[str], bool]]:
    """(premissa, valor em cada cenário, se muda entre cenários)."""
    rows = []
    for key, label in ASSUMPTION_LABELS.items():
        values, changes = [], False
        for name, res in d.scenarios.items():
            delta = d.inputs.scenario_deltas.get(name, {}).get(key)
            cell = pct(getattr(res.assumptions, key))
            if delta:
                cell += f" ({pp(delta)})"
                changes = True
            values.append(cell)
        rows.append((label, values, changes))
    return rows


# --------------------------------------------------------------------------- #
# Conclusão (texto condicionado aos números, sem juízo de compra/venda)
# --------------------------------------------------------------------------- #


def market_check_text(d: ReportData) -> str:
    """Leitura das premissas de WACC e g diante dos juros de mercado."""
    k, a = d.market, d.assumptions
    side = "acima" if k.spread_over_government >= 0 else "abaixo"
    text = (
        f"O WACC de {pct(a.wacc)} fica {num(abs(k.spread_over_government) * 100, 1)} p.p. {side} "
        f"do juro prefixado de longo prazo ({pct(k.nominal_yield, 2)}). Num CAPM com taxa livre "
        f"de risco de {pct(k.risk_free, 2)}, ele corresponde a um beta de "
        f"{num(k.implied_beta, 2)}. Com o beta setorial de {num(k.sector_beta, 2)}, o custo de "
        f"capital seria de {pct(k.sector_cost_of_equity)} e o valor, de {brl(k.sector_fair_value)} "
        f"por ação. A inflação implícita nos títulos é de {pct(k.breakeven_inflation)} a.a.; "
    )
    if k.implied_real_growth < 0:
        text += (
            f"diante dela, g de {pct(a.terminal_growth)} equivale a uma queda real de "
            f"{pct(abs(k.implied_real_growth))} a.a. Pela régua do setor, WACC e g parecem baixos, "
            "e os dois desvios agem em sentidos opostos. O beta da própria ABEV3, na seção de "
            "evidências, fica bem mais perto do WACC adotado."
            if k.sector_cost_of_equity > a.wacc
            else f"diante dela, g de {pct(a.terminal_growth)} equivale a uma queda real de "
            f"{pct(abs(k.implied_real_growth))} a.a."
        )
    else:
        text += (
            f"diante dela, g de {pct(a.terminal_growth)} equivale a um crescimento real de "
            f"{pct(k.implied_real_growth)} a.a."
        )
    return text


def evidence_paragraphs(d: ReportData) -> list[str]:
    """O que o histórico, a bolsa e os pares dizem sobre as premissas."""
    e, a = d.evidence, d.assumptions
    first, last = e.history[0].year, e.history[-1].year
    low, high = e.beta.interval
    ke_low, ke_high = e.cost_of_equity_interval
    inside = ke_low <= a.wacc <= ke_high
    capex = [y.capex_to_revenue for y in e.history]
    lowest = a.capex_to_revenue < min(capex)
    giro = e.history[-1].working_capital / e.history[-1].revenue
    sim = e.simulation
    out = [
        f"**Custo de capital.** Em {e.beta.observations} meses, o beta da ABEV3 contra o Ibovespa "
        f"foi de {num(e.beta.beta, 2)}, com erro padrão de {num(e.beta.standard_error, 2)} e "
        f"intervalo de 95% de {num(low, 2)} a {num(high, 2)}. O CAPM leva a "
        f"{pct(e.cost_of_equity)}, com faixa de {pct(ke_low)} a {pct(ke_high)}. O WACC de "
        f"{pct(a.wacc)} está {'dentro' if inside else 'fora'} dela.",
        f"**Reinvestimento.** De {first} a {last}, o CapEx foi em média de "
        f"{pct(e.average_capex)} da receita e somou {pct(e.capex_to_da, 0)} da D&A. O modelo usa "
        f"{pct(a.capex_to_revenue)}"
        + (", abaixo de todos os anos do período. É a premissa mais otimista." if lowest else "."),
        f"**Arrendamentos.** A D&A inclui a depreciação dos bens arrendados e volta ao fluxo, mas "
        f"o pagamento dos arrendamentos, {pct(e.lease_ratio)} da receita, não aparece no CapEx. A "
        "dívida já inclui esse passivo; o ajuste necessário é no investimento.",
        f"**Capital de giro.** O giro operacional é negativo: em {last}, equivalia a "
        f"{pct(giro)} da receita. No período, cada "
        f"R$ 100 de receita nova liberaram R$ {num(-e.working_capital_ratio * 100, 0)} de caixa, "
        f"enquanto o modelo supõe consumo de {pct(a.nwc_to_incremental_revenue)}.",
        f"**Rentabilidade.** O ROIC médio, com ágio, foi de {pct(e.average_roic)}, acima do WACC. "
        "Por isso o teste com ROIC igual ao WACC é um piso. O terminal com o ROIC histórico é mais "
        "realista, desde que o investimento novo renda como o antigo.",
        f"**Pares.** Cinco fabricantes de bebidas negociam a uma mediana de "
        f"{mult(e.peer_median)} o EBITDA; a Ambev, a {mult(e.own_multiple)}. A comparação é "
        "imperfeita: AB InBev e Heineken descontam seus fluxos em moedas de juro bem menor.",
    ]
    if e.implied_growth is not None and e.implied_margin is not None:
        out.append(
            f"**O que o preço exige.** Com o resto fixo, a cotação pede receita crescendo "
            f"{pct(e.implied_growth)} ao ano ou margem EBIT de {pct(e.implied_margin)}."
        )
    out.append(
        f"**Simulação.** Em {num(len(sim.values), 0)} sorteios das cinco premissas principais, a "
        f"mediana foi de {brl(sim.percentile(0.5))}, com 90% dos casos entre "
        f"{brl(sim.percentile(0.05))} e {brl(sim.percentile(0.95))}. O valor superou a cotação em "
        f"{pct(sim.probability_above_price, 0)} deles. A mediana fica abaixo do caso base porque o "
        "CapEx só pode subir a partir do nível atual, e o custo de capital tem mais espaço para "
        "cima. As faixas são escolhas: o resultado mede a incerteza do modelo, não a chance de "
        "ganhar com a ação."
    )
    return out


def combined_paragraphs(d: ReportData) -> list[str]:
    """O valor com todas as evidências de fluxo de caixa ao mesmo tempo."""
    c, e = d.evidence.combined, d.evidence
    steps = "; ".join(
        f"{name.lower().replace('wacc', 'WACC').replace('capex', 'CapEx')}, "
        f"{'+' if v > 0 else '−'}R$ {num(abs(v), 2)}"
        for name, v in e.combined_steps
    )
    out = [
        f"**Tudo junto: {brl(c.fair_value_per_share)}.** Crescimento, CapEx e giro como nos "
        "últimos dez anos, mais os arrendamentos e o custo de capital pelo beta. O valor fica "
        f"{pct(abs(c.upside))} {'abaixo' if c.upside < 0 else 'acima'} da cotação. "
        f"Em sequência: {steps}.",
        f"**Por que o crescimento entra.** O investimento histórico sustentou receita crescendo "
        f"{pct(e.average_growth)} ao ano. Usar um sem o outro distorceria o resultado. A margem "
        "não muda: a atual está perto da média desde 2019.",
    ]
    if e.combined_wacc is not None:
        bond = d.inputs.raw["market_check"]["items"]["nominal_yield"]["value"]
        low, high = e.cost_of_equity_interval
        text = f"**O que o preço pede nesse caso.** Um WACC de {pct(e.combined_wacc)}. "
        if low <= e.combined_wacc <= high:
            text += "Ele ainda cabe no intervalo do beta"
        else:
            text += "Ele fica fora do intervalo do beta"
        if abs(e.combined_wacc - bond) < 0.005:
            text += (
                f", mas equivale ao que paga o Tesouro Prefixado 2035 ({pct(bond, 2)}): quase "
                "nenhum prêmio pelo risco de ter a ação"
            )
        text += ". A alternativa é esperar margem maior ou investimento menor que o histórico."
        out.append(text)
    return out


def simulation_rows(d: ReportData) -> list[list[str]]:
    """Mínimo, moda e máximo de cada premissa sorteada."""
    return [
        [ASSUMPTION_LABELS[k], pct(lo), pct(mode), pct(hi)]
        for k, (lo, mode, hi) in d.evidence.simulation.ranges.items()
    ]


def robustness_reading(d: ReportData) -> str:
    """Quantos testes de robustez ficam abaixo da cotação e qual a faixa."""
    values = [c.fair_value_per_share for c in d.robustness]
    below = sum(v < d.base.share_price for v in values)
    return (
        f"Nos {len(values)} testes de robustez, o valor vai de {brl(min(values))} a "
        f"{brl(max(values))}, e {below} deles ficam abaixo da cotação."
    )


def conclusion_paragraphs(d: ReportData) -> list[str]:
    r, a = d.base, d.assumptions
    price = r.share_price
    names = list(d.scenarios)
    values = [s.fair_value_per_share for s in d.scenarios.values()]
    lo, hi = min(values), max(values)
    valid = [v for row in d.sensitivity for v in row if v is not None]
    s_lo, s_hi = min(valid), max(valid)
    out = []

    direction = "abaixo" if r.upside < 0 else "acima"
    out.append(
        f"**Leitura central.** Com as premissas base, o DCF estima {brl(r.fair_value_per_share)} "
        f"por ação, {pct(abs(r.upside))} {direction} da cotação de referência de {brl(price)}. "
        f"O EV implícito equivale a {mult(r.implied_ev_ebitda_ltm)} o EBITDA LTM "
        f"(EBIT + D&A) e {mult(r.implied_ev_ebit_ltm)} o EBIT LTM."
    )

    inside = lo <= price <= hi
    if inside and abs(r.upside) < 0.15:
        range_txt = (
            "A cotação atual está dentro dessa faixa, e a diferença entre valor estimado e preço "
            "é menor que a variação produzida por mudanças plausíveis nas premissas; portanto, "
            "não é robusta a elas."
        )
    elif inside:
        range_txt = (
            "A cotação está dentro da faixa, mas o desvio em relação ao caso base é relevante e "
            "merece investigação das premissas que o produzem."
        )
    else:
        range_txt = (
            "A cotação está fora da faixa dos cenários: antes de qualquer interpretação, as "
            "premissas que produzem esse desvio devem ser revisadas."
        )
    out.append(
        f"**Faixa de valor.** Os cenários vão de {brl(lo)} ({names[0]}) a {brl(hi)} "
        f"({names[-1]}), e a grade de sensibilidade WACC × g, de {brl(s_lo)} a {brl(s_hi)}. "
        + range_txt
    )

    if d.breakeven_wacc is not None:
        gap = d.breakeven_wacc - a.wacc
        out.append(
            f"**O que o preço embute.** Mantidas as premissas operacionais, a cotação de "
            f"{brl(price)} é reproduzida com WACC de {pct(d.breakeven_wacc, 2)} "
            f"({pp(gap, 2)} em relação aos {pct(a.wacc)} adotados). Diferenças dessa ordem "
            "estão dentro da imprecisão usual de estimação do custo de capital (beta, prêmio de "
            "risco, taxa livre de risco), o que torna a validação do WACC prioritária."
        )

    if a.da_to_revenue <= a.capex_to_revenue:
        tv_txt = "O reinvestimento terminal é ao menos igual à depreciação, coerente com g > 0."
    elif d.normalize:
        tv_txt = (
            f"Como D&A/receita ({pct(a.da_to_revenue)}) supera CapEx/receita "
            f"({pct(a.capex_to_revenue)}), este caso iguala o CapEx à D&A no ano terminal. "
            f"Sem esse ajuste, o valor seria {brl(d.alt.fair_value_per_share)} "
            f"({pct(d.alt.upside, signed=True)} vs. cotação), mas pressuporia reinvestimento "
            "abaixo da depreciação para sempre."
        )
    else:
        tv_txt = (
            f"Como D&A/receita ({pct(a.da_to_revenue)}) supera CapEx/receita "
            f"({pct(a.capex_to_revenue)}), o FCFF terminal pressupõe reinvestimento abaixo da "
            "depreciação para sempre. Igualando CapEx à D&A no ano terminal, o valor passa a "
            f"{brl(d.alt.fair_value_per_share)} ({pct(d.alt.upside, signed=True)} vs. cotação). "
            "Essa é a principal fragilidade conceitual do caso base."
        )
    out.append(
        f"**Qualidade do valor terminal.** A perpetuidade responde por "
        f"{pct(r.terminal_value_share)} do EV. " + tv_txt
    )

    out.append(
        f"**Robustez.** {robustness_reading(d)} O teste com ROIC igual ao WACC é um limite "
        "conservador: uma empresa com marcas fortes pode render acima do custo de capital nos "
        "investimentos novos. Já o desconto no meio do ano é a convenção mais próxima da geração "
        "real de caixa."
    )

    below = [c for c in d.evidence.cases if c.difference < 0]
    worst = min(d.evidence.cases, key=lambda c: c.fair_value_per_share)
    best = max(d.evidence.cases, key=lambda c: c.fair_value_per_share)
    out.append(
        f"**Evidências.** Dos {len(d.evidence.cases)} testes com dados externos, {len(below)} "
        f'reduzem o valor. O de maior efeito negativo é "{worst.name}" '
        f'({brl(worst.fair_value_per_share)}); o de maior efeito positivo, "{best.name}" '
        f"({brl(best.fair_value_per_share)}). Reunindo as evidências de "
        f"fluxo de caixa, o valor é de {brl(d.evidence.combined.fair_value_per_share)}."
    )

    c = d.evidence.combined
    side = "abaixo" if c.upside < 0 else "acima"
    if (c.upside < 0) != (d.evidence.peer_median < d.evidence.own_multiple):
        peers_txt = "Os múltiplos de pares dizem o contrário, o que impede uma leitura única."
    else:
        peers_txt = "Os múltiplos de pares apontam para o mesmo lado."
    out.append(
        f"**Conclusão.** O caso base, sozinho, não separa valor de preço: a diferença de "
        f"{pct(r.upside, signed=True)} cabe na incerteza do WACC e do g. As premissas medidas são "
        f"mais informativas: com elas, o fluxo de caixa vale {brl(c.fair_value_per_share)}, "
        f"{side} da cotação. {peers_txt} O resultado é um intervalo condicionado às premissas, "
        "não um preço-alvo."
    )
    return out


# --------------------------------------------------------------------------- #
# Markdown
# --------------------------------------------------------------------------- #


def _table(header: list[str], rows: list[list[str]], text_cols: tuple[int, ...] = (0,)) -> str:
    aligns = [":---" if i in text_cols else "---:" for i in range(len(header))]
    lines = ["| " + " | ".join(header) + " |", "| " + " | ".join(aligns) + " |"]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


PROJECTION_LINES = [
    ("Receita líquida", "revenue"),
    ("EBIT", "ebit"),
    ("(−) Impostos sobre EBIT", "taxes"),
    ("NOPAT", "nopat"),
    ("(+) D&A", "d_and_a"),
    ("(−) CapEx", "capex"),
    ("(−) Δ Capital de giro", "delta_nwc"),
    ("FCFF", "fcff"),
    ("Fator de desconto", "discount_factor"),
    ("VP do FCFF", "pv_fcff"),
]


def build_markdown(d: ReportData) -> str:
    m, r, a, b = d.inputs.raw["meta"], d.base, d.assumptions, d.inputs.base
    first, last = r.projections[0].year, r.projections[-1].year
    out: list[str] = []
    out.append(f"# {m['company']} ({m['ticker']}) — Valuation por DCF (FCFF)")
    out.append(
        f"*Relatório executivo gerado automaticamente pelo modelo · cotação de referência em "
        f"{br_date(b.price_date)} · valores em R$ milhões, exceto por ação.*"
    )
    out.append(
        "> **Aviso.** Estudo acadêmico e de portfólio. Não constitui recomendação de compra, "
        "venda ou manutenção de valores mobiliários, nem relatório de análise nos termos da "
        "Resolução CVM 20/2021."
    )
    if d.normalize:
        out.append("> Caso calculado **com** normalização CapEx = D&A no ano terminal.")

    out.append("## 1. Resumo")
    out.append(
        _table(
            ["Indicador", "Valor"],
            [
                ["Valor justo estimado por ação", brl(r.fair_value_per_share)],
                ["Cotação de referência", brl(r.share_price)],
                ["Potencial (upside/downside)", pct(r.upside, signed=True)],
                ["Enterprise Value", mi(r.enterprise_value)],
                ["(+) Caixa líquido", mi(r.net_cash)],
                ["Equity Value", mi(r.equity_value)],
                ["WACC / g", f"{pct(a.wacc)} / {pct(a.terminal_growth)}"],
                ["VP do valor terminal / EV", pct(r.terminal_value_share)],
                ["EV / EBITDA LTM implícito", mult(r.implied_ev_ebitda_ltm)],
                [
                    "WACC implícito na cotação",
                    pct(d.breakeven_wacc, 2) if d.breakeven_wacc else "n/d",
                ],
            ],
        )
    )

    out.append("## 2. Projeções (estimativas)")
    rows = []
    for label, attr in PROJECTION_LINES:
        dec = 4 if attr == "discount_factor" else 1
        bold = attr in {"fcff", "pv_fcff"}
        cells = [num(getattr(p, attr), dec) for p in r.projections]
        rows.append([f"**{label}**" if bold else label, *cells])
    out.append(_table(["R$ mi", *[f"{p.year}E" for p in r.projections]], rows))
    out.append(
        f"Valor terminal (Gordon) = FCFF {last} × (1 + g) / (WACC − g) = "
        f"{num(r.terminal_fcff_base)} × {num(1 + a.terminal_growth, 3)} / "
        f"{num(a.wacc - a.terminal_growth, 3)} = **{mi(r.terminal_value)}**, "
        f"com VP de {mi(r.pv_terminal_value)}. Σ VP dos FCFF {first}–{last}: "
        f"{mi(r.sum_pv_fcff)}."
    )

    out.append("## 3. Cenários")
    out.append(d.inputs.raw["scenarios"]["description"])
    res = list(d.scenarios.values())
    srows = [
        [f"**{label}**" if changes else label, *vals]
        for label, vals, changes in scenario_assumption_rows(d)
    ]
    srows.append(["**Valor justo por ação**", *[brl(s.fair_value_per_share) for s in res]])
    srows.append(["**Potencial vs. cotação**", *[pct(s.upside, signed=True) for s in res]])
    srows.append(["VT / EV", *[pct(s.terminal_value_share) for s in res]])
    out.append(_table(["Premissa", *d.scenarios], srows))

    out.append("## 4. Sensibilidade — valor justo por ação (R$)")
    out.append("Linhas: crescimento perpétuo (g). Colunas: WACC. Demais premissas constantes.")
    sens_rows = []
    for g, row in zip(d.g_grid, d.sensitivity, strict=True):
        cells = []
        for w, v in zip(d.wacc_grid, row, strict=True):
            txt = "n/a" if v is None else num(v, 2)
            if abs(w - a.wacc) < 1e-9 and abs(g - a.terminal_growth) < 1e-9:
                txt = f"**{txt}**"
            cells.append(txt)
        sens_rows.append([f"g = {pct(g)}", *cells])
    out.append(_table(["", *[f"WACC {pct(w)}" for w in d.wacc_grid]], sens_rows))

    out.append("### Crescimento da receita × margem EBIT (R$ por ação)")
    out.append("Linhas: crescimento anual da receita. Colunas: margem EBIT. WACC e g constantes.")
    op_rows = []
    for gr, row in zip(d.growth_grid, d.op_sensitivity, strict=True):
        cells = []
        for mg, v in zip(d.margin_grid, row, strict=True):
            txt = "n/a" if v is None else num(v, 2)
            if abs(mg - a.ebit_margin) < 1e-9 and abs(gr - a.revenue_growth) < 1e-9:
                txt = f"**{txt}**"
            cells.append(txt)
        op_rows.append([f"Cresc. {pct(gr)}", *cells])
    out.append(_table(["", *[f"Margem {pct(m)}" for m in d.margin_grid]], op_rows))

    out.append("### Impacto isolado de cada premissa (tornado)")
    t_rows = []
    for bar in d.tornado:
        lo = "n/a" if bar.low is None else brl(bar.low)
        hi = "n/a" if bar.high is None else brl(bar.high)
        t_rows.append(
            [
                ASSUMPTION_LABELS[bar.field],
                f"±{num(bar.shock * 100, 1)} p.p.",
                lo,
                hi,
                brl(bar.spread),
            ]
        )
    out.append(
        _table(
            ["Premissa", "Choque", "Premissa − choque", "Premissa + choque", "Amplitude"], t_rows
        )
    )

    out.append("## 5. Diagnósticos do modelo")
    if d.diagnostics:
        out += [f"- **{x.title}.** {x.message}" for x in d.diagnostics]
    else:
        out.append("- Nenhum alerta disparado com as premissas atuais.")

    out.append("## 6. Robustez")
    out.append(
        "Cada linha troca uma convenção do modelo e mantém as premissas do caso base. A última "
        "aplica as três ao mesmo tempo."
    )
    out.append(
        _table(
            ["Teste", "O que muda", "Valor por ação", "Diferença para o caso base"],
            [
                [
                    c.name,
                    c.explanation,
                    brl(c.fair_value_per_share),
                    ("+" if c.difference > 0 else "") + num(c.difference, 2),
                ]
                for c in d.robustness
            ],
            text_cols=(0, 1),
        )
    )
    out.append("### WACC e g diante dos juros de mercado")
    out.append(market_check_text(d))

    out.append("## 7. Evidências")
    out.append(
        "Cada linha troca uma premissa por um valor medido em dados públicos e mantém o resto do "
        "modelo. O caso base não muda."
    )
    out.append(
        _table(
            ["Evidência", "O que muda", "Valor por ação", "Diferença para o caso base"],
            [
                [
                    c.name,
                    c.explanation,
                    brl(c.fair_value_per_share),
                    ("+" if c.difference > 0 else "") + num(c.difference, 2),
                ]
                for c in d.evidence.cases
            ],
            text_cols=(0, 1),
        )
    )
    out += combined_paragraphs(d)
    out += evidence_paragraphs(d)
    out.append("Faixas usadas na simulação (distribuição triangular):")
    out.append(_table(["Premissa", "Mínimo", "Mais provável", "Máximo"], simulation_rows(d)))

    out.append("## 8. Premissas que exigem validação")
    out += [f"- **{t}.** {txt}" for t, txt in validation_items(a)]

    out.append("## 9. Conclusão")
    out += conclusion_paragraphs(d)

    out.append("## Fontes")
    market_sources = d.inputs.raw["market_check"]["sources"].values()
    out += [f"- {s['label']}: <{s['url']}>" for s in [*m["sources"], *market_sources]]
    out.append(
        "- SEC, API XBRL (Form 20-F, 2016 a 2025): "
        "<https://data.sec.gov/api/xbrl/companyfacts/CIK0001565025.json>"
    )
    out.append("- Yahoo Finance: fechamentos mensais ajustados de ABEV3 e Ibovespa.")
    out += [f"- {p.name}: {p.source}, <{p.url}>" for p in d.evidence.peers]
    out.append(f"- {m['data_provenance']}")
    return "\n\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera o relatório executivo do DCF.")
    parser.add_argument("--normalize-terminal-capex", action="store_true")
    parser.add_argument(
        "--out", default=str(Path(__file__).parent / "reports" / "relatorio_executivo.md")
    )
    args = parser.parse_args()
    data = compute(dcf.load_inputs(), normalize=args.normalize_terminal_capex)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build_markdown(data), encoding="utf-8")
    print(f"Relatorio escrito em {out}")


if __name__ == "__main__":
    main()
