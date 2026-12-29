-- One row per claim. Grain: claim_id.
select
    c.claim_id,
    p.policy_key,
    c.policy_id,
    c.loss_date,
    c.reported_date,
    datediff('day', c.loss_date, c.reported_date)   as report_lag_days,
    c.cause_of_loss,
    c.claim_status,
    c.reserve_amount,
    coalesce(cp.paid_amount, 0)                      as paid_amount,
    coalesce(cp.payment_count, 0)                    as payment_count,
    coalesce(cp.missing_amount_count, 0)             as missing_amount_count,
    c.reserve_amount + coalesce(cp.paid_amount, 0)   as incurred_amount
from {{ ref('stg_claims') }} c
left join {{ ref('int_claim_payments') }} cp using (claim_id)
left join {{ ref('dim_policy') }} p
    on p.policy_id = c.policy_id and p.is_current
