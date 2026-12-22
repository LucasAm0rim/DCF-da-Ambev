# Metodologia do DCF da Ambev

Detalhes do modelo apresentado no [README](../README.md): fórmulas, dados, premissas, testes e limitações.

## 1. Objetivo

Estimar o valor intrínseco por ação da Ambev a partir da sua capacidade de gerar caixa operacional e comparar o resultado com a cotação de referência (R$ 15,90 em 02/12/2026), de forma que:

- **cada número seja rastreável**: dado histórico, índice derivado do histórico ou premissa de julgamento;
- **cada premissa possa ser alterada** e o efeito, observado imediatamente;
- **as fragilidades do resultado fiquem visíveis**, sem ser escondidas para produzir um número "bonito".

O produto final não é um preço-alvo, mas um **intervalo de valor condicionado a premissas explícitas**, acompanhado da leitura do que o preço de mercado embute.

## 2. Resultado do caso base

*Premissas iniciais de `data/inputs.json`. O relatório completo, gerado pelo modelo, está em [reports/relatorio_executivo.md](../reports/relatorio_executivo.md).*

| Indicador | Valor |
|---|---:|
| Valor justo estimado por ação | R$ 14,92 |
| Cotação de referência (02/12/2026) | R$ 15,90 |
| Potencial | −6,2% |
| Enterprise Value | R$ 211,7 bi |
| Equity Value | R$ 230,9 bi |
| VP do valor terminal / EV | 62,4% |
| EV / EBITDA LTM implícito | 7,1x |
| WACC implícito na cotação | 14,70% (vs. 15,4% adotado) |
| Faixa dos cenários (pessimista → otimista) | R$ 11,72 → R$ 19,43 |
| Caso base com CapEx = D&A no ano terminal | R$ 13,87 (−12,8%) |

**Leitura:** o caso base fica abaixo da cotação, mas a diferença é menor que a variação produzida por mudanças plausíveis nas premissas. O preço atual é reproduzido com um WACC apenas 0,7 p.p. menor. Assim, o modelo **não identifica uma discrepância robusta** entre valor estimado e preço. A principal fragilidade conceitual é o reinvestimento terminal (D&A > CapEx), discutida na seção 6.

### Testes de robustez

Cada linha troca uma convenção do método, sem mexer nas premissas do caso base (R$ 14,92):

| Teste | Valor por ação | Diferença | Por que importa |
|---|---:|---:|---|
| Fluxos no meio do ano | R$ 15,93 | +1,02 | O caixa entra ao longo do ano, e não só em 31 de dezembro. |
| Terminal com ROIC = WACC | R$ 11,46 | −3,46 | Crescer 5% ao ano exige reinvestir. Aqui o investimento novo rende só o custo de capital, um limite conservador. |
| Ponte completa até o acionista | R$ 14,09 | −0,83 | Desconta dividendos a pagar, benefícios pós-emprego e a parte dos minoritários. |
| Os três ajustes juntos | R$ 11,47 | −3,44 | Combina as três mudanças. |

Só o desconto no meio do ano já bastaria para levar o valor à altura da cotação. O reinvestimento terminal pesa mais e age no sentido contrário.

### WACC e g diante do mercado

As duas premissas mais sensíveis foram comparadas com juros de 02/12/2026 e com um CAPM de referência:

- **O WACC parece baixo.** Os 15,4% ficam só 1,1 p.p. acima do Tesouro Prefixado 2035 (14,27%) e correspondem a um beta de 0,44. Com o beta setorial de 0,91 (bebidas alcoólicas em emergentes, Damodaran), o custo de capital seria de 18,9% e o valor, de R$ 11,45.
- **O g também parece baixo.** A inflação implícita entre o título prefixado e o Tesouro IPCA+ 2035 é de 6,4% a.a. Diante dela, 5% nominais equivalem a uma queda real de 1,3% a.a.

Os dois desvios agem em sentidos opostos. O beta da própria ABEV3, medido na seção seguinte, fica bem mais perto do WACC adotado que o beta do setor.

### Evidências

Cada linha troca uma premissa por um valor medido em dados públicos:

