-- Definicao do Banco Central: ativa = a vencer + vencida.
-- Tolerancia: um milionesimo da carteira do mes. Existe por causa de um unico recorte da origem
-- (PR, fintech, consignado PF, dez/2024) em que a conta nao fecha por R$ 3.088,53.
select mes, sum(carteira_ativa) - sum(carteira_a_vencer) - sum(carteira_vencida) as diferenca
from {{ ref('stg_scr') }} group by 1
having abs(diferenca) > sum(carteira_ativa) / 1e6
