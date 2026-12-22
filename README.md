# Ambev (ABEV3): valuation por fluxo de caixa descontado

[![CI](https://github.com/LucasAm0rim/dcf-da-ambev/actions/workflows/ci.yml/badge.svg)](https://github.com/LucasAm0rim/dcf-da-ambev/actions/workflows/ci.yml)
![Python 3.13](https://img.shields.io/badge/python-3.13-3776ab)
![Streamlit](https://img.shields.io/badge/interface-Streamlit-ff4b4b)
![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-6e6e73)

**Quanto vale a Ambev, e o que o preço atual exige que aconteça?** Este projeto responde com um fluxo de caixa descontado (FCFF) e depois testa cada premissa contra dez anos de balanços, cinco anos de bolsa e cinco concorrentes.

| Caso base | Com premissas medidas | Cotação em 02/12/2026 | Cenários |
|:---:|:---:|:---:|:---:|
| **R$ 14,92** | **R$ 13,64** | R$ 15,90 | R$ 11,72 a R$ 19,43 |

**[Resumo em duas páginas (PDF)](reports/resumo_ambev.pdf)** · [Relatório completo](reports/relatorio_executivo.md) · [Modelo em Excel](reports/modelo_ambev.xlsx) · [Metodologia](docs/metodologia.md)

![Visão geral do modelo: valor justo, indicadores e faixa de valor por ação](docs/img/01-visao-geral.png)

## O que descobri

1. **O caso base não separa valor de preço.** Um WACC de 14,70%, só 0,7 p.p. abaixo dos 15,4% adotados, já reproduz a cotação. Essa diferença cabe na margem de erro do próprio custo de capital, como mostra o item seguinte.
2. **O custo de capital se sustenta.** O beta da ABEV3 em 60 meses é de 0,49. Pelo CAPM, isso dá 15,8%, com faixa de 13,9% a 17,7%.
3. **O investimento é a premissa mais otimista.** O modelo usa CapEx de 4,6% da receita, o nível dos últimos doze meses. Nenhum ano entre 2016 e 2025 ficou tão baixo: a média foi de 7,7%.
4. **Há um investimento que o CapEx não mostra.** Os arrendamentos custam 1,3% da receita. A depreciação desses bens volta ao fluxo, mas o pagamento fica de fora.
5. **Com tudo medido, o valor é de R$ 13,64.** Para justificar a cotação, o WACC teria de ser 14,2%, quase o que paga o Tesouro Prefixado 2035 (14,27%).
6. **Os múltiplos apontam para o outro lado.** A Ambev negocia a 7,6x o EBITDA, e a mediana dos pares é de 9,1x.

Cada teste troca uma premissa por um valor medido e mantém o resto:

| Evidência | Valor por ação | Diferença |
|---|---:|---:|
| WACC pelo beta da ABEV3 | R$ 14,41 | −0,51 |
| Crescimento como no histórico (7,6% ao ano) | R$ 16,37 | +1,46 |
| Terminal com o ROIC histórico (22,3%) | R$ 12,22 | −2,70 |
| CapEx na média de dez anos | R$ 13,09 | −1,82 |
| Arrendamentos como investimento | R$ 14,18 | −0,74 |
| Giro como no histórico | R$ 15,28 | +0,36 |
| Múltiplo mediano dos pares | R$ 18,19 | +3,27 |
| **Evidências de caixa reunidas** | **R$ 13,64** | **−1,28** |

O caso reunido junta crescimento, CapEx e giro de dez anos, arrendamentos e WACC pelo beta. O teste do ROIC e os múltiplos ficam de fora, por serem outros métodos.

Em 20.000 combinações de premissas, a mediana foi de R$ 13,03 e 5% dos casos superaram a cotação. As faixas sorteadas são escolhas minhas, então isso mede a incerteza do modelo, não a chance de ganhar com a ação.

![Aba Evidências: do caso base ao valor medido, CapEx histórico, beta, simulação e múltiplos](docs/img/04-evidencias.png)

## O que o projeto tem

- **App interativo:** todas as premissas editáveis, com cenários, sensibilidade, tornado e WACC implícito no preço.
- **Excel com fórmulas vivas:** oito abas e o mesmo resultado do código. A aba Evidências tem uma linha livre para testar a sua própria combinação.
- **Resumo em PDF:** duas páginas com a tese, os gráficos e o que ainda não sei.
- **Dados rastreáveis:** cada número tem fonte pública, e os últimos doze meses são refeitos a partir dos releases da companhia.
- **Relatório gerado pelo modelo:** nenhum número é digitado à mão, e os testes conferem também os deste README.

<details>
<summary>Mais telas: cenários e projeções</summary>

![Cenários, tornado e grades de sensibilidade](docs/img/02-cenarios-sensibilidade.png)

![Demonstrativo projetado e ponte até o valor por ação](docs/img/03-projecoes.png)

</details>

## Como executar

Requer [uv](https://docs.astral.sh/uv/). No Windows, dois cliques em `iniciar.bat` instalam e abrem o app.

```bash
uv sync
uv run streamlit run app.py    # abre em http://localhost:8501
uv run pytest                  # 96 testes
```

## Como está organizado

| Arquivo | Papel |
|---|---|
| `dcf.py` | Projeção, valor terminal, cenários e sensibilidade |
| `robustness.py` | Outras convenções de método e confronto com juros de mercado |
| `evidence.py` | Histórico, beta, pares e simulação |
| `app.py`, `report.py` | Interface e relatório, sem fórmulas próprias do modelo |
| `data/` | Premissas justificadas, histórico, cotações e pares |
| `tools/` | Coleta de dados, geração do Excel e do PDF |

Os módulos de cálculo usam só a biblioteca padrão do Python. A cada push, a integração contínua roda os testes e confere se o relatório publicado corresponde ao código.

## Limitações

- A perpetuidade responde por 62,4% do valor da empresa.
- WACC e crescimento perpétuo continuam sendo julgamento, ainda que confrontados com dados.
- No caso base, a D&A supera o CapEx para sempre. Igualar os dois no ano terminal leva o valor a R$ 13,87.
- A operação em vários países é tratada como receita única em reais.

A lista completa está na [metodologia](docs/metodologia.md#6-limitações-metodológicas).

> **Aviso.** Estudo acadêmico e de portfólio. Os resultados dependem das premissas e **não constituem recomendação de compra, venda ou manutenção** de valores mobiliários, nem relatório de análise nos termos da Resolução CVM 20/2021.

## Licença

Código sob [licença MIT](LICENSE). As fontes incluídas em `static/fonts/` (Inter, Playfair Display, Source Serif 4 e Pinyon Script) seguem a SIL Open Font License 1.1.

## Autor

**Lucas Amorim** · [GitHub](https://github.com/LucasAm0rim)