| Evidência | Valor por ação | Diferença | De onde vem |
|---|---:|---:|---|
| WACC pelo beta da ABEV3 | R$ 14,41 | −0,51 | Beta de 0,49 em 60 meses contra o Ibovespa, com erro padrão de 0,13. |
| Crescimento como no histórico | R$ 16,37 | +1,46 | 7,6% ao ano, composto, de 2016 a 2025. |
| Terminal com o ROIC histórico | R$ 12,22 | −2,70 | ROIC médio de 22,3%, com ágio, de 2016 a 2025. |
| CapEx na média de dez anos | R$ 13,09 | −1,82 | 7,7% da receita, contra 4,6% no modelo. |
| Arrendamentos como investimento | R$ 14,18 | −0,74 | Principal pago: 1,3% da receita no LTM. |
| Giro como no histórico | R$ 15,28 | +0,36 | Crescer liberou caixa: o giro operacional é negativo. |
| Múltiplo mediano dos pares | R$ 18,19 | +3,27 | EV/EBITDA de 9,1x em cinco fabricantes de bebidas. |

**Caso reunido: R$ 13,64.** Soma as evidências de fluxo de caixa, uma após a outra: crescimento de dez anos, WACC pelo beta, CapEx de dez anos, arrendamentos e giro. Quatro escolhas pesam aqui:

- **Crescimento e investimento entram juntos.** O CapEx de 7,7% da receita sustentou crescimento de 7,6% ao ano. Combinar esse CapEx com 5% de crescimento daria R$ 12,29, um valor baixo demais por construção.
- **A margem não muda.** Os 26,1% do LTM estão perto da média de 25,5% desde 2019. A média de dez anos, de 28,5%, inclui o período anterior à alta de custos.
- **O ROIC e os múltiplos ficam de fora.** São outros métodos, e não premissas do mesmo fluxo.
- **O g continua em 5%.** Não há dado histórico que o meça.

**Arrendamentos (IFRS 16).** A depreciação do direito de uso faz parte da D&A e volta ao fluxo. O pagamento do principal fica nas atividades de financiamento, fora do CapEx. Os passivos de arrendamento (R$ 2.975,7 milhões em 2025) já estão na dívida e, portanto, no caixa líquido. O modelo usa o principal pago, R$ 1.132,9 milhões no LTM, como estimativa do investimento de reposição. Em 2025, as adições de direito de uso foram maiores, de R$ 1.553,3 milhões, então o ajuste é conservador.

A simulação sorteia 20.000 combinações de crescimento, margem, CapEx, WACC e g, em distribuições triangulares ancoradas no histórico e no mercado. A mediana é de R$ 13,03, e 90% dos casos ficam entre R$ 10,51 e R$ 15,89. Os sorteios são independentes: a correlação entre premissas, como juros e crescimento, não é modelada.

**Cuidados na leitura**

- O beta tem R² de 0,20. O intervalo de 95% vai de 0,24 a 0,74, o que dá um custo de capital de 13,9% a 17,7%.
- O ROIC histórico inclui o ágio das aquisições. Sem ele, o retorno seria maior e o reinvestimento exigido, menor.
- AB InBev e Heineken são avaliadas em dólar e euro, com juro bem menor que o brasileiro. Isso eleva os múltiplos delas.
- Os múltiplos usam o preço de 02/12/2026 com o EBITDA de 2025.

## 3. Metodologia

### 3.1 Por que FCFF

O FCFF é o caixa gerado pelas operações depois de impostos e reinvestimentos e antes de qualquer pagamento a credores ou acionistas. Por pertencer a todos os financiadores, ele é descontado pelo **WACC**, e o resultado (Enterprise Value) é ajustado pela posição financeira líquida para chegar ao valor do acionista. Para uma empresa com caixa líquido positivo e estrutura de capital estável, como sugere a base de dados, essa abordagem é mais direta que o FCFE.

### 3.2 Fórmulas

Todas estão implementadas em funções separadas em [dcf.py](../dcf.py) e exibidas na interface.

| Etapa | Fórmula |
|---|---|
| Receita | Receitaₜ = Receitaₜ₋₁ × (1 + crescimento) |
| EBIT | EBITₜ = Receitaₜ × margem EBIT |
| NOPAT | NOPATₜ = EBITₜ × (1 − alíquota) |
| D&A, CapEx | Receitaₜ × (D&A/receita), Receitaₜ × (CapEx/receita) |
| Capital de giro | ΔCGₜ = (Receitaₜ − Receitaₜ₋₁) × (ΔCG / receita incremental) |
| **FCFF** | **FCFFₜ = EBITₜ × (1 − t) + D&Aₜ − CapExₜ − ΔCGₜ** |
| Fator de desconto | 1 / (1 + WACC)ᵗ, fim de período, t = 1…5 |
| Valor terminal (Gordon) | VT₂₀₃₁ = FCFF₂₀₃₁ × (1 + g) / (WACC − g) |
| Enterprise Value | Σ VP(FCFFₜ) + VT × fator₂₀₃₁ |
| Equity Value | EV + caixa líquido |
| Valor por ação | Equity / ações diluídas |
| Potencial | Valor por ação / cotação − 1 |

