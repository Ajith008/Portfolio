select
    claim_id,
    count(*)                                   as payment_count,
    coalesce(sum(amount), 0)                   as paid_amount,
    count(*) filter (where is_amount_missing)  as missing_amount_count,
    min(payment_date)                          as first_payment_date,
    max(payment_date)                          as last_payment_date
from {{ ref('stg_payments') }}
group by claim_id
