select
    policy_id,
    upper(trim(line_of_business))          as line_of_business,
    upper(trim(state))                     as state,
    cast(annual_premium as decimal(12, 2)) as annual_premium,
    cast(effective_date as date)           as effective_date,
    cast(expiration_date as date)          as expiration_date,
    cast(updated_at as timestamp)          as updated_at
from {{ source('raw', 'policies') }}
