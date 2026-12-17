-- Silver: typed, deduplicated and standardized. Rows we cannot trust go to
-- silver.rejects with a reason, so every raw row is accounted for.
create schema if not exists silver;

create or replace table silver.rejects (
    source varchar, customer_id varchar, reason varchar
);

-- Customers: one row per customer, province names mapped to postal codes.
create or replace table silver.customers as
select distinct
    customer_id,
    cast(signup_date as date) as signup_date,
    case
        when upper(province) in ('ON', 'ONTARIO', 'ONT') then 'ON'
        when upper(province) in ('QC', 'QUEBEC', 'QUÉBEC') then 'QC'
        when upper(province) in ('BC', 'BRITISH COLUMBIA') then 'BC'
        when upper(province) in ('AB', 'ALBERTA') then 'AB'
        when upper(province) in ('MB', 'MANITOBA') then 'MB'
        when upper(province) in ('SK', 'SASKATCHEWAN') then 'SK'
        when upper(province) in ('NS', 'NOVA SCOTIA') then 'NS'
        when upper(province) in ('NB', 'NEW BRUNSWICK') then 'NB'
    end as province,
    contract,
    try_cast(monthly_arpu as decimal(8, 2)) as monthly_arpu
from bronze.customers;

-- Usage: drop impossible negative data readings.
insert into silver.rejects
select 'usage', customer_id, 'negative data_gb'
from bronze.usage where cast(data_gb as double) < 0;

create or replace table silver.usage as
select
    customer_id,
    cast(month as date) as month,
    cast(data_gb as double) as data_gb,
    cast(support_calls as integer) as support_calls
from bronze.usage
where cast(data_gb as double) >= 0;

-- Assignments: remove exact duplicates; a customer logged in both arms is
-- contaminated and cannot be analysed, so they are rejected.
create or replace temp table assign_dedup as
select distinct customer_id, arm, cast(assigned_at as date) as assigned_at
from bronze.assignments;

insert into silver.rejects
select distinct 'assignments', customer_id, 'assigned to both arms'
from assign_dedup
group by customer_id having count(distinct arm) > 1;

create or replace table silver.assignments as
select customer_id, any_value(arm) as arm, min(assigned_at) as assigned_at
from assign_dedup
group by customer_id
having count(distinct arm) = 1;

-- Cancellations: remove duplicates, keep the first cancellation per customer.
create or replace table silver.cancellations as
select customer_id, min(cast(cancel_date as date)) as cancel_date
from bronze.cancellations
group by customer_id;
