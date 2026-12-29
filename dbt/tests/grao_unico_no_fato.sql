select mes, uf, cliente, produto, count(*) from {{ ref('fct_carteira') }} group by all having count(*) > 1
