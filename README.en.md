# Credit radar

[Versão em português](README.md) | [Live dashboard](https://gabrielsicari.github.io/#en/credito)

![Project dashboard](docs/painel_en.png)

Credit delinquency in Brazil went from 3.0% in December 2024 to 5.1% in October 2026. This project uses open data from the Central Bank to answer two questions: **where the rise came from** and **where it is likely to continue over the next 3 months**.

**Start with the notebook:** [`radar_credito.ipynb`](radar_credito.ipynb) tells the project step by step, with charts and hypotheses (in Portuguese).

## What the numbers show

- **The amount more than 90 days late doubled**, from about R$ 200 billion to R$ 398 billion.
- **Almost all of it is deterioration within products.** Of the 2.11-point rise, 1.96 comes from higher rates and only 0.15 from a riskier portfolio mix.
- **Rural credit to individuals weighs more than anything else**: 9% of the portfolio, 28% of the rise. Its rate went from 2.2% to 8.8%.
- **The 3-month forecast is 14% more accurate** than assuming nothing changes, and it gets the direction right in 71% of relevant moves (62% using recent late payments alone).

## How it works

```mermaid
flowchart LR
  A[SCR.data<br>10 yearly files] --> B[Bronze<br>118 Parquet files]
  B --> C[dbt and DuckDB<br>staging, intermediate, marts]
  C --> D[14 data tests]
  C --> E[Check against the<br>official series]
  C --> F[LightGBM<br>walk-forward backtest]
  C --> G[Rate and mix<br>breakdown]
  F --> H[Dashboard]
  G --> H
```

| Step | File |
|---|---|
| Resumable download with integrity check | `src/baixar.py` |
| Incremental load to Parquet, with schema check | `src/carregar.py` |
| Data model and tests | `dbt/` |
| Check against the official series (SGS 21082) | `src/conferir.py` |
| Forecast and evaluation | `src/prever.py` |
| Breakdown of the rise | `src/analisar.py` |
| Dashboard file | `src/exportar.py` |
| Power BI data | `src/exportar_powerbi.py` |

## Can you trust it?

The rate calculated here was compared with the official one over **118 months: an average gap of 0.11 percentage points** and a maximum of 0.26. The pipeline stops if it goes over 0.30.

The forecast was evaluated walking forward in time. In each of the 15 quarters from 2023 to 2026, the model trained only on outcomes already observed. It beat the simple rule in 13 of them.

| 2023 to 2026 | Mean error (p.p.) |
|---|---|
| Model | 0.284 |
| "Same as today" | 0.330 |
| "Repeats the trend" | 0.395 |

## Also in Power BI

![Page showing where the rise came from, in Power BI](docs/powerbi_origem_da_alta.jpg)

The same analysis lives in [`powerbi/`](powerbi/README.md): a star schema, 52 DAX measures, a calculation group to compare periods and three pages (in Portuguese). The rate and mix breakdown is done in DAX. The project is stored as text (PBIP), so it opens straight from the repository and every change shows up in the history.

## Limits

- The model is better at direction than at size: in every quarter since 2025 it predicted a smaller rise than the real one.
- At finding the 10% of segments that will worsen the most, it is right 36% of the time. Looking only at the current rate gets 33%. The gain is real but small.
- The Central Bank publishes the data a few weeks late, so the useful lead time is shorter than 3 months.
- Part of the 2025 rise is accounting (CMN Resolution 4,966). Details are in [docs/decisoes.md](docs/decisoes.md) (in Portuguese), along with what went wrong along the way.

## Run it

```bash
pip install -r requirements.txt
make tudo      # downloads about 1.5 GB
make testes
```

Continuous integration uses a real sample from the state of Roraima (`amostra/`), so it runs in a few minutes.

## Source and authorship

Data: [SCR.data](https://dadosabertos.bcb.gov.br/dataset/scr_data) and SGS, Central Bank of Brazil. Project by Gabriel Sicari, built with AI assistance (Claude) for writing code.
