-- Business question: which lines of business and states are least profitable?
with premium as (
    select line_of_business, state, sum(annual_premium) as earned_premium, count(*) as policy_count
    from {{ ref('dim_policy') }} where is_current
    group by all
),
losses as (
    select p.line_of_business, p.state, sum(f.incurred_amount) as incurred_losses, count(*) as claim_count
    from {{ ref('fct_claims') }} f
    join {{ ref('dim_policy') }} p on p.policy_key = f.policy_key
    group by all
)
select
    premium.line_of_business,
    premium.state,
    premium.policy_count,
    coalesce(losses.claim_count, 0)                                   as claim_count,
    premium.earned_premium,
    coalesce(losses.incurred_losses, 0)                               as incurred_losses,
    round(coalesce(losses.incurred_losses, 0) / premium.earned_premium, 4) as loss_ratio
from premium
left join losses using (line_of_business, state)
order by loss_ratio desc