**Condição WACC > g.** O valor terminal é a soma da série geométrica Σₖ FCFF_N (1+g)ᵏ/(1+WACC)ᵏ, de razão q = (1+g)/(1+WACC). Ela converge apenas se q < 1, isto é, **WACC > g**. O modelo rejeita combinações que violem a condição, e a interface explica o motivo.

### 3.3 Análises complementares

- **Cenários.** Pessimista e otimista aplicam variações sobre a base atual (inclusive a editada pelo usuário):

  | Premissa | Pessimista | Otimista |
  |---|---:|---:|
  | Crescimento da receita | −2,0 p.p. | +2,0 p.p. |
  | Margem EBIT | −2,0 p.p. | +2,0 p.p. |
  | WACC | +1,0 p.p. | −1,0 p.p. |
  | Crescimento perpétuo (g) | −0,5 p.p. | +0,5 p.p. |

  Alíquota, D&A, CapEx e capital de giro não mudam entre cenários. Os deltas ficam em `data/inputs.json`.
- **Sensibilidade WACC × g.** Grade 5 × 5 (WACC ± 2 p.p., g ± 1 p.p.), colorida em relação à cotação.
- **Sensibilidade crescimento × margem EBIT.** Grade 5 × 5 (± 2 p.p. em cada eixo), para separar o risco operacional do risco de custo de capital.
- **Tornado.** Choque simétrico em uma premissa por vez (WACC ± 1 p.p., g ± 0,5 p.p., margem ± 1 p.p. etc.), ordenado pelo impacto no valor por ação. No caso base, o WACC sozinho move o valor em R$ 2,65, mais que o dobro de qualquer premissa operacional. Como a margem EBIT é fixa, elevar D&A/receita equivale a supor EBITDA maior, e por isso o valor sobe.
- **Faixa de valor ("football field").** Resume os intervalos de todas as análises num só gráfico, contra a cotação e o caso base.
- **WACC implícito.** Obtido por bisseção: a taxa que iguala o valor justo à cotação, mantidas as premissas operacionais. É uma forma de ler o preço "ao contrário".
- **Normalização do CapEx terminal (opcional).** Iguala CapEx à D&A apenas no fluxo que alimenta a perpetuidade.
- **Testes de robustez.** Em [robustness.py](../robustness.py): desconto no meio do período, valor terminal VT = NOPAT × (1 + g) × (1 − g/ROIC) / (WACC − g) e ponte completa até o acionista. O módulo também calcula inflação implícita, custo do capital por CAPM e o beta implícito no WACC.
- **Diagnósticos automáticos.** Alertas para VT/EV acima de 75%, spread WACC − g abaixo de 3 p.p., D&A > CapEx na perpetuidade, g acima do crescimento explícito e FCFF terminal não positivo.

## 4. Dados e fontes

Valores em R$ milhões (exceto por ação), base **LTM encerrado no 3º trimestre de 2026**.

| Dado | Valor | Tipo |
|---|---:|---|
| Receita líquida | 89.015,7 | Histórico |
| EBIT | 23.244,0 | Histórico |
| Depreciação e amortização | 6.641,6 | Histórico |
| CapEx | 4.110,0 | Histórico |
| Caixa líquido | 19.199,4 | Histórico |
| Ações diluídas (milhões) | 15.476,3 | Histórico |
| Cotação de referência (02/12/2026) | R$ 15,90 | Mercado |

**Fontes:**
- Ambev S.A., *Annual Report 2025 (Form 20-F)*, SEC: <https://www.sec.gov/Archives/edgar/data/1565025/000129281426000640/abevform20f_2025.htm>
- Ambev S.A., *3Q26 Results (Form 6-K)*, SEC: <https://www.sec.gov/Archives/edgar/data/1565025/000129281426005034/abevpr3q26_6k.htm>

- Ambev S.A., *4Q25 and FY25 Results (Form 6-K)*, reprodução no StockTitan: <https://www.stocktitan.net/sec-filings/ABEV/6-k-ambev-s-a-current-report-foreign-issuer-b6a9e582bd64.html>

**Reconstrução do LTM.** Últimos doze meses = ano de 2025 + 9M26 − 9M25, em R$ milhões:

