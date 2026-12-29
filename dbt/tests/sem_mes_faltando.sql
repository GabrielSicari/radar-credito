-- Uma lacuna na serie estragaria a previsao em silencio.
with m as (select distinct mes from {{ ref('fct_carteira') }}),
     g as (select mes, lag(mes) over (order by mes) as anterior from m)
select * from g where anterior is not null and mes <> last_day(anterior + interval 1 day)
