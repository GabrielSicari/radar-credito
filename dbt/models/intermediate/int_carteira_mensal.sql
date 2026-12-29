-- Do recorte bruto (milhoes de linhas) para o grao de decisao: mes, UF, cliente, porte, segmento e produto.
select
    s.mes,
    s.uf,
    s.cliente,
    s.porte,
    s.segmento,
    p.produto,
    sum(s.carteira_ativa)          as carteira_ativa,
    sum(s.carteira_inadimplente)   as carteira_inadimplente,
    sum(s.vencido_15_90)           as vencido_15_90,
    sum(s.ativo_problematico)      as ativo_problematico,
    sum(s.operacoes)               as operacoes_informadas,
    count(*) filter (where s.operacoes_ocultas) as recortes_ocultos,
    count(*)                       as recortes
from {{ ref('stg_scr') }} s
join {{ ref('dim_produto') }} p using (modalidade, submodalidade)
group by all
