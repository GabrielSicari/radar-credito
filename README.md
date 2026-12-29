# Radar de crédito

[English version](README.en.md) | [Painel no ar](https://gabrielsicari.github.io/#pt/credito)

![Painel do projeto](docs/painel_pt.png)

A inadimplência no Brasil foi de 3,0% em dezembro de 2024 para 5,1% em outubro de 2026. Este projeto responde a duas perguntas com dados abertos do Banco Central: **de onde veio essa alta** e **onde ela deve continuar nos próximos 3 meses**.

**Comece pelo notebook:** [`radar_credito.ipynb`](radar_credito.ipynb) conta o projeto etapa por etapa, com gráficos e hipóteses.

## O que os números mostram

- **O volume em atraso acima de 90 dias dobrou**, de cerca de R$ 200 bilhões para R$ 398 bilhões.
- **Quase tudo é piora dentro dos produtos.** Dos 2,11 pontos de alta, 1,96 vem de taxas maiores e só 0,15 de uma carteira com perfil mais arriscado.
- **O crédito rural de pessoa física pesa mais que qualquer outro**: tem 9% da carteira e responde por 28% da alta. A taxa foi de 2,2% para 8,8%.
- **A previsão de 3 meses erra 14% menos** do que supor que nada muda, e acerta a direção de 71% dos movimentos relevantes (62% usando só o atraso recente).

## Como funciona

```mermaid
flowchart LR
  A[SCR.data<br>10 arquivos anuais] --> B[Bronze<br>118 arquivos Parquet]
  B --> C[dbt e DuckDB<br>staging, intermediário, marts]
  C --> D[14 testes de dados]
  C --> E[Conferência com a<br>série oficial do BC]
  C --> F[LightGBM<br>backtest no tempo]
  C --> G[Decomposição<br>taxa e mix]
  F --> H[Painel]
  G --> H
```

| Etapa | Arquivo |
|---|---|
| Download com retomada e teste de integridade | `src/baixar.py` |
| Carga incremental para Parquet, com conferência de esquema | `src/carregar.py` |
| Modelo de dados e testes | `dbt/` |
| Conferência com a série oficial (SGS 21082) | `src/conferir.py` |
| Previsão e avaliação | `src/prever.py` |
| Decomposição da alta | `src/analisar.py` |
| Arquivo do painel | `src/exportar.py` |
| Dados do Power BI | `src/exportar_powerbi.py` |

## Dá para confiar?

A taxa calculada aqui foi comparada com a oficial em **118 meses: diferença média de 0,11 ponto percentual** e máxima de 0,26. O pipeline para se passar de 0,30.

A previsão foi avaliada andando no tempo. Em cada um dos 15 trimestres de 2023 a 2026, o modelo só treinou com resultados já observados. Ganhou da regra simples em 13.

| 2023 a 2026 | Erro médio (p.p.) |
|---|---|
| Modelo | 0,284 |
| "Fica igual a hoje" | 0,330 |
| "Repete a tendência" | 0,395 |

## Também em Power BI

![Página De onde veio a alta, no Power BI](docs/powerbi_origem_da_alta.jpg)

A mesma análise está em [`powerbi/`](powerbi/README.md): modelo estrela, 52 medidas DAX, um grupo de cálculo para comparar períodos e três páginas. A decomposição entre taxa e mix é feita em DAX. O projeto está em formato de texto (PBIP), então abre direto do repositório e cada mudança aparece no histórico.

## Limites

- O modelo acerta mais a direção do que o tamanho: em todos os trimestres desde 2025, previu uma alta menor que a real.
- Para achar os 10% de recortes que mais vão piorar, ele acerta 36%. Olhar só a taxa atual acerta 33%. O ganho existe, mas é pequeno.
- O Banco Central publica os dados com algumas semanas de atraso, então a antecedência útil é menor que 3 meses.
- Parte da alta de 2025 é contábil (Resolução CMN 4.966). Os detalhes estão em [docs/decisoes.md](docs/decisoes.md), junto com o que deu errado no caminho.

## Rodar

```bash
pip install -r requirements.txt
make tudo      # baixa cerca de 1,5 GB
make testes
```

A integração contínua usa uma amostra real de Roraima (`amostra/`), para rodar em poucos minutos.

## Fonte e autoria

Dados: [SCR.data](https://dadosabertos.bcb.gov.br/dataset/scr_data) e SGS, Banco Central do Brasil. Projeto de Gabriel Sicari, desenvolvido com apoio de IA (Claude) na escrita do código.
