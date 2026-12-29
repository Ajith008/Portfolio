-- SCD Type 2 policy dimension built from the dbt snapshot.
select
    {{ dbt_utils_surrogate('policy_id', 'dbt_valid_from') }} as policy_key,
    policy_id,
    line_of_business,
    state,
    annual_premium,
    effective_date,
    expiration_date,
    dbt_valid_from as valid_from,
    dbt_valid_to   as valid_to,
    dbt_valid_to is null as is_current
from {{ ref('policies_snapshot') }}
