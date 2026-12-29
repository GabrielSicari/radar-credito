# Decisões e o que deu errado

**Prever 3 meses, não 6.** A primeira versão tentava 6 meses e perdeu para a regra "a taxa fica igual a hoje" (erro de 0,497 contra 0,492 p.p.). O motivo é o próprio ciclo do atraso: uma parcela vencida há 15 dias chega a 90 dias em até 3 meses. Dali em diante, quase tudo depende de atrasos que ainda não aconteceram.

**Separar uma prova final.** As escolhas de modelo usaram só resultados até dezembro de 2022. O período de 2023 em diante ficou para o fim. Uma ressalva: a versão de 6 meses, descartada, chegou a ser avaliada em dois cortes de 2023 antes dessa separação.

**Comparar com regras simples.** Sem isso, um erro de 0,28 p.p. parece bom sozinho. Contra "fica igual a hoje", a melhora é de 14%.

**Carga incremental na ingestão, reconstrução completa no dbt.** Cada mês é um arquivo e só é relido se o conteúdo mudar (CRC). As transformações refazem tudo em cerca de 40 segundos, e isso é mais simples de manter do que um modelo incremental. A escolha muda se o volume crescer dez vezes.

**`-1` não é uma quantidade.** O Banco Central publica -1 em `numero_de_operacoes` quando há poucos contratos, para preservar o sigilo. Isso acontece em mais de um quarto das linhas. Somar a coluna direto daria um total errado sem nenhum aviso. Aqui vira nulo, com uma marca à parte.

**Downloads que travavam.** O servidor reduz a velocidade de conexões longas, e um arquivo chegou truncado. A solução foi baixar em blocos de 8 MB, retomar de onde parou e só aceitar o zip depois do teste de integridade.

**Um recorte que não fecha.** Em dez/2024, uma linha (PR, fintech, consignado) tem carteira ativa R$ 3.088,53 menor que a soma das partes. É erro da origem. A tolerância do teste foi escrita por causa dele e está explicada no próprio teste.

**Mudança de regra em 2025.** A Resolução CMN 4.966 fez os bancos demorarem mais para baixar dívidas como prejuízo, e isso eleva a taxa medida. Segundo o Relatório de Estabilidade Financeira de outubro de 2026, a inadimplência também teria subido sem a mudança: 22% em doze meses, contra 25% observados. Por isso a alta é tratada aqui como real, mas em parte contábil.