| Item | 2025 | 9M26 | 9M25 | LTM |
|---|---:|---:|---:|---:|
| Receita líquida | 88.242,5 | 64.208,0 | 63.434,8 | 89.015,7 |
| EBIT (lucro operacional reportado) | 23.317,6 | 16.340,7 | 16.414,4 | 23.243,9 |
| D&A | 6.832,1 | 4.824,5 | 5.015,0 | 6.641,6 |
| CapEx | 4.590,5 | 2.479,8 | 2.960,3 | 4.110,0 |
| Arrendamentos, principal pago | 1.152,3 | 827,8 | 847,2 | 1.132,9 |
| Lucro antes dos impostos | 19.421,7 | 14.519,1 | 13.489,9 | 20.450,9 |
| Imposto de renda e CSLL | 3.433,2 | 2.792,5 | 2.031,0 | 4.194,7 |

Essas parcelas estão em `data/inputs.json` (bloco `ltm_bridge`), e os testes falham se deixarem de somar o LTM usado no modelo. A diferença de 0,1 no EBIT é arredondamento. O EBIT inclui itens excepcionais, como divulgado pela companhia.

**Proveniência:** os valores foram compilados a partir dessas fontes. O programa roda off-line e não as consulta sozinho. O histórico de dez anos e as cotações mensais são baixados por `tools/coletar_dados.py` e ficam salvos em `data/`.

## 5. Premissas e justificativas

| Premissa | Valor inicial | Classificação | Justificativa |
|---|---:|---|---|
| Crescimento da receita | 5,0% a.a. | **Premissa de julgamento** | Crescimento nominal em R$ (inflação + volume/mix). Não é calculado a partir dos demonstrativos fornecidos. |
| Margem EBIT | 26,1% | Derivada do LTM | 23.244,0 / 89.015,7 = 26,11%, mantida constante. |
| Alíquota sobre o EBIT | 20,5% | Derivada do LTM | Alíquota efetiva: 4.194,7 / 20.450,9 = 20,51%. Fica abaixo dos 34% nominais por JCP, incentivos e mix de países. Oscila (17,7% em 2025 e 19,2% nos 9M26), então mantê-la constante é uma simplificação. |
| D&A / receita | 7,5% | Derivada do LTM | 6.641,6 / 89.015,7 = 7,46%. |
| CapEx / receita | 4,6% | Derivada do LTM | 4.110,0 / 89.015,7 = 4,62%. |
| ΔCG / receita incremental | 2,0% | **Premissa de julgamento** | Simplificação conservadora: no histórico, crescer liberou caixa. |
| WACC | 15,4% | **Premissa de julgamento** | Nominal em R$. Confrontado com juros de mercado e CAPM setorial na seção 2, sem ser substituído. |
| Crescimento perpétuo (g) | 5,0% | **Premissa de julgamento** | Nominal em R$: inflação de longo prazo + crescimento real modesto. |

### Premissas que exigem validação antes de qualquer uso

1. **WACC.** É a premissa de maior impacto: ±1 p.p. move o valor justo de R$ 13,72 a R$ 16,37. O beta da ABEV3 já foi medido, mas o erro padrão ainda permite uma faixa larga.
2. **Permanência da alíquota de 20,5%.** O nível bate com o LTM; falta separar benefícios recorrentes de não recorrentes.
3. **D&A > CapEx.** O CapEx do LTM não é representativo: fica abaixo de todos os anos de 2016 a 2025. A D&A inclui a depreciação do direito de uso (IFRS 16), e o efeito dos arrendamentos está medido nas evidências.
4. **Capital de giro.** O histórico mostra que crescer liberou caixa, e a premissa de consumo é conservadora. Falta modelar os prazos médios.
5. **Ponte EV → Equity.** Os testes de robustez já medem dividendos a pagar, benefícios pós-emprego e não controladores. Os arrendamentos já estão na dívida. Faltam coligadas e a opção de venda de minoritários.
6. **Coerência nominal.** Crescimento, g e WACC devem embutir a mesma inflação de longo prazo.

## 6. Limitações metodológicas

