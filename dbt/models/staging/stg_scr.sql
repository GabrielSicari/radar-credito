-- Uma linha por recorte publicado pelo Banco Central. So tipos e nomes, sem regra de negocio.
select
    cast(data_base as date)                                        as mes,
    uf,
    segmento,
    cliente,
    cnae_ocupacao                                                  as ocupacao_ou_setor,
    trim(porte)                                                    as porte,
    regexp_replace(trim(modalidade), '\s+', ' ', 'g')              as modalidade,
    submodalidade,
    origem,
    indexador,
    -- O Banco Central publica -1 quando ha poucas operacoes, para proteger o sigilo.
    nullif(cast(numero_de_operacoes as bigint), -1)                as operacoes,
    cast(numero_de_operacoes as bigint) = -1                       as operacoes_ocultas,
    {{ valor('carteira_a_vencer') }}                               as carteira_a_vencer,
    {{ valor('vencido_de_15_ate_90_dias') }}                       as vencido_15_90,
    {{ valor('vencido_acima_de_90_dias') }}                        as vencido_90_mais,
    {{ valor('carteira_vencida') }}                                as carteira_vencida,
    {{ valor('carteira_ativa') }}                                  as carteira_ativa,
    {{ valor('carteira_inadimplencia') }}                          as carteira_inadimplente,
    {{ valor('ativo_problematico') }}                              as ativo_problematico
from read_parquet('{{ var("bronze") }}')
