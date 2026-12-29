-- Fails if any claim has a negative paid or reserve amount.
select claim_id from {{ ref('fct_claims') }}
where paid_amount < 0 or reserve_amount < 0
