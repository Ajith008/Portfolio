select
    d::date                    as date_day,
    year(d)                    as year,
    quarter(d)                 as quarter,
    month(d)                   as month,
    strftime(d, '%Y-%m')       as year_month,
    dayofweek(d) in (0, 6)     as is_weekend
from range(date '2023-01-01', date '2027-12-31', interval 1 day) t(d)
