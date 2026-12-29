-- Visao nacional por mes, cliente, porte e produto, para o painel.
select mes, cliente, porte, produto, segmento,
    sum(carteira_ativa) as carteira_ativa,
    sum(carteira_inadimplente) as carteira_inadimplente,
    sum(vencido_15_90) as vencido_15_90
from {{ ref('int_carteira_mensal') }}
group by all
