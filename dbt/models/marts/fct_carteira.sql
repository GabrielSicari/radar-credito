-- Fato no grao mes, UF, cliente e produto. A taxa e sempre razao de somas, nunca media de taxas.
with mensal as (
    select mes, uf, cliente, produto,
        sum(carteira_ativa)        as carteira_ativa,
        sum(carteira_inadimplente) as carteira_inadimplente,
        sum(vencido_15_90)         as vencido_15_90,
        sum(ativo_problematico)    as ativo_problematico
    from {{ ref('int_carteira_mensal') }}
    group by all
)
select
    *,
    carteira_inadimplente / nullif(carteira_ativa, 0) as inadimplencia,
    vencido_15_90 / nullif(carteira_ativa, 0)         as atraso_curto,
    ativo_problematico / nullif(carteira_ativa, 0)    as taxa_problematico,
    -- Em janeiro de 2025 mudou a regra contabil (Resolucao 4.966) e a definicao de ativo problematico.
    mes >= date '2025-01-31'                          as regra_nova
from mensal
