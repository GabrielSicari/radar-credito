{# Converte "1234,56" (padrao brasileiro) em numero. #}
{% macro valor(coluna) -%}
cast(replace({{ coluna }}, ',', '.') as decimal(20, 2))
{%- endmacro %}
