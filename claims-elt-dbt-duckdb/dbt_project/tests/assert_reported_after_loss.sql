-- A claim cannot be reported before the loss occurred.
select claim_id from {{ ref('fct_claims') }} where report_lag_days < 0
