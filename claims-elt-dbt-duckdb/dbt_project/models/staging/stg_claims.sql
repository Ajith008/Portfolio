-- Source contains exact duplicate rows and inconsistent casing; both are fixed here.
with typed as (
    select
        claim_id,
        policy_id,
        cast(loss_date as date)                 as loss_date,
        cast(reported_date as date)             as reported_date,
        upper(trim(cause_of_loss))              as cause_of_loss,
        upper(trim(status))                     as claim_status,
        cast(reserve_amount as decimal(12, 2))  as reserve_amount
    from {{ source('raw', 'claims') }}
),
deduped as (
    select *, row_number() over (partition by claim_id order by reported_date) as rn
    from typed
)
select * exclude (rn) from deduped where rn = 1
