-- Inadimplencia e atraso sao partes da carteira.
select * from {{ ref('fct_carteira') }}
where carteira_inadimplente > carteira_ativa + 0.01 or vencido_15_90 > carteira_ativa + 0.01 or carteira_ativa < 0