- **Capital de giro simplificado.** ΔCG como percentual da receita incremental não captura prazos médios, sazonalidade ou mudanças no ciclo de caixa. Se a receita cair, o modelo libera capital de giro na mesma proporção.
- **Índices constantes.** Margem, D&A, CapEx e crescimento são fixos por cinco anos, sem rampa de convergência para a perpetuidade.
- **Reinvestimento terminal inconsistente no caso base.** Com D&A (7,5%) > CapEx (4,6%) e g = 5%, a perpetuidade pressupõe imobilizado líquido encolhendo indefinidamente enquanto a receita cresce. A normalização CapEx = D&A reduz o valor em cerca de R$ 1,05/ação. A versão mais rigorosa, que amarra o reinvestimento a g pelo ROIC, está nos testes de robustez e reduz o valor em R$ 3,46/ação quando ROIC = WACC.
- **Peso do valor terminal.** Cerca de 62% do EV vem da perpetuidade, de modo que o resultado é mais sensível a WACC e g do que às projeções explícitas.
- **WACC arbitrado e constante.** É confrontado com o mercado e com o beta medido, mas segue como escolha.
- **Multimoeda.** A operação em diversos países é tratada como receita em R$ nominal, sem câmbio ou inflação por região.
- **Ponte EV → Equity simplificada no caso base.** Considera somente o caixa líquido; a versão mais completa aparece nos testes de robustez.
- **Impostos.** A alíquota é aplicada sobre o EBIT. JCP, incentivos e prejuízos fiscais não são modelados.
- **Datas.** O LTM termina no 3T26, a cotação é de 02/12/2026, 2027 é projetado como "um ano" após o LTM (na prática, ~1,25 ano) e descontado como um ano inteiro (convenção de fim de período). O 4T26 não é modelado separadamente.
- **Poucos comparáveis.** São cinco pares, em moedas e mercados diferentes. A mediana serve de referência, não de preço.
- **Simulação sem correlação.** As premissas são sorteadas de forma independente.

## 7. Arquitetura

```
dcf-ambev/
├── app.py                    interface Streamlit (sem fórmulas financeiras)
├── dcf.py                    motor de cálculo puro: só biblioteca padrão, sem I/O de rede
├── robustness.py             convenções alternativas e confronto com juros de mercado
├── evidence.py               histórico, beta, pares, simulação e valor por evidência
├── report.py                 relatório executivo gerado a partir do modelo
├── data/inputs.json          dados históricos, premissas, cenários e alertas
├── data/historico_anual.csv  dez anos de demonstrações (SEC)
├── data/cotacoes_mensais.csv ABEV3 e Ibovespa, 61 meses
├── data/pares.json           pares, com fonte de cada número
├── reports/modelo_ambev.xlsx o mesmo modelo em Excel, com fórmulas vivas
├── reports/resumo_ambev.pdf  resumo do estudo em duas páginas
├── reports/relatorio_executivo.md   relatório do caso base (gerado)
├── tests/test_dcf.py         testes das fórmulas e invariantes
├── tests/test_robustness.py  LTM refeito pelos releases, ROIC, meio de período, CAPM
├── tests/test_evidence.py    histórico, regressão, pares e simulação
├── tests/test_excel.py       planilha = modelo em Python
├── tests/test_report.py      relatório = modelo, formatação, aviso legal
├── tests/test_app.py         o app abre e reage às premissas
├── tests/test_resumo.py      PDF = modelo
├── tests/test_docs.py        números do README e do PORTFOLIO = modelo
├── PORTFOLIO.md              resumo do projeto para portfólio
├── iniciar.bat               atalho para Windows: instala e abre o app (duplo clique)
├── docs/img/                 capturas de tela da interface
├── docs/linkedin/            carrossel 16:9, banner do perfil e prévia do GitHub (gerados pelo modelo)
├── tools/coletar_dados.py    baixa o histórico e as cotações
├── tools/gerar_excel.py      gera a planilha
├── tools/gerar_resumo.py     gera o resumo em PDF
├── tools/linkedin_assets.py  gerador das peças de divulgação
├── .github/workflows/ci.yml  lint, testes e reprodutibilidade do relatório a cada push
├── static/fonts/             fonte Inter (licença SIL OFL 1.1), servida localmente
└── .streamlit/config.toml    tema visual e fonte
```

### Interface

Linguagem visual sóbria, inspirada no design da Apple: a tipografia conduz a leitura, as superfícies são brancas sobre fundo cinza-claro e há um único azul de destaque.

