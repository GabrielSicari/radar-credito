# Conferência das medidas

Valores calculados no banco DuckDB do projeto, sem passar pelos CSVs nem pelo Power BI. Cada medida do relatório tem de
mostrar o mesmo número, sem filtros além do contexto indicado. Último mês: 10/2026. Mês base: 12/2024.

| Medida no Power BI | Contexto | Valor esperado |
|---|---|---|
| Inadimplência % | Brasil, último mês | 5,105% |
| Inadimplência % | Brasil, dez/2024 | 2,996% |
| Inadimplência % | Brasil, ano de 2024 (tem de dar dezembro) | 2,996% |
| Inadimplência % no mês base | Brasil | 2,996% |
| Atraso curto % | Brasil, último mês | 1,039% |
| Inadimplência % (12 meses antes) | Brasil | 4,167% |
| Variação em 12 meses (p.p.) | Brasil | 0,937 p.p. |
| Inadimplência % (média de 12 meses) | Brasil | 4,673% |
| Carteira (R$ bi) | Brasil, último mês | R$ 7.804,0 bi |
| Valor inadimplente (R$ bi) | Brasil, último mês | R$ 398,4 bi |
| Valor inadimplente (R$ bi) | Brasil, dez/2024 | R$ 200,0 bi |
| Variação desde o mês base (p.p.) | Brasil | 2,109 p.p. |
| Efeito taxa (p.p.) | Brasil | 1,960 p.p. |
| Efeito mix (p.p.) | Brasil | 0,150 p.p. |
| Contribuição para a alta (p.p.) | Brasil | 2,109 p.p. |
| Efeito taxa (p.p.) | Rural de pessoa física | 0,601 p.p. |
| Efeito mix (p.p.) | Rural de pessoa física | -0,014 p.p. |
| Contribuição para a alta (p.p.) | Rural de pessoa física | 0,587 p.p. |
| Participação na alta % | Rural de pessoa física | 27,839% |
| Efeito taxa (p.p.) | Mato Grosso | 3,405 p.p. |
| Efeito mix (p.p.) | Mato Grosso | -0,071 p.p. |
| Posição do estado | Estado com a maior taxa (MA) | 1 |
| Inadimplência % | Rural de pessoa física | 8,746% |
| Inadimplência % | Maior taxa entre os estados (MA) | 9,554% |
| Inadimplência % por porte | PF com renda acima de 20 salários | 6,170% |
| Diferença média para a oficial (p.p.) | Todos os meses | 0,105 p.p. |
| Maior diferença para a oficial (p.p.) | Todos os meses | 0,259 p.p. |
| Erro do modelo (p.p.) | Prova final, 2023 a 2026 | 0,284 p.p. |
| Erro da regra simples (p.p.) | Prova final, 2023 a 2026 | 0,330 p.p. |
| Erro de repetir a tendência (p.p.) | Prova final, 2023 a 2026 | 0,395 p.p. |
| Ganho sobre a regra simples % | Prova final, 2023 a 2026 | 14,079% |
| Acerto de direção % | Prova final, 2023 a 2026 | 70,955% |
| Previsões avaliadas | Prova final, 2023 a 2026 | 8.890 |
| Trimestres em que o modelo ganhou | Prova final, 2023 a 2026 | 13 |

O efeito taxa do rural de pessoa física é 0,60 ponto. Somando o efeito mix, que é levemente negativo, a contribuição
total fica em 0,59.

## Linhas por arquivo

| Arquivo | Linhas |
|---|---|
| `dim_produto.csv` | 14 |
| `dim_cliente.csv` | 2 |
| `dim_uf.csv` | 27 |
| `dim_porte.csv` | 14 |
| `fato_carteira.csv` | 83.055 |
| `fato_porte.csv` | 1.630 |
| `fato_backtest.csv` | 695 |
| `fato_alerta.csv` | 600 |
| `fato_serie_oficial.csv` | 119 |

Gerado por `src/exportar_powerbi.py`. Para refazer a conta com as fórmulas DAX do modelo, veja
`verificacao/conferir_dax.mjs`.
