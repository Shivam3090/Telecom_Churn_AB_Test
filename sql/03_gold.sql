-- Gold: one row per customer in the experiment, ready for analysis.
create schema if not exists gold;

-- Customers who had already cancelled before they were assigned were never
-- really at risk during the test, so they are excluded.
insert into silver.rejects
select 'experiment', a.customer_id, 'cancelled before assignment'
from silver.assignments a
join silver.cancellations c using (customer_id)
where c.cancel_date < a.assigned_at;

create or replace table gold.experiment_customers as
with usage_6m as (
    select customer_id,
           avg(data_gb) as avg_data_gb,
           avg(support_calls) as avg_support_calls
    from silver.usage
    group by customer_id
),
arpu_fill as (
    select contract, median(monthly_arpu) as median_arpu
    from silver.customers group by contract
),
base as (
    select
        a.customer_id,
        a.arm,
        a.assigned_at,
        c.province,
        c.contract,
        datediff('month', c.signup_date, a.assigned_at) as tenure_months,
        coalesce(c.monthly_arpu, f.median_arpu) as monthly_arpu,
        c.monthly_arpu is null as arpu_imputed,
        u.avg_data_gb,
        u.avg_support_calls,
        x.cancel_date
    from silver.assignments a
    join silver.customers c using (customer_id)
    join arpu_fill f using (contract)
    left join usage_6m u using (customer_id)
    left join silver.cancellations x using (customer_id)
    where x.cancel_date is null or x.cancel_date >= a.assigned_at
)
select
    *,
    case
        when contract = 'Month-to-month' and tenure_months < 12 then 'Month-to-month, under 1 year'
        when contract = 'Month-to-month' then 'Month-to-month, 1 year or more'
        else 'On contract'
    end as segment,
    coalesce(cancel_date <= assigned_at + interval 90 day, false) as churned_90d,
    -- months the customer was still billed during the 3-month offer period
    least(3, coalesce(datediff('day', assigned_at, cancel_date), 90) / 30.0) as months_active
from base;
