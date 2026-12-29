-- O total por mes no fato tem de ser igual ao da origem, ao centavo.
with origem as (select mes, sum(carteira_ativa) v, sum(carteira_inadimplente) i from {{ ref('stg_scr') }} group by 1),
     fato as (select mes, sum(carteira_ativa) v, sum(carteira_inadimplente) i from {{ ref('fct_carteira') }} group by 1)
select * from origem full join fato using (mes)
where origem.v is distinct from fato.v or origem.i is distinct from fato.i
