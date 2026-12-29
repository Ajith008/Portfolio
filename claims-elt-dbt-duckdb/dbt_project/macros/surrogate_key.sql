{# Small stand-in for dbt_utils.generate_surrogate_key so the project has no package dependency. #}
{% macro dbt_utils_surrogate(col_a, col_b) -%}
    md5(cast({{ col_a }} as varchar) || '|' || coalesce(cast({{ col_b }} as varchar), ''))
{%- endmacro %}
