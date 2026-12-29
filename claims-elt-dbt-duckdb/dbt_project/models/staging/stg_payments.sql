-- Payments with a missing amount are kept but flagged, so finance can review them.
select
    payment_id,
    claim_id,
    cast(payment_date as date)                     as payment_date,
    try_cast(nullif(trim(amount), '') as decimal(12, 2)) as amount,
    nullif(trim(amount), '') is null               as is_amount_missing
from {{ source('raw', 'payments') }}