- **Abertura**: o valor justo em tipografia grande e uma frase com a diferença para a cotação e a faixa dos cenários.
- **Faixa de números**: Enterprise Value, Equity Value, WACC, peso do valor terminal, WACC implícito no preço e cotação.
- **Faixa de valor**: o intervalo de cada análise contra a cotação e o caso base.
- **Gráficos**: receita, fluxo de caixa livre, cascata do EBIT ao caixa, ponte do caixa ao valor, cenários e tornado.
- **Tabelas**: coluna histórica separada das estimativas; sensibilidades com escala azul (acima da cotação) e vermelha (abaixo).
- **Premissas** com vírgula decimal, justificativa no ícone **?** e botão para restaurar os valores iniciais.
- **Alertas** discretos e bloqueio, com a explicação matemática, quando WACC ≤ g.
- **Downloads**: projeções em CSV e relatório em Markdown.
- Layout responsivo, sem rolagem horizontal no celular, e fonte servida localmente (funciona off-line).

Princípios:
- **Separação total entre cálculo e interface.** `dcf.py` não importa Streamlit nem pandas. A interface e o relatório apenas consomem suas funções.
- **Fonte única de dados.** Toda premissa inicial, classificação e justificativa fica em `data/inputs.json`.
- **Relatório sem números digitados à mão.** `report.py` monta o texto a partir dos resultados, então a conclusão sempre corresponde ao modelo.
- **Off-line.** Nenhuma API paga ou conexão externa é necessária para executar o modelo.

## 8. Como executar

Requer [uv](https://docs.astral.sh/uv/). O Python 3.13 é instalado pelo próprio uv.

**Windows, sem terminal:** dê dois cliques em `iniciar.bat`. Ele instala as dependências na primeira vez e abre o modelo em <http://localhost:8501>. Para encerrar, feche a janela preta.

**Terminal:**

```bash
uv sync                                  # ambiente e dependências
uv run streamlit run app.py              # interface em http://localhost:8501
uv run pytest                            # testes
uv run python report.py                  # regenera reports/relatorio_executivo.md
uv run python report.py --normalize-terminal-capex --out reports/relatorio_normalizado.md
uv run python tools/coletar_dados.py     # atualiza histórico e cotações
uv run python tools/gerar_excel.py       # regenera o Excel (recalcula com LibreOffice)
uv run python tools/gerar_resumo.py      # regenera o PDF (usa o Chrome)
uv run ruff check .                      # lint
```

> Em rede corporativa com inspeção TLS (`invalid peer certificate: UnknownIssuer`), use `uv sync --system-certs`.

## 9. Testes

Os 96 testes cobrem:
- **fórmulas elementares**: NOPAT, FCFF, ΔCG (inclusive liberação), fator de desconto, Gordon e potencial;
- **um caso de dois anos calculado à mão**, documentado no próprio teste para ser refeito em planilha;
- **validações**: WACC ≤ g, alíquota fora de [0, 1), índices negativos e base inválida;
- **invariantes**:
  - se o crescimento explícito é igual a g, o EV equivale a uma única perpetuidade FCFF₁ / (WACC − g) para qualquer horizonte, o que testa a coerência entre projeção e valor terminal;
  - o EV cai com o WACC e sobe com g;
  - a ponte EV → Equity fecha;
- **cenários, sensibilidade (inclusive a grade genérica por qualquer par de premissas), tornado, WACC implícito e normalização do CapEx terminal**;
- **dados da Ambev**: o JSON carrega com as premissas especificadas, e as premissas "derivadas" batem com o LTM.
- **origem dos dados**: receita, EBIT, D&A, CapEx e alíquota do LTM são refeitos a partir dos releases;
- **robustez**: com ROIC = WACC o crescimento não cria valor, a fórmula do ROIC coincide com Gordon quando o reinvestimento é o mesmo, e o CAPM e o beta implícito são inversos;
- **evidências**: o beta e o erro padrão são refeitos pelos resíduos, o histórico de 2025 bate com o release e a simulação é reproduzível;
- **Excel**: as fórmulas da planilha chegam aos mesmos números do Python, inclusive as 25 células de sensibilidade;
- **relatório**: todo número do texto coincide com o modelo, há o aviso de não recomendação e a formatação segue o padrão pt-BR;
- **app e documentação**: a interface abre sem erro, e os números deste README precisam bater com o modelo.

## 10. Referências metodológicas

- Damodaran, A. *Investment Valuation*, 3ª ed. Wiley, 2012. Capítulos sobre FCFF, valor terminal e taxa de reinvestimento.
- Koller, T.; Goedhart, M.; Wessels, D. (McKinsey & Company). *Valuation: Measuring and Managing the Value of Companies*, 7ª ed. Wiley, 2020.
- Assaf Neto, A. *Valuation: Métricas de Valor e Avaliação de Empresas*. Atlas.
