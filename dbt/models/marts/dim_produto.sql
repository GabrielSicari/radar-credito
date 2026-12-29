-- Agrupa as 13 modalidades e dezenas de submodalidades nos produtos que uma area de credito acompanha.
with base as (select distinct modalidade, submodalidade from {{ ref('stg_scr') }})
select
    md5(modalidade || '|' || submodalidade)  as produto_id,
    modalidade,
    submodalidade,
    case
        when submodalidade ilike 'cartão de crédito - compra à vista%'            then 'Cartão à vista'
        when submodalidade ilike '%cartão de crédito%' and modalidade not ilike '%descontad%'
                                                                                  then 'Cartão rotativo e parcelado'
        when submodalidade ilike 'cheque especial%'                               then 'Cheque especial'
        when submodalidade ilike '%com consignação%'                              then 'Consignado'
        when submodalidade ilike '%sem consignação%'                              then 'Crédito pessoal'
        when submodalidade ilike '%microcrédito%'                                 then 'Microcrédito'
        when submodalidade ilike '%veículos automotores%' and submodalidade not ilike '%exceto%'
                                                                                  then 'Veículos'
        when submodalidade ilike 'capital de giro%' or submodalidade ilike 'conta garantida%'
                                                                                  then 'Capital de giro'
        when modalidade ilike '%imobiliári%'                                      then 'Imobiliário'
        when modalidade ilike '%rura%'                                            then 'Rural'
        when modalidade ilike '%exporta%' or modalidade ilike '%importa%'         then 'Comércio exterior'
        when modalidade ilike '%descontad%' or submodalidade ilike '%recebíveis%' then 'Recebíveis'
        when modalidade ilike '%infraestrutura%' or submodalidade ilike 'financiamento de projeto%'
                                                                                  then 'Projetos e infraestrutura'
        else 'Outros'
    end                                      as produto
from base
