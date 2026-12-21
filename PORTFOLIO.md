# Valuation da Ambev (ABEV3) por DCF: estudo de portfólio

**Tipo:** equity research / valuation fundamentalista · **Método:** DCF por FCFF · **Ferramentas:** Python, Streamlit, Plotly, pytest

> Estudo acadêmico. Não constitui recomendação de investimento.

## Objetivo do projeto

Construir um modelo de valuation **transparente, auditável e interativo** para a Ambev, em que cada número tenha origem identificada (histórico, derivado ou premissa), cada premissa seja editável e justificada, e as fragilidades do resultado apareçam junto com ele.

## Problema analisado

*Quanto vale uma ação da Ambev com base na sua geração de caixa operacional, e o que a cotação de R$ 15,90 (02/12/2026) implica sobre as premissas do mercado?*

A pergunta tem duas metades. A primeira (valor intrínseco) depende de premissas incertas. A segunda (o que o preço embute) transforma essa incerteza em informação: em vez de perguntar apenas "quanto vale?", o modelo pergunta também "que custo de capital justificaria o preço atual?".

## Metodologia

1. **Base LTM (3T26)** a partir do 20-F 2025 e do release do 3T26: receita, EBIT, D&A, CapEx, caixa líquido e ações diluídas.
2. **Classificação de cada premissa.** Margem EBIT, alíquota efetiva, D&A/receita e CapEx/receita são *derivadas* do LTM. Crescimento, capital de giro, WACC e g são *premissas de julgamento*, explicitadas e justificadas.
3. **Projeção 2027–2031** de receita → EBIT → NOPAT → FCFF, com reinvestimento (CapEx, ΔCG) proporcional à receita.
4. **Valor terminal por Gordon**, com validação matemática de WACC > g (condição de convergência da série geométrica).
5. **Ponte EV → Equity → valor por ação** e potencial frente à cotação.
6. **Análise de risco do resultado:**
   - cenários pessimista, base e otimista com variações explícitas;
   - grades de sensibilidade WACC × g e crescimento × margem EBIT;
   - tornado: impacto isolado de cada premissa;
   - faixa de valor ("football field") consolidando todas as análises contra a cotação;
   - WACC implícito no preço (por bisseção);
   - diagnósticos automáticos de consistência (peso do valor terminal, spread WACC − g, reinvestimento terminal);
   - testes de robustez: desconto no meio do ano, reinvestimento pelo ROIC e ponte completa até o acionista;
   - confronto de WACC e g com juros de mercado e CAPM setorial.

## Ferramentas utilizadas

| Ferramenta | Uso |
|---|---|
| Python 3.13 | Motor de cálculo puro, sem dependências externas (`dcf.py`) |
| Streamlit | Interface interativa com premissas editáveis |
| Plotly | Gráficos (faixa de valor, tornado, receita, FCFF, cascatas, cenários) |
| pytest | Testes: caso calculado à mão e invariantes matemáticas |
| ruff · uv | Padronização de código e ambiente reprodutível |

## Resultados (caso base)

| | |
|---|---:|
| Valor justo estimado | **R$ 14,92/ação** |
| Cotação de referência | R$ 15,90 |
| Potencial | −6,2% |
| Faixa dos cenários | R$ 11,72 – R$ 19,43 |
| WACC implícito no preço | 14,70% (vs. 15,4% adotado) |
| Valor terminal / EV | 62,4% |
| EV / EBITDA LTM implícito | 7,1x |

**Conclusão:** o modelo **não aponta uma discrepância robusta** entre valor estimado e preço. A diferença de −6,2% é menor que a variação gerada por mudanças plausíveis nas premissas, e o preço atual é reproduzido com um WACC apenas 0,7 p.p. menor que o adotado. O resultado deve ser lido como intervalo, não como preço-alvo.

**Testes de robustez** (mesmas premissas, outra convenção):

| Teste | Valor por ação |
|---|---:|
| Fluxos no meio do ano | R$ 15,93 |
| Terminal com ROIC = WACC | R$ 11,46 |
| Ponte completa até o acionista | R$ 14,09 |
| Os três ajustes juntos | R$ 11,47 |
| WACC de 18,9%, com beta setorial | R$ 11,45 |

## Principais aprendizados

- **O valor está nas premissas, não na fórmula.** O mesmo modelo vai de R$ 11,72 a R$ 19,43 com variações modestas de crescimento, margem, WACC e g. A competência analítica está em justificar e testar premissas, não em aplicar a equação.
- **Consistência interna importa mais que precisão aparente.** O caso base perpetua D&A (7,5%) acima de CapEx (4,6%) com crescimento de 5% a.a., o que implica ativos encolhendo enquanto a receita cresce para sempre. Corrigir essa inconsistência no ano terminal reduz o valor para R$ 13,87. Reconhecer isso explicitamente é mais honesto do que apresentar um número único.
- **Ler o preço ao contrário é tão útil quanto estimar o valor.** O WACC implícito de 14,70% mostra que a divergência entre modelo e mercado cabe na margem de erro usual da estimação do custo de capital.
- **Convenção também é premissa.** Descontar no meio do ano soma R$ 1,02 por ação, mais que a distância até a cotação. Exigir reinvestimento compatível com g tira R$ 3,46.
- **Premissas nominais precisam conversar com os juros.** O WACC de 15,4% equivale a um beta de só 0,44, e g de 5% fica abaixo da inflação implícita nos títulos públicos (6,4%).
- **O custo de capital pesa mais que a operação.** No tornado, ±1 p.p. de WACC move o valor em R$ 2,65 por ação, contra R$ 1,07 para ±1 p.p. de crescimento e R$ 0,92 para ±1 p.p. de margem. Antes de refinar projeções operacionais, a prioridade é validar o WACC.
- **Valor terminal domina o DCF.** Cerca de 62% do EV vem da perpetuidade, por isso diagnósticos de VT/EV e do spread WACC − g fazem parte do produto.
- **Separar cálculo e apresentação torna o modelo auditável.** Fórmulas isoladas e testadas (inclusive a invariante "crescimento explícito = g ⇒ EV = FCFF₁/(WACC − g)") dão confiança de que os números exibidos estão corretos.

## Limitações

- WACC e g são premissas de julgamento. O CAPM setorial serve de comparação, e o beta da ABEV3 não foi estimado.
- O capital de giro é modelado como percentual da receita incremental, não por prazos médios.
- A ponte EV → Equity do caso base considera apenas o caixa líquido. Coligadas e arrendamentos ficam fora até dos testes de robustez.
- Operação multimoeda é tratada como R$ nominal.
- Índices constantes por cinco anos, sem convergência explícita para a perpetuidade.
- Sem análise de comparáveis. Os dados foram compilados manualmente; os testes refazem o LTM a partir dos releases.

## Próximos passos

1. Estimar o beta da ABEV3 contra o Ibovespa e fechar o WACC pelo CAPM.
2. Modelar capital de giro por prazos médios e estimar o ROIC histórico da companhia.
3. Incluir coligadas, arrendamentos e a opção de venda de minoritários na ponte EV → Equity.
4. Adicionar uma análise de múltiplos de pares como validação cruzada.
5. Segmentar a receita por região (Brasil, CAC, LAS, Canadá) com premissas de câmbio.
