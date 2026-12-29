# Radar de crédito no Power BI

A mesma análise do projeto, com modelo estrela e medidas DAX. Os arquivos estão no formato de projeto do Power BI
(PBIP): o modelo em TMDL e o relatório em PBIR. São textos, então cada mudança aparece no histórico do Git.

![Visão geral](../docs/powerbi_visao_geral.jpg)

## Como abrir

1. Instale o Power BI Desktop, em versão de março de 2026 ou mais nova.
2. Baixe o repositório e abra `powerbi/RadarCredito.pbip`. Se ele não abrir, ative os itens de projeto do Power BI (PBIP),
   TMDL e PBIR em Arquivo > Opções > Recursos de visualização.
3. Clique em **Atualizar**. O projeto não guarda dados: eles vêm dos CSVs deste repositório, pela internet. Na primeira vez,
   escolha acesso **Anônimo** e nível de privacidade **Público**.

Não é preciso instalar banco, ajustar caminho nem ter senha. Para ler os CSVs de outro lugar, mude o parâmetro `UrlBase`.

## O que tem

| Página | Pergunta |
|---|---|
| Visão geral | Quanto subiu, e a conta bate com a do Banco Central? |
| De onde veio a alta | Quais produtos, faixas de renda e estados puxaram a taxa? |
| Previsão | O modelo ganha da regra simples, e onde a taxa deve subir mais? |

O modelo tem 5 tabelas de fatos, 5 dimensões com relações de direção única, 52 medidas separadas em pastas, um grupo de cálculo
para comparar períodos e um filtro que troca o mês base.

- **A carteira é um estoque.** Nenhuma medida soma meses. Em um ano inteiro, o valor mostrado é o do último mês com dados.
- **A taxa é sempre razão de somas**, nunca média de taxas.
- **O efeito taxa e o efeito mix são calculados em DAX** e somam exatamente a variação total, como em `src/analisar.py`.

## Conferência

Aberto e atualizado no Power BI Desktop em dezembro de 2026: os números das três páginas batem com os valores abaixo.

| Medida | Valor esperado |
|---|---|
| Inadimplência em out/2026 | 5,105% |
| Inadimplência em dez/2024 | 2,996% |
| Variação | 2,11 p.p. |
| Efeito taxa | 1,96 p.p. |
| Efeito mix | 0,15 p.p. |
| Efeito taxa do rural de pessoa física | 0,60 p.p. |
| Diferença média para a taxa oficial | 0,11 p.p. |
| Erro do modelo e da regra simples | 0,284 e 0,330 p.p. |

A lista completa está em [conferencia.md](conferencia.md). Para testar fora do Power BI:

```bash
python powerbi/verificacao/verificar_projeto.py               # nomes, relações e campos
cd powerbi/verificacao && npm install && npm test             # executa as fórmulas DAX sobre os CSVs
```

O segundo teste usa o pacote aberto `dax-sql`, que traduz DAX para SQL. Ele não substitui o Power BI: serve para achar erro
de fórmula antes de abrir o relatório.

## Atualizar os dados

`python src/exportar_powerbi.py` refaz os CSVs e a conferência a partir do banco do projeto.

## Autoria

Projeto de Gabriel Sicari. Os arquivos do Power BI foram gerados com apoio de IA (Claude).
